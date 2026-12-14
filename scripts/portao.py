#!/usr/bin/env python3
"""Portão da publicação automática: roda depois do agente da pauta e decide, sem o agente, o que vai ao ar.

  python3 scripts/portao.py <copia-da-fila-antes.json>
  python3 scripts/portao.py conferir out/<id>-pub.mp4   (o agente confere antes de pôr na fila)
  python3 scripts/portao.py conferir carrosseis/<tema>/vN
  python3 scripts/portao.py teste

1. Aprovação que o agente tenha mexido em item antigo volta ao que era.
2. Cada item novo passa por: QA do vídeo (formato, volume, silêncio, tela preta), auditoria de movimento,
   fala ouvida × roteiro e legenda (tamanho, sem promessa, com os textos de "legenda_obrigatoria" do marca.json).
   Passou: aprovado e marcado para o próximo horário livre ("horarios" do marca.json).
   Reprovou: fica com aprovado false e o motivo em "reprovado", para você ver.
3. Variedade, nos Reels de diálogo: cenário diferente dos 2 Reels anteriores, no máximo 1 efeito igual ao anterior
   e pelo menos 1 novidade (cenário ou efeito que nunca apareceu na fila).
4. Carrossel: item {"carrossel": "carrosseis/<tema>/vN"}, de 2 a 10 slides 4:5 exportados, legenda do conteudo.json
   com as mesmas regras, tema que nunca foi carrossel na fila e "formato" (FORMATOS_CARROSSEL) diferente do anterior.
5. Inovar sempre: o gancho (1ª linha da legenda) não pode ser do mesmo tipo (pergunta, citação, número, afirmação)
   dos 2 anteriores do mesmo formato nem repetir 4 palavras seguidas dos 10 anteriores; o CTA (última pergunta) não
   pode repetir 4 palavras seguidas dos 5 anteriores; o Reel de diálogo declara o "arco" emocional no plano,
   diferente dos 2 Reels anteriores.
6. Valor: toda peça declara "foco" (FOCOS) no plano ou no conteudo.json, sem o mesmo foco 3 vezes seguidas no mesmo
   formato. E nada de promessa (PROMESSA): mostrar valor nunca é garantir resultado.
7. Abertura nova: o quadro 1 de um Reel precisa diferir pelo menos ABERTURA_MIN dos 5 Reels anteriores. Medido num
   perfil real: Reels que repetiam a abertura (diferença de 0,00 a 0,06) caíram para 1,7 s assistidos.
8. Série: o Reel de diálogo é um episódio. O plano declara "episodio": {"n", "liga" (como retoma o anterior),
   "gancho" (o que fica para o próximo)}, com n = anterior + 1. A bíblia da história fica em serie.json.

ponytail: as checagens medem arquivo e texto; não ouvem pronúncia nem conferem fatos. Erro de fato passa.
"""
import json, re, subprocess, sys, unicodedata
from datetime import datetime, time, timedelta
from pathlib import Path

VIDEO = Path(__file__).resolve().parents[1]
FILA = VIDEO / "fila.json"
MARCA = json.loads((VIDEO / "marca.json").read_text(encoding="utf-8"))
MOVIMENTO = Path(__file__).with_name("audit_motion.py")
HORAS = {"reel": "12:00", "carrossel": "18:00", **MARCA.get("horarios", {})}  # carrossel longe do Reel
HORA = HORAS["reel"]


FORMATOS_CARROSSEL = ("checklist", "passo-a-passo", "mito-verdade", "erros-comuns", "glossario", "perguntas", "historia",
                      "antes-depois")


def _formato(item):
    c = VIDEO / item["carrossel"] / "conteudo.json"
    return json.loads(c.read_text(encoding="utf-8")).get("formato") if c.is_file() else None


ABERTURA_MIN = 0.10  # diferença média do quadro 1 em cinza 36×64 (0 a 1); aberturas iguais dão 0,00 a 0,06


def quadro1(video):
    from PIL import Image
    b = subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.1", "-i", str(video), "-frames:v", "1", "-vf", "scale=36:64,format=gray",
                        "-f", "rawvideo", "-"], capture_output=True).stdout
    return Image.frombytes("L", (36, 64), b) if len(b) == 36 * 64 else None


def diferenca(a, b):
    from PIL import ImageChops, ImageStat
    return ImageStat.Stat(ImageChops.difference(a, b)).mean[0] / 255


def abertura_nova(item, anteriores):
    """Motivo para reprovar se o quadro 1 do Reel repete o de um dos 5 Reels anteriores (regra 7)."""
    if tipo(item) != "reel" or not (q := quadro1(VIDEO / item["video"])):
        return []
    for i in [x for x in anteriores if tipo(x) == "reel"][-5:]:
        if (VIDEO / i["video"]).is_file() and (o := quadro1(VIDEO / i["video"])) and (d := diferenca(q, o)) < ABERTURA_MIN:
            return [f"quadro 1 igual ao de {i['video']} (diferença {d:.2f}, mínimo {ABERTURA_MIN}): abra com outra imagem, "
                    "outro plano, rosto à vista"]
    return []


FOCOS = ("dinheiro", "ganhar", "sair-na-frente", "dica")
PROMESSA = re.compile(r"vit[oó]ria garantida|ganho garantido|lucro (certo|garantido)|dinheiro f[aá]cil|sem risco|fique rico|"
                      r"100% (de chance|garantid)|garantimos|vai ganhar (a |o |toda|qualquer)|ganhe (sempre|todas|qualquer)", re.I)


def foco_de(item):
    if tipo(item) == "carrossel":
        c = VIDEO / item["carrossel"] / "conteudo.json"
    else:
        c = VIDEO / "blender" / "planos" / f"{re.sub(r'-pub\.mp4$', '', Path(item['video']).name)}.json"
    return json.loads(c.read_text(encoding="utf-8")).get("foco") if c.is_file() else None


def checar_foco(item, anteriores, ler=foco_de):
    f = ler(item)
    if f not in FOCOS:
        return [f'sem "foco" válido no plano/conteudo.json: um de {", ".join(FOCOS)} (ganho concreto para quem assiste)']
    seguidos = [ler(i) for i in anteriores if tipo(i) == tipo(item)][-2:]
    return [f"foco {f} pela 3ª vez seguida: alterne entre {', '.join(FOCOS)}"] if seguidos == [f, f] else []


def legenda_de(item):
    if tipo(item) == "carrossel":
        c = VIDEO / item["carrossel"] / "conteudo.json"
        return json.loads(c.read_text(encoding="utf-8")).get("legenda", "") if c.is_file() else ""
    p = VIDEO / item.get("legenda", "")
    return p.read_text() if p.is_file() else ""


def gancho_e_cta(texto):
    linhas = [x.strip() for x in texto.strip().splitlines() if x.strip()]
    return (linhas[0] if linhas else ""), next((x for x in reversed(linhas) if "?" in x), "")


def tipo_gancho(g):
    g = g.strip()
    if g[:1] in "“\"'«":
        return "citação"
    if re.match(r"[\d.,]+\s*(%|mil|dias?|horas?|reais|R\$)?", g) and g[:1].isdigit() or g.startswith("R$"):
        return "número"
    return "pergunta" if "?" in re.split(r"(?<=[.!?])\s", g)[0] else "afirmação"


def _palavras(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return re.findall(r"[a-z0-9%]+", "".join(c for c in s if not unicodedata.combining(c)))


def repete(a, b, n=4):
    """Sequência de n palavras que a e b têm em comum ("" se nenhuma)."""
    pa, pb = _palavras(a), _palavras(b)
    comuns = {tuple(pa[i:i + n]) for i in range(len(pa) - n + 1)} & {tuple(pb[i:i + n]) for i in range(len(pb) - n + 1)}
    return " ".join(min(comuns)) if comuns else ""


def novidade_texto(item, anteriores, ler=legenda_de):
    """Gancho e CTA que não repetem os anteriores (regra 5)."""
    g, c = gancho_e_cta(ler(item))
    hist = [(i, *gancho_e_cta(ler(i))) for i in anteriores]
    motivos = []
    mesmos = [tipo_gancho(hg) for i, hg, _ in hist if tipo(i) == tipo(item) and hg][-2:]
    if g and len(mesmos) == 2 and mesmos == [tipo_gancho(g)] * 2:
        motivos.append(f"gancho em {tipo_gancho(g)} pela 3ª vez seguida: abra com outro tipo (pergunta, citação, número, afirmação)")
    for i, hg, _ in hist[-10:]:
        if g and (r := repete(g, hg)):
            motivos.append(f'gancho repete "{r}" de {chave(i)}')
            break
    for i, _, hc in hist[-5:]:
        if c and (r := repete(c, hc)):
            motivos.append(f'CTA repete "{r}" de {chave(i)}: escreva outra pergunta')
            break
    return motivos


def chave(item):
    return item.get("video") or item.get("carrossel")


def tipo(item):
    return "carrossel" if item.get("carrossel") else "reel"


def proximo_horario(ocupados, agora, hora=HORA):
    corte = datetime.combine(agora.date(), time.fromisoformat(hora)) - timedelta(minutes=30)  # meia hora de folga
    dia = agora.date() + timedelta(days=agora >= corte)
    while f"{dia}T{hora}" in ocupados:
        dia += timedelta(days=1)
    return f"{dia}T{hora}"


def checar_legenda(texto):
    motivos = [] if 1 <= len(texto) <= 2200 else [f"legenda com {len(texto)} caracteres"]
    if m := PROMESSA.search(texto):
        motivos.append(f'legenda promete resultado ("{m.group(0)}"): mostre como aumentar a chance, sem garantir')
    return motivos + [f'legenda sem "{x}"' for x in MARCA.get("legenda_obrigatoria", []) if x not in texto]


def checar_carrossel(item):
    from PIL import Image
    pasta = VIDEO / item["carrossel"]
    if not (pasta / "conteudo.json").is_file():
        return [f"carrossel sem conteudo.json em {item['carrossel']}"]
    conteudo = json.loads((pasta / "conteudo.json").read_text(encoding="utf-8"))
    slides = sorted((pasta / "exportados").glob("slide-*.png"))
    motivos = checar_legenda(conteudo.get("legenda", "").strip())
    if not 2 <= len(slides) <= 10:
        motivos.append(f"{len(slides)} slides exportados; a API aceita de 2 a 10")
    if len(slides) != len(conteudo.get("slides", [])):
        motivos.append("exportados não batem com os slides do conteudo.json: exporte de novo")
    for s in slides:
        w, h = Image.open(s).size
        if abs(w / h - 0.8) > 0.01:
            motivos.append(f"{s.name} em {w}×{h}, fora de 4:5")
    return motivos


def checar(item):
    """Lista de motivos para reprovar; vazia = pode publicar."""
    if tipo(item) == "carrossel":
        return checar_carrossel(item)
    video, legenda = VIDEO / item["video"], VIDEO / item["legenda"]
    if not video.is_file() or not legenda.is_file():
        return ["vídeo ou legenda não existe"]
    motivos = checar_legenda(legenda.read_text().strip())
    peca = re.sub(r"-pub\.mp4$", "", video.name)
    plano = VIDEO / "blender" / "planos" / f"{peca}.json"
    voz = json.loads(plano.read_text()).get("dados", {}).get("voz") if plano.is_file() else None
    comandos = {"QA do vídeo": ["scripts/qa_video.py", str(video)],
                "movimento": [str(MOVIMENTO), str(video)],
                "fala ouvida × roteiro": ["scripts/qa_video.py", "falas", voz or "sem-voz"]}
    for nome, cmd in comandos.items():
        r = subprocess.run([sys.executable, *cmd], cwd=VIDEO, capture_output=True, text=True)
        if r.returncode or (nome.startswith("fala") and not voz):
            motivos.append(f"{nome}: {(r.stdout + r.stderr).strip()[-200:] or 'sem voz no plano'}")
    return motivos


def _plano(item):
    if tipo(item) == "carrossel":
        return None
    p = VIDEO / "blender" / "planos" / f"{re.sub(r'-pub\.mp4$', '', Path(item['video']).name)}.json"
    plano = json.loads(p.read_text()) if p.is_file() else None
    return plano if plano and plano.get("modelo") == "dialogo" else None


def assinatura(plano):
    """(cenário, {efeitos}) de um Reel de diálogo."""
    falas = json.loads((VIDEO / plano["dados"]["roteiro"]).read_text())
    return plano.get("cenario", "mercearia"), {e for f in falas for e in f.get("efeitos", [])}


def variedade(item, anteriores, ler=_plano):
    """Motivos para reprovar por repetição. anteriores: itens da fila antes deste, do mais antigo ao mais novo."""
    if tipo(item) == "carrossel":
        tema, formato = Path(item["carrossel"]).parent.name, _formato(item)
        antes = [i for i in anteriores if tipo(i) == "carrossel"]
        motivos = [f"tema {tema} já foi carrossel na fila: escolha outro assunto"] if tema in [Path(i["carrossel"]).parent.name for i in antes] else []
        if formato not in FORMATOS_CARROSSEL:
            motivos.append(f'conteudo.json sem "formato" válido: um de {", ".join(FORMATOS_CARROSSEL)}')
        elif antes and _formato(antes[-1]) == formato:
            motivos.append(f"formato {formato} repetido do carrossel anterior")
        return motivos
    plano = ler(item)
    if not plano:
        return []
    cenario, efeitos = assinatura(plano)
    planos = [p for p in map(ler, anteriores) if p]
    hist = [assinatura(p) for p in planos]
    motivos = []
    arcos = [p.get("arco") for p in planos if p.get("arco")][-2:]
    if not plano.get("arco"):
        motivos.append('plano sem "arco" (o arco emocional da história)')
    elif plano["arco"] in arcos:
        motivos.append(f"arco {plano['arco']} repetido de um dos 2 Reels anteriores")
    if cenario in [c for c, _ in hist[-2:]]:
        motivos.append(f"cenário {cenario} repetido de um dos 2 Reels anteriores")
    if hist and len(efeitos & hist[-1][1]) > 1:
        motivos.append(f"efeitos repetidos do Reel anterior: {sorted(efeitos & hist[-1][1])}")
    usados = {c for c, _ in hist} | {e for _, es in hist for e in es}
    if hist and not ({cenario} | efeitos) - usados:
        motivos.append("nenhuma novidade: use um cenário ou crie um efeito que nunca apareceu")
    return motivos


def continuidade(item, anteriores, ler=_plano):
    """Regra 8: o Reel de diálogo continua a série. Mede a declaração no plano, não a qualidade da história."""
    plano = ler(item)
    if not plano:
        return []
    ep = plano.get("episodio") or {}
    motivos = [] if len(ep.get("liga", "")) >= 15 and len(ep.get("gancho", "")) >= 15 else [
        'plano sem "episodio" com "liga" (como retoma o episódio anterior) e "gancho" (o que fica para o próximo)']
    ns = [p["episodio"]["n"] for p in map(ler, anteriores) if p and (p.get("episodio") or {}).get("n")]
    if ns and ep.get("n") != ns[-1] + 1:
        motivos.append(f"episódio {ep.get('n')} fora de ordem: o anterior foi o {ns[-1]}, este é o {ns[-1] + 1}")
    return motivos


def portao(antes, itens, agora, checar=checar, ler=_plano, ler_legenda=legenda_de, ler_foco=foco_de, abrir=abertura_nova):
    aprovados_antes = {chave(i): i["aprovado"] for i in antes}
    for i in itens:
        if chave(i) in aprovados_antes and i["aprovado"] != aprovados_antes[chave(i)]:
            print(f"ALERTA: o agente mexeu na aprovação de {chave(i)}; desfeito.")
            i["aprovado"] = aprovados_antes[chave(i)]
    for i in itens:
        if chave(i) in aprovados_antes or i["publicado"]:
            continue
        ant = itens[:itens.index(i)]
        motivos = (checar(i) + variedade(i, ant, ler) + novidade_texto(i, ant, ler_legenda) + checar_foco(i, ant, ler_foco)
                   + abrir(i, ant) + continuidade(i, ant, ler))
        i["aprovado"] = not motivos
        if motivos:
            i["quando"], i["reprovado"] = "", motivos
            print(f"REPROVADO {chave(i)}: " + " | ".join(motivos))
        else:
            i["quando"] = proximo_horario({x["quando"] for x in itens}, agora, HORAS[tipo(i)])
            i["aprovacao"] = f"automática pelo portão em {agora:%Y-%m-%d %H:%M} (publicação automática pedida pelo usuário em 08/12/2026)"
            print(f"APROVADO {chave(i)} para {i['quando']}")
    return itens


def teste():
    agora = datetime(2026, 12, 8, 20, 0)
    assert proximo_horario({"2026-12-09T12:00"}, agora) == "2026-12-10T12:00"
    assert proximo_horario(set(), datetime(2026, 12, 8, 9, 0)) == "2026-12-08T12:00"
    assert proximo_horario(set(), datetime(2026, 12, 8, 11, 45)) == "2026-12-09T12:00"
    antes = [{"video": "velho", "aprovado": False, "publicado": "", "quando": "2026-12-01T09:00"}]
    itens = [dict(antes[0], aprovado=True),
             {"video": "bom", "aprovado": True, "publicado": "", "quando": ""},
             {"video": "ruim", "aprovado": False, "publicado": "", "quando": "2026-12-09T09:00"}]
    portao(antes, itens, agora, checar=lambda i: [] if i["video"] == "bom" else ["falhou"], ler=lambda i: None, ler_legenda=lambda i: "",
           ler_foco=lambda i: {"bom": "dinheiro"}.get(i["video"], "dica"), abrir=lambda i, a: [])
    assert [i["aprovado"] for i in itens] == [False, True, False], itens
    assert itens[1]["quando"] == "2026-12-09T12:00" and itens[2]["quando"] == "" and itens[2]["reprovado"] == ["falhou"]
    # variedade: planos falsos em memória
    arco = lambda v: {"dados": {}, "arco": v}
    planos = {"a": ("mercearia", {"x", "y"}), "b": ("mercearia", {"z"}), "c": ("escola", {"x", "y"}), "d": ("escola", {"novo"}),
              "e": ("casa_noite", {"z", "w"}), "f": ("mercearia", {"x"})}
    global assinatura
    real, assinatura = assinatura, lambda p: planos[p]
    try:
        ler = lambda i: i["video"] if i["video"] in planos else None
        assinatura = lambda p: planos[p if isinstance(p, str) else p["id"]]
        arcos = {"a": "medo", "b": "noite", "e": "merenda", "f": "medo", "c": "orgulho", "d": "virada"}
        ler = lambda i: {"id": i["video"], "arco": arcos[i["video"]]} if i["video"] in planos else None
        hist = [{"video": "a"}, {"video": "b"}]
        assert any("repetido" in m for m in variedade({"video": "f"}, hist, ler))           # mercearia de novo
        assert any("efeitos repetidos" in m for m in variedade({"video": "c"}, [{"video": "a"}], ler))
        assert variedade({"video": "e"}, hist, ler) == []                                    # cenário novo
        assert variedade({"video": "d"}, hist, ler) == []
        assert any("novidade" in m for m in variedade({"video": "f"}, [{"video": "a"}, {"video": "e"}, {"video": "d"}], ler))
    finally:
        assinatura = real
    eps = {"a": {"n": 3, "liga": "Lia recebeu o calote de ontem", "gancho": "o fiscal vem amanhã conferir"},
           "b": {"n": 4, "liga": "o fiscal chegou e achou a caixa errada", "gancho": "quem paga a troca da entrega?"}}
    ler_ep = lambda i: {"episodio": eps[i["video"]]} if i["video"] in eps else ({"episodio": {}} if i["video"] == "sem" else None)
    assert continuidade({"video": "b"}, [{"video": "a"}], ler_ep) == []
    assert any("fora de ordem" in m for m in continuidade({"video": "a"}, [{"video": "b"}], ler_ep))
    assert any("liga" in m for m in continuidade({"video": "sem"}, [{"video": "a"}], ler_ep))
    # carrossel: horário próprio e tema novo
    car = [{"carrossel": "carrosseis/mei/v1", "aprovado": True, "publicado": "x", "quando": "2026-12-08T18:00"},
           {"carrossel": "carrosseis/ata/v1", "aprovado": False, "publicado": "", "quando": ""},
           {"carrossel": "carrosseis/mei/v2", "aprovado": False, "publicado": "", "quando": ""}]
    global _formato
    real_f, _formato = _formato, lambda i: {"carrosseis/mei/v1": "checklist", "carrosseis/ata/v1": "mito-verdade"}.get(i["carrossel"], "checklist")
    try:
        portao(car[:1], car, datetime(2026, 12, 8, 20, 0), checar=lambda i: [], ler=lambda i: None, ler_legenda=lambda i: "",
               ler_foco=lambda i: "dica", abrir=lambda i, a: [])
        assert any("formato checklist repetido" in m for m in variedade({"carrossel": "carrosseis/novo/v1"}, car[:1]))
    finally:
        _formato = real_f
    assert car[1]["aprovado"] and car[1]["quando"] == "2026-12-09T18:00", car[1]
    assert not car[2]["aprovado"] and "já foi carrossel" in car[2]["reprovado"][0], car[2]
    assert proximo_horario({"2026-12-09T12:00"}, agora, HORAS["carrossel"]) == "2026-12-09T18:00"  # não disputa com o Reel
    # texto: gancho e CTA
    leg = {"r1": "Ganhou o cliente? Calma.\nE você: o que te trava no prazo? Comenta aqui.",
           "r2": "A culpa é do pregoeiro? Às vezes.\nJá aconteceu com você? Conta aqui.",
           "r3": "Dá para vender sem loja? Dá.\nE você: o que te trava na dispensa? Comenta.",
           "r4": "“Pode entregar, eu assumo.” Cuidado.\nComo terminou a sua última entrega?"}
    lr = lambda i: leg.get(i["video"], "")
    ant = [{"video": "r1"}, {"video": "r2"}]
    assert any("3ª vez" in m for m in novidade_texto({"video": "r3"}, ant, lr))            # 3 perguntas seguidas
    assert any(m.startswith("CTA repete") for m in novidade_texto({"video": "r3"}, ant, lr))  # "e você: o que te trava"
    assert novidade_texto({"video": "r4"}, ant, lr) == []                                  # citação e CTA novo
    assert tipo_gancho("25% a mais no contrato.") == "número" and tipo_gancho("Ninguém te conta isso.") == "afirmação"
    # valor: foco obrigatório, sem 3 iguais seguidos, sem promessa
    focos = {"x1": "dinheiro", "x2": "dinheiro", "x3": "dinheiro", "x4": "ganhar", "x5": None}
    lf = lambda i: focos[i["video"]]
    assert any("3ª vez" in m for m in checar_foco({"video": "x3"}, [{"video": "x1"}, {"video": "x2"}], lf))
    assert checar_foco({"video": "x4"}, [{"video": "x1"}, {"video": "x2"}], lf) == []
    assert "foco" in checar_foco({"video": "x5"}, [], lf)[0]
    assert any("promete" in m for m in checar_legenda("Fonte: lei. Não orientação jurídica. Vitória garantida!"))
    assert not any("promete" in m for m in checar_legenda("Fonte: art. 96. A garantia contratual é de até 5%. não orientação jurídica"))
    from PIL import Image
    branco, cinza = Image.new("L", (36, 64), 255), Image.new("L", (36, 64), 200)
    assert diferenca(branco, branco) == 0 and diferenca(branco, cinza) > ABERTURA_MIN
    print("teste ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["teste"]:
        teste()
    elif sys.argv[1:2] == ["conferir"] and sys.argv[2].startswith("carrosseis/"):
        item = {"carrossel": sys.argv[2].rstrip("/")}
        fila_ = [i for i in json.loads(FILA.read_text()) if i.get("carrossel") != item["carrossel"]]
        motivos = checar(item) + variedade(item, fila_) + novidade_texto(item, fila_) + checar_foco(item, fila_) + abertura_nova(item, fila_) \
            + continuidade(item, fila_)
        print("\n".join(motivos) or "ok: passa no portão")
        sys.exit(1 if motivos else 0)
    elif sys.argv[1:2] == ["conferir"]:
        item = {"video": sys.argv[2].removeprefix(str(VIDEO) + "/"), "legenda": re.sub(r"-pub\.mp4$", "-legenda.txt", sys.argv[2])}
        fila_ = [i for i in json.loads(FILA.read_text()) if i.get("video") != item["video"]]
        motivos = checar(item) + variedade(item, fila_) + novidade_texto(item, fila_) + checar_foco(item, fila_) + abertura_nova(item, fila_) \
            + continuidade(item, fila_)
        print("\n".join(motivos) or "ok: passa no portão")
        sys.exit(1 if motivos else 0)
    else:
        itens = portao(json.loads(Path(sys.argv[1]).read_text()), json.loads(FILA.read_text()), datetime.now())
        FILA.write_text(json.dumps(itens, ensure_ascii=False, indent=1) + "\n")
