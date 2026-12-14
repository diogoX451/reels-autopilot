"""Personagens de demonstração no Blender: Lia (confeiteira) e Beto (entregador).

Formas arredondadas, argila fosca, cores da paleta (render3d.COR) nas roupas. Rosto: olhos com pálpebras e cílios,
sobrancelhas, nariz, bochechas e boca com shape keys que segue a fala pelas formas do Rhubarb Lip Sync (visemas()).
Medidas, cores, emoções e formas de boca em rosto.json; Pessoa.expressar() anima tudo. Personagem novo: uma
entrada em rosto.json com "base" e só o que muda (ficha()), sem tocar neste arquivo.

Esqueleto de vazios, sem armature: raiz > quadril > tronco > peito > cabeça; ombro > cotovelo > mão; coxa > joelho.
Coordenadas: as medidas estão num sistema de y para cima e frente +z e passam por b(): Blender (x, -z, y),
frente -y. Ângulos das juntas na mesma convenção: x negativo leva braço e perna para a frente,
positivo inclina tronco e cabeça para a frente; girar() converte.
"""
import bisect
import json
import math
import os
import random
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

from render3d import ligar, material, vazio


def b(p):
    return (p[0], -p[2], p[1])


def bs(s):
    return (s[0], s[2], s[1])


def girar(obj, r):
    """Ângulos (x, y, z) do sistema local. three aplica z, y, x; no Blender isso é a ordem YZX com y -> -z."""
    obj.rotation_mode = "YZX"
    obj.rotation_euler = (r[0], -r[2], r[1])


# ---------- malhas ----------
def peca(nome, mat, pai, fazer, local=(0, 0, 0), escala=(1, 1, 1), rot=None):
    bm = bmesh.new()
    fazer(bm)
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.shade_smooth()
    o = ligar(bpy.data.objects.new(nome, me), pai)
    o.location = b(local)
    o.scale = bs(escala)
    if rot:
        girar(o, rot)
    return o


def esfera(r=1.0, u=32, v=20):
    return lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)


def capsula(r, comp, u=24, v=16):
    """Cápsula em pé, centrada na origem, como a CapsuleGeometry."""
    def f(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
        for vt in bm.verts:
            vt.co.z += comp / 2 if vt.co.z >= -1e-6 else -comp / 2
    return f


def cone(r_topo, r_base, h, lados=32):
    return lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=lados, radius1=r_base, radius2=r_topo, depth=h)


def arco(r_topo, r_base, h, ang, lados=32):
    """Pedaço de cilindro aberto de frente para -y (avental). Ganha espessura com solidify."""
    def f(bm):
        def anel(r, z):
            return [bm.verts.new((r * math.sin(a), -r * math.cos(a), z)) for a in (ang * (i / lados - 0.5) for i in range(lados + 1))]
        cima, baixo = anel(r_topo, h / 2), anel(r_base, -h / 2)
        for i in range(lados):
            bm.faces.new((baixo[i], baixo[i + 1], cima[i + 1], cima[i]))
    return f


def anel(raio, esp, seg=40, sub=12):
    """Toro deitado (plano xy)."""
    def f(bm):
        g = [[bm.verts.new(((raio + esp * math.cos(c)) * math.cos(a), (raio + esp * math.cos(c)) * math.sin(a), esp * math.sin(c)))
              for c in (2 * math.pi * j / sub for j in range(sub))] for a in (2 * math.pi * i / seg for i in range(seg))]
        for i in range(seg):
            for j in range(sub):
                bm.faces.new((g[i][j], g[(i + 1) % seg][j], g[(i + 1) % seg][(j + 1) % sub], g[i][(j + 1) % sub]))
    return f


def bloco(w, h, d):
    """Caixa w (x) por h (y local) por d (z local); arredonde com chanfrar()."""
    def f(bm):
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x, v.co.y, v.co.z = v.co.x * w, v.co.y * d, v.co.z * h
    return f


def chanfrar(o, largura, seg=3):
    m = o.modifiers.new("chanfro", "BEVEL")
    m.width, m.segments, m.harden_normals = largura, seg, True
    return o


def nuvem(pontos, sub=2):
    """Muitas bolinhas numa malha só (cachos). pontos: [(p_cena_ts, raio)]."""
    def f(bm):
        from mathutils import Matrix
        for p, r in pontos:
            bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r, matrix=Matrix.Translation(b(p)))
    return f


def calota(r, ang, u=32, v=8, baixo=False):
    """Calota esférica de raio r em volta do eixo +z (−z com baixo), do polo até o ângulo ang: íris, pupila, pálpebras."""
    def f(bm):
        s = -1 if baixo else 1
        polo = bm.verts.new((0, 0, s * r))
        aneis = [[bm.verts.new((r * math.sin(p) * math.cos(a), r * math.sin(p) * math.sin(a), s * r * math.cos(p)))
                  for a in (2 * math.pi * j / u for j in range(u))] for p in (ang * (i + 1) / v for i in range(v))]
        for j in range(u):
            bm.faces.new((polo, aneis[0][j], aneis[0][(j + 1) % u]))
        for a, c in zip(aneis, aneis[1:]):
            for j in range(u):
                bm.faces.new((a[j], c[j], c[(j + 1) % u], a[(j + 1) % u]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return f


def tubo(pontos, raios, lados=8, ref=(0, 1, 0)):
    """Tubo pelos pontos (Blender), com raio variável e pontas fechadas: sobrancelha, cílios. ref: eixo nunca paralelo ao tubo."""
    def f(bm):
        aneis = []
        for i, (p, r) in enumerate(zip(pontos, raios)):
            tg = (Vector(pontos[min(i + 1, len(pontos) - 1)]) - Vector(pontos[max(i - 1, 0)])).normalized()
            n = tg.cross(Vector(ref)).normalized()
            m = tg.cross(n)
            aneis.append([bm.verts.new(Vector(p) + r * (math.cos(a) * n + math.sin(a) * m))
                          for a in (2 * math.pi * j / lados for j in range(lados))])
        for a, c in zip(aneis, aneis[1:]):
            for j in range(lados):
                bm.faces.new((a[j], a[(j + 1) % lados], c[(j + 1) % lados], c[j]))
        bm.faces.new(aneis[0][::-1])
        bm.faces.new(aneis[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return f


# ---------- materiais ----------
def argila(nome, cor, rug=0.84, tecido=0.0, pele=False):
    m = material(nome, cor, rug=rug, especular=0.3)
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    if tecido:
        bsdf.inputs["Sheen Weight"].default_value = tecido
    if pele:
        bsdf.inputs["Subsurface Weight"].default_value = 0.12
        bsdf.inputs["Subsurface Radius"].default_value = (0.9, 0.45, 0.3)
        bsdf.inputs["Subsurface Scale"].default_value = 0.02
    return m


# ---------- poses ----------
POSES = {  # poses do corpo
    "neutra": {"tronco": (0.02, 0, 0), "cabeca": (0.06, 0, 0), "bracoE": (-0.08, 0, 0.1), "cotoveloE": -0.2, "bracoD": (-0.08, 0, -0.1), "cotoveloD": -0.2},
    "esfregaOlhos": {"tronco": (0.2, 0, 0.03), "cabeca": (0.34, 0, 0.05), "bracoE": (-0.6, 0, 0.2), "cotoveloE": -0.72, "bracoD": (-1.9, 0, 0.36), "cotoveloD": -2.2},
    "esperanca": {"tronco": (0.03, 0, 0), "cabeca": (0.16, 0, 0), "bracoE": (-1.05, 0, 0.1), "cotoveloE": -1.2, "bracoD": (-0.95, 0, -0.1), "cotoveloD": -1.25},
    "olhaCelular": {"tronco": (0.14, 0, 0), "cabeca": (0.48, 0.12, 0), "bracoE": (-0.45, 0, 0.2), "cotoveloE": -0.75, "bracoD": (-0.8, 0, -0.06), "cotoveloD": -1.55},
    "paralisada": {"tronco": (0.14, 0, 0), "cabeca": (0.36, 0, 0), "bracoE": (-0.14, 0, 0.07), "cotoveloE": -0.12, "bracoD": (-0.14, 0, -0.07), "cotoveloD": -0.12},
    "comemora": {"tronco": (-0.06, 0, 0), "cabeca": (-0.18, 0, 0), "bracoE": (-2.75, 0, 0.32), "cotoveloE": -0.35, "bracoD": (-2.75, 0, -0.32), "cotoveloD": -0.35},
    "explica": {"tronco": (0.04, 0, 0), "cabeca": (0.04, 0, 0), "bracoE": (-0.1, 0, 0.12), "cotoveloE": -0.3, "bracoD": (-0.55, 0, -0.22), "cotoveloD": -1.15},
    "explicaDuas": {"tronco": (0.05, 0, 0), "cabeca": (0.02, 0, 0), "bracoE": (-0.55, 0, 0.24), "cotoveloE": -1.1, "bracoD": (-0.55, 0, -0.24), "cotoveloD": -1.1},
    "aponta": {"tronco": (0.02, 0, 0), "cabeca": (0.0, 0, 0), "bracoE": (-0.1, 0, 0.12), "cotoveloE": -0.3, "bracoD": (-1.35, 0, -0.05), "cotoveloD": -0.15},
    "semGraca": {"tronco": (0.1, 0, -0.04), "cabeca": (0.34, -0.1, -0.12), "bracoE": (-2.1, 0, 0.75), "cotoveloE": -2.35, "bracoD": (-0.3, 0, -0.1), "cotoveloD": -0.6},
    "susto": {"tronco": (-0.08, 0, 0), "cabeca": (-0.12, 0, 0), "bracoE": (-0.7, 0, 0.35), "cotoveloE": -1.7, "bracoD": (-0.7, 0, -0.35), "cotoveloD": -1.7},
    "segura": {"tronco": (0.04, 0, 0), "cabeca": (0.1, 0, 0), "bracoE": (-0.5, 0, 0.16), "cotoveloE": -1.0, "bracoD": (-0.12, 0, -0.1), "cotoveloD": -0.3},
}


def mistura_pose(a, c, k):
    def lerp(x, y):
        return tuple(p + (q - p) * k for p, q in zip(x, y)) if isinstance(x, tuple) else x + (y - x) * k
    return {chave: lerp(a[chave], c[chave]) for chave in a}


# ---------- rosto ----------
# Tudo que se ajusta (medidas, cores, emoções, formas de boca) está em rosto.json; confira com scripts/rosto_folha.py.
ROSTO = json.loads(Path(__file__).with_name("rosto.json").read_text(encoding="utf-8"))
EMOCOES, VISEMAS, EMOCAO_DA_POSE = ROSTO["emocoes"], ROSTO["visemas"], ROSTO["emocao_da_pose"]
FORMAS = [k for k in VISEMAS if k != "X"]  # shape keys da boca; X (repouso) é a base
CRANIO_C, CRANIO_R = (0.0, 0.11, 0.008), (0.1248, 0.143, 0.1274)  # elipsoide do _cranio (já com a escala)
RHUBARB = os.environ.get("RHUBARB") or shutil.which("rhubarb") or "rhubarb"  # README: Rhubarb Lip Sync
COLUNAS = 28
# Linhas da malha da boca, de baixo para cima: lábio de baixo (fração da espessura, de fora para dentro), as 5 linhas de
# dentro (borda de baixo, topo da língua, meio, base dos dentes, borda de cima) e o lábio de cima (de dentro para fora).
LINHAS = [("baixo", 1.0), ("baixo", 0.6), ("baixo", 0.25), ("dentro", 0), ("dentro", 1), ("dentro", 2), ("dentro", 3),
          ("dentro", 4), ("cima", 0.25), ("cima", 0.6), ("cima", 1.0)]
MAT_DA_FAIXA = [0, 0, 0, 3, 1, 1, 2, 0, 0, 0]  # entre as linhas: 0 lábio, 1 interior, 2 dentes, 3 língua (só no meio)


def mistura_emocao(a, c, k):
    return {chave: EMOCOES[a][chave] + (EMOCOES[c][chave] - EMOCOES[a][chave]) * k for chave in EMOCOES[a]}


def na_pele(x, y, folga=0.0):
    """Ponto na frente do crânio (x, y do sistema local) e o giro que aponta o +z local para fora da pele."""
    (cx, cy, cz), (a, bb, c) = CRANIO_C, CRANIO_R
    u, v = x / a, (y - cy) / bb
    z = cz + c * math.sqrt(max(0.0, 1 - u * u - v * v))
    n = Vector((x / a ** 2, (y - cy) / bb ** 2, (z - cz) / c ** 2)).normalized()
    return tuple(Vector((x, y, z)) + n * folga), (-math.asin(n.y), math.atan2(n.x, n.z), 0.0)


def envelope(mp3, por_segundo=100):
    """Volume da fala (0..1, normalizado no percentil 95) a cada 1/por_segundo s do mp3. Abre a boca no ritmo da voz."""
    import subprocess
    import numpy as np
    bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                           capture_output=True, check=True).stdout
    x = np.frombuffer(bruto, np.int16).astype(np.float32)
    n = 8000 // por_segundo
    rms = np.sqrt(np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1))
    return np.clip(rms / (np.percentile(rms, 95) + 1e-6), 0, 1.2)


def visemas(mp3):
    """[(segundo, forma)] da fala: formas de boca A–H/X do Rhubarb Lip Sync (MIT), lidas do áudio. Cache em NN.boca.json.
    Sem o Rhubarb (variável RHUBARB), cai no volume: quanto mais alto, mais aberta."""
    mp3 = Path(mp3)
    cache = mp3.with_suffix(".boca.json")
    if cache.exists() and cache.stat().st_mtime >= mp3.stat().st_mtime:
        return [tuple(c) for c in json.loads(cache.read_text())]
    if not Path(RHUBARB).exists():
        print(f"[personagens] sem o Rhubarb em {RHUBARB}: boca pelo volume", flush=True)
        return [(i / 20, "D" if x > 0.65 else "C" if x > 0.35 else "B" if x > 0.12 else "X") for i, x in enumerate(envelope(mp3, 20))]
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "fala.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-ac", "1", "-ar", "16000", str(wav)], check=True)
        saida = subprocess.run([RHUBARB, "-q", "-r", "phonetic", "-f", "json", str(wav)], capture_output=True, text=True, check=True).stdout
    cues = [(c["start"], c["value"]) for c in json.loads(saida)["mouthCues"]]
    cache.write_text(json.dumps(cues))
    return cues


def pesos_da_boca(cues, s, troca=0.07):
    """Pesos das formas no segundo s do áudio: cada forma entra em `troca` s, misturada à anterior."""
    i = bisect.bisect_right([c[0] for c in cues], s) - 1
    if i < 0:
        return {"X": 1.0}
    k = min(1.0, (s - cues[i][0]) / troca)
    k = k * k * (3 - 2 * k)
    w = {cues[i - 1][1] if i else "X": 1 - k}
    w[cues[i][1]] = w.get(cues[i][1], 0.0) + k
    return w


def boca_pontos(bc, v, curva=0.0):
    """Vértices da boca (Blender, espaço da cabeça) na forma v de VISEMAS, cantos em curva (−1..1). bc: "boca" do rosto.json.
    A abertura, a língua, os dentes e os lábios são faixas da mesma malha: os dentes nunca saem da boca."""
    meia = bc["largura"] * v["largura"]
    h = bc["fresta"] + bc["abertura"] * v["abre"]
    pts = []
    for nome, fr in LINHAS:
        for i in range(COLUNAS + 1):
            s = -1 + 2 * i / COLUNAS
            g = max(0.0, 1 - abs(s) ** 2.2) ** 0.5
            meio = bc["sorriso"] * curva * s * s
            cima, baixo = meio + h * bc["cima"] * g, meio - h * (1 - bc["cima"]) * g
            x, folga = meia * s, 0.0005
            if nome == "dentro":  # língua embaixo e dentes em cima, frações da abertura (lingua + dentes <= 1)
                yl, yd = baixo + (cima - baixo) * v["lingua"], cima - (cima - baixo) * v["dentes"]
                y = (baixo, yl, (yl + yd) / 2, yd, cima)[fr]
            else:
                esp = bc["labio"] * (0.45 + 0.55 * g) * (1.15 if nome == "baixo" else 1.0)
                y = cima + esp * fr if nome == "cima" else baixo - esp * fr
                x *= 1 + 0.12 * fr
                folga = 0.0005 * (1 - fr) - 0.0007 * fr + bc["volume"] * (1 + v["bico"]) * math.sin(math.pi * fr ** 0.75)
            pts.append(b(na_pele(x, bc["y"] + y, folga)[0]))
    return pts


@dataclass
class Pessoa:
    raiz: object
    quadril: object
    tronco: object
    peito: object
    cabeca: object
    ombroE: object
    ombroD: object
    cotE: object
    cotD: object
    coxaE: object
    coxaD: object
    joelhoE: object
    joelhoD: object
    maoE: object
    maoD: object
    itens: dict
    altura_quadril: float
    olhar: float = 0.0  # giro fixo da cabeça (rad), para olhar a outra personagem com o corpo aberto para a câmera
    rosto: dict | None = None

    @property
    def juntas(self):
        r = self.rosto or {}
        return [self.raiz, self.quadril, self.tronco, self.peito, self.cabeca, self.ombroE, self.ombroD, self.cotE, self.cotD,
                self.coxaE, self.coxaD, self.joelhoE, self.joelhoD, *self.itens.values(), *r.get("animados", [])]

    @property
    def extras(self):
        """Shape keys da boca: o render3d grava o valor em cada quadro."""
        return [(kb, "value") for kb in (self.rosto or {}).get("formas", {}).values()]

    def expressar(self, emo, t, boca=None):
        """emo: dict de EMOCOES (já misturado). boca: pesos das formas da própria fala agora (pesos_da_boca); None = calada."""
        r, cfg = self.rosto, self.rosto["cfg"]
        pisca = max((max(0.0, 1 - abs(t - tp) / 0.075) for tp in r["piscadas"] if abs(t - tp) < 0.08), default=0.0)
        cima = max(-0.3, min(0.95, cfg["palpebra"]["cima"] + 0.9 * (emo["olho"] - 1)))
        cima += (-0.97 - cima) * pisca
        baixo = max(-0.98, min(-0.2, cfg["palpebra"]["baixo"] + 0.45 * emo["baixo"] + 0.15 * pisca))
        olhadinha = r["olhadinhas"][int(t / 1.3) % len(r["olhadinhas"])]  # micro-movimento dos olhos
        for lado, sup, inf, mira, base in r["olhos"]:
            sup.rotation_euler = (-math.asin(cima), lado * 0.35 * emo["inclina"], 0.0)  # borda da frente na altura `cima`
            inf.rotation_euler = (-math.asin(baixo), 0.0, 0.0)
            mira.rotation_euler = (base[0] + olhadinha[1], 0.0, base[1] + olhadinha[0])
        for lado, s, loc, rot in r["sobr"]:
            s.location = (loc[0], loc[1], loc[2] + emo["sobe"] + 0.002 * pisca)
            girar(s, (rot[0], rot[1], -lado * emo["inclina"]))
        for g, loc in r["bochechas"]:
            g.location = (loc[0], loc[1], loc[2] + 0.003 * max(0.0, emo["curva"]))
        w = dict(boca) if boca else {"X": 1.0}
        calada = w.pop("X", 0.0)  # sem som, a boca fica como a emoção pede (entreaberta, em "o")
        w["B"] = w.get("B", 0.0) + calada * emo["abre"] * (1 - emo["redonda"])
        w["E"] = w.get("E", 0.0) + calada * emo["abre"] * emo["redonda"]
        for k, kb in r["formas"].items():
            kb.value = emo["curva"] if k == "sorriso" else w.get(k, 0.0)

    def posar(self, p, t=0.0, fala=0.0, acento=0.0):
        """p: pose (dict como POSES). fala: 0..1, quanto está falando. acento: pulso das sílabas (0..1)."""
        resp = math.sin(t * 1.55)
        tr = p["tronco"]
        girar(self.tronco, (tr[0] + 0.006 * resp + 0.02 * acento, tr[1] + 0.03 * fala * math.sin(t * 2.1), tr[2]))
        self.peito.scale = (1 + 0.006 * resp, 1 + 0.01 * resp, 1 + 0.008 * resp)
        cb = p["cabeca"]
        girar(self.cabeca, (cb[0] + 0.012 * math.sin(t * 0.9) + 0.07 * acento - 0.02 * fala,
                            cb[1] + self.olhar + 0.016 * math.sin(t * 0.63) + 0.05 * fala * math.sin(t * 1.7), cb[2] + 0.03 * fala * math.sin(t * 1.3)))
        girar(self.ombroE, p["bracoE"])
        girar(self.ombroD, p["bracoD"])
        girar(self.cotE, (p["cotoveloE"] - 0.1 * acento * fala, 0, 0))
        girar(self.cotD, (p["cotoveloD"] - 0.14 * acento * fala, 0, 0))
        self.quadril.location = (0, 0, self.altura_quadril + 0.004 * resp)


# ---------- construção ----------
def _cabelo_cacheado(semente=11):
    rnd = random.Random(semente)
    pts = []
    for _ in range(150):
        u, th = rnd.uniform(-1, 1), rnd.uniform(0, 2 * math.pi)
        s = math.sqrt(1 - u * u)
        d = (s * math.cos(th), u, s * math.sin(th))
        if d[2] > 0.12 and d[1] < 0.8:
            continue  # rosto e testa livres
        pts.append(((d[0] * 0.14, 0.13 + d[1] * 0.145, d[2] * 0.135 - 0.008), 0.034 + rnd.random() * 0.026))
    for _ in range(120):
        th = math.pi * 0.08 + rnd.random() * math.pi * 0.84  # volta por trás, de um lado ao outro
        y, rr = 0.09 - rnd.random() * 0.36, 0.135 + rnd.random() * 0.05
        pts.append(((math.cos(th) * rr, y, -math.sin(th) * rr * 0.92 + 0.012), 0.032 + rnd.random() * 0.026))
    return pts


def _cabelo_curto(semente=5):
    """Curto e ondulado: calota de bolinhas no alto e atrás, nuca baixa, rosto e orelhas livres."""
    rnd = random.Random(semente)
    pts = []
    while len(pts) < 170:
        u, th = rnd.uniform(-1, 1), rnd.uniform(0, 2 * math.pi)
        s = math.sqrt(1 - u * u)
        d = (s * math.cos(th), u, s * math.sin(th))
        if d[1] < 0.05 or (d[2] > 0.25 and d[1] < 0.72) or (d[1] < 0.3 and abs(d[0]) > 0.75):
            continue
        rr = 0.128 + (0.018 if d[1] > 0.6 else 0.006) * rnd.random()
        pts.append(((d[0] * rr * 1.02, 0.125 + d[1] * rr * 1.12, d[2] * rr), 0.024 + rnd.random() * 0.02))
    for _ in range(40):  # nuca
        th = math.pi * 0.2 + rnd.random() * math.pi * 0.6
        pts.append(((math.cos(th) * 0.12, 0.06 + rnd.random() * 0.06, -math.sin(th) * 0.115), 0.022 + rnd.random() * 0.012))
    return pts


ESTILOS = {
    "lia": {"pele": "#E2B08E", "cabelo": "#8E3A1C", "cachos": True, "blusa": "#FF8F6B", "manga_curta": True, "avental": None,
            "calca": "#2F2D7A", "barra": None, "sapato": "#F4F0E8", "cinto": None, "gola": "#FAF7F2", "brinco": True, "escala": 0.97},
    "beto": {"pele": "#6E4630", "cabelo": "#141016", "cachos": False, "blusa": "#E8B04A", "manga_curta": True, "avental": None,
             "calca": "#2E3A59", "barra": None, "sapato": "#F4F0E8", "cinto": "#3A2A20", "gola": None, "brinco": False, "escala": 1.05},
}


def ficha(nome):
    """Rosto e corpo de um personagem de rosto.json. Personagem novo: "base" (lia ou beto) e só o que muda; "corpo"
    troca roupa, pele e cabelo (chaves de ESTILOS). Um nível de mistura: {"olho": {"iris_cor": ...}} mantém o resto."""
    p = ROSTO["personagens"][nome]
    base = ficha(p["base"]) if "base" in p else {"corpo": ESTILOS[nome]}
    f = {**base, **p}
    for k, v in base.items():
        if isinstance(v, dict) and isinstance(p.get(k), dict):
            f[k] = {**v, **p[k]}
    return f


def _rosto(nome, estilo, e, cabeca, pele):
    """Olhos (globo, íris, pupila, reflexo, pálpebras de pele e cílios), sobrancelhas, nariz, bochechas e a boca com shape
    keys, presos à pele do crânio. Medidas e cores em rosto.json; animação em Pessoa.expressar()."""
    cfg = ficha(estilo)
    rnd = random.Random(sum(map(ord, nome)))
    o, pal, sb = cfg["olho"], cfg["palpebra"], cfg["sobrancelha"]
    branco = argila(f"{nome}_olho", o["branco"], rug=0.25)
    iris = argila(f"{nome}_iris", o["iris_cor"], rug=0.2)
    pupila = argila(f"{nome}_pupila", o["pupila_cor"], rug=0.15)
    brilho = material(f"{nome}_brilho", "#FFFFFF", rug=1, brilho=4)
    pelo = argila(f"{nome}_pelo", sb["cor"] or e["cabelo"], rug=0.9)
    r = {"cfg": cfg, "olhos": [], "sobr": [], "bochechas": []}

    def grupo(nm, x, y, folga):
        p, rot = na_pele(x, y, folga)
        g = vazio(f"{nome}_{nm}", b(p), cabeca)
        girar(g, rot)
        return g, rot

    for lado in (-1, 1):
        # Globo afundado na cabeça; filhos em coordenadas do Blender do grupo: x lado, −y frente, z cima, raio 1.
        olho, _ = grupo(f"olho{lado}", lado * o["x"], o["y"], -o["fundo"] * o["profundidade"])
        olho.scale = (o["largura"], o["profundidade"], o["altura"])
        peca(f"{nome}_globo{lado}", branco, olho, esfera(1, 32, 20))
        mira = vazio(f"{nome}_mira{lado}", (0, 0, 0), olho)
        # A frente do globo segue a pele e abre ~21° para fora: sem isto as íris ficam divergentes (vesgas). Mira as duas
        # num foco comum à frente do rosto (olho.foco, em m); a matriz do grupo já desfaz o giro e a escala do globo.
        d = (olho.matrix_basis.to_3x3().inverted() @ (Vector(b((0.0, o["y"], o["foco"]))) - olho.location)).normalized()
        base = (math.asin(max(-1.0, min(1.0, -d.z))), math.atan2(d.x, -d.y))  # (inclina, vira) que levam −y até d
        for nm, mat, raio, ang in (("iris", iris, 1.012, math.asin(o["iris"])),
                                   ("pupila", pupila, 1.022, math.asin(o["iris"] * o["pupila"]))):
            peca(f"{nome}_{nm}{lado}", mat, mira, calota(raio, ang)).rotation_euler = (math.pi / 2, 0, 0)  # +z -> frente
        reflexo = peca(f"{nome}_brilho{lado}", brilho, mira, esfera(1, 12, 8))
        reflexo.location = Vector((0.36, -1.0, 0.4)).normalized() * 1.03
        reflexo.scale = (o["brilho"], 0.04, o["brilho"])
        sup = peca(f"{nome}_palpebra_cima{lado}", pele, olho, calota(1.07, math.pi / 2, 32, 10))
        inf = peca(f"{nome}_palpebra_baixo{lado}", pele, olho, calota(1.06, math.pi / 2, 32, 10, baixo=True))
        for pp in (sup, inf):
            s = pp.modifiers.new("espessura", "SOLIDIFY")
            s.thickness, s.offset = 0.09, 0.0
        if pal["cilios"]:  # na borda da pálpebra de cima, mais grosso para fora; ponta = cílio puxado no canto
            pts, rs = [], []
            for i in range(15):
                q = 0.06 + 0.88 * i / 14  # 0 canto de dentro, 1 de fora
                a = math.pi * (1 - q) if lado > 0 else math.pi * q
                pts.append((1.1 * math.cos(a), -1.1 * math.sin(a), 0.02))
                rs.append(pal["cilios"] * (0.45 + 0.75 * q))
            if pal["ponta"]:
                ult = Vector(pts[-1])
                pts += [tuple(ult + Vector((lado * 0.12, -0.04, 0.12)) * pal["ponta"]),
                        tuple(ult + Vector((lado * 0.26, -0.06, 0.3)) * pal["ponta"])]
                rs += [rs[-1] * 0.8, rs[-1] * 0.35]
            peca(f"{nome}_cilios{lado}", pelo, sup, tubo(pts, rs, ref=(0, 0, 1)))
        r["olhos"].append((lado, sup, inf, mira, base))

        sobr, rot = grupo(f"sobr{lado}", lado * sb["x"], sb["y"], sb["espessura"] * 0.5)
        pts, rs = [], []
        for i in range(13):  # arco mais alto a 60% para fora, grossa por dentro e fina na ponta; acompanha a curva da testa
            q = i / 12
            x = lado * (q - 0.5) * sb["comprimento"]
            pts.append((x, x * x / 0.25, sb["arco"] * (1 - ((q - 0.6) / 0.6) ** 2)))
            rs.append(sb["espessura"] * (1 - 0.5 * q) * min(1.0, 0.5 + 4 * q, 0.35 + 4 * (1 - q)))
        peca(f"{nome}_sobrancelha{lado}", pelo, sobr, tubo(pts, rs, ref=(0, 1, 0)))
        r["sobr"].append((lado, sobr, tuple(sobr.location), rot))

        bq = cfg["bochecha"]
        if bq["forca"]:
            g, _ = grupo(f"bochecha{lado}", lado * bq["x"], bq["y"], -0.004)
            peca(f"{nome}_rubor{lado}", argila(f"{nome}_rubor", bq["cor"], rug=0.8), g, esfera(1, 20, 12),
                 escala=(0.022, 0.015, 0.0035 + 0.003 * bq["forca"]))
            r["bochechas"].append((g, tuple(g.location)))

    nz = cfg["nariz"]
    nariz, _ = grupo("nariz", 0.0, nz["y"], -0.3 * nz["saliencia"])
    peca(f"{nome}_nariz", pele, nariz, esfera(1, 24, 16), escala=(nz["largura"], nz["altura"], nz["saliencia"]))
    r["formas"] = _boca(nome, cfg["boca"], cabeca)

    t, r["piscadas"] = rnd.uniform(0.4, 1.5), []
    while t < 180:
        r["piscadas"].append(t)
        if rnd.random() < 0.15:
            r["piscadas"].append(t + 0.22)  # piscada dupla de vez em quando
        t += rnd.uniform(2.0, 4.2)
    r["olhadinhas"] = [(0.0, 0.0)] + [(rnd.uniform(-0.12, 0.12), rnd.uniform(-0.05, 0.07)) for _ in range(40)]
    r["animados"] = [x for _, sup, inf, mira, _ in r["olhos"] for x in (sup, inf, mira)] + [s for _, s, _, _ in r["sobr"]] + \
        [g for g, _ in r["bochechas"]]
    return r


def _boca(nome, bc, cabeca):
    """Malha da boca (lábios, interior, dentes e língua) com uma shape key por forma de VISEMAS e "sorriso" (−1..1)."""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in boca_pontos(bc, VISEMAS["X"])]
    n = COLUNAS + 1
    for faixa, mat in enumerate(MAT_DA_FAIXA):
        for i in range(COLUNAS):
            f = bm.faces.new((vs[faixa * n + i], vs[faixa * n + i + 1], vs[(faixa + 1) * n + i + 1], vs[(faixa + 1) * n + i]))
            f.material_index = 1 if mat == 3 and abs(-1 + 2 * (i + 0.5) / COLUNAS) > 0.7 else mat
    me = bpy.data.meshes.new(f"{nome}_boca")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(argila(f"{nome}_labio", bc["labio_cor"], rug=0.55, pele=True))
    me.materials.append(argila(f"{nome}_interior", bc["interior"], rug=0.7))
    me.materials.append(argila(f"{nome}_dentes", bc["dentes"], rug=0.35))
    me.materials.append(argila(f"{nome}_lingua", bc["lingua"], rug=0.45))
    me.shade_smooth()
    o = ligar(bpy.data.objects.new(f"{nome}_boca", me), cabeca)
    o.shape_key_add(name="X")
    formas = {}
    for k in FORMAS + ["sorriso"]:
        kb = o.shape_key_add(name=k, from_mix=False)
        for d, p in zip(kb.data, boca_pontos(bc, VISEMAS["X" if k == "sorriso" else k], 1.0 if k == "sorriso" else 0.0)):
            d.co = p
        formas[k] = kb
    formas["sorriso"].slider_min = -1.0
    return formas


def pessoa(nome, estilo, local=(0, 0, 0), giro=0.0, segura=(), olhar=0.0):
    """Monta a personagem de pé em local (Blender), virada giro rad a partir de -y. segura: 'folha', 'celular', 'prancheta'."""
    e = ficha(estilo)["corpo"]
    pele = argila(f"{nome}_pele", e["pele"], rug=0.7, pele=True)
    blusa = argila(f"{nome}_blusa", e["blusa"], tecido=0.35)
    calca = argila(f"{nome}_calca", e["calca"], tecido=0.25)
    sapato = argila(f"{nome}_sapato", e["sapato"], rug=0.6)
    cabelo = argila(f"{nome}_cabelo", e["cabelo"], rug=0.95)

    raiz = vazio(f"{nome}_raiz", local)
    raiz.rotation_euler = (0, 0, giro)
    raiz.scale = (e["escala"],) * 3
    hq = 0.84
    quadril = vazio(f"{nome}_quadril", (0, 0, hq), raiz)
    peca(f"{nome}_bacia", calca, quadril, esfera(1, 24, 18), escala=(0.18, 0.15, 0.13))
    tronco = vazio(f"{nome}_tronco", b((0, 0.04, 0)), quadril)
    peito = vazio(f"{nome}_peito", (0, 0, 0), tronco)
    if e["avental"]:
        peca(f"{nome}_torso", blusa, peito, capsula(0.135, 0.24), (0, 0.24, 0), (1.14, 1, 0.8))
    else:  # camisa por fora desce até o cinto
        peca(f"{nome}_torso", blusa, peito, capsula(0.14, 0.31), (0, 0.205, 0), (1.14, 1, 0.82))

    if e["avental"]:
        av = argila(f"{nome}_avental", e["avental"], tecido=0.3)
        for o in (peca(f"{nome}_peitilho", av, peito, arco(0.128, 0.16, 0.3, math.pi / 1.05), (0, 0.2, 0.012), (1.14, 1, 0.84)),
                  peca(f"{nome}_saia", av, quadril, arco(0.172, 0.225, 0.56, math.pi / 0.825), (0, -0.21, 0.004), (1, 1, 0.82))):
            s = o.modifiers.new("espessura", "SOLIDIFY")
            s.thickness, s.offset = 0.008, 1
        peca(f"{nome}_cintura", av, quadril, anel(0.165, 0.014), (0, 0.07, 0), (1.12, 1, 0.84))
        for lado in (-1, 1):
            chanfrar(peca(f"{nome}_alca{lado}", av, peito, bloco(0.03, 0.2, 0.012), (lado * 0.07, 0.42, 0.098), rot=(0, 0, lado * 0.18)), 0.004)
    if e["cinto"]:  # camisa para dentro: cintura da calça, cinto e barra da camisa
        peca(f"{nome}_cos", calca, quadril, cone(0.168, 0.172, 0.17, 32), (0, 0.03, 0), (1.1, 1, 0.82))
        peca(f"{nome}_cinto", argila(f"{nome}_couro", e["cinto"], rug=0.5), quadril, anel(0.17, 0.016), (0, 0.095, 0), (1.1, 1, 0.82))
        chanfrar(peca(f"{nome}_fivela", argila(f"{nome}_metal", "#C9B48A", rug=0.35), quadril, bloco(0.046, 0.03, 0.012), (0, 0.095, 0.146)), 0.004)
        peca(f"{nome}_barra_camisa", blusa, quadril, cone(0.142, 0.162, 0.16, 32), (0, 0.18, 0), (1.1, 1, 0.82))
    if e["gola"]:
        gola = argila(f"{nome}_gola", e["gola"], tecido=0.35)
        peca(f"{nome}_colarinho", gola, peito, anel(0.06, 0.02), (0, 0.47, 0.0), (1.0, 1, 0.95))
        for k in range(2):  # botões da polo
            peca(f"{nome}_botao{k}", argila(f"{nome}_osso", "#EFE7D7"), peito, esfera(0.008, 12, 8), (0, 0.42 - k * 0.045, 0.118))

    peca(f"{nome}_pescoco", pele, peito, cone(0.046, 0.054, 0.1, 20), (0, 0.5, 0))
    cabeca = vazio(f"{nome}_cabeca", b((0, 0.54, 0)), peito)
    peca(f"{nome}_cranio", pele, cabeca, esfera(0.13, 40, 28), (0, 0.11, 0.008), (0.96, 1.1, 0.98))
    for lado in (-1, 1):
        peca(f"{nome}_orelha{lado}", pele, cabeca, esfera(0.024, 16, 10), (lado * 0.126, 0.1, 0))
        if e["brinco"]:
            peca(f"{nome}_brinco{lado}", material(f"{nome}_perola", "#FFF8EE", rug=0.3), cabeca, esfera(0.011, 12, 8), (lado * 0.128, 0.065, 0.01))
    peca(f"{nome}_cachos" if e["cachos"] else f"{nome}_cabelo", cabelo, cabeca, nuvem(_cabelo_cacheado() if e["cachos"] else _cabelo_curto()))
    rosto = _rosto(nome, estilo, e, cabeca, pele)

    def braco(lado):
        ombro = vazio(f"{nome}_ombro{lado}", b((lado * 0.175, 0.385, 0)), peito)
        if e["manga_curta"]:
            peca(f"{nome}_manga{lado}", blusa, ombro, capsula(0.058, 0.08), (0, -0.07, 0))
            peca(f"{nome}_braco{lado}", pele, ombro, capsula(0.046, 0.19), (0, -0.115, 0))
        else:
            peca(f"{nome}_braco{lado}", blusa, ombro, capsula(0.05, 0.19), (0, -0.115, 0))
        cot = vazio(f"{nome}_cot{lado}", b((0, -0.255, 0)), ombro)
        if not e["manga_curta"]:
            peca(f"{nome}_punho{lado}", blusa, cot, anel(0.044, 0.016, 28, 10), (0, -0.03, 0))
        peca(f"{nome}_antebraco{lado}", pele, cot, capsula(0.04, 0.17), (0, -0.101, 0))
        mao = vazio(f"{nome}_mao{lado}", b((0, -0.245, 0)), cot)
        peca(f"{nome}_palma{lado}", pele, mao, esfera(0.052, 20, 14), (0, -0.015, 0), (0.92, 1.08, 0.72))
        peca(f"{nome}_polegar{lado}", pele, mao, capsula(0.015, 0.04, 12, 8), (lado * -0.05, -0.012, 0.01), rot=(0, 0, lado * 0.55))
        return ombro, cot, mao

    ombroE, cotE, maoE = braco(1)
    ombroD, cotD, maoD = braco(-1)

    def perna(lado):
        coxa = vazio(f"{nome}_coxa{lado}", b((lado * 0.088, -0.02, 0)), quadril)
        peca(f"{nome}_coxam{lado}", calca, coxa, capsula(0.075, 0.27), (0, -0.165, 0))
        joelho = vazio(f"{nome}_joelho{lado}", b((0, -0.37, 0)), coxa)
        peca(f"{nome}_canela{lado}", calca, joelho, capsula(0.058, 0.26), (0, -0.153, 0))
        if e["barra"]:
            peca(f"{nome}_barra{lado}", argila(f"{nome}_barra", e["barra"], tecido=0.25), joelho, cone(0.066, 0.068, 0.04, 24), (0, -0.33, 0))
        peca(f"{nome}_pe{lado}", sapato, joelho, esfera(1, 24, 14), (0, -0.405, 0.035), (0.062, 0.045, 0.115))
        return coxa, joelho

    coxaE, joelhoE = perna(1)
    coxaD, joelhoD = perna(-1)

    itens = {}
    papel = argila("papel", "#FAF7F2", rug=0.9)
    if "folha" in segura:
        itens["folha"] = chanfrar(peca(f"{nome}_folha", papel, maoE, bloco(0.24, 0.32, 0.004), (0, -0.05, 0.02), rot=(-0.25, 0, 0)), 0.002)
    if "celular" in segura:
        cel = chanfrar(peca(f"{nome}_celular", argila("celular", "#1B2B2D", rug=0.4), maoD, bloco(0.082, 0.165, 0.012), (0, -0.05, 0.03), rot=(-0.45, 0, 0)), 0.005)
        itens["celular"] = cel
        peca(f"{nome}_tela", material("tela", "#EAF6F6", rug=0.3, brilho=0.6), cel, bloco(0.07, 0.148, 0.001), (0, 0, 0.0065))
    if "prancheta" in segura:
        pr = chanfrar(peca(f"{nome}_prancheta", argila("madeira_clara", "#C79B66", rug=0.7), maoE, bloco(0.2, 0.28, 0.008), (0.0, -0.06, 0.04), rot=(-0.2, 0, 0.1)), 0.006)
        itens["prancheta"] = pr
        peca(f"{nome}_folha_pr", papel, pr, bloco(0.17, 0.22, 0.002), (0, -0.015, 0.005))
        chanfrar(peca(f"{nome}_clipe", argila("metal", "#BFC6C4", rug=0.35), pr, bloco(0.07, 0.03, 0.014), (0, 0.13, 0.006)), 0.004)

    pessoa_ = Pessoa(raiz, quadril, tronco, peito, cabeca, ombroE, ombroD, cotE, cotD, coxaE, coxaD, joelhoE, joelhoD, maoE, maoD, itens, hq, olhar, rosto)
    pessoa_.expressar(EMOCOES["neutra"], 0.0)  # rosto já arrumado no quadro 0, mesmo sem animação
    return pessoa_
