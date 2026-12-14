"""Folha do rosto das personagens: todas as emoções, formas de boca e a piscada, de perto, numa imagem só (~1 min).
Ajuste blender/rosto.json, rode de novo e compare.

Uso: python3 scripts/rosto_folha.py [lia] [beto] [--cenario casa_noite]  ->  out/rosto-folha.png
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

VIDEO = Path(__file__).resolve().parents[1]
LADO, COLUNAS = 300, 9


def main(args):
    rosto = json.loads((VIDEO / "blender/rosto.json").read_text(encoding="utf-8"))
    quem = [a for a in args if a in rosto["personagens"]] or ["lia", "beto"]
    cenario = args[args.index("--cenario") + 1] if "--cenario" in args else "mercearia"
    rotulos = list(rosto["emocoes"]) + [f"{k} · {v['som']}" for k, v in rosto["visemas"].items()] + ["piscada"]
    n = len(quem) * len(rotulos)
    plano = Path(tempfile.mkdtemp()) / "rosto-folha.json"
    plano.write_text(json.dumps({"id": "rosto-folha", "modelo": "rosto", "formato": "1:1", "motor": "eevee",
                                 "cenario": cenario, "dados": {"quem": quem}}))
    subprocess.run(["blender", "-b", "-P", str(VIDEO / "blender/render3d.py"), "--", str(plano), "--rascunho",
                    "--quadros", ",".join(str(i) for i in range(1, n + 1))], check=True, cwd=VIDEO, stdout=subprocess.DEVNULL)
    pasta = VIDEO / "public/blender/rosto-folha/conferir"
    linhas = -(-len(rotulos) // COLUNAS)
    folha = Image.new("RGB", (COLUNAS * LADO, len(quem) * linhas * LADO), "white")
    fonte = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf", 22)
    for i in range(n):
        q, k = divmod(i, len(rotulos))
        img = Image.open(pasta / f"{i + 1:04d}.jpg").resize((LADO, LADO))
        d = ImageDraw.Draw(img)
        d.rectangle((0, 0, LADO, 34), fill=(63, 61, 153))
        d.text((10, 4), f"{quem[q]} · {rotulos[k]}", font=fonte, fill="white")
        folha.paste(img, ((k % COLUNAS) * LADO, (q * linhas + k // COLUNAS) * LADO))
    saida = VIDEO / "out/rosto-folha.png"
    folha.save(saida)
    print(saida)


if __name__ == "__main__":
    main(sys.argv[1:])
