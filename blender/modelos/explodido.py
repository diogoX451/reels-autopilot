"""Vista explodida: os documentos saem da pasta e sobem em camadas, cada um com seu rótulo.
Serve para "o que vai dentro de…" (um kit, uma proposta, um dossiê).

dados: {"itens": ["Contrato social", "Certidões", "Balanço", "Atestado técnico"]}  (2 a 6 itens, de baixo para cima)
"""
import math

from mathutils import Vector

from render3d import COR, Ancora, Modelo, caixa, cilindro, entre, material, mistura, mola, vazio

L, A, E = 1.1, 1.45, 0.03  # papel: largura, altura, espessura
DESTAQUES = ["primaria", "acento", "texto"]


def documento(i, papel, linha, marca):
    raiz = vazio(f"doc{i}")
    caixa(f"folha{i}", (L, A, E), papel, (0, 0, 0), 0.012, pai=raiz)
    for j in range(5):  # linhas de "texto", sem letras
        w = L * (0.72 if j % 3 else 0.5)
        caixa(f"linha{i}-{j}", (w, 0.045, 0.012), linha, (-(L - w) / 2 + 0.12 - 0.07, A / 2 - 0.3 - j * 0.15, E / 2 + 0.004), 0.004, pai=raiz)
    selo = cilindro(f"selo{i}", 0.14, 0.03, marca, (L / 2 - 0.27, -A / 2 + 0.27, E / 2 + 0.01), pai=raiz, chanfro=0.008)
    return raiz, selo


def montar(plano):
    itens = plano["dados"]["itens"]
    n = len(itens)
    papel = material("papel", COR["branco"], rug=0.7)
    linha = material("linha", COR["linha"], rug=0.7)
    pasta = material("pasta", COR["primaria"], rug=0.5)
    caixa("pasta", (L + 0.25, A + 0.2, 0.05), pasta, (0, 0, 0.025), 0.03)
    caixa("aba", (0.45, 0.25, 0.05), pasta, (-0.3, A / 2 + 0.2, 0.025), 0.03)

    vao = 0.58
    docs = []
    for i in range(n):
        raiz, _ = documento(i, papel, linha, material(f"marca{i}", COR[DESTAQUES[i % len(DESTAQUES)]], rug=0.4))
        fechado = (0, 0, 0.07 + i * (E + 0.004))
        aberto = ((-0.08 if i % 2 else 0.08), 0, 0.45 + i * vao)
        giro = math.radians(5 if i % 2 else -5)
        t0 = 0.1 + (n - 1 - i) * 0.16  # o de cima sai primeiro
        docs.append((raiz, fechado, aberto, giro, t0))

    def pose(t):
        for raiz, fechado, aberto, giro, t0 in docs:
            k = mola(entre(t, t0, t0 + 1.1, lambda x: x))
            raiz.location = mistura(fechado, aberto, k)
            raiz.rotation_euler = (math.radians(-4) * k, 0, giro * k)

    def borda(raiz):
        return lambda: raiz.matrix_world @ Vector((L / 2, 0, 0))

    ancoras = [Ancora(texto, borda(raiz), "callout", t0 + 0.9) for texto, (raiz, _, _, _, t0) in zip(itens, docs)]
    return Modelo(
        animados=[d[0] for d in docs], pose=pose, ancoras=ancoras,
        camera={"azimute": [-38, -20], "elevacao": 24, "ocupa": [0.6, 0.48], "deslocar": [0.1, -0.015]},
    )
