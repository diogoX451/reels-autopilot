#!/usr/bin/env python3
"""Publica no Instagram pela API oficial (Instagram Login; Facebook Login também funciona).

  python3 scripts/publicar_instagram.py reel out/video.mp4 out/legenda.txt   (ou URL https do vídeo)
  python3 scripts/publicar_instagram.py imagens out/legenda.txt URL1 [URL2 ...]
  python3 scripts/publicar_instagram.py carrossel carrosseis/<tema>/vN   (slides de exportados/, legenda do conteudo.json)

  python3 scripts/publicar_instagram.py fila     (publica o próximo item aprovado de fila.json)

Sem --publicar só confere e mostra o que faria. Com --publicar, publica de verdade.
Uma URL = post único; duas ou mais = carrossel. As imagens precisam estar em URL pública
(a Meta baixa o arquivo); o vídeo sobe direto do disco.

Credenciais: IG_ACCESS_TOKEN (e IG_USER_ID no Facebook Login), do ambiente ou do .env na raiz. Veja docs/CHAVES.md.
  python3 scripts/publicar_instagram.py token   (renova o token de 60 dias; a pauta diária chama)
"""
import contextlib, functools, http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, time
import urllib.error, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path

API = "https://graph.facebook.com/v27.0"
VIDEO = Path(__file__).resolve().parents[1]
FILA = VIDEO / "fila.json"
ENV = VIDEO / ".env"


def credencial(nome):
    if os.environ.get(nome):
        return os.environ[nome]
    if ENV.exists():
        for linha in ENV.read_text().splitlines():
            if linha.startswith(nome + "="):
                return linha.split("=", 1)[1].strip().strip("\"'")
    sys.exit(f"Falta {nome} (ambiente ou {ENV}).")


def chamar(url, params=None, corpo=None, cabecalhos=None, metodo="POST"):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=corpo, headers=cabecalhos or {}, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Erro {e.code} da Meta: {e.read().decode(errors='replace')}")


def esperar(api, container, token):
    # A Meta recomenda consultar por até 5 minutos.
    for _ in range(30):
        s = chamar(f"{api}/{container}", {"fields": "status_code,status", "access_token": token}, metodo="GET")
        if s["status_code"] == "FINISHED":
            return
        if s["status_code"] != "IN_PROGRESS":
            sys.exit(f"Container {container} falhou: {s}")
        time.sleep(10)
    sys.exit(f"Container {container} não ficou pronto em 5 minutos.")


@contextlib.contextmanager
def url_temporaria(*arquivos):
    """Endereços públicos só para estes arquivos, por um túnel rápido da Cloudflare (cloudflared).

    O login do Instagram só aceita vídeo e imagem por URL. O túnel vive enquanto a Meta baixa e some no fim:
    nada fica hospedado. ponytail: túnel sem conta e sem garantia; trocar por bucket se a Meta recusar.
    """
    pasta = tempfile.mkdtemp()
    nomes = [f"{i:02d}{a.suffix}" for i, a in enumerate(arquivos)]
    for a, n in zip(arquivos, nomes):
        os.symlink(a.resolve(), Path(pasta) / n)  # a pasta servida só tem estes arquivos
    servidor = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=pasta))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    tunel = None
    try:
        # Cada túnel tem endereço novo: escapa do "não existe" que o DNS local guardou do anterior.
        for _ in range(3):
            tunel, url = abrir_tunel(servidor.server_port, nomes[0])
            if url:
                break
            tunel.terminate()
        else:
            raise TunelFalhou("O túnel não ficou acessível em 3 tentativas.")
        yield [f"{url}/{n}" for n in nomes]
    finally:
        if tunel:
            tunel.terminate()
        servidor.shutdown()
        shutil.rmtree(pasta)


class TunelFalhou(SystemExit):
    """Falha antes de qualquer envio à Meta: repetir não publica duas vezes."""


def jpegs(slides, pasta):
    """A API só aceita JPEG: converte os PNGs exportados (2160×2700) para JPEG 1440×1800 em pasta."""
    from PIL import Image
    saida = []
    for s in slides:
        destino = Path(pasta) / f"{s.stem}.jpg"
        Image.open(s).convert("RGB").resize((1440, 1800), Image.LANCZOS).save(destino, quality=92)
        saida.append(destino)
    return saida


def abrir_tunel(porta, teste):
    # --config /dev/null: sem isso o ~/.cloudflared/config.yml da máquina desvia o túnel e tudo responde 404.
    tunel = subprocess.Popen(["cloudflared", "tunnel", "--config", "/dev/null", "--url", f"http://127.0.0.1:{porta}"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    url = None
    for linha in tunel.stderr:
        achado = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", linha)
        if achado:
            url = achado.group(0)
            break
    if not url:
        return tunel, None
    threading.Thread(target=tunel.stderr.read, daemon=True).start()  # esvazia o log para não travar
    # Medido em 08/12/2026: o DNS do endereço novo leva ~15 s. Perguntar antes faz o resolvedor
    # guardar "não existe"; as falhas de novembro ("não ficou acessível em 1 minuto") vieram disso.
    time.sleep(8)
    for _ in range(40):
        try:
            urllib.request.urlopen(urllib.request.Request(f"{url}/{teste}", method="HEAD"), timeout=10)
            return tunel, url
        except OSError:
            time.sleep(3)
    return tunel, None


def gravar_env(arquivo, valores):
    """Troca ou acrescenta linhas NOME=valor, sem tocar nas outras."""
    linhas = [l for l in (arquivo.read_text().splitlines() if arquivo.exists() else []) if l.split("=", 1)[0] not in valores]
    arquivo.write_text("\n".join(linhas + [f"{k}={v}" for k, v in valores.items()]) + "\n")


def renovar_token():
    """Troca o token curto do Explorador por um de ~60 dias e descobre o IG_USER_ID. Não imprime segredos."""
    if credencial("IG_ACCESS_TOKEN").startswith("IGA"):
        # Login do Instagram: o próprio token de 60 dias se renova (precisa ter mais de 24 h). A pauta diária chama isto.
        r = chamar("https://graph.instagram.com/refresh_access_token",
                   {"grant_type": "ig_refresh_token", "access_token": credencial("IG_ACCESS_TOKEN")}, metodo="GET")
        gravar_env(ENV, {"IG_ACCESS_TOKEN": r["access_token"]})
        return print(f"Token do Instagram renovado: vale mais {r.get('expires_in', 0) // 86400} dias.")
    r = chamar(f"{API}/oauth/access_token", {
        "grant_type": "fb_exchange_token", "client_id": credencial("META_APP_ID"),
        "client_secret": credencial("META_APP_SECRET"), "fb_exchange_token": credencial("IG_ACCESS_TOKEN")}, metodo="GET")
    token = r["access_token"]
    paginas = chamar(f"{API}/me/accounts", {"fields": "name,instagram_business_account{username}", "access_token": token}, metodo="GET")["data"]
    contas = [(p["name"], p["instagram_business_account"]) for p in paginas if p.get("instagram_business_account")]
    if len(contas) != 1:
        sys.exit(f"Esperava uma Página com Instagram profissional vinculado; achei {len(contas)} em {[p['name'] for p in paginas]}.")
    pagina, conta = contas[0]
    gravar_env(ENV, {"IG_ACCESS_TOKEN": token, "IG_USER_ID": conta["id"]})
    dias = r.get("expires_in", 0) // 86400
    print(f"Token renovado ({dias} dias) e IG_USER_ID gravados em {ENV.name}. Página: {pagina}. Instagram: @{conta.get('username')}.")


def fila():
    """Publica o próximo item da fila que esteja aprovado, vencido e ainda não publicado. Um por execução."""
    itens = json.loads(FILA.read_text())
    agora = datetime.now().isoformat(timespec="minutes")
    for item in itens:
        if item["aprovado"] and not item["publicado"] and item["quando"] <= agora:
            # Marca antes de enviar: se algo falhar no meio, o item fica "tentando" e não é postado duas vezes.
            item["publicado"] = "tentando"
            FILA.write_text(json.dumps(itens, ensure_ascii=False, indent=1) + "\n")
            if item.get("carrossel"):
                sys.argv = [sys.argv[0], "carrossel", str(FILA.parent / item["carrossel"]), "--publicar"]
            else:
                sys.argv = [sys.argv[0], "reel", str(VIDEO / item["video"]), str(VIDEO / item["legenda"]), "--publicar"]
            try:
                item["publicado"] = main()
            except TunelFalhou as e:
                item["publicado"] = ""  # nada chegou à Meta: a próxima rodada tenta de novo
                print(f"{e.code} Nada foi enviado; tento de novo na próxima rodada.")
            FILA.write_text(json.dumps(itens, ensure_ascii=False, indent=1) + "\n")
            return
    print("Fila: nada aprovado para publicar agora.")


def main():
    if sys.argv[1:] == ["token"]:
        return renovar_token()
    if sys.argv[1:] == ["fila"]:
        return fila()
    args = [a for a in sys.argv[1:] if a != "--publicar"]
    publicar = "--publicar" in sys.argv
    tipo = args[0] if args else ""
    slides = []
    if tipo == "carrossel" and len(args) == 2:
        pasta = Path(args[1])
        legenda = json.loads((pasta / "conteudo.json").read_text(encoding="utf-8")).get("legenda", "").strip()
        slides = sorted((pasta / "exportados").glob("slide-*.png"))
        if not 2 <= len(slides) <= 10:
            sys.exit(f"Carrossel com {len(slides)} slides em {pasta}/exportados; a API aceita de 2 a 10.")
    elif tipo not in ("reel", "imagens") or len(args) < 3:
        sys.exit(__doc__)
    else:
        legenda = Path(args[2] if tipo == "reel" else args[1]).read_text().strip()
    video = Path(args[1]) if tipo == "reel" else None
    urls = args[2:] if tipo == "imagens" else []

    if not legenda or len(legenda) > 2200:
        sys.exit(f"Legenda com {len(legenda)} caracteres; o Instagram aceita de 1 a 2200.")
    video_url = args[1] if tipo == "reel" and args[1].startswith("https://") else None
    if video and not video_url and not video.is_file():
        sys.exit(f"Vídeo não encontrado: {video}")
    if len(urls) > 20 or any(not u.startswith("https://") for u in urls):
        sys.exit("Imagens: de 1 a 20 URLs públicas https.")

    print(f"Tipo: {tipo}\nArquivo: {video or urls or [s.name for s in slides]}\nLegenda ({len(legenda)} caracteres):\n{legenda}\n")
    if not publicar:
        print("Ensaio: nada foi enviado. Acrescente --publicar para publicar.")
        return

    token = credencial("IG_ACCESS_TOKEN")
    # Token IGA = login do Instagram: outro servidor, e o vídeo só entra por URL pública.
    login_instagram = token.startswith("IGA")
    API = "https://graph.instagram.com/v27.0" if login_instagram else globals()["API"]
    ig = "me" if login_instagram else credencial("IG_USER_ID")
    if tipo == "reel" and video_url:
        container = chamar(f"{API}/{ig}/media", {"media_type": "REELS", "video_url": video_url, "caption": legenda, "access_token": token})["id"]
    elif tipo == "reel" and login_instagram:
        with url_temporaria(video) as (url,):  # o túnel fica aberto até a Meta terminar de baixar
            container = chamar(f"{API}/{ig}/media", {"media_type": "REELS", "video_url": url, "caption": legenda, "access_token": token})["id"]
            esperar(API, container, token)
    elif tipo == "reel":
        c = chamar(f"{API}/{ig}/media", {"media_type": "REELS", "upload_type": "resumable", "caption": legenda, "access_token": token})
        dados = video.read_bytes()
        chamar(c["uri"], corpo=dados, cabecalhos={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(dados))})
        container = c["id"]
    elif tipo == "carrossel":
        with tempfile.TemporaryDirectory() as tmp, url_temporaria(*jpegs(slides, tmp)) as urls_tunel:
            filhos = [chamar(f"{API}/{ig}/media", {"image_url": u, "is_carousel_item": "true", "access_token": token})["id"]
                      for u in urls_tunel]
            for f in filhos:  # a Meta baixa as imagens agora: o túnel só fecha depois
                esperar(API, f, token)
            container = chamar(f"{API}/{ig}/media", {"media_type": "CAROUSEL", "children": ",".join(filhos), "caption": legenda,
                                                     "access_token": token})["id"]
            esperar(API, container, token)
    elif len(urls) == 1:
        container = chamar(f"{API}/{ig}/media", {"image_url": urls[0], "caption": legenda, "access_token": token})["id"]
    else:
        filhos = [chamar(f"{API}/{ig}/media", {"image_url": u, "is_carousel_item": "true", "access_token": token})["id"] for u in urls]
        container = chamar(f"{API}/{ig}/media", {"media_type": "CAROUSEL", "children": ",".join(filhos), "caption": legenda, "access_token": token})["id"]

    esperar(API, container, token)
    midia = chamar(f"{API}/{ig}/media_publish", {"creation_id": container, "access_token": token})["id"]
    link = chamar(f"{API}/{midia}", {"fields": "permalink", "access_token": token}, metodo="GET").get("permalink", "")
    print(f"Publicado: {midia} {link}")
    return link or midia


if __name__ == "__main__":
    main()
