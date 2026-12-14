"""Objeto herói: gira devagar no fundo escuro, a câmera se aproxima, linhas brancas apontam as partes.

dados: {"arquivo": "caminho.glb" (opcional; padrão: documento com lupa feito aqui),
        "pontos": [{"texto": "Prazo", "ponto": [x, y, z], "ini": 1.5}]}
  ponto: posição relativa à caixa do objeto, cada eixo de -1 a 1 (z=-1 é a base, z=1 o topo).
  arquivo: .glb/.gltf/.obj/.fbx, relativo à raiz do projeto. Ele é centralizado e ajustado a 2 unidades de altura.
"""
import math
from pathlib import Path

import bpy
from mathutils import Vector

from render3d import COR, VIDEO, Ancora, Modelo, caixa, cilindro, entre, material, toro, vazio

ALTURA = 2.0


def documento_lupa(raiz):
    """Objeto padrão: documento em pé, levemente inclinado, com a lupa na frente."""
    papel = material("papel", COR["marfim"], rug=0.7)
    linha = material("linha", COR["linha"], rug=0.7)
    primaria = material("primaria", COR["primaria"], rug=0.45)
    vidro = material("vidro", COR["branco"], rug=0.02, transmissao=1.0, especular=0.5)
    doc = vazio("documento", (0, 0.15, 0), raiz)
    doc.rotation_euler = (math.radians(-12), 0, 0)
    caixa("folha", (1.3, 0.04, 1.8), papel, (0, 0, 0.9), 0.015, pai=doc)
    caixa("faixa", (1.3, 0.05, 0.22), primaria, (0, 0, 1.69), 0.01, pai=doc)
    for j in range(6):
        w = 0.95 if j % 3 else 0.6
        caixa(f"linha{j}", (w, 0.05, 0.05), linha, (-(1.0 - w) / 2, -0.01, 1.35 - j * 0.17), 0.01, pai=doc)
    lupa = vazio("lupa", (0.35, -0.45, 0.75), raiz)
    lupa.rotation_euler = (math.radians(80), 0, math.radians(-15))
    toro("aro", 0.36, 0.05, primaria, (0, 0, 0), lupa)
    cilindro("lente", 0.33, 0.02, vidro, (0, 0, 0), pai=lupa)
    cabo = cilindro("cabo", 0.06, 0.6, primaria, (0.48, 0, -0.48), pai=lupa, chanfro=0.02)
    cabo.rotation_euler = (0, math.radians(-45), 0)


def importar(arquivo, raiz):
    caminho = (VIDEO / arquivo).resolve()
    antes = set(bpy.data.objects)
    ext = Path(arquivo).suffix.lower()
    {".glb": bpy.ops.import_scene.gltf, ".gltf": bpy.ops.import_scene.gltf, ".fbx": bpy.ops.import_scene.fbx,
     ".obj": bpy.ops.wm.obj_import}[ext](filepath=str(caminho))
    novos = [o for o in bpy.data.objects if o not in antes]
    for o in novos:
        if o.parent is None:
            o.parent = raiz
    bpy.context.view_layer.update()
    cantos = [o.matrix_world @ Vector(c) for o in novos if o.type == "MESH" for c in o.bound_box]
    lo = Vector(min(c[i] for c in cantos) for i in range(3))
    hi = Vector(max(c[i] for c in cantos) for i in range(3))
    s = ALTURA / max(hi.z - lo.z, 1e-6)
    raiz.scale = (s, s, s)
    centro = (lo + hi) / 2
    raiz.location = (-centro.x * s, -centro.y * s, -lo.z * s)


def montar(plano):
    d = plano.get("dados", {})
    giro = vazio("giro")
    raiz = vazio("objeto", pai=giro)
    if d.get("arquivo"):
        importar(d["arquivo"], raiz)
    else:
        documento_lupa(raiz)
        raiz.scale = (1.05, 1.05, 1.05)
    bpy.context.view_layer.update()

    cantos = [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.type == "MESH" for c in o.bound_box]
    lo = Vector(min(c[i] for c in cantos) for i in range(3))
    hi = Vector(max(c[i] for c in cantos) for i in range(3))
    meio, meia = (lo + hi) / 2, (hi - lo) / 2

    dur = plano.get("segundos", 6)

    def pose(t):
        k = entre(t, 0, dur, lambda x: x)
        giro.rotation_euler = (0, 0, math.radians(-14 + 28 * k))
        giro.location = (0, 0, 0.04 * math.sin(t * 1.6))

    pontos = d.get("pontos") or [
        {"texto": "Objeto", "ponto": [-0.1, 0.3, 0.7], "ini": 1.2},
        {"texto": "Prazo", "ponto": [0.2, 0.3, 0.15], "ini": 2.0},
        {"texto": "Habilitação", "ponto": [0.6, -0.6, -0.1], "ini": 2.8},
    ]
    ancoras = []
    for p in pontos:
        local = giro.matrix_world.inverted() @ (meio + Vector([meia[i] * p["ponto"][i] for i in range(3)]))
        ancoras.append(Ancora(p["texto"], (lambda l=local: giro.matrix_world @ l), "callout", p.get("ini", 1.5)))

    return Modelo(
        animados=[giro], pose=pose, ancoras=ancoras, fundo="escuro",
        camera={"azimute": [-22, -8], "elevacao": 12, "lente": 55, "ocupa": [0.5, 0.42], "distancia": [1.25, 1.0], "deslocar": [0.1, 0.0]},
    )
