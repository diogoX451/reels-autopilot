#!/usr/bin/env python3
"""Confere se a máquina e as chaves estão prontas. Não imprime segredo nenhum.

  python3 scripts/checar.py          programas, .env e marca.json
  python3 scripts/checar.py --rede   também testa as chaves no Instagram e no Deepgram (só leitura)
"""
import json, os, shutil, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PROGRAMAS = {  # nome: (obrigatório?, para quê)
    "python3": (True, "scripts"), "node": (True, "Remotion"), "npx": (True, "Remotion"), "ffmpeg": (True, "QA e áudio"),
    "blender": (True, "render 3D (testado no Blender 5.2)"), "cloudflared": (True, "URL temporária para a Meta baixar o vídeo"),
    "claude": (True, "agente da pauta automática (Claude Code)"),
    os.environ.get("CHROME_BIN", "google-chrome"): (False, "exportar carrossel"),
    os.environ.get("RHUBARB", "rhubarb"): (False, "boca sincronizada com a fala"),
}


def env(nome):
    if os.environ.get(nome):
        return os.environ[nome]
    arq = RAIZ / ".env"
    for linha in arq.read_text().splitlines() if arq.is_file() else []:
        if linha.startswith(nome + "="):
            return linha.split("=", 1)[1].strip().strip("\"'")
    return ""


def pegar(url, cabecalhos=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=cabecalhos or {}), timeout=30) as r:
            return json.load(r), None
    except urllib.error.HTTPError as e:
        return None, f"{e.code}: {e.read().decode(errors='replace')[:160]}"
    except OSError as e:
        return None, str(e)


def main():
    falhas = 0
    print("Programas")
    for nome, (obrigatorio, uso) in PROGRAMAS.items():
        ok = shutil.which(nome) or Path(nome).is_file()
        falhas += not ok and obrigatorio
        print(f"  {'ok' if ok else ('FALTA' if obrigatorio else 'opcional, falta')}  {nome}: {uso}")
    try:
        import PIL  # noqa: F401
        print("  ok  Pillow (python3 -m pip install pillow)")
    except ImportError:
        falhas += 1
        print("  FALTA  Pillow: python3 -m pip install pillow")
    ok = (RAIZ / "node_modules" / "remotion").is_dir()
    falhas += not ok
    print(f"  {'ok' if ok else 'FALTA'}  node_modules: npm install")
    ok = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True,
                        env={**os.environ, "NODE_PATH": subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()}).returncode == 0
    print(f"  {'ok' if ok else 'opcional, falta'}  playwright global (motor viral sem token: npm i -g playwright && npx playwright install chromium)")

    print("\nChaves (.env ou ambiente) — passo a passo em docs/CHAVES.md")
    tok, dg = env("IG_ACCESS_TOKEN"), env("DEEPGRAM_KEY")
    for nome, valor in (("IG_ACCESS_TOKEN", tok), ("DEEPGRAM_KEY", dg)):
        falhas += not valor
        print(f"  {'ok' if valor else 'FALTA'}  {nome}")
    if tok and not tok.startswith("IGA") and not env("IG_USER_ID"):
        falhas += 1
        print("  FALTA  IG_USER_ID: token do Facebook Login (EAA...) precisa dele; com o Instagram Login (IGA...) não")

    marca = json.loads((RAIZ / "marca.json").read_text(encoding="utf-8"))
    print("\nmarca.json")
    pendente = [k for k in ("nome", "produto", "referencias") if "Minha Marca" in str(marca.get(k)) or "descreva aqui" in str(marca.get(k))
                or "perfil_do_nicho" in str(marca.get(k))]
    print("  " + (f"edite: {', '.join(pendente)}" if pendente else "ok"))
    if not (RAIZ / "public" / marca.get("logo", "-")).is_file():
        falhas += 1
        print(f"  FALTA  logo em public/{marca.get('logo')}")

    if "--rede" in sys.argv:
        print("\nTeste das chaves (só leitura)")
        if tok:
            base = "https://graph.instagram.com/v27.0/me" if tok.startswith("IGA") else f"https://graph.facebook.com/v27.0/{env('IG_USER_ID')}"
            r, erro = pegar(f"{base}?fields=username&access_token={tok}")
            falhas += bool(erro)
            print(f"  {'ok  Instagram: @' + r.get('username', '?') if r else 'ERRO  Instagram ' + erro}")
        if dg:
            r, erro = pegar("https://api.deepgram.com/v1/projects", {"Authorization": f"Token {dg}"})
            falhas += bool(erro)
            print(f"  {'ok  Deepgram: ' + str(len(r.get('projects', []))) + ' projeto(s)' if r else 'ERRO  Deepgram ' + erro}")
    print(f"\n{'Tudo pronto.' if not falhas else f'{falhas} pendência(s) acima.'}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
