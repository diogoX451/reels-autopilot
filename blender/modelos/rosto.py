"""Folha de expressões: cada quadro mostra de perto uma emoção, uma forma de boca ou a piscada de uma personagem, no
cenário de verdade. Serve para ajustar blender/rosto.json vendo o resultado: python3 scripts/rosto_folha.py [lia] [beto].
plano.dados.quem: ["lia", "beto"]; plano.cenario: como no diálogo (padrão mercearia).
"""
from mathutils import Vector

from cenarios import CENARIOS
from personagens import EMOCOES, POSES, VISEMAS, b, pessoa
from render3d import FPS, Modelo, mirar

MARCAS = {"atras": ((0.15, 0.62, 0), -0.22), "frente": ((-0.3, -0.78, 0), 2.62)}  # as do diálogo


def itens():
    return [("emocao", e) for e in EMOCOES] + [("boca", v) for v in VISEMAS] + [("piscada", "")]


def montar(plano):
    quem = plano.get("dados", {}).get("quem", ["lia", "beto"])
    lista = itens()
    plano["segundos"] = len(quem) * len(lista) / FPS
    cena = CENARIOS[plano.get("cenario", "mercearia")]()
    def lugar(i):  # 1º atrás, 2º na frente; cada dupla seguinte 1,6 m ao lado, para os rostos não se sobreporem
        (x, y, z), giro = MARCAS[("atras", "frente")[i % 2]]
        return (x + 1.6 * (i // 2), y, z), giro

    gente = {q: pessoa(q, q, *lugar(i)) for i, q in enumerate(quem)}

    def atual(t):
        k = round(t * FPS)
        return quem[min(k // len(lista), len(quem) - 1)], lista[k % len(lista)]

    def pose(t):
        if cena["pose"]:
            cena["pose"](0.0)
        q, (tipo, nome) = atual(t)
        for nm, p in gente.items():
            p.posar(POSES["neutra"], 0.0)
            emo = EMOCOES[nome] if nm == q and tipo == "emocao" else EMOCOES["neutra"]
            boca = {nome: 1.0} if nm == q and tipo == "boca" else None
            p.expressar(emo, p.rosto["piscadas"][0] if nm == q and tipo == "piscada" else -0.5, boca)

    def camera(cam, t):
        p = gente[atual(t)[0]]
        m = p.cabeca.matrix_world
        centro = m @ Vector(b((0, 0.1, 0.0)))
        frente = (m.to_3x3() @ Vector((0, -1, 0))).normalized()
        cam.location = centro + frente * 0.62 + Vector((0, 0, 0.015))
        mirar(cam, centro)
        cam.data.lens = 70
        cam.data.dof.use_dof = False

    return Modelo(animados=[o for p in gente.values() for o in p.juntas] + cena["animados"], pose=pose, camera_fn=camera,
                  fundo="cena", extras=[x for p in gente.values() for x in p.extras])
