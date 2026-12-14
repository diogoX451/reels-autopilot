"""Diálogo de Lia e Beto num dos cenários de cenarios.py (padrão: a mercearia), com a câmera cortando entre os dois.

Tudo sai dos tempos da locução: quem fala gesticula e acena com a cabeça a cada palavra; cada fala escolhe a pose e o plano.
plano.dados:
  roteiro: roteiros/<peça>/v1/locucao.json  (as falas da locução, com quem, pose, plano e reacao opcional: {"beto": "semGraca"})
  voz:     nome em public/voz/<voz>.json, saída de scripts/locucao_deepgram.py
  ritmo:   o playbackRate que o Remotion vai usar (1.3); os tempos da voz são divididos por ele
O vídeo do Blender acaba logo depois que a última fala (o fecho com CTA, que o Remotion desenha) começa.
  elenco:  ["lia", "beto"] (padrão). O 1º fica atrás do balcão, o 2º na frente; qualquer personagem de rosto.json
           serve, inclusive um novo. Planos de câmera pela posição: "atras*" e "frente*".
plano.cenario: mercearia | casa_noite | escola | reparticao (cenarios.CENARIOS).
plano.tela (o Remotion lê): titulo, chave (palavras em destaque), fonte, fecho {titulo, destaque, botao}.
plano.episodio: {n, liga, gancho}, a série (serie.json; regra 8 do portão). Rosto: cada fala pode ter "emocao"
(rosto.json; sem ela, vem da pose) e "reacao_emocao" ({"beto": "triste"}); a boca segue a fala pelas formas de boca
do Rhubarb Lip Sync (personagens.visemas).
"""
import json
import math

from mathutils import Matrix, Vector

import efeitos as fx
from efeitos import EFEITOS, PALCO, Janela
from motion import crash_zoom, impulse_shake, shake
from cenarios import CENARIOS
from personagens import EMOCAO_DA_POSE, POSES, mistura_emocao, mistura_pose, pesos_da_boca, pessoa, visemas
from render3d import VIDEO, Modelo, entre, mirar, saida, suave

TRANSICAO = 0.32  # segundos para trocar de pose
RELAXA = 0.9      # depois da própria fala, volta à neutra


ATRAS, FRENTE = Vector((0.15, 0.62, 0)), Vector((-0.3, -0.78, 0))  # quem está na frente fica mais à esquerda: a mão não entra no plano de quem está atrás
# Posição, alvo, lente (mm), órbita (graus ao longo do plano) e f (abertura: menor = fundo mais desfocado).
# Medidos para nenhum corpo da outra personagem entrar no quadro. Os insertos olham o PALCO do balcão.
PLANOS = {
    "abertura": dict(pos=FRENTE + Vector((1.0, 0.85, 1.15)), alvo=FRENTE + Vector((0, 0, 1.55)), lente=30, orbita=22, f=2.8),
    "atras": dict(pos=ATRAS + Vector((0.7, -2.87, 1.5)), alvo=ATRAS + Vector((0, 0, 1.28)), lente=58, orbita=6, f=2.8),
    "atras_perto": dict(pos=ATRAS + Vector((0.25, -2.17, 1.52)), alvo=ATRAS + Vector((0, 0, 1.42)), lente=70, orbita=5, f=2.4),
    "frente": dict(pos=FRENTE + Vector((1.32, 2.13, 1.58)), alvo=FRENTE + Vector((0, 0, 1.24)), lente=52, orbita=-6, f=2.8),
    "frente_baixo": dict(pos=FRENTE + Vector((1.32, 2.13, 1.66)), alvo=FRENTE + Vector((0, 0, 1.45)), lente=53, orbita=-6, f=2.8),  # "frente" com o rosto abaixo do cartão do título
    "dupla": dict(pos=Vector((2.9, -1.2, 1.55)), alvo=(ATRAS + FRENTE) / 2 + Vector((0, 0, 1.12)), lente=22, orbita=8, f=6.0),
    "balcao": dict(pos=PALCO + Vector((0.45, -0.8, 0.62)), alvo=PALCO + Vector((0.02, 0.02, -0.08)), lente=40, orbita=24, f=2.2),
    "barra": dict(pos=PALCO + Vector((0.55, -1.15, 0.6)), alvo=PALCO + Vector((0, 0, -0.02)), lente=38, orbita=-14, f=2.4),
    "trilho": dict(pos=PALCO + Vector((0.3, -1.05, 0.55)), alvo=PALCO + Vector((0.01, 0, -0.06)), lente=34, orbita=-12, f=2.6),
    "bolo": dict(pos=PALCO + Vector((0.55, -0.85, 0.48)), alvo=PALCO + Vector((0.05, 0, 0.06)), lente=48, orbita=25, f=2.0),
    "explodido": dict(pos=PALCO + Vector((0.75, -1.2, 0.6)), alvo=PALCO + Vector((0.02, 0, 0.03)), lente=33, orbita=18, f=2.6),
    # celular de pé no balcão (efeito "celular"): alvo no meio da altura do grupo para a página não subir até o título
    "celular": dict(pos=PALCO + Vector((0.06 + 0.47, 0.02 - 0.83, 0.03 + 0.64)), alvo=PALCO + Vector((0.06, 0.02, 0.03)), lente=38, orbita=12, f=2.2),
}


def montar(plano):
    d = plano.get("dados", {})
    falas = json.loads((VIDEO / d["roteiro"]).read_text(encoding="utf-8"))
    voz = json.loads((VIDEO / "public" / "voz" / f"{d['voz']}.json").read_text(encoding="utf-8"))
    r = d.get("ritmo", 1.3)
    L = [{**f, "ini": v["ini"] / r, "fim": v["fim"] / r, "audio": v["audio"] / r, "palavras": [w["ini"] / r for w in v["palavras"]],
          "ditas": [(w["t"], w["ini"] / r) for w in v["palavras"]]}
         for f, v in zip(falas, voz["linhas"])]
    plano["segundos"] = round(L[-1]["ini"] - 0.15 + 0.6, 2)  # o Remotion cobre o resto com o cartão final
    cenas = L[:-1]  # a última fala é o fecho

    cena = CENARIOS[plano.get("cenario", "mercearia")]()
    lampadas = cena["luzes"]
    atras, frente = d.get("elenco", ["lia", "beto"])
    gente = {
        atras: pessoa(atras, atras, tuple(ATRAS), -0.22),
        frente: pessoa(frente, frente, tuple(FRENTE), 2.62, segura=("celular",), olhar=0.31),  # corpo 3/4 para a câmera, cabeça em quem está atrás
    }

    def linha_do_tempo(quem):
        """[(t, pose, emoção)]: a da própria fala (ou a reação na fala da outra) e a volta à neutra, que a próxima cancela."""
        ev = [(0.0, "neutra", "neutra")]
        for f in cenas:
            p = f["pose"] if f["quem"] == quem else f.get("reacao", {}).get(quem)
            emo = f.get("emocao") if f["quem"] == quem else f.get("reacao_emocao", {}).get(quem)
            if not p and not emo:
                continue
            p = p or "neutra"
            emo = emo or EMOCAO_DA_POSE.get(p, "neutra")
            t = f["audio"] - 0.12
            ev = [e for e in ev if not (e[1] == "neutra" and e[0] > t - 0.05)] + [(t, p, emo), (f["fim"] + RELAXA, "neutra", "neutra")]
        ev = sorted(ev, key=lambda e: e[0])
        if len(ev) > 1 and ev[1][0] < 0.5:
            ev[0] = (0.0, ev[1][1], ev[1][2])  # quadro 1 já no meio da ação
        return ev

    tempos = {q: linha_do_tempo(q) for q in gente}

    def estado(quem, t):
        """Pose e emoção misturadas na transição."""
        ev = tempos[quem]
        antes, atual, t0 = ev[0], ev[0], 0.0
        for i, e in enumerate(ev):
            if e[0] <= t:
                antes, atual, t0 = (ev[i - 1] if i else e), e, e[0]
        k = suave((t - t0) / TRANSICAO)
        return mistura_pose(POSES[antes[1]], POSES[atual[1]], k), mistura_emocao(antes[2], atual[2], k)

    pasta_voz = VIDEO / "public" / "voz" / d["voz"]
    bocas = [visemas(pasta_voz / f"{n:02d}.mp3") if (pasta_voz / f"{n:02d}.mp3").exists() else None for n in range(len(cenas))]

    def boca(quem, t):
        """Formas de boca da própria fala no segundo t do vídeo (o mp3 toca acelerado pelo ritmo); None quando calada."""
        for f, cues in zip(cenas, bocas):
            if f["quem"] == quem and cues and f["audio"] <= t <= f["fim"] + 0.2:
                return pesos_da_boca(cues, (t - f["audio"]) * r)
        return None

    # efeitos: cada nome vale para as falas seguidas que o pedem
    dinamico = plano.get("dinamico", False)  # v3: regras de dinamismo (câmera constante, mão, punch, trancos, insertos vivos)
    fx.VIVO = dinamico
    efeitos = []
    for nome in dict.fromkeys(e for f in cenas for e in f.get("efeitos", [])):
        i = 0
        while i < len(cenas):
            if nome in cenas[i].get("efeitos", []):
                k = i
                while k + 1 < len(cenas) and nome in cenas[k + 1].get("efeitos", []):
                    k += 1
                j = Janela(cenas[i]["audio"], cenas[k]["fim"], [w for f in cenas[i:k + 1] for w in f["ditas"]])
                extra = {"confete": (FRENTE + Vector((0, 0, 1.9)),), "papelada": (FRENTE + Vector((0, 0, 1.6)),), "moedas": (FRENTE + Vector((0, 0, 1.8)),), "caixotes": (FRENTE + Vector((0, 0, 1.7)),), "sacos": (FRENTE + Vector((0, 0, 1.75)),), "tenso": (lampadas,)}.get(nome, ())
                efeitos.append(EFEITOS[nome](j, *extra))
                i = k + 1
            else:
                i += 1

    def pose(t):
        if cena["pose"]:
            cena["pose"](t)
        for ef in efeitos:
            ef.pose(t)
        for quem, p in gente.items():
            minhas = [f for f in cenas if f["quem"] == quem]
            fala = max((entre(t, f["audio"] - 0.1, f["audio"] + 0.15) * (1 - entre(t, f["fim"], f["fim"] + 0.3)) for f in minhas), default=0.0)
            acento = max((math.exp(-((t - w - 0.04) / 0.07) ** 2) for f in minhas for w in f["palavras"]), default=0.0)
            corpo, emo = estado(quem, t)
            p.posar(corpo, t, fala, acento)
            p.expressar(emo, t, boca(quem, t))

    cortes = []  # (início, plano), só quando o plano muda
    for i, f in enumerate(cenas):
        if not cortes or cortes[-1][1] != f["plano"]:
            cortes.append((0.0 if i == 0 else f["audio"] - 0.08, f["plano"]))
        for k, nome in f.get("cortes", []):  # corte no meio de fala longa, na palavra de índice k (evita trecho parado)
            cortes.append((f["ditas"][k][1] - 0.08, nome))

    # palavra forte de cada fala (campo "punch", prefixo): zoom rápido que segura até o corte
    punches = sorted({next((w for p_, w in f["ditas"] if p_.startswith(f["punch"])), None) for f in cenas if f.get("punch")} - {None})
    batidas = sorted(b for ef in efeitos for b in ef.batidas)

    def camera(cam, t):
        ini, nome = max((c for c in cortes if c[0] <= t), key=lambda c: c[0])
        fim = min((c[0] for c in cortes if c[0] > t), default=plano["segundos"])
        p = PLANOS[nome]
        alvo = Vector(p["alvo"])
        if dinamico:  # velocidade constante: a câmera nunca chega a parar antes do corte
            k = min(1.0, max(0.0, (t - ini) / (fim - ini)))
            empurra, orbita = 0.12, p["orbita"] * 1.5
        else:
            k = 1 - (1 - min(1.0, max(0.0, (t - ini) / (fim - ini + 0.5)))) ** 2  # aproximação lenta dentro do plano
            empurra, orbita = 0.08, p["orbita"]
        rajada = 1 - saida((t - ini) / 0.5)  # no corte a câmera chega de mais longe e encaixa rápido
        braco = (Vector(p["pos"]) - alvo) * (1.0 - empurra * k) * (1 + 0.22 * rajada)
        braco.rotate(Matrix.Rotation(math.radians(orbita) * (k - 0.5), 3, "Z"))
        cam.location = alvo + braco
        mirar(cam, alvo)
        cam.data.lens = p["lente"]
        if dinamico:
            d = braco.length
            mao = Vector(shake(t, 0.0022 * d, 1.4))  # câmera na mão, proporcional à distância
            tranco = sum(impulse_shake(t, b, 0.006 * d, 0.3) for b in batidas if ini <= b < fim)
            cam.location = cam.location + mao + Vector((0, 0, tranco))
            for w in punches:
                if ini <= w - 0.03 < fim:
                    cam.data.lens *= crash_zoom(t, w - 0.03, 0.14, 0.16)
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = braco.length
        cam.data.dof.aperture_fstop = p["f"]

    return Modelo(animados=[o for p in gente.values() for o in p.juntas] + [o for ef in efeitos for o in ef.animados] + cena["animados"],
                  pose=pose, ancoras=[a for ef in efeitos for a in ef.ancoras], camera_fn=camera, fundo="cena",
                  extras=[x for ef in efeitos for x in ef.extras] + [x for p in gente.values() for x in p.extras])
