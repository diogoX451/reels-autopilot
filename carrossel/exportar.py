#!/usr/bin/env python3
"""Exporta um carrossel em PNG 4:5 (2160×2700) com o Chrome headless.

  python3 carrossel/exportar.py carrosseis/<tema>/v1/conteudo.json   ->  carrosseis/<tema>/v1/exportados/slide-NN.png

Depois abra cada PNG e confira acentos, cortes e contraste. CHROME_BIN troca o navegador (padrão: google-chrome).
"""
import functools, http.server, json, os, shutil, subprocess, sys, threading, urllib.parse
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def main(arg):
    post = (RAIZ / arg).resolve()
    if not post.is_relative_to(RAIZ) or not post.is_file():
        sys.exit(f"conteudo.json não encontrado dentro do projeto: {arg}")
    slides = json.loads(post.read_text(encoding="utf-8")).get("slides", [])
    if not 2 <= len(slides) <= 10 or not all(s.get("chamada") and s.get("titulo") for s in slides):
        sys.exit("De 2 a 10 slides, cada um com chamada e titulo.")
    chrome = os.environ.get("CHROME_BIN", "google-chrome")
    if not shutil.which(chrome):
        sys.exit(f"Chrome não encontrado: {chrome}. Instale ou defina CHROME_BIN.")
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(
        type("Quieto", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=str(RAIZ)))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    saida = post.parent / "exportados"
    saida.mkdir(exist_ok=True)
    for velho in saida.glob("slide-*.png"):
        velho.unlink()  # slides a menos não sobram de uma exportação anterior
    try:
        for i in range(1, len(slides) + 1):
            png = saida / f"slide-{i:02}.png"
            url = f"http://127.0.0.1:{servidor.server_port}/carrossel/slide.html?" + urllib.parse.urlencode(
                {"post": str(post.relative_to(RAIZ)), "slide": i})
            r = subprocess.run([chrome, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-sandbox", "--force-device-scale-factor=2",
                                "--window-size=1080,1350", "--virtual-time-budget=4000", f"--screenshot={png}", url],
                               capture_output=True, text=True)
            if r.returncode or not png.is_file():
                sys.exit(f"Falha no slide {i}: {r.stderr[-600:]}")
            print(png.relative_to(RAIZ))
    finally:
        servidor.shutdown()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__))
