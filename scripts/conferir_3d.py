"""Conferência de um Reel 3D (padrões da skill blender-video-layers).

1. Zonas: lê public/blender/<id>/ancoras.json e avisa quando uma linha de legenda cai atrás do título, da etiqueta/legenda
   ou fora do quadro, com os segundos em que isso acontece.
2. Mosaico: junta quadros num JPG para olhar de uma vez — do vídeo final (--video + --tempos) ou dos quadros de
   conferência do Blender (public/blender/<id>/conferir/*.jpg).

Uso:
  python3 scripts/conferir_3d.py exemplo-v1
  python3 scripts/conferir_3d.py exemplo-v1 --video out/exemplo-v1.mp4 --tempos 0.3,9.6,16.3,25.2
  python3 scripts/conferir_3d.py --teste
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

VIDEO = Path(__file__).resolve().parent.parent
# Zonas do ReelBlender em 1080×1920 (px). Título: cartão em top 264 até ~434; etiqueta de quem fala em 1090, legenda de 1160 a ~1400.
TITULO_FIM, LEGENDA_INI, DIREITA = 440, 1080, 1080 - 150


def caixa_do_texto(estilo, x, y):
    """Faixa vertical (topo, base) e x máximo que o texto ocupa, como o Rotulo do PlanoBlender desenha."""
    if estilo == "valor":    # acima do ponto, centrado
        return y - 60, y, x + 160
    if estilo == "rotulo":   # abaixo do ponto, centrado
        return y, y + 36, x + 140
    return y - 48, y + 48, x  # callout: duas linhas centradas no ponto; a coluna de texto é fixa e já fica na zona segura


def problema(estilo, x, y, largura=1080, altura=1920):
    topo, base, xmax = caixa_do_texto(estilo, x, y)
    if not (0 <= x <= largura and 0 <= y <= altura):
        return "fora do quadro"
    if topo < TITULO_FIM:
        return "atrás do título"
    if base > LEGENDA_INI:
        return "atrás da legenda"
    if xmax > DIREITA:
        return "na faixa direita (botões do Instagram)"
    return None


def zonas(dados):
    fps, avisos = dados["fps"], []
    for a in dados["ancoras"]:
        ultimo = min(round(a["fim"] * fps) if a.get("fim") is not None else len(a["pontos"]), len(a["pontos"]))
        atual, desde = None, None
        for q in range(round(a["ini"] * fps), ultimo + 1):
            p = problema(a["estilo"], *a["pontos"][q]) if q < ultimo else None
            if p != atual:
                if atual:
                    avisos.append(f'"{a["texto"]}" ({a["estilo"]}) {desde / fps:.2f}–{q / fps:.2f} s: {atual}')
                atual, desde = p, q
    return avisos


def mosaico(imagens, saida, largura=300):
    from PIL import Image
    abertas = [Image.open(i) for i in imagens]
    alt = round(largura * abertas[0].height / abertas[0].width)
    por_linha = min(len(abertas), 6)
    m = Image.new("RGB", (largura * por_linha, alt * -(-len(abertas) // por_linha)), "white")
    for n, im in enumerate(abertas):
        m.paste(im.resize((largura, alt)), ((n % por_linha) * largura, (n // por_linha) * alt))
    saida.parent.mkdir(parents=True, exist_ok=True)
    m.save(saida, quality=85)
    return saida


def teste():
    assert problema("callout", 500, 900) is None
    assert problema("valor", 350, 470) == "atrás do título"
    assert problema("callout", 600, 1100) == "atrás da legenda"
    assert problema("valor", 900, 700) == "na faixa direita (botões do Instagram)"
    assert problema("rotulo", -10, 700) == "fora do quadro"
    d = {"fps": 10, "ancoras": [{"texto": "X", "estilo": "callout", "ini": 0.0, "fim": 0.8,
                                 "pontos": [[500, 900]] * 2 + [[500, 1100]] * 3 + [[500, 900]] * 5}]}
    assert zonas(d) == ['"X" (callout) 0.20–0.50 s: atrás da legenda'], zonas(d)
    print("ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("id", nargs="?")
    ap.add_argument("--video", help="vídeo final para tirar os quadros do mosaico")
    ap.add_argument("--tempos", help="segundos separados por vírgula (com --video)")
    ap.add_argument("--saida", help="JPG do mosaico (padrão out/conferir/<id>.jpg)")
    ap.add_argument("--teste", action="store_true")
    a = ap.parse_args()
    if a.teste:
        return teste()
    if not a.id:
        ap.error("informe o id do plano")
    pasta = VIDEO / "public" / "blender" / a.id
    arq = pasta / "ancoras.json" if (pasta / "ancoras.json").exists() else pasta / "conferir" / "ancoras.json"
    avisos = zonas(json.loads(arq.read_text(encoding="utf-8"))) if arq.exists() else []
    print("\n".join(avisos) if avisos else ("zonas ok" if arq.exists() else f"sem ancoras.json em {pasta}"))
    if a.video:
        tmp = Path(tempfile.mkdtemp(prefix="conferir-"))
        imagens = []
        for n, t in enumerate((a.tempos or "1").split(",")):
            q = tmp / f"{n:02d}.jpg"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", t, "-i", a.video, "-frames:v", "1", str(q)], check=True)
            imagens.append(q)
    else:
        imagens = sorted((pasta / "conferir").glob("*.jpg"))
    if imagens:
        print(f"mosaico: {mosaico(imagens, Path(a.saida) if a.saida else VIDEO / 'out' / 'conferir' / f'{a.id}.jpg')}")
    return 1 if avisos else 0


if __name__ == "__main__":
    sys.exit(main())
