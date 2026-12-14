"""Gera a locução frase a frase com Deepgram Flux TTS e mede o tempo de cada palavra com Deepgram STT.
Uso: python3 scripts/locucao_deepgram.py <nome> roteiros/<arquivo>.json [voz] [speed] [--refazer 2,3]
  --refazer: gera de novo só essas falas e reaproveita os mp3 das outras (a voz varia a cada geração; os tempos são remedidos).
  voz: flux-bruno-pt (padrão). Outras pt-BR: bianca, claudia, leandro, marcia, mariana, marta, mateus, miguel, renato, roberto, rodrigo.
Chave: DEEPGRAM_KEY no ambiente ou no .env da raiz (docs/CHAVES.md). Só biblioteca padrão.
Entrada: lista de {texto, say?, pausa?, voz?}. `voz` na fala troca o locutor só nela (diálogo). `texto` vai para a legenda, com " / " marcando os blocos; `say` é o que se fala
(números por extenso) e pode repetir os " / " para os blocos seguirem as palavras faladas.
Saída: public/voz/<nome>/NN.mp3 e public/voz/<nome>.json com
  {voz, linhas: [{texto, quem, nota, audio, ini, fim, palavras: [{t, ini, fim}], blocos: [{texto, ini, fim}]}], fim}.
`audio` é onde o mp3 começa; `ini`/`fim` são a primeira e a última palavra."""
import json, os, pathlib, re, sys, urllib.request

args = sys.argv[1:]
refazer = None
if "--refazer" in args:
    i = args.index("--refazer")
    refazer = {int(x) for x in args[i + 1].split(",")}
    del args[i:i + 2]
nome, entrada = args[:2]
voz = args[2] if len(args) > 2 else "flux-bruno-pt"
speed = args[3] if len(args) > 3 else "1.0"
raiz = pathlib.Path(__file__).resolve().parent.parent
pasta = raiz / "public" / "voz"
(pasta / nome).mkdir(parents=True, exist_ok=True)

chave = os.environ.get("DEEPGRAM_KEY")
if not chave:
    env = raiz / ".env"
    achou = re.search(r"^DEEPGRAM_KEY=(.*)$", env.read_text(), re.M) if env.is_file() else None
    if not achou:
        sys.exit("Falta DEEPGRAM_KEY (ambiente ou .env). Veja docs/CHAVES.md.")
    chave = achou.group(1).strip().strip("\"'")


def chamar(url, corpo, tipo):
    req = urllib.request.Request(url, data=corpo, headers={"Authorization": f"Token {chave}", "Content-Type": tipo})
    try:
        return urllib.request.urlopen(req, timeout=120).read()
    except urllib.error.HTTPError as e:
        sys.exit(f"Deepgram {e.code}: {e.read().decode()[:400]}")


def blocos_da_fala(l, palavras):
    """Divide a legenda em blocos com o tempo das palavras faladas; sem casar a contagem, divide por tamanho do texto."""
    textos = l["texto"].split(" / ")
    falados = [len(x.split()) for x in l.get("say", l["texto"]).split(" / ")]
    ini, fim = palavras[0]["ini"], palavras[-1]["fim"]
    if len(falados) == len(textos) and sum(falados) == len(palavras):
        saida, k = [], 0
        for texto, n in zip(textos, falados):
            saida.append({"texto": texto, "ini": palavras[k]["ini"], "fim": palavras[k + n - 1]["fim"]})
            k += n
    else:
        print("  aviso: contagem de palavras não casou, blocos por tamanho:", l["texto"])
        total, c, saida = sum(map(len, textos)), ini, []
        for texto in textos:
            d = (fim - ini) * len(texto) / total
            saida.append({"texto": texto, "ini": round(c, 3), "fim": round(c + d, 3)})
            c += d
    # cada bloco fica na tela até o próximo começar
    for a, b in zip(saida, saida[1:]):
        a["fim"] = b["ini"]
    return saida


agora, linhas = 0.15, []
for i, l in enumerate(json.loads(pathlib.Path(entrada).read_text())):
    fala = l.get("say", l["texto"]).replace(" / ", " ")
    arq = pasta / nome / f"{i:02}.mp3"
    if refazer is not None and i not in refazer and arq.exists():
        mp3 = arq.read_bytes()
    else:
        mp3 = chamar(f"https://api.deepgram.com/v2/speak?model={l.get('voz', voz)}&speed={speed}", json.dumps({"text": fala}).encode(), "application/json")
        arq.write_bytes(mp3)
    r = json.loads(chamar("https://api.deepgram.com/v1/listen?model=nova-3&language=pt-BR", mp3, "audio/mpeg"))
    ws = r["results"]["channels"][0]["alternatives"][0]["words"]
    if not ws:
        sys.exit(f"Fala {i} sem palavras reconhecidas: {fala}")
    palavras = [{"t": w["word"], "ini": round(agora + w["start"], 3), "fim": round(agora + w["end"], 3)} for w in ws]
    print(f"{i:02} {palavras[0]['ini']:6.2f}-{palavras[-1]['fim']:6.2f}  ouvido: {' '.join(w['word'] for w in ws)}")
    linhas.append({"texto": l["texto"], "quem": l.get("quem"), "nota": l.get("nota"), "audio": round(agora, 3), "ini": palavras[0]["ini"], "fim": palavras[-1]["fim"], "palavras": palavras, "blocos": blocos_da_fala(l, palavras)})
    agora = palavras[-1]["fim"] + 0.1 + l.get("pausa", 0.1)

(pasta / f"{nome}.json").write_text(json.dumps({"voz": voz, "linhas": linhas, "fim": round(agora, 3)}, ensure_ascii=False, indent=1))
print(len(linhas), "falas;", round(agora, 1), "s; voz", voz)
