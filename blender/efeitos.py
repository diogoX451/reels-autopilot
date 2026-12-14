"""Efeitos 3D dos Reels de diálogo, tirados do artigo "How to Make Top 1% 3D Animations With Claude + Blender":
ação no quadro 1 (confete), luz dramática no momento tenso, e insertos no balcão com os moldes do artigo —
documento com carimbo (case file), barra que sobe (rising bar chart), trilho do tempo (timeline rail), vista explodida
e objeto herói (bolo) — com âncoras para as linhas de legenda brancas que o Remotion desenha.

Cada efeito recebe a janela das falas que o pedem (campo `efeitos` do roteiro) e devolve Efeito(animados, pose, ancoras, extras).
Nada de letras no 3D: os nomes vão nas âncoras.
"""
import math
import random
from dataclasses import dataclass, field

import bpy
from mathutils import Vector

from personagens import argila, bloco, chanfrar, cone, esfera, peca
from render3d import Ancora, caixa, cilindro, ligar, material, mola, saida, suave, toro, vazio

PALCO = Vector((0.15, -0.05, 0.952))  # tampo do balcão, entre o notebook e a calculadora
QUASE_ZERO = 1e-4
VIVO = False  # v3+: insertos giram e flutuam sem parar (o dialogo liga com "dinamico": true no plano)


def deriva(t, j, vel):
    """Giro contínuo do inserto (rad/s) desde o começo da janela; zero quando VIVO está desligado."""
    return vel * (t - j.ini) if VIVO else 0.0


@dataclass
class Janela:
    ini: float     # começo do áudio da primeira fala
    fim: float     # fim da última palavra da última fala
    palavras: list  # [(texto, segundo)] das falas da janela

    def quando(self, prefixo, padrao=None):
        """Segundo da primeira palavra que começa com prefixo (para sincronizar com o que é dito)."""
        return next((s for p, s in self.palavras if p.lower().startswith(prefixo)), self.ini if padrao is None else padrao)


@dataclass
class Efeito:
    animados: list
    pose: object
    ancoras: list = field(default_factory=list)
    extras: list = field(default_factory=list)  # (datablock, caminho) com keyframe por quadro
    batidas: list = field(default_factory=list)  # segundos de impacto: a câmera dá um tranco


def surgir(t, t0, t1=None, dur=0.45):
    """0 -> 1 com mola a partir de t0; 1 -> 0 depois de t1."""
    k = mola((t - t0) / dur) if t >= t0 else 0.0
    if t1 is not None:
        k *= 1 - suave((t - t1) / 0.3)
    return max(k, QUASE_ZERO)


def no_mundo(obj, local=(0, 0, 0)):
    return lambda: obj.matrix_world @ Vector(local)


# ---------- quadro 1: confete ----------
def confete(j: Janela, centro, n=90, semente=3, cores=None, tam=(0.034, 0.02), moeda=False, grosso=0.002, chanfro=0.006):
    """Explosão de papel picado já no primeiro quadro; cai devagar como papel e para no chão. Com moeda=True, discos no lugar do papel; com grosso, caixas."""
    rnd = random.Random(semente)
    cores = cores or ["#3F3D99", "#FF8F6B", "#DEDCF3", "#E9A23B", "#C93B3B", "#FAF7F2"]
    raiz = vazio("confete", tuple(centro))
    pedacos = []
    for i in range(n):
        c = rnd.choice(cores)
        if moeda:
            o = cilindro(f"moeda{i}", tam[0], 0.008, argila(f"moeda{c}", c, rug=0.35), lados=28, pai=raiz, chanfro=0.002)
        else:
            o = caixa(f"confete{i}", (*tam, grosso), argila(f"conf{c}", c, rug=0.5), chanfro=chanfro if grosso > 0.01 else 0, pai=raiz)
        a, el = rnd.uniform(0, 2 * math.pi), rnd.uniform(0.3, 1.2)
        v = rnd.uniform(1.6, 3.2)
        pedacos.append((o, Vector((math.cos(a) * math.cos(el) * v, math.sin(a) * math.cos(el) * v, math.sin(el) * v + 1.0)),
                        Vector([rnd.uniform(-10, 10) for _ in range(3)]), rnd.uniform(0, 6.3), rnd.uniform(0.0, 0.12)))
    t0, arrasto, g = j.ini - 0.25, 3.2, 3.0  # começa antes da fala: no quadro 1 já está no ar
    chao = -centro.z + max(0.002, grosso / 2)

    def pose(t):
        for o, v0, w, fase, atraso in pedacos:
            dt = t - t0 - atraso
            if dt <= 0:
                o.scale = (QUASE_ZERO,) * 3
                continue
            e = (1 - math.exp(-arrasto * dt)) / arrasto
            z = (v0.z + g / arrasto) * e - g * dt / arrasto
            o.location = Vector((v0.x * e + 0.04 * math.sin(dt * 5 + fase), v0.y * e + 0.04 * math.cos(dt * 4 + fase), max(z, chao)))
            o.rotation_euler = (w.x * dt, w.y * dt, w.z * dt) if z > chao else (0, 0, fase)
            o.scale = (1, 1, 1)
    return Efeito([o for o, *_ in pedacos], pose)


# ---------- luz dramática ----------
def tenso(j: Janela, luzes):
    """Apaga a loja e acende um foco na Lia durante a fala, como as luzes baixas dos canais de suspense."""
    base = {nome: l.data.energy for nome, l in luzes.items()}
    foco = bpy.data.lights.new("foco_tenso", "SPOT")
    foco.energy, foco.spot_size, foco.spot_blend, foco.color = 0.0, 0.5, 0.35, (1.0, 0.84, 0.66)
    obj = bpy.data.objects.new("foco_tenso", foco)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (0.55, -0.4, 2.7)
    obj.rotation_euler = (Vector((0.15, 0.62, 1.4)) - obj.location).to_track_quat("-Z", "Y").to_euler()
    arvore = bpy.context.scene.world.node_tree
    forca = arvore.nodes["Background"].inputs[1].default_value

    def pose(t):
        k = suave((t - j.ini + 0.1) / 0.35) * (1 - suave((t - j.fim - 0.15) / 0.4))
        for nome, l in luzes.items():
            l.data.energy = base[nome] * (1 - 0.9 * k)
        foco.energy = 380 * k
        arvore.nodes["Background"].inputs[1].default_value = forca * (1 - 0.85 * k)
    return Efeito([], pose, extras=[(l.data, "energy") for l in luzes.values()] + [(foco, "energy"),
                                   (arvore, 'nodes["Background"].inputs[1].default_value')])


# ---------- insertos no balcão ----------
def contrato(j: Janela, rotulos=("Contrato", "Recusado"), gatilho="recus", giro=0.16, visto=False):
    """Contrato desliza pelo balcão (case file) e leva um carimbo vermelho quando a fala diz a palavra do gatilho. Com visto=True, o carimbo
    é primária e deixa um visto no lugar do X."""
    raiz = vazio("contrato", tuple(PALCO))
    papel = argila("papel_contrato", "#FAF7F2", rug=0.9)
    linha = argila("linha_contrato", "#A9B5B5")
    doc = vazio("doc", (0, 0, 0), raiz)
    chanfrar(peca("folha_contrato", papel, doc, bloco(0.3, 0.004, 0.42), (0, 0.002, 0)), 0.003)
    for i in range(7):
        caixa("linha_c", (0.22 if i % 3 else 0.14, 0.008, 0.0015), linha, (-0.03 + (0.04 if i % 3 else 0), 0.15 - i * 0.035, 0.005), chanfro=0, pai=doc)
    caixa("assinatura", (0.16, 0.004, 0.0015), argila("tinta_assin", "#1E1B3A"), (0.04, -0.15, 0.005), chanfro=0, pai=doc)
    caneta = vazio("caneta", (0.19, -0.05, 0.012), raiz)
    cilindro("caneta_corpo", 0.008, 0.15, argila("caneta", "#3F3D99", rug=0.4), (0, 0, 0), lados=16, pai=caneta).rotation_euler = (math.pi / 2, 0, 0)
    caneta.rotation_euler.z = 0.5
    vermelho = argila("carimbo_visto", "#3F3D99", rug=0.5) if visto else argila("carimbo", "#C93B3B", rug=0.55)
    selo = vazio("selo", (0.04, -0.06, 0.004), doc)  # a marca que fica no papel
    toro("selo_aro", 0.07, 0.006, vermelho, (0, 0, 0), pai=selo).scale = (1, 1, 0.25)
    tracos = ((0.05, (-0.03, -0.0125, 0), -0.785), (0.092, (0.0165, 0.006, 0), 0.9)) if visto else ((0.1, (0, 0, 0), 0.785), (0.1, (0, 0, 0), -0.785))
    for comp, local, a in tracos:
        caixa("selo_x", (comp, 0.014, 0.002), vermelho, local, chanfro=0, pai=selo).rotation_euler.z = a
    carimbo = vazio("carimbo", (0.04, -0.06, 0.01), doc)
    cilindro("carimbo_base", 0.075, 0.03, vermelho, (0, 0, 0.015), lados=40, pai=carimbo, chanfro=0.006)
    madeira = argila("cabo", "#8A5A3B", rug=0.5)
    cilindro("carimbo_cabo", 0.022, 0.09, madeira, (0, 0, 0.075), lados=24, pai=carimbo)
    peca("carimbo_bola", madeira, carimbo, esfera(0.04, 24, 16), (0, 0.13, 0))
    t_carimbo = j.quando(gatilho, j.ini + 1.5)

    def pose(t):
        k = saida((t - j.ini) / 0.7)
        raiz.location = PALCO + Vector((0.0, 0.5 * (1 - k), 0))  # vem do lado da Lia
        raiz.rotation_euler.z = 0.35 * (1 - k) - 0.12 + deriva(t, j, giro)
        s = surgir(t, j.ini - 0.05, j.fim)
        raiz.scale = (s, s, s)
        c = (t - t_carimbo) / 0.25  # 0→1 cai, 1→2 amassa, 2→4 sobe e sai
        carimbo.location.z = 0.01 + 0.35 * (1 - suave(c)) + 0.5 * suave((c - 2) / 2)
        e = 1 + 0.18 * math.sin(math.pi * min(1.0, max(0.0, c - 1)))
        k_c = surgir(t, t_carimbo - 0.5, dur=0.3) * (1 - suave((c - 3) / 1))
        carimbo.scale = (k_c * e, k_c * e, k_c / e)
        k_s = mola((c - 1) / 1.2) if c >= 1 else 0.0
        selo.scale = (max(k_s, QUASE_ZERO),) * 2 + (1,)
    anc = [Ancora(rotulos[0], no_mundo(doc, (0, 0.21, 0.01)), "rotulo", j.ini + 0.5, j.fim),
           Ancora(rotulos[1], no_mundo(selo), "callout", t_carimbo + 0.35, j.fim)]
    return Efeito([raiz, selo, carimbo], pose, anc, batidas=[t_carimbo + 0.25])


def barra(j: Janela, rotulos=("Total", "Parte: 30%"), gatilho="trinta", fracao=0.3, cor=("acento", "#E9A23B"), embaixo=False):
    """Barra que sobe: a coluna inteira é o total; a de acento sobe até a fração quando a fala diz o gatilho."""
    raiz = vazio("barra", tuple(PALCO))
    alto = 0.28
    caixa("barra_base", (0.5, 0.2, 0.014), argila("barra_base", "#FAF7F2", rug=0.6), (0, 0, 0.007), chanfro=0.006, pai=raiz)
    inteira = vazio("barra_inteira", (-0.11, 0, 0.014), raiz)
    caixa("coluna", (0.15, 0.13, alto), argila("coluna", "#3F3D99", rug=0.5), (0, 0, 0), chanfro=0.02, base=True, pai=inteira)
    multa = vazio("barra_multa", (0.11, 0, 0.014), raiz)
    caixa("coluna_multa", (0.15, 0.13, alto * fracao), argila(*cor, rug=0.45), (0, 0, 0), chanfro=0.02, base=True, pai=multa)
    t_sobe = j.quando(gatilho, j.ini + 1.2)

    def pose(t):
        s = surgir(t, j.ini, j.fim)
        raiz.scale = (s, s, s)
        raiz.rotation_euler.z = deriva(t, j, 0.16) - 0.15 * VIVO
        inteira.scale = (1, 1, max(QUASE_ZERO, saida((t - j.ini) / 0.6)))
        multa.scale = (1, 1, max(QUASE_ZERO, mola((t - t_sobe) / 0.7)))
    anc = [Ancora(rotulos[0], no_mundo(inteira, (0, -0.065, alto * 0.75)), "callout", j.ini + 0.45, j.fim),
           Ancora(rotulos[1], no_mundo(multa, (0, 0, alto * fracao)), "callout", t_sobe + 0.4, j.fim)]
    if embaixo:  # nome embaixo de cada barra: a linha até a coluna fixa punha o nome da segunda em cima da primeira
        y = -0.1 if embaixo is True else embaixo  # um número põe o nome mais perto da barra, longe da legenda
        anc = [Ancora(rotulos[0], no_mundo(raiz, (-0.11, y, 0.014)), "rotulo", j.ini + 0.45, j.fim),
               Ancora(rotulos[1], no_mundo(raiz, (0.11, y, 0.014)), "rotulo", t_sobe + 0.4, j.fim)]
    return Efeito([raiz, inteira, multa], pose, anc, batidas=[t_sobe + 0.15])


def trilho(j: Janela, rotulo=lambda i: f"{i + 1} ano" + ("s" if i else ""), gatilho="três"):
    """Trilho do tempo: três blocos de um ano acendem em fila e um cadeado fecha no fim."""
    raiz = vazio("trilho", tuple(PALCO + Vector((0, 0.02, 0))))
    caixa("trilho_base", (0.62, 0.06, 0.02), argila("trilho", "#E8D3B0", rug=0.6), (0, 0, 0.01), chanfro=0.008, pai=raiz)
    anos, cor = [], argila("ano", "#3F3D99", rug=0.6)
    for i in range(3):
        b = vazio(f"ano{i}", (-0.24 + i * 0.17, 0, 0.02), raiz)
        caixa(f"ano_bloco{i}", (0.14, 0.11, 0.09), cor, (0, 0, 0), chanfro=0.025, base=True, pai=b)
        anos.append(b)
    cad = vazio("cadeado", (0.26, 0, 0.02), raiz)
    caixa("cadeado_corpo", (0.1, 0.05, 0.08), argila("cadeado", "#E9A23B", rug=0.4), (0, 0, 0), chanfro=0.015, base=True, pai=cad)
    alca = vazio("alca", (0, 0, 0.08), cad)
    toro("cadeado_alca", 0.032, 0.009, argila("metal_alca", "#BFC6C4", rug=0.35), (0, 0, 0), pai=alca).rotation_euler = (math.pi / 2, 0, 0)
    t0 = j.quando(gatilho, j.ini + 0.3)
    passos = [t0 + 0.05 + i * 0.32 for i in range(3)]

    def pose(t):
        s = surgir(t, j.ini - 0.05, j.fim)
        raiz.scale = (s, s, s)
        raiz.rotation_euler.z = deriva(t, j, -0.06) + 0.06 * VIVO
        for b, tb in zip(anos, passos):
            b.scale = (1, 1, max(QUASE_ZERO, mola((t - tb) / 0.4) if t >= tb else 0.0))
        kc = surgir(t, passos[-1] + 0.35)
        cad.scale = (kc, kc, kc)
        alca.location.z = 0.08 + 0.035 * (1 - saida((t - passos[-1] - 0.7) / 0.25))
    anc = [Ancora(rotulo(i), no_mundo(b, (0, 0, 0.09)), "valor", tb + 0.15, j.fim) for i, (b, tb) in enumerate(zip(anos, passos))]
    return Efeito([raiz, cad, alca, *anos], pose, anc, batidas=[tb + 0.1 for tb in passos])


def bolo(j: Janela):
    """Objeto herói: o bolo da encomenda aparece no balcão e as velas acendem em 'festa'."""
    raiz = vazio("bolo", tuple(PALCO + Vector((0.05, 0, 0))))
    cilindro("prato", 0.2, 0.012, argila("prato", "#FAF7F2", rug=0.3), (0, 0, 0.006), lados=48, pai=raiz)
    cilindro("andar1", 0.16, 0.1, argila("massa1", "#F6E2B8", rug=0.7), (0, 0, 0.062), lados=48, pai=raiz)
    toro("cobertura1", 0.158, 0.014, argila("cobertura", "#FFFDF8", rug=0.5), (0, 0, 0.112), pai=raiz)
    cilindro("andar2", 0.11, 0.08, argila("massa2", "#E79A3A", rug=0.7), (0, 0, 0.152), lados=48, pai=raiz)
    toro("cobertura2", 0.108, 0.012, argila("cobertura", "#FFFDF8", rug=0.5), (0, 0, 0.192), pai=raiz)
    for i in range(10):  # confeitos
        a = 2 * math.pi * i / 10
        peca("confeito", argila(f"confeito{i % 3}", ["#3F3D99", "#C93B3B", "#FF8F6B"][i % 3], rug=0.4), raiz, esfera(0.012, 10, 8),
             (math.cos(a) * 0.14, 0.12, -math.sin(a) * 0.14))
    chamas = []
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3
        x, y = math.cos(a) * 0.06, math.sin(a) * 0.06
        cilindro("vela", 0.007, 0.07, argila("vela", "#DEDCF3", rug=0.5), (x, y, 0.227), lados=12, pai=raiz)
        ch = vazio("chama", (x, y, 0.272), raiz)
        peca("chama_g", material("chama", "#FF8F6B", rug=1, brilho=12), ch, esfera(0.012, 12, 10), escala=(1, 1.7, 1))
        chamas.append(ch)
    t_festa = j.quando("festa", j.fim - 0.6)

    def pose(t):
        s = surgir(t, j.ini + 0.1, j.fim, dur=0.55)
        raiz.scale = (s, s, s)
        raiz.rotation_euler.z = 0.6 * (1 - saida((t - j.ini) / 1.2)) + deriva(t, j, 0.45)
        for i, ch in enumerate(chamas):
            k = surgir(t, t_festa + i * 0.07, dur=0.3)
            ch.scale = (k, k, k * (1 + 0.08 * math.sin(t * 23 + i * 1.7)))
    anc = [Ancora("Aceitou? Entrega.", no_mundo(raiz, (0.16, 0, 0.1)), "callout", t_festa + 0.1, j.fim)]
    return Efeito([raiz, *chamas], pose, anc, batidas=[t_festa])


def explodido(j: Janela):
    """Vista explodida do preço: a caixa do lance se abre em camadas (custo, imposto, frete) a cada palavra."""
    raiz = vazio("preco", tuple(PALCO + Vector((0.02, 0, 0))))
    nomes = [("custo", "Custo", "#3F3D99"), ("imposto", "Imposto", "#E9A23B"), ("frete", "Frete", "#BFE0DA")]
    camadas = []
    for i, (chave, _, cor) in enumerate(nomes):
        c = vazio(f"camada_{chave}", (0, 0, 0.07 * i), raiz)
        caixa(f"camada_{chave}_m", (0.24, 0.18, 0.055), argila(f"camada_{chave}", cor, rug=0.55), (0, 0, 0), chanfro=0.015, base=True, pai=c)
        camadas.append((c, j.quando(chave, j.ini + 0.6 + 0.4 * i)))
    tampa = vazio("tampa_preco", (0, 0, 0.21), raiz)
    caixa("tampa_preco_m", (0.25, 0.19, 0.018), argila("tampa_preco", "#FAF7F2", rug=0.6), (0, 0, 0), chanfro=0.008, base=True, pai=tampa)
    abre = min(s for _, s in camadas) - 0.15

    def pose(t):
        s = surgir(t, j.ini - 0.05, j.fim)
        raiz.scale = (s, s, s)
        raiz.rotation_euler.z = -0.5 + 0.35 * saida((t - j.ini) / 2.5) + deriva(t, j, 0.22)
        k = saida((t - abre) / 0.6)
        for i, (c, _) in enumerate(camadas):
            c.location.z = 0.07 * i + 0.08 * i * k + (0.012 * k * math.sin(t * 2.6 + i * 1.9) if VIVO else 0)
        tampa.location.z = 0.21 + (0.08 * 3 + 0.06) * k
    anc = [Ancora(rotulo, no_mundo(c, (0.12, 0, 0.028)), "callout", tc + 0.05, j.fim) for (c, tc), (_, rotulo, _) in zip(camadas, nomes)]
    return Efeito([raiz, tampa, *(c for c, _ in camadas)], pose, anc, batidas=[tc for _, tc in camadas])


def celular(j: Janela, rotulos=("Nota", "O que falta", "Trecho e página"), gatilhos=("nota", "falta", "trecho")):
    """Tela de celular (ideia do artigo): o celular de pé no balcão mostra a nota (aro), o que falta (linhas, a última em
    acento) e uma página que sai da tela com o trecho marcado. Nada de letras: os nomes vão nas âncoras."""
    raiz = vazio("celular", tuple(PALCO + Vector((0.02, 0.02, 0))))
    fone = vazio("fone", (0, 0, 0), raiz)
    fone.rotation_euler = (-0.6, 0, 0.51)  # tela inclinada para a câmera do inserto (balcao)
    caixa("fone_corpo", (0.13, 0.012, 0.26), argila("fone", "#1E1B3A", rug=0.5), (0, 0, 0), chanfro=0.012, base=True, pai=fone)
    caixa("fone_tela", (0.118, 0.002, 0.244), material("tela", "#F1F0FA", rug=0.9, brilho=1.2), (0, -0.0065, 0.13), chanfro=0, pai=fone)
    caixa("fone_topo", (0.1, 0.002, 0.02), argila("petroleo_tela", "#3F3D99", rug=0.5), (0, -0.008, 0.228), chanfro=0, pai=fone)
    nota = vazio("nota", (0, -0.009, 0.178), fone)
    toro("nota_aro", 0.03, 0.007, argila("petroleo_tela", "#3F3D99", rug=0.5), (0, 0, 0), pai=nota).rotation_euler = (math.pi / 2, 0, 0)
    linhas = []
    for i, cor in enumerate(("#3F3D99", "#3F3D99", "#E9A23B")):
        ln = vazio(f"falta{i}", (-0.045, -0.009, 0.118 - i * 0.028), fone)
        caixa(f"falta_ponto{i}", (0.016, 0.003, 0.016), argila(f"falta_cor{i}", cor, rug=0.5), (0.008, 0, 0), chanfro=0.004, pai=ln)
        caixa(f"falta_barra{i}", (0.06 if i < 2 else 0.07, 0.002, 0.01), argila(f"falta_barra{i}", "#A9B5B5" if i < 2 else cor), (0.06, 0, 0), chanfro=0.003, pai=ln)
        linhas.append(ln)
    pagina = vazio("pagina", (0, -0.01, 0.13), fone)
    caixa("pagina_folha", (0.1, 0.003, 0.13), argila("papel_pagina", "#FAF7F2", rug=0.9), (0, 0, 0), chanfro=0.003, pai=pagina)
    for i in range(5):
        cor = argila("trecho", "#E9A23B", rug=0.5) if i == 2 else argila("linha_pagina", "#A9B5B5")
        caixa("pagina_linha", (0.075 if i != 4 else 0.045, 0.002, 0.008 if i != 2 else 0.014), cor, (0, -0.002, 0.045 - i * 0.022), chanfro=0, pai=pagina)
    t_nota = j.quando("anota", j.quando(gatilhos[0], j.ini + 0.3))  # o STT junta "a nota" em "anota"
    t_falta = j.quando(gatilhos[1], t_nota + 0.6)
    t_pag = j.quando(gatilhos[2], t_falta + 0.6)
    passos = [t_falta + 0.05 + i * 0.14 for i in range(3)]

    def pose(t):
        s = surgir(t, j.ini - 0.05, j.fim)
        raiz.scale = (s, s, s)
        raiz.location = PALCO + Vector((0.02, 0.02 - 0.3 * (1 - saida((t - j.ini) / 0.6)), 0))  # vem do lado do Beto
        raiz.rotation_euler.z = deriva(t, j, -0.12) + 0.08 * VIVO
        kn = surgir(t, t_nota, dur=0.4)
        nota.scale = (kn, kn, kn)
        nota.rotation_euler.y = 2 * math.pi * saida((t - t_nota) / 0.8)  # o aro gira ao aparecer, como um ponteiro que enche
        for i, (ln, tl) in enumerate(zip(linhas, passos)):
            k = mola((t - tl) / 0.35) if t >= tl else 0.0
            pulsa = 1 + (0.12 * math.sin((t - tl) * 9) * (t > tl + 0.35) if i == 2 else 0)
            ln.scale = (max(k, QUASE_ZERO) * pulsa, 1, max(k, QUASE_ZERO) * pulsa)
        kp = saida((t - t_pag) / 0.6) if t >= t_pag else 0.0
        pagina.scale = (max(QUASE_ZERO, mola((t - t_pag) / 0.45)) if t >= t_pag else QUASE_ZERO,) * 3
        pagina.location = Vector((0.125 * kp, -0.01 - 0.05 * kp, 0.13 + 0.04 * kp + (0.008 * math.sin(t * 2.4) if VIVO else 0)))  # sai para o lado, longe do título
        pagina.rotation_euler.y = -0.25 * kp
    anc = [Ancora(rotulos[0], no_mundo(nota), "callout", t_nota + 0.2, j.fim),
           Ancora(rotulos[1], no_mundo(linhas[2], (0.06, 0, 0)), "callout", t_falta + 0.4, j.fim),
           Ancora(rotulos[2], no_mundo(pagina, (0.04, 0, -0.045)), "callout", t_pag + 0.4, j.fim)]
    return Efeito([raiz, fone, nota, pagina, *linhas], pose, anc, batidas=[t_nota, passos[-1], t_pag + 0.1])


def acrescimo(j: Janela, gatilhos=("mais", "menos")):
    """Valor que muda de tamanho: a coluna primária é o valor inicial; o bloco acento sobe
    +25% em 'mais' e, em 'menos', some e a coluna encolhe para 75%, deixando a régua do valor inicial no ar."""
    raiz = vazio("acrescimo", tuple(PALCO))
    alto = 0.2
    caixa("acr_base", (0.36, 0.22, 0.014), argila("barra_base", "#FAF7F2", rug=0.6), (0, 0, 0.007), chanfro=0.006, pai=raiz)
    col = vazio("acr_coluna", (0, 0, 0.014), raiz)
    caixa("acr_coluna_m", (0.16, 0.14, alto), argila("coluna", "#3F3D99", rug=0.5), (0, 0, 0), chanfro=0.02, base=True, pai=col)
    regua = vazio("acr_regua", (0, 0, 0.014 + alto), raiz)  # marca do valor inicial
    caixa("acr_regua_m", (0.24, 0.18, 0.006), argila("regua", "#DEDCF3", rug=0.5), (0, 0, 0), chanfro=0.002, pai=regua)
    topo = vazio("acr_topo", (0, 0, 0.018 + alto), raiz)
    caixa("acr_topo_m", (0.16, 0.14, alto * 0.25), argila("acento", "#E9A23B", rug=0.45), (0, 0, 0), chanfro=0.02, base=True, pai=topo)
    t_mais = j.quando(gatilhos[0], j.ini + 1.0)
    t_menos = j.quando(gatilhos[1], t_mais + 1.5)

    def pose(t):
        s = surgir(t, j.ini - 0.05, j.fim)
        raiz.scale = (s, s, s)
        raiz.rotation_euler.z = deriva(t, j, 0.16) - 0.25 * VIVO
        corte = 0.25 * suave((t - t_menos) / 0.45)
        col.scale = (1, 1, max(QUASE_ZERO, saida((t - j.ini) / 0.6) * (1 - corte)))
        some = 1 - suave((t - t_menos + 0.05) / 0.3)  # some inteiro: achatado só em z deixava uma mancha de acento na régua
        ka = (mola((t - t_mais) / 0.6) if t >= t_mais else 0.0) * some
        topo.scale = (max(QUASE_ZERO, some), max(QUASE_ZERO, some), max(QUASE_ZERO, ka))
        kr = surgir(t, j.ini + 0.4, dur=0.35)
        regua.scale = (kr, kr, 1)
    anc = [Ancora("Valor do contrato", no_mundo(col, (0, -0.07, alto * 0.5)), "callout", j.ini + 0.45, j.fim),
           Ancora("Até +25%", no_mundo(topo, (0.08, 0, alto * 0.125)), "callout", t_mais + 0.3, t_menos),
           Ancora("Ou até –25%", no_mundo(col, (0.08, 0, alto)), "callout", t_menos + 0.4, j.fim)]
    return Efeito([raiz, col, topo, regua], pose, anc, batidas=[t_mais + 0.15, t_menos + 0.15])


def entrega(j: Janela, certa=False):
    """Pedido × entrega: duas pilhas de caixas, a da entrega menor. Em 'rejeitar' cai o X
    vermelho; em 'tudo' a pilha pula e em 'parte' só a caixa de cima sai. Com certa=True, a pilha cresce em 'entrego' até
    igualar a do contrato e ganha um visto em 'certo'."""
    raiz = vazio("entrega", tuple(PALCO + Vector((-0.04, 0.02, 0))))
    papelao = argila("papelao", "#C79B66", rug=0.9)
    caixa("entrega_base", (0.52, 0.24, 0.014), argila("barra_base", "#FAF7F2", rug=0.6), (0, 0, 0.007), chanfro=0.006, pai=raiz)
    lado, alto, menor = 0.15, 0.115, 0.62

    def pilha(nome, x, cor):
        base = vazio(f"pilha_{nome}", (x, 0, 0.014), raiz)
        caixas = []
        for i in range(2):
            c = vazio(f"cx_{nome}{i}", (0, 0, alto * i), base)
            caixa(f"cx_{nome}_m{i}", (lado, lado, alto - 0.004), papelao, (0, 0, 0), chanfro=0.008, base=True, pai=c)
            caixa(f"cx_{nome}_fita{i}", (0.03, lado + 0.004, alto - 0.001), argila(f"fita_{nome}", cor, rug=0.5), (0, 0, 0), chanfro=0.002, base=True, pai=c)
            caixas.append(c)
        return base, caixas
    contr, cx_contr = pilha("contrato", -0.13, "#3F3D99")
    entr, cx_entr = pilha("entrega", 0.13, "#E9A23B")
    marca = vazio("marca_entrega", (0.13, -0.1, 0.09), raiz)  # de pé, na frente da pilha da entrega
    marca.rotation_euler.z = 0.35  # de frente para as câmeras dos insertos
    if certa:
        tinta = argila("visto", "#3F3D99", rug=0.45)
        for dims, local, giro in (((0.06, 0.016, 0.022), (-0.035, 0, -0.012), 0.8), ((0.12, 0.016, 0.022), (0.025, 0, 0.01), -0.9)):
            caixa("visto_m", dims, tinta, local, chanfro=0.006, pai=marca).rotation_euler.y = giro
    else:
        tinta = argila("carimbo", "#C93B3B", rug=0.55)
        for a in (0.785, -0.785):
            caixa("x_entrega", (0.15, 0.016, 0.026), tinta, (0, 0, 0), chanfro=0.006, pai=marca).rotation_euler.y = a
    t_marca = j.quando("certo", j.fim - 0.3) if certa else j.quando("rejeitar", j.ini + 1.6)
    t_cresce = j.quando("entrego", t_marca - 0.8)
    t_tudo, t_parte = j.quando("tudo", t_marca + 0.8), j.quando("parte", t_marca + 1.6)
    if certa:
        t_tudo = t_parte = 1e6

    def pose(t):
        s = surgir(t, j.ini - 0.05, j.fim)
        raiz.scale = (s, s, s)
        raiz.rotation_euler.z = deriva(t, j, 0.14) - 0.12 * VIVO
        for i, c in enumerate(cx_contr + cx_entr):  # caixas caem empilhando, uma a uma
            chega = j.ini + 0.1 + 0.13 * i
            c.location.z = alto * (i % 2) + 0.25 * (1 - suave((t - chega) / 0.28))
            k = surgir(t, chega, dur=0.3)
            c.scale = (k, k, k)
        k = menor + (1 - menor) * (mola((t - t_cresce) / 0.6) if certa and t >= t_cresce else 0.0)
        entr.scale = (k, k, k)
        pulo = math.sin(math.pi * min(1.0, max(0.0, (t - t_tudo) / 0.35)))
        entr.location.z = 0.014 + 0.05 * pulo
        sai = suave((t - t_parte) / 0.5)  # só uma parte: a caixa de cima vai embora
        cx_entr[1].location.x, cx_entr[1].location.z = 0.2 * sai, cx_entr[1].location.z + 0.1 * math.sin(math.pi * sai)
        cx_entr[1].rotation_euler.z = 0.9 * sai
        km = surgir(t, t_marca - 0.1, dur=0.22)
        bate = 1 + 1.4 * (1 - suave((t - t_marca + 0.1) / 0.2))  # chega grande e encaixa, como carimbo
        marca.scale = (km * bate,) * 3
        marca.location.z = (0.14 if certa else 0.08) + 0.05 * pulo
        marca.location.y = -0.1 - 0.2 * (1 - suave((t - t_marca + 0.1) / 0.2))
    anc = [Ancora("No contrato", no_mundo(raiz, (-0.13, -0.12, 0.014)), "rotulo", j.ini + 0.45, j.fim),
           Ancora("Na entrega", no_mundo(raiz, (0.13, -0.12, 0.014)), "rotulo", j.ini + 0.7, j.fim)]
    return Efeito([raiz, entr, marca, *cx_contr, *cx_entr], pose, anc,
                  batidas=[t_marca + 0.1] + ([t_cresce + 0.2] if certa else [t_tudo + 0.35]))


def fatia(nome, raio, a0, a1, grossura, mat, pai, passos=10):
    """Fatia de pizza de pé, no plano XZ, com a frente em -Y. Ângulos em horas do relógio (0 = topo, sentido horário)."""
    arco = [(a0 + (a1 - a0) * i / passos) * math.pi / 6 for i in range(passos + 1)]
    borda = [(0.0, 0.0)] + [(raio * math.sin(a), raio * math.cos(a)) for a in arco]
    n = len(borda)
    me = bpy.data.meshes.new(nome)
    me.from_pydata([(x, y, z) for y in (-grossura, 0.0) for x, z in borda], [],
                   [tuple(range(n)), tuple(reversed(range(n, 2 * n)))] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)])
    me.materials.append(mat)
    return ligar(bpy.data.objects.new(nome, me), pai)


def relogio(j: Janela, pronto=False):
    """Prazo de no mínimo duas horas (IN Seges 73/2022, art. 29, § 2º): relógio de pé no balcão; em 'duas' e 'horas' acendem duas
    fatias acento, o ponteiro anda duas horas e a proposta desliza em 'proposta'. Com pronto=True, o ponteiro ainda está no começo:
    três documentos caem na pilha antes do prazo e ganham um visto em 'pronto'."""
    raiz = vazio("relogio", tuple(PALCO + Vector((-0.02, 0.02, 0))))
    rel = vazio("relogio_corpo", (-0.1, 0.03, 0.155), raiz)
    rel.rotation_euler.z = 0.42  # de frente para a câmera do inserto "barra"
    r = 0.135
    primaria, acento = argila("relogio", "#3F3D99", rug=0.5), argila("acento", "#E9A23B", rug=0.45)
    cilindro("relogio_caixa", r + 0.012, 0.05, primaria, (0, 0.028, 0), lados=64, pai=rel, chanfro=0.008).rotation_euler.x = math.pi / 2
    cilindro("relogio_fundo", r - 0.008, 0.006, argila("mostrador", "#FAF7F2", rug=0.8), (0, 0, 0), lados=64, pai=rel).rotation_euler.x = math.pi / 2
    toro("relogio_aro", r, 0.01, primaria, (0, -0.002, 0), pai=rel).rotation_euler.x = math.pi / 2
    for i in range(12):
        a, forte = i * math.pi / 6, i % 3 == 0
        caixa("relogio_marca", (0.009 if forte else 0.005, 0.004, 0.022 if forte else 0.012), argila("tinta_assin", "#1E1B3A"),
              (0.108 * math.sin(a), -0.005, 0.108 * math.cos(a)), chanfro=0, pai=rel).rotation_euler.y = a
    for x in (-0.07, 0.07):
        cilindro("relogio_pe", 0.014, 0.03, primaria, (x, 0.028, -r - 0.005), lados=20, pai=rel)
    fatias = [] if pronto else [fatia(f"hora{i}", 0.094, i, i + 1 - 0.06, 0.005, argila("fatia_hora", "#D9761A", rug=0.6), rel) for i in range(2)]
    for f in fatias:
        f.location.y = -0.004
    ponteiros = []
    for nome, larg, comp, y in (("hora", 0.013, 0.062, -0.013), ("minuto", 0.008, 0.092, -0.018)):
        p = vazio(f"ponteiro_{nome}", (0, y, 0), rel)
        caixa(f"ponteiro_{nome}_m", (larg, 0.005, comp), argila("tinta_assin", "#1E1B3A"), (0, 0, comp / 2 - 0.008), chanfro=0.002, pai=p)
        ponteiros.append(p)
    cilindro("ponteiro_pino", 0.011, 0.014, acento, (0, -0.018, 0), lados=24, pai=rel).rotation_euler.x = math.pi / 2

    folhas = []
    for i in range(3 if pronto else 1):
        d = vazio(f"folha_rel{i}", (0.15, -0.06, 0.008 + 0.014 * i), raiz)
        d.rotation_euler.z = 0.3 + (0.09, -0.07, 0.0)[i if pronto else 2]
        caixa(f"folha_rel_m{i}", (0.17, 0.23, 0.01), argila("papel_contrato", "#FAF7F2", rug=0.9), (0, 0, 0), chanfro=0.003, pai=d)
        caixa(f"folha_rel_topo{i}", (0.13, 0.026, 0.003), primaria, (0, 0.085, 0.006), chanfro=0, pai=d)
        for k in range(4):
            caixa(f"folha_rel_l{i}{k}", (0.13 if k % 2 == 0 else 0.09, 0.009, 0.002), argila("linha_contrato", "#A9B5B5"),
                  (0 if k % 2 == 0 else -0.02, 0.045 - k * 0.034, 0.006), chanfro=0, pai=d)
        folhas.append(d)
    visto = vazio("visto_rel", (0.16, -0.08, 0.11), raiz)  # de pé sobre a pilha, só quando está tudo pronto
    visto.rotation_euler.z = 0.42
    if pronto:
        for dims, local, giro in (((0.06, 0.016, 0.022), (-0.035, 0, -0.012), 0.8), ((0.12, 0.016, 0.022), (0.025, 0, 0.01), -0.9)):
            caixa("visto_rel_m", dims, argila("visto", "#3F3D99", rug=0.45), local, chanfro=0.006, pai=visto).rotation_euler.y = giro
    t_duas = j.quando("duas", j.ini + 1.2)
    t_horas = j.quando("horas", t_duas + 0.25)
    t_prop = j.quando("proposta", t_horas + 0.9)
    t_pronto = j.quando("pronto", j.ini + 1.2)
    chegadas = [t_pronto - 0.75 + 0.22 * i for i in range(3)] if pronto else [t_prop]

    def pose(t):
        s = surgir(t, j.ini - 0.05, j.fim)
        raiz.scale = (0.84 * s,) * 3  # em tamanho cheio o aro subia até o cartão do título
        raiz.rotation_euler.z = deriva(t, j, 0.1) - 0.12 * VIVO
        horas = 0.25 * suave((t - j.ini) / (j.fim - j.ini)) if pronto else 2 * suave((t - t_duas) / max(0.6, j.fim - t_duas))
        ponteiros[0].rotation_euler.y = horas * math.pi / 6
        ponteiros[1].rotation_euler.y = horas * 2 * math.pi + (0 if pronto else 0.12 * math.sin(t * 6) * (t < t_duas))
        for f, tf in zip(fatias, (t_duas, t_horas)):
            k = max(QUASE_ZERO, mola((t - tf) / 0.35)) if t >= tf else QUASE_ZERO
            f.scale = (k, 1, k)
        for i, (d, tc) in enumerate(zip(folhas, chegadas)):
            k = saida((t - tc) / 0.35)
            d.scale = (surgir(t, tc, dur=0.3),) * 3
            d.location = Vector((0.15 + (0 if pronto else 0.25 * (1 - k)), -0.06, 0.008 + 0.014 * i + (0.2 * (1 - k) if pronto else 0)))
        if pronto:
            kv = surgir(t, t_pronto, dur=0.3)
            visto.scale = (kv, kv, kv)
            visto.location.z = 0.11 + 0.008 * math.sin(t * 3)
    # um rótulo só, embaixo do relógio: a coluna fixa do callout cai em cima do mostrador, e embaixo da pilha fica a legenda
    anc = [] if pronto else [Ancora("Mínimo: 2 horas", no_mundo(raiz, (-0.08, -0.06, 0.0)), "rotulo", t_horas + 0.2, j.fim)]
    return Efeito([raiz, *ponteiros, *fatias, *folhas, visto], pose, anc,
                  batidas=[t_pronto + 0.1] if pronto else [t_duas + 0.1, t_horas + 0.1, t_prop + 0.2])


def balao(j: Janela):
    """Combinado só de boca: um balão de fala em pé no balcão, com três pontos que pulam como quem
    fala; em 'nulo' o X vermelho bate, o balão amassa e murcha para o lado."""
    raiz = vazio("balao", tuple(PALCO + Vector((0.04, 0.02, 0))))
    corpo = vazio("balao_corpo", (0, 0, 0.0), raiz)  # origem na ponta do rabicho: murcha a partir dela
    corpo.rotation_euler.z = 0.45  # de frente para a câmera do inserto
    primaria = argila("balao", "#3F3D99", rug=0.55)
    caixa("balao_m", (0.32, 0.19, 0.19), primaria, (0.03, 0, 0.165), chanfro=0.08, pai=corpo).scale = (1, 0.38, 1)
    rabicho = peca("balao_rabicho", primaria, corpo, cone(0.045, 0.002, 0.1, 32), (-0.035, 0.05, 0))
    rabicho.scale = (1, 0.6, 1)
    pontos = []
    for i in range(3):
        p = vazio(f"balao_ponto{i}", (-0.045 + 0.075 * i, -0.04, 0.165), corpo)
        peca(f"balao_ponto_m{i}", argila("ponto_balao", "#FAF7F2", rug=0.5), p, esfera(0.023, 24, 16), escala=(1, 1, 0.6))
        pontos.append(p)
    marca = vazio("balao_x", (0.03, -0.075, 0.165), corpo)
    for a in (0.785, -0.785):
        caixa("balao_x_m", (0.2, 0.02, 0.036), argila("x_balao", "#A31515", rug=0.6), (0, 0, 0), chanfro=0.008, pai=marca).rotation_euler.y = a
    t_nulo = j.quando("nulo", j.fim - 0.6)

    def pose(t):
        s = surgir(t, j.ini - 0.05, j.fim)
        raiz.scale = (0.86 * s,) * 3  # em tamanho cheio o balão subia até o cartão do título
        raiz.rotation_euler.z = deriva(t, j, -0.1) + 0.1 * VIVO
        bate = t - t_nulo
        amassa = 0.16 * math.sin(math.pi * min(1.0, max(0.0, bate / 0.25)))
        murcha = suave((bate - 0.2) / 0.5)
        corpo.scale = (1 + amassa, 1, (1 - amassa) * (1 - 0.22 * murcha))
        corpo.rotation_euler.y = 0.05 * math.sin(t * 5) * (bate < 0) + 0.26 * murcha
        for i, p in enumerate(pontos):
            p.location.z = 0.165 + (0.022 * max(0.0, math.sin(t * 9 - i * 0.9)) if bate < 0 else 0.0)
        km = surgir(t, t_nulo - 0.08, dur=0.22)
        chega = 1 - suave((bate + 0.08) / 0.18)  # vem grande e de perto, como carimbo
        marca.scale = (km * (1 + 1.2 * chega),) * 3
        marca.location.y = -0.075 - 0.2 * chega
    return Efeito([raiz, corpo, marca, *pontos], pose,
                  [Ancora("Só de boca", no_mundo(raiz, (0.03, -0.04, 0.015)), "rotulo", j.ini + 0.5, j.fim)], batidas=[t_nulo + 0.05])


EFEITOS = {"confete": confete, "tenso": tenso, "contrato": contrato, "barra": barra, "trilho": trilho, "bolo": bolo, "explodido": explodido,
           "celular": celular, "acrescimo": acrescimo, "entrega": entrega, "relogio": relogio, "balao": balao,
           # variações: os efeitos com "centro" entram no quadro 1 (ação logo de cara)
           "papelada": lambda j, centro: confete(j, centro, n=22, semente=7, cores=["#FAF7F2", "#FFFDF8", "#F1F0FA"], tam=(0.09, 0.12)),
           "moedas": lambda j, centro: confete(j, centro, n=60, semente=5, cores=["#E9A23B", "#D98E2B", "#F0B44C"], tam=(0.034, 0), moeda=True),
           "caixotes": lambda j, centro: confete(j, centro, n=16, semente=11, cores=["#C79B66", "#B98A58", "#D9B98F"], tam=(0.12, 0.1), grosso=0.08),
           "sacos": lambda j, centro: confete(j, centro, n=16, semente=13, cores=["#F2E8D8", "#FAF7F2", "#D9B98F"], tam=(0.13, 0.09), grosso=0.06, chanfro=0.026),
           "carimbo_ok": lambda j: contrato(j, ("Contrato", "Assinado"), "assin", giro=0.45, visto=True),
           "entrega_certa": lambda j: entrega(j, certa=True),
           "relogio_pronto": lambda j: relogio(j, pronto=True)}
