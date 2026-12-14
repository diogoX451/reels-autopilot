"""Render 3D: renderiza um plano (JSON) no Blender, na GPU, e grava as âncoras dos textos para o Remotion.

Uso (na raiz do projeto):
  blender -b -P blender/render3d.py -- blender/planos/<id>.json [--rascunho] [--motor eevee] [--quadros 1,200,400]
  --quadros renderiza só esses quadros (para conferir), em public/blender/<id>/conferir/.

Saída em public/blender/<id>/: quadros 0001.jpg…, ancoras.json (plano + posição de cada texto por quadro),
cena.blend (abra no Blender com o addon MCP para ajustar) e previa.mp4.
Texto nunca é renderizado no 3D: o Remotion desenha títulos e rótulos com as fontes da marca sobre os quadros.
Cores: a paleta abaixo é o padrão; "cores" em marca.json troca qualquer uma pelo nome.
Modelos ficam em blender/modelos/<nome>.py e expõem montar(plano) -> Modelo.
"""
import importlib
import json
import math
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

AQUI = Path(__file__).resolve().parent
VIDEO = AQUI.parent
sys.path.insert(0, str(AQUI))

COR = {
    "primaria": "#3F3D99", "tinta": "#1E1B3A", "texto": "#5E5A7A", "pastel": "#F1F0FA", "claro": "#DEDCF3",
    "marfim": "#FAF7F2", "bege": "#EFE6D6", "acento": "#FF8F6B", "alerta": "#C93B3B", "branco": "#FFFFFF",
    "noite": "#17153A", "linha": "#BDB9E3",
}
if (VIDEO / "marca.json").is_file():
    COR.update(json.loads((VIDEO / "marca.json").read_text(encoding="utf-8")).get("cores", {}))
FORMATOS = {"9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080), "16:9": (1920, 1080)}
FPS = 30


def rgb(hexa: str):
    """Hex sRGB da marca -> RGBA linear, que é o que o Blender espera nos materiais."""
    h = COR.get(hexa, hexa).lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


# ---------- curvas de tempo (t em segundos) ----------
def lim(k): return min(1.0, max(0.0, k))
def suave(k): k = lim(k); return k * k * (3 - 2 * k)
def saida(k): k = lim(k); return 1 - (1 - k) ** 3
def mola(k):
    """Ease-out com leve passada do ponto (overshoot ~10%), para objetos que 'chegam'."""
    k = lim(k); c = 1.70158
    return 1 + (c + 1) * (k - 1) ** 3 + c * (k - 1) ** 2
def entre(t, a, b, f=suave): return f((t - a) / (b - a)) if b > a else float(t >= a)
def mistura(a, b, k): return tuple(x + (y - x) * k for x, y in zip(a, b))


# ---------- geometria e materiais ----------
def material(nome, cor, rug=0.6, brilho=0.0, transmissao=0.0, metal=0.0, especular=0.35):
    """Material Principled; o padrão é argila fosca, como os objetos 3d-v2."""
    m = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    if m.node_tree is None:  # Blender < 5 cria materiais sem nós
        m.use_nodes = True
    nos = m.node_tree.nodes
    b = next((n for n in nos if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        b = nos.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nos if n.type == "OUTPUT_MATERIAL"), None) or nos.new("ShaderNodeOutputMaterial")
        m.node_tree.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Base Color"].default_value = rgb(cor)
    b.inputs["Roughness"].default_value = rug
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = especular
    b.inputs["Transmission Weight"].default_value = transmissao
    if brilho:
        b.inputs["Emission Color"].default_value = rgb(cor)
        b.inputs["Emission Strength"].default_value = brilho
    m.diffuse_color = rgb(cor)
    return m


def ligar(obj, pai=None):
    bpy.context.scene.collection.objects.link(obj)
    if pai:
        obj.parent = pai
    return obj


def caixa(nome, dims, mat, local=(0, 0, 0), chanfro=0.04, base=False, pai=None):
    """Caixa arredondada. base=True põe a origem na face de baixo (para crescer em escala Z)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * dims[0], v.co.y * dims[1], v.co.z * dims[2] + (dims[2] / 2 if base else 0)))
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me); bm.free()
    obj = ligar(bpy.data.objects.new(nome, me), pai)
    obj.location = local
    obj.data.materials.append(mat)
    if chanfro:
        mod = obj.modifiers.new("chanfro", "BEVEL")
        mod.width = min(chanfro, min(dims) * 0.45)
        mod.segments = 4
        mod.harden_normals = True
    obj.data.shade_smooth()
    return obj


def cilindro(nome, raio, altura, mat, local=(0, 0, 0), lados=48, pai=None, chanfro=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=lados, radius1=raio, radius2=raio, depth=altura)
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me); bm.free()
    obj = ligar(bpy.data.objects.new(nome, me), pai)
    obj.location = local
    obj.data.materials.append(mat)
    if chanfro:
        mod = obj.modifiers.new("chanfro", "BEVEL")
        mod.width = chanfro; mod.segments = 3; mod.harden_normals = True
    obj.data.shade_smooth()
    return obj


def toro(nome, raio, espessura, mat, local=(0, 0, 0), pai=None):
    bm = bmesh.new()
    seg, sub = 64, 20
    grade = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        anel = []
        for j in range(sub):
            b = 2 * math.pi * j / sub
            r = raio + espessura * math.cos(b)
            anel.append(bm.verts.new((r * math.cos(a), r * math.sin(a), espessura * math.sin(b))))
        grade.append(anel)
    for i in range(seg):
        for j in range(sub):
            bm.faces.new((grade[i][j], grade[(i + 1) % seg][j], grade[(i + 1) % seg][(j + 1) % sub], grade[i][(j + 1) % sub]))
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me); bm.free()
    obj = ligar(bpy.data.objects.new(nome, me), pai)
    obj.location = local
    obj.data.materials.append(mat)
    obj.data.shade_smooth()
    return obj


def vazio(nome, local=(0, 0, 0), pai=None):
    obj = ligar(bpy.data.objects.new(nome, None), pai)
    obj.location = local
    return obj


def ciclorama(cor, raio=5.0, largura=80.0, parede_y=10.0, altura=40.0):
    """Fundo infinito de estúdio: chão que vira parede numa curva, sem horizonte no quadro."""
    perfil = [(-40.0, 0.0), (parede_y - raio, 0.0)]
    perfil += [(parede_y - raio + raio * math.cos(a), raio + raio * math.sin(a))
               for a in (-math.pi / 2 + math.pi / 2 * i / 16 for i in range(1, 17))]
    perfil += [(parede_y, altura)]
    vs = [(x, y, z) for x in (-largura / 2, largura / 2) for (y, z) in perfil]
    n = len(perfil)
    faces = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    me = bpy.data.meshes.new("ciclorama")
    me.from_pydata(vs, [], faces)
    obj = ligar(bpy.data.objects.new("ciclorama", me))
    obj.data.materials.append(material("fundo", cor, rug=0.9, especular=0.1))
    obj.data.shade_smooth()
    return obj


def mirar(obj, alvo):
    obj.rotation_euler = (Vector(alvo) - obj.location).to_track_quat("-Z", "Y").to_euler()


def luz(nome, energia, cor, local, alvo=(0, 0, 0.8), tamanho=2.0, tipo="AREA"):
    d = bpy.data.lights.new(nome, tipo)
    d.energy = energia
    d.color = rgb(cor)[:3]
    if tipo == "AREA":
        d.shape = "DISK"; d.size = tamanho
    obj = ligar(bpy.data.objects.new(nome, d))
    obj.location = local
    mirar(obj, alvo)
    return obj


def estudio(fundo: str, alvo):
    """Luz e fundo da marca. claro: marfim, luz de dia suave. escuro: primária-noite com recorte pastel."""
    w = bpy.data.worlds.new("mundo")
    bpy.context.scene.world = w
    if fundo == "escuro":
        ciclorama(COR["noite"])
        luz("principal", 500, "#FFF4E6", (-3.5, -4.0, 5.5), alvo, 3.0)
        luz("recorte", 900, COR["claro"], (3.0, 3.5, 3.5), alvo, 1.5)
        luz("recorte2", 300, COR["primaria"], (-3.5, 3.0, 2.0), alvo, 2.0)
        cor, forca = COR["noite"], 0.15
    else:
        ciclorama(COR["marfim"])
        luz("principal", 700, "#FFF8EE", (-3.5, -4.5, 6.0), alvo, 4.0)
        luz("preenchimento", 180, COR["claro"], (4.5, -3.5, 2.5), alvo, 3.0)
        luz("recorte", 350, "#FFFFFF", (2.0, 4.5, 4.5), alvo, 2.0)
        cor, forca = COR["marfim"], 0.6
    bpy.context.scene.view_settings.exposure = 0.0 if fundo == "escuro" else 0.7  # AgX acinzenta o marfim sem isso
    # Cor do mundo vira luz ambiente fraca.
    w.color = rgb(cor)[:3]
    if w.node_tree is None:
        w.use_nodes = True
    bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None) if w.node_tree else None
    if bg:
        bg.inputs["Color"].default_value = rgb(cor)
        bg.inputs["Strength"].default_value = forca


# ---------- plano ----------
@dataclass
class Ancora:
    texto: str
    ponto: Callable[[], Vector]  # posição no mundo no quadro atual
    estilo: str = "callout"      # callout | valor | rotulo
    ini: float = 0.0             # segundo em que o texto aparece
    fim: float | None = None


@dataclass
class Modelo:
    animados: list               # objetos com transformações animadas
    pose: Callable[[float], None]  # aplica o estado no segundo t
    ancoras: list = field(default_factory=list)
    alvo: tuple | None = None    # padrão: centro do objeto na pose final
    # azimute [ini, fim] em graus, elevacao, lente, subida, deslocar [x, y], ocupa [largura, altura], distancia [ini, fim]
    # ocupa: fração do quadro que o objeto (pose final) preenche; distancia: multiplica a distância que cumpre ocupa
    # (1.15 -> 1.0 = aproximação lenta)
    # deslocar: lens shift em fração do lado maior do quadro; x>0 empurra o objeto para a esquerda, y>0 para baixo
    camera: dict = field(default_factory=dict)
    fundo: str = "claro"         # claro | escuro | cena (o modelo monta luz e cenário)
    camera_fn: Callable | None = None  # (cam, t): o modelo dirige a câmera (planos e cortes); dispensa o enquadramento
    extras: list = field(default_factory=list)  # (datablock, caminho): outras propriedades animadas (energia de luz…)


def caixa_cena():
    cantos = [o.matrix_world @ Vector(c) for o in bpy.context.scene.objects if o.type == "MESH" for c in o.bound_box]
    return (Vector(min(c[i] for c in cantos) for i in range(3)), Vector(max(c[i] for c in cantos) for i in range(3)))


def enquadrar(lo, hi, cfg, larg, alt):
    """Distância em que a caixa do objeto ocupa cfg["ocupa"] do quadro, olhando os dois campos de visão."""
    sensor = 36.0  # sensor_fit AUTO: os 36 mm valem para o lado maior do quadro
    tan_h = sensor * min(1, larg / alt) / 2 / cfg["lente"]
    tan_v = sensor * min(1, alt / larg) / 2 / cfg["lente"]
    raio = max(hi.x - lo.x, hi.y - lo.y) / 2  # vale para qualquer azimute
    meia_altura = (hi.z - lo.z) / 2
    return max(raio / (tan_h * cfg["ocupa"][0]), meia_altura / (tan_v * cfg["ocupa"][1])) + raio


def camera_em(cam, cfg, alvo, t, dur):
    k = entre(t, 0, dur)
    az = math.radians(cfg["azimute"][0] + (cfg["azimute"][1] - cfg["azimute"][0]) * k)
    el = math.radians(cfg["elevacao"])
    d = cfg["distancia"][0] + (cfg["distancia"][1] - cfg["distancia"][0]) * k
    a = Vector(alvo) + Vector((0, 0, cfg.get("subida", 0) * k))
    cam.location = a + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * d
    mirar(cam, a)


def gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for tipo in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = tipo
        except TypeError:
            continue
        prefs.refresh_devices()
        achadas = [d for d in prefs.devices if d.type == tipo]
        if achadas:
            for d in prefs.devices:
                d.use = d.type == tipo
            bpy.context.scene.cycles.device = "GPU"
            return f"{tipo} {achadas[0].name}"
    raise SystemExit("Nenhuma GPU NVIDIA para o Cycles. Confira nvidia-smi; o render na CPU seria lento demais.")


def configurar(plano, saida: Path, rascunho: bool, motor: str):
    c = bpy.context.scene
    c.render.fps = FPS
    c.frame_start, c.frame_end = 1, round(plano.get("segundos", 6) * FPS)
    c.render.resolution_x, c.render.resolution_y = FORMATOS[plano.get("formato", "9:16")]
    c.render.resolution_percentage = 50 if rascunho else 100
    c.view_settings.view_transform = "AgX"
    c.view_settings.look = "AgX - Medium High Contrast"
    c.render.image_settings.file_format = "JPEG"
    c.render.image_settings.quality = 95
    c.render.filepath = str(saida / "####")
    if motor == "eevee":
        c.render.engine = "BLENDER_EEVEE"
        c.eevee.taa_render_samples = plano.get("amostras_eevee", 64)
        c.eevee.use_raytracing = True
        c.view_settings.exposure += plano.get("exposicao_eevee", 0.3)  # o EEVEE rebate menos luz que o Cycles
        return f"EEVEE, {c.eevee.taa_render_samples} amostras"
    c.render.engine = "CYCLES"
    disp = gpu()
    c.cycles.samples = 24 if rascunho else plano.get("amostras", 128)
    c.cycles.use_adaptive_sampling = True
    if plano.get("rapido", True):  # argila fosca não precisa de 12 rebatidas nem de cáusticas; medido em 08/12/2026
        cy = c.cycles
        cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 6, 3, 2, 4, 4
        cy.caustics_reflective = cy.caustics_refractive = False
        cy.adaptive_threshold = 0.03
    c.cycles.use_denoising = True
    c.cycles.denoiser = "OPENIMAGEDENOISE"
    c.cycles.denoising_use_gpu = True
    c.render.use_persistent_data = True  # reaproveita a BVH entre quadros
    c.render.use_motion_blur = not rascunho
    c.render.motion_blur_shutter = 0.4
    return f"Cycles {disp}, {c.cycles.samples} amostras"


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        raise SystemExit(__doc__)
    caminho = Path(args[0]).resolve()
    rascunho = "--rascunho" in args
    quadros = [int(q) for q in args[args.index("--quadros") + 1].split(",")] if "--quadros" in args else []
    plano = json.loads(caminho.read_text(encoding="utf-8"))
    motor = args[args.index("--motor") + 1] if "--motor" in args else plano.get("motor", "cycles")
    pid = plano.get("id", caminho.stem)
    saida = VIDEO / "public" / "blender" / pid
    if quadros:
        saida = saida / "conferir"
    if saida.exists():
        shutil.rmtree(saida)  # cada render substitui o anterior do mesmo id; mude o id para preservar
    saida.mkdir(parents=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    modelo: Modelo = importlib.import_module(f"modelos.{plano['modelo']}").montar(plano)
    fundo = plano.get("fundo", modelo.fundo)
    cfg = {**{"azimute": [-25, -10], "elevacao": 22, "distancia": [1.12, 1.0], "lente": 50, "ocupa": [0.8, 0.5]},
           **modelo.camera, **plano.get("camera", {})}
    larg, alt = FORMATOS[plano.get("formato", "9:16")]
    modelo.pose(plano.get("segundos", 6))
    bpy.context.view_layer.update()
    if not modelo.camera_fn:
        lo, hi = caixa_cena()
        alvo = modelo.alvo or tuple((lo + hi) / 2)
        base = enquadrar(lo, hi, cfg, larg, alt)
        cfg["distancia"] = [base * x for x in cfg["distancia"]]
    if fundo != "cena":
        estudio(fundo, alvo)
    cam = ligar(bpy.data.objects.new("camera", bpy.data.cameras.new("camera")))
    cam.data.lens = cfg["lente"]
    cam.data.shift_x, cam.data.shift_y = cfg.get("deslocar", (0, 0))
    bpy.context.scene.camera = cam
    info = configurar(plano, saida, rascunho, motor)
    if modelo.camera_fn:
        bpy.context.scene.render.motion_blur_position = "START"  # com a câmera em degrau, o borrão não mistura planos no corte

    c = bpy.context.scene
    dur = (c.frame_end - c.frame_start + 1) / FPS
    pontos = [[] for _ in modelo.ancoras]
    for f in range(c.frame_start, c.frame_end + 1):
        t = (f - 1) / FPS
        modelo.pose(t)
        if modelo.camera_fn:
            modelo.camera_fn(cam, t)
        else:
            camera_em(cam, cfg, alvo, t, dur)
        for o in modelo.animados:
            for prop in ("location", "rotation_euler", "scale"):
                o.keyframe_insert(prop, frame=f)
        edicao = bpy.context.preferences.edit
        if modelo.camera_fn:
            edicao.keyframe_new_interpolation_type = "CONSTANT"  # corte seco entre planos
        for prop in ("location", "rotation_euler", "scale"):
            cam.keyframe_insert(prop, frame=f)
        cam.data.keyframe_insert("lens", frame=f)
        if modelo.camera_fn:
            cam.data.keyframe_insert("dof.focus_distance", frame=f)
            cam.data.keyframe_insert("dof.aperture_fstop", frame=f)
        edicao.keyframe_new_interpolation_type = "BEZIER"
        for dado, caminho in modelo.extras:
            dado.keyframe_insert(caminho, frame=f)
        bpy.context.view_layer.update()
        for i, a in enumerate(modelo.ancoras):
            p = world_to_camera_view(c, cam, a.ponto())
            pontos[i].append([round(p.x * larg, 1), round((1 - p.y) * alt, 1)])

    (saida / "ancoras.json").write_text(json.dumps({
        "id": pid, "fps": FPS, "largura": larg, "altura": alt, "quadros": c.frame_end,
        "fundo": fundo, "rascunho": rascunho, "plano": plano,
        "ancoras": [{"texto": a.texto, "estilo": a.estilo, "ini": a.ini, "fim": a.fim, "pontos": pontos[i]}
                    for i, a in enumerate(modelo.ancoras)],
    }, ensure_ascii=False), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(saida / "cena.blend"))
    if quadros:
        for q in quadros:
            c.frame_set(q)
            c.render.filepath = str(saida / f"{q:04d}.jpg")
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            print(f"[render3d] quadro {q}: {time.time() - t0:.1f}s ({info})", flush=True)
        print(f"[render3d] {len(quadros)} quadros para conferir -> {saida}", flush=True)
        return

    print(f"[render3d] {pid}: {c.frame_end} quadros, {info}", flush=True)
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    print(f"[render3d] render em {time.time() - t0:.0f}s -> {saida}", flush=True)
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", str(saida / "%04d.jpg"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(saida / "previa.mp4")], check=False)


if __name__ == "__main__":
    main()
