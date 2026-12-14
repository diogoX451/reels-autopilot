#!/usr/bin/env python3
"""Motor viral: acha os Reels do nicho que passaram muito da média do próprio perfil.

  python3 scripts/motor_viral.py            # consulta os perfis pela API e grava a lista do dia
  python3 scripts/motor_viral.py --pagina   # sem token: lê a página pública de cada perfil (12 Reels mais recentes)
  python3 scripts/motor_viral.py --demo     # confere o cálculo com dados inventados, sem rede

Só API oficial da Meta (Business Discovery), com as mesmas credenciais do publicador:
IG_USER_ID e IG_ACCESS_TOKEN, mais a permissão instagram_manage_insights.
O gancho falado usa o Deepgram (DEEPGRAM_KEY), que o projeto já usa na locução.

A lista mostra o que já funcionou para os outros. Não garante resultado para nós, e
view_count soma alcance pago: confira o Reel antes de copiar o formato.
"""
import json, os, statistics, subprocess, sys, urllib.error, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

from publicar_instagram import API, credencial

# Perfis de referência do nicho: "referencias" em marca.json. Só contas profissionais respondem pela API.
PERFIS = json.loads((Path(__file__).resolve().parents[1] / "marca.json").read_text(encoding="utf-8")).get("referencias", [])
CORTE = 3.0        # vezes a mediana do perfil
MINIMO_REELS = 5   # com menos que isso a mediana não diz nada
TRANSCREVER = 10   # só os primeiros da lista, para não gastar crédito
SAIDA = Path(__file__).resolve().parents[1] / "motor-viral"
# Focos que o público quer: como ganhar, como sair na frente, dicas e dinheiro.
# Palavras sem acento, minúsculas; o primeiro foco que bater vale.
FOCOS = {"dinheiro": ("dinheiro", "faturar", "fatur", "lucro", "receber", "pagamento", "r$", "mil reais", "milhoes", "renda"),
         "ganhar": ("ganhar", "ganhei", "vencer", "venci", "vencedor", "vitoria", "ganha "),
         "sair-na-frente": ("concorrente", "na frente", "vantagem", "antes de todo", "ninguem te conta", "segredo", "estrategia"),
         "dica": ("dica", "erro", "passo", "como ", "checklist", "aprenda", "evite", "cuidado")}
CAMPOS = "media_product_type,caption,permalink,timestamp,media_url,like_count,comments_count,view_count"


def baixar(url, corpo=None, cabecalhos=None):
    req = urllib.request.Request(url, data=corpo, headers=cabecalhos or {})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def reels_do_perfil(perfil, ig, token):
    # ponytail: só a primeira página (os mais recentes); paginar com cursor se precisar de histórico.
    campos = f"business_discovery.username({perfil}){{media{{{CAMPOS}}}}}"
    url = f"{API}/{ig}?" + urllib.parse.urlencode({"fields": campos, "access_token": token})
    midias = baixar(url)["business_discovery"].get("media", {}).get("data", [])
    return [m for m in midias if m.get("media_product_type") == "REELS" and m.get("view_count")]


def destaques(perfil, reels):
    """Reels com views >= CORTE × mediana do perfil."""
    if len(reels) < MINIMO_REELS:
        return []
    mediana = statistics.median(r["view_count"] for r in reels)
    achados = []
    for r in reels:
        vezes = r["view_count"] / mediana
        if vezes >= CORTE:
            curtidas = r.get("like_count")  # ausente quando o dono esconde curtidas
            # Muita view e quase nenhuma curtida costuma ser anúncio (caso de 258 mil views e 2 curtidas).
            suspeito = curtidas is not None and curtidas / r["view_count"] < 0.001
            achados.append({**r, "perfil": perfil, "mediana": mediana, "vezes": vezes, "anuncio": suspeito})
    return achados


def gancho_falado(media_url, chave):
    try:
        r = baixar("https://api.deepgram.com/v1/listen?model=nova-3&language=pt-BR&smart_format=true",
                   json.dumps({"url": media_url}).encode(),
                   {"Authorization": f"Token {chave}", "Content-Type": "application/json"})
        fala = r["results"]["channels"][0]["alternatives"][0]["transcript"]
        return " ".join(fala.split()[:18])
    except (urllib.error.URLError, KeyError, IndexError) as e:
        return f"(sem transcrição: {e})"


def coletar(modo, alvos):
    """Roda scripts/coletar_reels.cjs (navegador de teste, sem login) e devolve o JSON dele."""
    raiz = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["node", str(Path(__file__).with_name("coletar_reels.cjs")), modo, *alvos],
                       capture_output=True, text=True, env={**os.environ, "NODE_PATH": raiz})
    if r.returncode:
        sys.exit("Coletor falhou: " + r.stderr[-400:])
    return json.loads(r.stdout)


def pela_pagina():
    achados, falhas = [], []
    for perfil, reels in coletar("perfis", PERFIS).items():
        if isinstance(reels, dict):
            falhas.append(f"@{perfil} ({reels['erro']})")
        else:
            achados += destaques(perfil, reels)
    achados.sort(key=lambda a: -a["vezes"])
    detalhes = coletar("reels", [a["permalink"] for a in achados]) if achados else {}
    for a in achados:
        d = detalhes.get(a["permalink"], {})
        a.update({"timestamp": "", "caption": "", **({} if "erro" in d else d)})
        a["anuncio"] = a.get("like_count") is not None and a["like_count"] / a["view_count"] < 0.001
    return achados, falhas


def foco(a):
    import unicodedata
    s = unicodedata.normalize("NFKD", f"{a.get('gancho') or ''} {a.get('caption') or ''}".lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return next((f for f, palavras in FOCOS.items() if any(w in s for w in palavras)), "")


def celula(texto):
    return (texto or "").replace("|", "/").replace("\n", " ").strip()


def relatorio(achados, falhas, fonte):
    linhas = [f"# Motor viral — {date.today():%d/%m/%Y}", "",
              f"Reels com {CORTE:g}× a mediana de views do próprio perfil ou mais. Fonte: {fonte}, "
              "consultada na data acima. As views incluem alcance pago. "
              "Copiar formato e gancho, nunca o fato: todo dado da nossa peça precisa de fonte própria.", "",
              "Os de foco em dinheiro, ganhar, sair na frente ou dica vêm primeiro: é o que o público quer.", "",
              "| Foco | × mediana | Views | Mediana | Perfil | Data | Gancho falado | Início da legenda | Link |",
              "|---|---|---|---|---|---|---|---|---|"]
    for a in achados:
        aviso = " (possível anúncio)" if a["anuncio"] else ""
        linhas.append(f"| {foco(a) or '—'} | {a['vezes']:.1f}×{aviso} | {a['view_count']} | {a['mediana']:.0f} | @{a['perfil']} | "
                      f"{a['timestamp'][:10]} | {celula(a.get('gancho'))} | {celula(a.get('caption'))[:90]} | {a['permalink']} |")
    if not achados:
        linhas.append("| Nenhum Reel passou do corte. | | | | | | | | |")
    if falhas:
        linhas += ["", "Perfis sem resposta: " + "; ".join(falhas)]
    return "\n".join(linhas) + "\n"


def demo():
    reels = [{"view_count": v, "like_count": c, "permalink": "x", "timestamp": "2026-11-01T00:00:00+0000"}
             for v, c in [(1000, 50), (1200, 60), (900, 40), (1100, 55), (5000, 300), (40000, 2)]]
    achados = destaques("teste", reels)
    assert [a["view_count"] for a in achados] == [5000, 40000], achados
    assert [a["anuncio"] for a in achados] == [False, True]
    assert destaques("poucos", reels[:4]) == []
    assert "possível anúncio" in relatorio(achados, [], "teste")
    assert foco({"caption": "Como faturar R$ 50 mil no ano"}) == "dinheiro"
    assert foco({"gancho": "O segredo que seu concorrente não conta"}) == "sair-na-frente"
    assert foco({"caption": "Bom dia, pessoal"}) == ""
    print("demo ok")


def main():
    if "--demo" in sys.argv:
        return demo()
    if "--pagina" in sys.argv:
        fonte = "página pública de cada perfil no Instagram, sem login (12 Reels mais recentes)"
        achados, falhas = pela_pagina()
    else:
        fonte = "API oficial da Meta (Business Discovery)"
        ig, token = credencial("IG_USER_ID"), credencial("IG_ACCESS_TOKEN")
        achados, falhas = [], []
        for perfil in PERFIS:
            try:
                achados += destaques(perfil, reels_do_perfil(perfil, ig, token))
            except urllib.error.HTTPError as e:
                falhas.append(f"@{perfil} ({e.code}: {e.read().decode(errors='replace')[:120]})")
            except (urllib.error.URLError, KeyError) as e:
                falhas.append(f"@{perfil} ({e})")
        if len(falhas) == len(PERFIS):
            sys.exit("Nenhum perfil respondeu:\n" + "\n".join(falhas))
        achados.sort(key=lambda a: -a["vezes"])
        chave = credencial("DEEPGRAM_KEY")
        for a in achados[:TRANSCREVER]:
            a["gancho"] = gancho_falado(a["media_url"], chave) if a.get("media_url") else "(vídeo sem link de mídia)"
    achados.sort(key=lambda a: (not foco(a), -a["vezes"]))  # os de foco primeiro
    for a in achados:
        a["foco"] = foco(a)
    SAIDA.mkdir(exist_ok=True)
    arquivo = SAIDA / f"{date.today():%Y-%m-%d}.md"
    arquivo.write_text(relatorio(achados, falhas, fonte))
    # Painel (motor-viral/index.html): um JSON por rodada e dados.js com todas, para abrir sem servidor.
    for a in achados:
        a.pop("media_url", None)  # link temporário da Meta, não serve guardado
    arquivo.with_suffix(".json").write_text(json.dumps({"fonte": fonte, "achados": achados, "falhas": falhas}, ensure_ascii=False))
    rodadas = {p.stem: json.loads(p.read_text()) for p in sorted(SAIDA.glob("*.json"))}
    (SAIDA / "dados.js").write_text("window.MOTOR = " + json.dumps(rodadas, ensure_ascii=False) + ";\n")
    print(f"{len(achados)} destaques, {len(falhas)} perfis sem resposta → {arquivo}")


if __name__ == "__main__":
    main()
