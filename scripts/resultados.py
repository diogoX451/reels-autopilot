#!/usr/bin/env python3
"""Resultados dos nossos posts: o que funcionou e o que não, para a pauta repetir o acerto e evitar o erro.

  python3 scripts/resultados.py    ->  ../motor-viral/resultados.md (+ .json)

Lê pela API do Instagram (só leitura) as métricas de cada post publicado e cruza com a fila: gancho, abertura
(pose e plano da 1ª fala), foco, arco e cenário. Ordena pelo tempo médio assistido, o sinal de que o gancho segurou.
ponytail: views de post com menos de 48 h ainda crescem; compare tempo médio e alcance, não só views.
"""
import json, re, sys
from datetime import datetime, timezone
from pathlib import Path

from publicar_instagram import FILA, VIDEO, chamar, credencial

API = "https://graph.instagram.com/v27.0"
SAIDA = VIDEO / "motor-viral" / "resultados.md"
METRICAS = "views,reach,saved,shares,total_interactions,ig_reels_avg_watch_time"


def codigo(link):
    m = re.search(r"/(?:reel|p)/([\w-]+)", link or "")
    return m.group(1) if m else None


def ficha(item):
    """Gancho, abertura, foco, arco e cenário do item da fila (o que estiver registrado)."""
    f = {"gancho": "", "abertura": "", "foco": "", "arco": "", "cenario": ""}
    if item.get("carrossel"):
        c = VIDEO / item["carrossel"] / "conteudo.json"
        d = json.loads(c.read_text()) if c.is_file() else {}
        f.update(gancho=d.get("legenda", "").strip().split("\n")[0], foco=d.get("foco", ""), abertura=d.get("formato", ""))
        return f
    leg = VIDEO / item.get("legenda", "")
    f["gancho"] = leg.read_text().strip().split("\n")[0] if leg.is_file() else ""
    plano = VIDEO / "blender" / "planos" / f"{re.sub(r'-pub\.mp4$', '', Path(item['video']).name)}.json"
    if plano.is_file():
        p = json.loads(plano.read_text())
        f.update(foco=p.get("foco", ""), arco=p.get("arco", ""), cenario=p.get("cenario", "mercearia") if p.get("modelo") == "dialogo" else "")
        rot = VIDEO / p.get("dados", {}).get("roteiro", "-")
        if rot.is_file():
            a = json.loads(rot.read_text())[0]
            f["abertura"] = f"{a.get('pose', '')} / {a.get('plano', '')}"
    return f


def main():
    tok = credencial("IG_ACCESS_TOKEN")
    midias = chamar(f"{API}/me/media", {"fields": "id,timestamp,permalink,media_product_type", "limit": "50", "access_token": tok},
                    metodo="GET").get("data", [])
    por_codigo = {codigo(m["permalink"]): m for m in midias}
    agora = datetime.now(timezone.utc)
    linhas = []
    for item in json.loads(FILA.read_text()):
        m = por_codigo.get(codigo(item.get("publicado")))
        if not m:
            continue
        ins = chamar(f"{API}/{m['id']}/insights", {"metric": METRICAS, "access_token": tok}, metodo="GET")["data"]
        v = {d["name"]: d["values"][0]["value"] for d in ins}
        idade = (agora - datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))).total_seconds() / 3600
        linhas.append({"peca": Path(item.get("video") or item["carrossel"]).name.replace("-pub.mp4", ""), "data": m["timestamp"][:10],
                       "idade_h": round(idade), "views": v.get("views", 0), "alcance": v.get("reach", 0), "salvos": v.get("saved", 0),
                       "compart": v.get("shares", 0), "media_s": round(v.get("ig_reels_avg_watch_time", 0) / 1000, 1),
                       "link": m["permalink"], **ficha(item)})
    linhas.sort(key=lambda x: -x["media_s"])
    md = [f"# Resultados dos nossos posts — {datetime.now():%d/%m/%Y %H:%M}", "",
          "Fonte: API do Instagram (insights), só leitura. Ordem: tempo médio assistido, o sinal de que o gancho segurou.",
          "Post com menos de 48 h ainda está crescendo. Repita a mecânica dos de cima e evite a dos de baixo; não copie o texto.", "",
          "| Tempo médio | Views | Alcance | Salvos | Compart. | Idade | Peça | Abertura (pose / plano) | Foco | Arco | Cenário | Gancho |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in linhas:
        md.append(f"| {x['media_s']} s | {x['views']} | {x['alcance']} | {x['salvos']} | {x['compart']} | {x['idade_h']} h | "
                  f"[{x['peca']}]({x['link']}) | {x['abertura']} | {x['foco'] or '—'} | {x['arco'] or '—'} | {x['cenario'] or '—'} | "
                  f"{x['gancho'][:80].replace('|', '/')} |")
    SAIDA.write_text("\n".join(md) + "\n")
    SAIDA.with_suffix(".json").write_text(json.dumps(linhas, ensure_ascii=False, indent=1))
    print(f"{len(linhas)} posts com métricas -> {SAIDA}")


if __name__ == "__main__":
    sys.exit(main())
