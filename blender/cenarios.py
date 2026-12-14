"""Cenários do diálogo. Todos seguem a mesma marcação de palco, para os planos de câmera e os efeitos servirem em qualquer um:

  Lia em (0.15, 0.62), atrás do tampo; Beto em (-0.3, -0.78), na frente; tampo de 2,8 × 0,72 m com o topo em z = 0.952
  (o PALCO dos efeitos, em efeitos.py). Deixe livre o trecho x de -0.35 a 0.6 do tampo: é onde os efeitos aparecem.
  O que a câmera vê atrás: plano "atras" -> parede do fundo (y = 2), x de -0.5 a 2; "frente" e "abertura" -> parede da
  frente (y = -3.6), x de -3 a -0.5, e a lateral esquerda; "dupla" -> lateral esquerda (x = -3.2), y de -1 a 2.

Cada cenário devolve {"luzes": {nome: luz}, "animados": [objetos], "pose": f(t) ou None}. "luzes" precisa ter luzes
(o efeito "tenso" apaga todas) e o mundo precisa do nó Background. Para criar outro cenário: copie um, troque o
ambiente, a luz e o clima, e registre em CENARIOS. Variedade é regra (skill blender-video-layers).
"""
import math
import random

import bpy

from personagens import argila, capsula, cone, esfera, peca
from render3d import caixa, cilindro, ligar, material, mirar, rgb, vazio


# ---------- peças comuns ----------
def plano_chao(nome, dims, mat, local, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(nome)
    w, h = dims
    me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
    o = ligar(bpy.data.objects.new(nome, me))
    o.location, o.rotation_euler = local, rot
    me.materials.append(mat)
    return o


def bola(nome, mat, r, local, escala=(1, 1, 1), pai=None):
    """Esfera em coordenadas do Blender (peca() usa as do sistema local)."""
    x, y, z = local
    return peca(nome, mat, pai, esfera(r, 20, 14), (x, z, -y), (escala[0], escala[2], escala[1]))


def sala(chao, parede, fundo, frente=None, teto="#F4ECDD"):
    plano_chao("chao", (9, 8), argila("chao", chao, rug=0.8), (0, -1, 0))
    plano_chao("teto", (9, 8), argila("teto", teto), (0, -1, 3.3), (math.pi, 0, 0))
    plano_chao("fundo", (9, 3.4), argila("parede_fundo", fundo, rug=0.9), (0, 2, 1.7), (math.pi / 2, 0, 0))
    lateral = argila("parede", parede, rug=0.9)
    plano_chao("frente", (9, 3.4), argila("parede_frente", frente or parede, rug=0.9), (0, -3.6, 1.7), (-math.pi / 2, 0, 0))
    for x in (-3.2, 3.2):
        plano_chao(f"lateral{x}", (8, 3.4), lateral, (x, -1, 1.7), (math.pi / 2, 0, -math.copysign(math.pi / 2, x)))


def tampo(corpo, cima, chanfro=0.025):
    """O móvel entre os dois, com o topo em z = 0.952 (PALCO)."""
    caixa("balcao", (2.8, 0.72, 0.9), argila("balcao", corpo), (0, 0, 0.45), chanfro=chanfro)
    caixa("tampo", (3.0, 0.86, 0.06), argila("tampo", cima, rug=0.6), (0, 0, 0.92), chanfro=0.022)


def relogio(local, raio, hora, minuto, aro="#3F3D99"):
    """Relógio de parede virado para -y (parede do fundo), com ponteiros na hora pedida."""
    corpo = vazio("relogio", local)
    c = cilindro("relogio_aro", raio, 0.05, argila("relogio_aro", aro), (0, 0, 0), lados=48, pai=corpo)
    c.rotation_euler.x = math.pi / 2
    f = cilindro("relogio_face", raio * 0.88, 0.052, argila("relogio_face", "#FAF7F2"), (0, -0.002, 0), lados=48, pai=corpo)
    f.rotation_euler.x = math.pi / 2
    tinta = argila("ponteiro", "#1E1B3A")
    for i in range(12):
        m = vazio("marca", (0, -0.03, 0), corpo)
        m.rotation_euler.y = i * math.pi / 6
        caixa("marca_h", (0.012, 0.006, raio * 0.12), tinta, (0, 0, raio * 0.74), chanfro=0.002, pai=m)
    for frac, comp, larg in ((((hora % 12) + minuto / 60) / 12, 0.5, 0.022), (minuto / 60, 0.76, 0.014)):
        p = vazio("ponteiro", (0, -0.034, 0), corpo)
        p.rotation_euler.y = 2 * math.pi * frac
        caixa("ponteiro_h", (larg, 0.006, raio * comp), tinta, (0, 0, raio * comp / 2), chanfro=0.003, pai=p)
    return corpo


def area(nome, energia, cor, local, alvo, tam, forma="DISK"):
    d = bpy.data.lights.new(nome, "AREA")
    d.energy, d.color, d.shape, d.size = energia, rgb(cor)[:3], forma, tam
    o = ligar(bpy.data.objects.new(nome, d))
    o.location = local
    mirar(o, alvo)
    return o


def ponto(nome, energia, cor, local, raio=0.08):
    p = bpy.data.lights.new(nome, "POINT")
    p.energy, p.color, p.shadow_soft_size = energia, rgb(cor)[:3], raio
    o = ligar(bpy.data.objects.new(nome, p))
    o.location = local
    return o


def mundo(cor, forca, exposicao):
    w = bpy.data.worlds.new("mundo")
    bpy.context.scene.world = w
    if w.node_tree is None:
        w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = rgb(cor)
    bg.inputs["Strength"].default_value = forca
    bpy.context.scene.view_settings.exposure = exposicao


# ---------- mercearia (dia) — a original, sem mudança ----------
def mercearia():
    rnd = random.Random(4)
    parede, chao = argila("parede", "#E4D6BF", rug=0.9), argila("chao", "#D8C4A6", rug=0.8)
    plano_chao("chao", (9, 8), chao, (0, -1, 0))
    plano_chao("teto", (9, 8), argila("teto", "#F4ECDD"), (0, -1, 3.3), (math.pi, 0, 0))
    plano_chao("fundo", (9, 3.4), argila("parede_fundo", "#CFE3DE", rug=0.9), (0, 2, 1.7), (math.pi / 2, 0, 0))
    plano_chao("frente", (9, 3.4), parede, (0, -3.6, 1.7), (-math.pi / 2, 0, 0))
    for x in (-3.2, 3.2):
        plano_chao(f"lateral{x}", (8, 3.4), parede, (x, -1, 1.7), (math.pi / 2, 0, -math.copysign(math.pi / 2, x)))
    caixa("rodape", (6.4, 0.04, 0.9), argila("menta_parede", "#BFE0DA"), (0, 1.97, 0.45), chanfro=0.01)
    for x in (-2.2, -1.1, 0, 1.1, 2.2):
        caixa(f"viga{x}", (0.14, 8, 0.14), argila("viga", "#CFAE82"), (x, -1, 3.22), chanfro=0.03)

    # janela na parede esquerda (luz do dia) e porta aberta na frente
    plano_chao("vidro", (1.5, 1.6), material("ceu", "#CFE8F2", rug=1, brilho=2.2), (-3.18, -0.2, 1.8), (math.pi / 2, 0, math.pi / 2))
    moldura = argila("moldura", "#F8F2E6")
    for dy, dz, w, h in ((0, 0.84, 1.66, 0.08), (0, -0.84, 1.66, 0.08), (0.79, 0, 0.08, 1.75), (-0.79, 0, 0.08, 1.75)):
        caixa("moldura", (0.08, w, h), moldura, (-3.13, -0.2 + dy, 1.8 + dz), chanfro=0.012)
    plano_chao("porta_luz", (1.1, 2.3), material("rua", "#FFF6DE", rug=1, brilho=2.5), (0.9, -3.58, 1.15), (-math.pi / 2, 0, 0))
    caixa("porta", (1.1, 0.06, 2.3), argila("porta", "#6FA7A0"), (0.05, -3.2, 1.15), chanfro=0.015).rotation_euler.z = 0.9

    # prateleiras cheias
    madeira = argila("madeira", "#B98A58", rug=0.75)
    for z in (1.08, 1.52, 1.96, 2.4):
        caixa("prateleira", (4.4, 0.42, 0.05), madeira, (0, 1.76, z), chanfro=0.012)
    for x in (-2.2, -0.73, 0.73, 2.2):
        caixa("montante", (0.06, 0.4, 1.75), madeira, (x, 1.76, 1.72), chanfro=0.012)
    tampas, corpos = ["#3F3D99", "#E9A23B", "#B7532F", "#F2E8D8"], ["#BFE0DA", "#F6E2B8", "#E8EEE6", "#D9B98F", "#CFE6E3", "#E79A3A"]
    for z in (1.105, 1.545, 1.985):
        x = -2.05
        while x < 2.1:
            if abs(x + 0.73) > 0.08 and abs(x - 0.73) > 0.08 and rnd.random() > 0.18:
                k, y = rnd.random(), 1.74 + rnd.random() * 0.06
                c1, c2 = rnd.choice(corpos), rnd.choice(tampas)
                corpo, tampa = argila(f"corpo{c1}", c1), argila(f"tampa{c2}", c2)
                if k < 0.45:
                    cilindro("pote", 0.075, 0.2, corpo, (x, y, z + 0.1), lados=20)
                    cilindro("tampa", 0.066, 0.035, tampa, (x, y, z + 0.215), lados=20)
                elif k < 0.75:
                    caixa("caixa", (0.17, 0.14, 0.26), corpo, (x, y, z + 0.13), chanfro=0.018)
                else:
                    cilindro("lata", 0.058, 0.13, tampa, (x, y, z + 0.065), lados=20)
            x += 0.27

    # caixote de frutas e planta
    caixa("caixote", (0.8, 0.55, 0.32), argila("caixote", "#C79B66"), (-2.1, -0.9, 0.16), chanfro=0.02)
    frutas = vazio("frutas", (-2.1, -0.9, 0))
    for i in range(7):
        cor = "#E79A3A" if i % 3 else "#C9483F"
        peca("fruta", argila(f"fruta{cor}", cor, rug=0.5), frutas, esfera(0.075, 16, 12), (-0.26 + rnd.random() * 0.52, 0.36, -0.14 + rnd.random() * 0.28))
    vaso = vazio("vaso", (2.6, 1.4, 0))
    cilindro("vaso_corpo", 0.18, 0.36, argila("vaso", "#EFE7D7"), (0, 0, 0.18), lados=24, pai=vaso)
    for i in range(12):
        peca("folha_planta", argila("planta", "#5F9B74", rug=0.7), vaso, esfera(1, 12, 10),
             (-0.2 + rnd.random() * 0.4, 0.5 + rnd.random() * 0.45, -0.16 + rnd.random() * 0.32), (0.09, 0.15, 0.05))

    # balcão e o que está nele
    caixa("balcao", (2.8, 0.72, 0.9), argila("balcao", "#A9D2C4"), (0, 0, 0.45), chanfro=0.025)
    caixa("tampo", (3.0, 0.86, 0.06), argila("tampo", "#E8D3B0", rug=0.6), (0, 0, 0.92), chanfro=0.022)
    ripa = argila("ripa", "#8FBDAD")
    x = -1.3
    while x <= 1.31:
        caixa("ripa", (0.016, 0.01, 0.82), ripa, (x, -0.362, 0.44), chanfro=0.003)
        x += 0.2
    papel = argila("papel", "#FAF7F2", rug=0.9)
    for i in range(10):
        caixa("folha_pilha", (0.36, 0.48, 0.009), papel, (-1.15 + (rnd.random() - 0.5) * 0.02, 0.1 + (rnd.random() - 0.5) * 0.02, 0.956 + i * 0.012),
              chanfro=0.003).rotation_euler.z = (rnd.random() - 0.5) * 0.12
    calc = vazio("calc", (0.75, 0.05, 0.95))
    calc.rotation_euler.z = 0.2
    caixa("calc_corpo", (0.14, 0.2, 0.024), argila("calc", "#EFE7D7"), (0, 0, 0.012), chanfro=0.008, pai=calc)
    caixa("calc_visor", (0.11, 0.04, 0.004), argila("pastel", "#BFE0DA"), (0, 0.065, 0.026), chanfro=0, pai=calc)
    note = vazio("notebook", (-0.6, 0.12, 0.962))  # fora da linha das câmeras
    note.rotation_euler.z = 0.35
    cinza = argila("aluminio", "#C9D4D3", rug=0.45)
    caixa("note_base", (0.5, 0.32, 0.022), cinza, (0, 0, 0), chanfro=0.01, pai=note)
    tampa = vazio("note_tampa", (0, -0.16, 0.012), note)
    tampa.rotation_euler.x = 0.3  # a tela fica de frente para a Lia
    caixa("note_tela", (0.5, 0.016, 0.32), cinza, (0, 0, 0.16), chanfro=0.008, pai=tampa)

    # luminária sobre o balcão
    cilindro("fio", 0.008, 1.0, argila("fio", "#2B2B2B"), (0, 0.15, 2.8), lados=8)
    peca("cupula", argila("cupula", "#3F3D99", rug=0.6), None, cone(0.04, 0.3, 0.26, 32), (0, 2.2, -0.15))
    peca("bulbo", material("lampada", "#FFE8BE", rug=1, brilho=6), None, esfera(0.07, 16, 12), (0, 2.06, -0.15))

    luzes = {
        "sol_janela": area("sol_janela", 650, "#FFE9C4", (-3.0, -0.2, 1.9), (0.3, 0.0, 0.9), 1.6, "SQUARE"),
        "porta": area("porta", 220, "#FFF3DC", (0.9, -3.3, 1.3), (0, 0, 1.1), 1.2, "SQUARE"),
        "preenchimento": area("preenchimento", 130, "#FFF8EE", (1.6, -2.4, 2.6), (0, -0.2, 1.2), 2.5),
        "recorte": area("recorte", 200, "#DEDCF3", (1.4, 1.7, 2.6), (-0.2, -0.4, 1.3), 1.2),
        "pendente": ponto("pendente", 70, "#FFD29A", (0, 0.15, 2.02)),
    }
    mundo("#FFF3E0", 0.2, -0.15)
    return {"luzes": luzes, "animados": [], "pose": None}


# ---------- cozinha de casa, de noite, com chuva na janela ----------
def casa_noite():
    """Madrugada na cozinha: contas na mesa, notebook acendendo o rosto, chuva escorrendo no vidro. Drama e intimidade."""
    rnd = random.Random(7)
    sala("#9C7B5C", "#D9CBB4", "#D2C3AA", teto="#E6DCCB")
    # fundo: armários, azulejo, geladeira com desenhos de criança, relógio quase meia-noite
    porta_arm = argila("armario", "#3F3D99", rug=0.7)
    for x in (-2.4, -1.6, -0.8, 0.0, 0.8, 1.6):
        caixa("arm_baixo", (0.78, 0.58, 0.86), porta_arm, (x, 1.7, 0.43), chanfro=0.02)
        cilindro("puxador", 0.012, 0.12, argila("latao", "#C9A66B", rug=0.35), (x + 0.28, 1.4, 0.7), lados=12)
        caixa("arm_alto", (0.78, 0.36, 0.7), argila("armario_alto", "#F2E8D8"), (x, 1.8, 2.45), chanfro=0.02)
    caixa("bancada", (5.0, 0.62, 0.05), argila("bancada", "#E8D3B0", rug=0.5), (-0.4, 1.69, 0.885), chanfro=0.01)
    azulejo = argila("azulejo", "#8FBDB3", rug=0.5)
    for i in range(20):
        for j in range(6):
            caixa("azulejo", (0.23, 0.02, 0.14), azulejo, (-2.75 + i * 0.25, 1.985, 1.0 + j * 0.155), chanfro=0.006)
    caixa("geladeira", (0.8, 0.7, 1.95), argila("geladeira", "#F4F0E8", rug=0.45), (2.45, 1.6, 0.975), chanfro=0.05)
    for k, cor in enumerate(("#E9A23B", "#C9483F", "#5F9B74", "#6FA7A0")):  # desenhos presos com ímã
        caixa("desenho", (0.2, 0.01, 0.16), argila("desenho_papel", "#FAF7F2"), (2.3 + (k % 2) * 0.26, 1.245, 1.35 + (k // 2) * 0.22), chanfro=0.002)
        bola("rabisco", argila(f"rabisco{cor}", cor), 0.035, (2.3 + (k % 2) * 0.26, 1.238, 1.36 + (k // 2) * 0.22), (1, 0.3, 1))
    relogio((-0.9, 1.97, 2.0), 0.2, 23, 52)
    chaleira = vazio("chaleira", (-1.9, 1.65, 0.91))
    bola("chaleira_corpo", argila("chaleira", "#B7532F", rug=0.4), 0.13, (0, 0, 0.11), (1, 1, 0.85), pai=chaleira)
    # janela da esquerda: noite azul, luzes da cidade desfocadas e gotas escorrendo
    plano_chao("vidro", (1.6, 1.4), material("noite", "#1F3B5E", rug=1, brilho=0.7), (-3.18, 0.3, 1.75), (math.pi / 2, 0, math.pi / 2))
    for i in range(14):
        cor = rnd.choice(("#FFD9A0", "#FFE9C4", "#F6C37A"))
        bola("cidade", material(f"cidade{cor}", cor, rug=1, brilho=4), 0.018, (-3.17, 0.3 + rnd.uniform(-0.7, 0.7), 1.2 + rnd.uniform(0, 0.5)))
    moldura = argila("moldura", "#F8F2E6")
    for dy, dz, w, h in ((0, 0.74, 1.76, 0.08), (0, -0.74, 1.76, 0.08), (0.84, 0, 0.08, 1.56), (-0.84, 0, 0.08, 1.56), (0, 0, 0.05, 1.4)):
        caixa("moldura", (0.08, w, h), moldura, (-3.13, 0.3 + dy, 1.75 + dz), chanfro=0.012)
    for lado in (-1, 1):
        caixa("cortina", (0.06, 0.38, 1.9), argila("cortina", "#BFE0DA", rug=0.95), (-3.08, 0.3 + lado * 1.05, 1.75), chanfro=0.03)
    gota_mat = material("gota", "#DDEBFA", rug=0.2, brilho=0.6)
    gotas = []
    for i in range(46):
        g = peca("gota", gota_mat, None, capsula(0.005, rnd.uniform(0.02, 0.07), 10, 6), (-3.165, 1.75, -(0.3 + rnd.uniform(-0.76, 0.76))))
        gotas.append((g, rnd.uniform(0, 10), rnd.uniform(0.12, 0.45)))
    # frente: corredor com luz quente, porta-retratos da família
    plano_chao("corredor", (1.0, 2.2), material("corredor", "#FFD9A0", rug=1, brilho=1.6), (-1.0, -3.58, 1.1), (-math.pi / 2, 0, 0))
    for k in range(5):
        caixa("retrato", (0.26, 0.03, 0.2 + 0.06 * (k % 2)), argila("retrato", "#6B4E3A"), (-2.6 + (k % 3) * 0.34, -3.57, 1.45 + (k // 3) * 0.36), chanfro=0.008)
        caixa("foto", (0.2, 0.01, 0.14 + 0.06 * (k % 2)), argila(f"foto{k}", ("#E9C9A0", "#BFE0DA", "#F2D6B3")[k % 3]), (-2.6 + (k % 3) * 0.34, -3.552, 1.45 + (k // 3) * 0.36), chanfro=0.004)
    # mesa: contas, notebook aceso, caneca
    tampo("#8A6A4E", "#EFE7D7")
    papel = argila("papel", "#FAF7F2", rug=0.9)
    for i in range(8):
        caixa("conta", (0.3, 0.42, 0.006), papel, (-1.15 + rnd.uniform(-0.12, 0.12), 0.08 + rnd.uniform(-0.1, 0.1), 0.956 + i * 0.008),
              chanfro=0.002).rotation_euler.z = rnd.uniform(-0.5, 0.5)
    caixa("envelope", (0.32, 0.18, 0.008), argila("envelope", "#E9A23B"), (-1.2, -0.18, 1.02), chanfro=0.002).rotation_euler.z = 0.3
    note = vazio("notebook", (-0.6, 0.12, 0.962))
    note.rotation_euler.z = 0.35
    cinza = argila("aluminio", "#C9D4D3", rug=0.45)
    caixa("note_base", (0.5, 0.32, 0.022), cinza, (0, 0, 0), chanfro=0.01, pai=note)
    tampa_n = vazio("note_tampa", (0, -0.16, 0.012), note)
    tampa_n.rotation_euler.x = 0.3
    caixa("note_tela", (0.5, 0.016, 0.32), cinza, (0, 0, 0.16), chanfro=0.008, pai=tampa_n)
    caixa("note_luz", (0.44, 0.004, 0.27), material("tela_note", "#CFEFFF", rug=1, brilho=2.5), (0, 0.01, 0.16), chanfro=0, pai=tampa_n)
    caneca = vazio("caneca", (0.85, -0.05, 0.952))
    cilindro("caneca_corpo", 0.05, 0.11, argila("caneca", "#F2E8D8"), (0, 0, 0.055), lados=24, pai=caneca)
    # pendente baixo e quente sobre a mesa
    cilindro("fio", 0.008, 0.9, argila("fio", "#2B2B2B"), (0, 0.15, 2.85), lados=8)
    peca("cupula", argila("cupula", "#E9A23B", rug=0.6), None, cone(0.04, 0.26, 0.24, 32), (0, 2.3, -0.15))
    peca("bulbo", material("lampada", "#FFD7A0", rug=1, brilho=5), None, esfera(0.06, 16, 12), (0, 2.17, -0.15))

    luzes = {
        "pendente": ponto("pendente", 150, "#FFC98A", (0, 0.15, 2.12), 0.06),
        "lua": area("lua", 150, "#8FB3E8", (-3.0, 0.3, 1.9), (0.2, 0.2, 1.0), 1.4, "SQUARE"),
        "tela": area("tela", 30, "#CFEFFF", (-0.55, 0.05, 1.2), (0.15, 0.62, 1.5), 0.35, "SQUARE"),
        "recorte": area("recorte", 90, "#9FC3E6", (1.4, 1.7, 2.6), (-0.2, -0.4, 1.3), 1.2),
        "corredor": area("corredor", 90, "#FFD9A0", (-1.0, -3.3, 1.4), (-0.3, -0.78, 1.3), 1.0, "SQUARE"),
        "rosto_frente": area("rosto_frente", 70, "#FFD2A0", (0.9, 0.5, 1.9), (-0.3, -0.78, 1.5), 0.8),  # sem ela o Beto vira silhueta
    }
    mundo("#13203A", 0.06, -0.55)

    def pose(t):
        for g, fase, vel in gotas:  # escorre, some embaixo e volta em cima
            k = ((t * vel + fase) % 1.5) / 1.5
            g.location.z = 2.42 - 1.34 * k
    return {"luzes": luzes, "animados": [g for g, _, _ in gotas], "pose": pose}


# ---------- refeitório da escola, de dia ----------
def escola():
    """Refeitório com desenhos das crianças e bandeirinhas: onde a entrega da empresa vira a merenda. Alegria e propósito."""
    rnd = random.Random(12)
    sala("#E7DFCF", "#F6EAD2", "#F3E3C3", frente="#F1E6D0", teto="#FBF5EA")
    caixa("faixa", (6.4, 0.03, 1.0), argila("faixa_escola", "#F6D58A"), (0, 1.985, 0.5), chanfro=0.01)
    cores = ("#E9A23B", "#C9483F", "#5F9B74", "#6FA7A0", "#3F3D99", "#E79A3A")
    for i in range(9):  # desenhos das crianças: sol, casa, árvore
        x, z = -2.6 + (i % 5) * 0.62 + (0.31 if i >= 5 else 0), 1.55 + (i // 5) * 0.55
        folha = caixa("desenho", (0.42, 0.012, 0.32), argila("desenho_papel", "#FAF7F2"), (x, 1.98, z), chanfro=0.003)
        folha.rotation_euler.y = rnd.uniform(-0.08, 0.08)
        bola("sol", argila("sol_giz", "#F2B33D"), 0.045, (x - 0.1, 1.97, z + 0.07), (1, 0.25, 1))
        caixa("casinha", (0.12, 0.008, 0.09), argila(f"giz{i}", rnd.choice(cores)), (x + 0.07, 1.971, z - 0.06), chanfro=0.002)
    for fileira, z in ((0, 2.9), (1, 2.7)):  # bandeirinhas de festa
        for i in range(26):
            x = -3.0 + i * 0.24
            b = peca("bandeirinha", argila(f"band{i % 6}", cores[(i + fileira) % 6], rug=0.9), None, cone(0.0, 0.07, 0.13, 3),
                     (x, z - 0.12 * math.sin(math.pi * i / 25) - 0.07, -(1.2 - fileira * 1.4)), rot=(math.pi, 0, 0))
            b.rotation_euler.z += rnd.uniform(-0.15, 0.15)
    for y in (0.0, 1.2):  # janelas grandes e claras à esquerda
        plano_chao("vidro", (1.0, 1.5), material("ceu", "#D6EEF7", rug=1, brilho=2.4), (-3.18, -0.6 + y, 1.75), (math.pi / 2, 0, math.pi / 2))
        for dz in (-0.78, 0.78):
            caixa("moldura", (0.08, 1.06, 0.06), argila("moldura", "#FAF7F2"), (-3.13, -0.6 + y, 1.75 + dz), chanfro=0.01)
    # frente: lousa com desenho de giz, mochilinhas, mesinhas e cadeirinhas coloridas
    caixa("lousa", (2.0, 0.04, 1.0), argila("lousa", "#2F4F46", rug=0.95), (-1.9, -3.57, 1.6), chanfro=0.02)
    giz = argila("giz", "#F4F0E8", rug=1)
    for (x0, z0, x1, z1) in ((-2.5, 1.35, -2.2, 1.75), (-2.2, 1.75, -1.9, 1.35), (-2.5, 1.35, -1.9, 1.35), (-1.6, 1.4, -1.2, 1.4)):
        mx, mz, comp = (x0 + x1) / 2, (z0 + z1) / 2, math.hypot(x1 - x0, z1 - z0)
        c = caixa("giz_traco", (comp, 0.01, 0.018), giz, (mx, -3.545, mz), chanfro=0.004)
        c.rotation_euler.y = -math.atan2(z1 - z0, x1 - x0)
    bola("giz_sol", giz, 0.1, (-1.4, -3.545, 1.82), (1, 0.08, 1))
    for i in range(4):
        caixa("mochila", (0.24, 0.14, 0.3), argila(f"mochila{i}", cores[i]), (-0.6 + i * 0.32, -3.48, 1.25), chanfro=0.06)
    for x, y in ((-2.3, -2.3), (-1.2, -2.6)):
        caixa("mesinha", (0.9, 0.6, 0.04), argila("mesinha", "#F6D58A"), (x, y, 0.55), chanfro=0.015)
        for dx in (-0.3, 0.3):
            caixa("cadeirinha", (0.3, 0.3, 0.32), argila(f"cad{dx}", "#6FA7A0" if dx < 0 else "#E9A23B"), (x + dx, y - 0.45, 0.16), chanfro=0.05)
        caixa("bandeja", (0.32, 0.24, 0.02), argila("bandeja", "#BFE0DA"), (x, y, 0.58), chanfro=0.008)
    # balcão do refeitório: caixotes de fruta e pães, bandejas empilhadas
    tampo("#D5DBDA", "#F4F0E8")
    for i in range(6):
        caixa("bandeja_pilha", (0.34, 0.26, 0.018), argila("bandeja", "#BFE0DA"), (0.9, 0.12, 0.962 + i * 0.022), chanfro=0.006)
    caixote = vazio("caixote", (-1.15, 0.05, 0.952))
    caixa("caixote_corpo", (0.46, 0.34, 0.16), argila("caixote", "#C79B66"), (0, 0, 0.08), chanfro=0.015, pai=caixote)
    for i in range(9):
        bola("laranja", argila("laranja", "#E79A3A", rug=0.55), 0.055, (-0.15 + (i % 3) * 0.15, -0.1 + (i // 3) * 0.1, 0.19), pai=caixote)
    for i in range(3):
        p = peca("pao", argila("pao", "#D9A35E", rug=0.75), None, capsula(0.04, 0.12, 14, 8), (-0.62 + i * 0.1, 1.0, 0.2), rot=(0, 0, math.pi / 2))
        p.rotation_euler.z = 0.3

    luzes = {
        "sol": area("sol", 950, "#FFE6B8", (-3.0, 0.0, 2.2), (0.3, -0.2, 0.9), 2.0, "SQUARE"),
        "preenchimento": area("preenchimento", 260, "#FFF8EE", (1.6, -2.4, 2.6), (0, -0.2, 1.2), 2.5),
        "recorte": area("recorte", 220, "#FFF0D6", (1.4, 1.7, 2.6), (-0.2, -0.4, 1.3), 1.2),
        "teto": area("teto", 260, "#FFF8EE", (0, -1.0, 3.2), (0, -1.0, 0), 3.0, "SQUARE"),
    }
    mundo("#FFF6E6", 0.35, 0.0)
    return {"luzes": luzes, "animados": [], "pose": None}


# ---------- protocolo de um órgão público ----------
def reparticao():
    """Balcão de protocolo: arquivos de aço, fichas de senha, relógio grande marcando o fim do prazo. Tensão e burocracia."""
    rnd = random.Random(3)
    sala("#C9CFD0", "#E6E9E4", "#DDE3DE", teto="#F2F4F2")
    caixa("faixa", (6.4, 0.03, 1.1), argila("faixa_rep", "#B9C7C2"), (0, 1.985, 0.55), chanfro=0.01)
    aco = argila("aco", "#AEB8B8", rug=0.45)
    for x in (-2.6, -2.0, -1.4, 1.4, 2.0, 2.6):  # arquivos de aço
        caixa("arquivo", (0.56, 0.6, 1.4), aco, (x, 1.68, 0.7), chanfro=0.015)
        for g in range(4):
            caixa("gaveta", (0.48, 0.02, 0.26), argila("gaveta", "#BCC6C6", rug=0.45), (x, 1.375, 0.22 + g * 0.33), chanfro=0.008)
            caixa("puxa", (0.12, 0.03, 0.02), argila("cromado", "#E3E7E7", rug=0.25), (x, 1.36, 0.3 + g * 0.33), chanfro=0.006)
    cores = ("#3F3D99", "#E9A23B", "#C9483F", "#6FA7A0", "#44669A")
    for z in (1.75, 2.15):  # pastas nas prateleiras de cima
        caixa("prateleira", (1.8, 0.36, 0.04), aco, (2.0, 1.8, z), chanfro=0.008)
        x = 1.2
        while x < 2.85:
            w = rnd.uniform(0.06, 0.09)
            caixa("pasta", (w, 0.28, rnd.uniform(0.26, 0.32)), argila(f"pasta{x:.1f}", rnd.choice(cores)), (x, 1.8, z + 0.17), chanfro=0.006)
            x += w + 0.012
    relogio((0.0, 1.97, 2.35), 0.3, 17, 56, aro="#1E1B3A")
    for x in (-1.1, 1.1):  # luminárias fluorescentes
        caixa("fluorescente", (0.5, 1.6, 0.04), material("fluor", "#F2F7FF", rug=1, brilho=3.5), (x, -0.6, 3.27), chanfro=0.01)
    for i in range(14):  # persiana na janela da esquerda
        caixa("persiana", (0.03, 1.6, 0.06), argila("persiana", "#E3E7E7", rug=0.5), (-3.12, -0.2, 1.1 + i * 0.1), chanfro=0.005).rotation_euler.y = 0.5
    plano_chao("vidro", (1.6, 1.5), material("ceu", "#DCE8F0", rug=1, brilho=2.0), (-3.18, -0.2, 1.75), (math.pi / 2, 0, math.pi / 2))
    # frente: cadeiras de espera, painel de senha, bebedouro
    for i in range(4):
        x = -2.7 + i * 0.55
        caixa("assento", (0.46, 0.44, 0.06), argila("cadeira_esp", "#3F3D99", rug=0.5), (x, -3.15, 0.46), chanfro=0.02)
        caixa("encosto", (0.46, 0.05, 0.4), argila("cadeira_esp", "#3F3D99", rug=0.5), (x, -3.38, 0.72), chanfro=0.02)
    caixa("trilho_cad", (2.3, 0.08, 0.05), aco, (-1.9, -3.15, 0.4), chanfro=0.01)
    caixa("painel", (0.7, 0.06, 0.32), argila("painel", "#1B2B2D", rug=0.4), (-1.9, -3.56, 2.25), chanfro=0.02)
    caixa("painel_luz", (0.56, 0.01, 0.16), material("senha", "#FF5A4A", rug=1, brilho=3), (-1.9, -3.525, 2.25), chanfro=0)
    caixa("bebedouro", (0.34, 0.34, 1.05), argila("bebedouro", "#F4F0E8", rug=0.4), (-0.45, -3.3, 0.525), chanfro=0.04)
    cilindro("galao", 0.14, 0.36, material("galao", "#BFE3F2", rug=0.15, transmissao=0.6), (-0.45, -3.3, 1.23), lados=24)
    # balcão do protocolo: carimbo, bandejas de papel, sininho, dispensador de senha
    tampo("#8FA3A6", "#DDE3E1")
    papel = argila("papel", "#FAF7F2", rug=0.9)
    for k in range(2):
        caixa("bandeja_doc", (0.36, 0.46, 0.05), argila("bandeja_doc", "#1E1B3A", rug=0.5), (-1.15, 0.1, 0.977 + k * 0.08), chanfro=0.008)
        for i in range(4):
            caixa("folha", (0.3, 0.4, 0.006), papel, (-1.15, 0.1, 0.99 + k * 0.08 + i * 0.008), chanfro=0.002)
    carimbo = vazio("carimbo_mesa", (-0.62, -0.12, 0.952))
    cilindro("carimbo_base", 0.05, 0.04, argila("carimbo", "#C9483F"), (0, 0, 0.02), lados=20, pai=carimbo)
    cilindro("carimbo_cabo", 0.022, 0.1, argila("cabo", "#1E1B3A"), (0, 0, 0.09), lados=16, pai=carimbo)
    sino = vazio("sino", (0.85, -0.18, 0.952))
    cilindro("sino_base", 0.06, 0.015, argila("sino_base", "#1E1B3A"), (0, 0, 0.008), lados=24, pai=sino)
    bola("sino_cupula", argila("sino", "#C9A66B", rug=0.3), 0.05, (0, 0, 0.03), (1, 1, 0.8), pai=sino)
    caixa("senha_disp", (0.16, 0.12, 0.26), argila("senha_disp", "#C9483F"), (1.2, 0.15, 1.08), chanfro=0.03)

    luzes = {
        "fluor_e": area("fluor_e", 320, "#EEF4FF", (-1.1, -0.6, 3.2), (-1.1, -0.6, 0), 1.4, "RECTANGLE"),
        "fluor_d": area("fluor_d", 320, "#EEF4FF", (1.1, -0.6, 3.2), (1.1, -0.6, 0), 1.4, "RECTANGLE"),
        "janela": area("janela", 260, "#DCE8F5", (-3.0, -0.2, 1.8), (0.3, 0.0, 1.0), 1.5, "SQUARE"),
        "recorte": area("recorte", 160, "#E8F1F8", (1.4, 1.7, 2.6), (-0.2, -0.4, 1.3), 1.2),
    }
    for nome in ("fluor_e", "fluor_d"):
        luzes[nome].data.size_y = 0.5
    mundo("#E8EEF2", 0.3, -0.05)
    return {"luzes": luzes, "animados": [], "pose": None}


CENARIOS = {"mercearia": mercearia, "casa_noite": casa_noite, "escola": escola, "reparticao": reparticao}
