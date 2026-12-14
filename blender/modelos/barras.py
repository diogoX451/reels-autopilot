"""Barras 3D que sobem uma a uma, câmera em órbita lenta. Para números com fonte (IBGE, relatório oficial…).

dados: {"barras": [{"rotulo": "Jan", "valor": 1200, "texto": "1,2 mil"}], "destaque": 3}
  texto: o que aparece em cima da barra (padrão: o valor). destaque: índice pintado de primária (padrão: o maior).
"""
from mathutils import Vector

from render3d import COR, Ancora, Modelo, caixa, entre, material, mola


def montar(plano):
    d = plano["dados"]
    barras = d["barras"]
    n = len(barras)
    vmax = max(b["valor"] for b in barras) or 1
    destaque = d.get("destaque", max(range(n), key=lambda i: barras[i]["valor"]))
    passo, larg, alt_max = 1.0, 0.68, 4.2
    escuro = plano.get("fundo") == "escuro"

    caixa("base", (n * passo + 0.5, 1.5, 0.14), material("base", COR["tinta"] if escuro else COR["branco"], rug=0.5), (0, 0, -0.07), 0.06)
    comum = material("barra", COR["texto"] if escuro else COR["linha"], rug=0.55)
    forte = material("barra-destaque", COR["primaria"], rug=0.45)

    itens = []
    for i, b in enumerate(barras):
        x = (i - (n - 1) / 2) * passo
        h = max(0.06, alt_max * b["valor"] / vmax)
        o = caixa(f"barra{i}", (larg, larg, h), forte if i == destaque else comum, (x, 0, 0), 0.07, base=True)
        itens.append((o, x, h, 0.1 + i * 0.2))  # objeto, x, altura final, segundo em que começa a subir

    def pose(t):
        for o, _, _, t0 in itens:
            o.scale = (1, 1, max(0.002, mola(entre(t, t0, t0 + 0.9, lambda k: k))))

    def topo(o, x, h):
        return lambda: Vector((x, 0, h * o.scale.z + 0.25))

    ancoras = []
    for (o, x, h, t0), b in zip(itens, barras):
        ancoras.append(Ancora(b.get("texto", str(b["valor"])), topo(o, x, h), "valor", t0 + 0.6))
        ancoras.append(Ancora(b["rotulo"], (lambda x=x: Vector((x, -0.75, 0))), "rotulo", t0))

    return Modelo(
        animados=[o for o, *_ in itens], pose=pose, ancoras=ancoras,
        camera={"azimute": [-24, -12], "elevacao": 14, "ocupa": [0.84, 0.42], "deslocar": [0, 0.03]},
    )
