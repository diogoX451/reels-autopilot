#!/usr/bin/env python3
"""QA dos Reels antes de publicar: formato, volume, silêncio, tela preta e fala ouvida × roteiro.

  python3 scripts/qa_video.py                  (itens não publicados de fila.json)
  python3 scripts/qa_video.py out/a.mp4 ...    (arquivos escolhidos)
  python3 scripts/qa_video.py normalizar out/a.mp4 ...   (cria out/a-pub.mp4 em -16 LUFS e mede; publique a cópia)
  python3 scripts/qa_video.py falas [nome]    (compara o que o reconhecimento ouviu com o texto, em public/voz/*.json)
  python3 scripts/qa_video.py teste

Requer ffmpeg. Sai com código 1 se algo reprovar. Não substitui assistir: não vê texto cortado nem ouve pronúncia.
ponytail: limites fixos abaixo; ajuste se o Instagram mudar a normalização (hoje perto de -14 LUFS).
"""
import difflib, json, re, subprocess, sys, unicodedata
from pathlib import Path

VIDEO = Path(__file__).resolve().parents[1]
LUFS = (-19.0, -11.0)   # volume integrado aceito
PICO = -0.5             # dBFS; acima disso pode distorcer
PRETO = 0.5             # segundos de tela preta tolerados no total
SILENCIO = 2.0          # segundos seguidos sem som
DURACAO = (5, 90)
PARECIDO = 0.8          # fala ouvida × texto


def medir(arquivo):
    p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(arquivo)],
                                  capture_output=True, text=True, check=True).stdout)
    v = next((s for s in p["streams"] if s["codec_type"] == "video"), None)
    tem_audio = any(s["codec_type"] == "audio" for s in p["streams"])
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(arquivo), "-vf", "blackdetect=d=0.2:pix_th=0.08"]
    if tem_audio:
        cmd += ["-af", f"ebur128=peak=sample,silencedetect=noise=-50dB:d={SILENCIO}"]
    log = subprocess.run(cmd + ["-f", "null", "-"], capture_output=True, text=True).stderr
    ultimo = lambda padrao: (re.findall(padrao, log) or [None])[-1]
    return {
        "tamanho": f'{v["width"]}x{v["height"]}' if v else "sem vídeo",
        "duracao": float(p["format"]["duration"]),
        "lufs": float(ultimo(r"I:\s+(-?[\d.]+) LUFS")) if tem_audio and ultimo(r"I:\s+(-?[\d.]+) LUFS") else None,
        "pico": float(ultimo(r"Peak:\s+(-?[\d.]+) dBFS")) if tem_audio and ultimo(r"Peak:\s+(-?[\d.]+) dBFS") else None,
        "preto": sum(map(float, re.findall(r"black_duration:([\d.]+)", log))),
        "silencios": len(re.findall(r"silence_start", log)),
    }


def problemas(m):
    p = []
    if m["tamanho"] != "1080x1920": p.append(f'tamanho {m["tamanho"]}')
    if not DURACAO[0] <= m["duracao"] <= DURACAO[1]: p.append(f'duração {m["duracao"]:.0f}s')
    if m["lufs"] is None: p.append("sem áudio")
    elif not LUFS[0] <= m["lufs"] <= LUFS[1]: p.append(f'volume {m["lufs"]} LUFS')
    if m["pico"] is not None and m["pico"] > PICO: p.append(f'pico {m["pico"]} dBFS')
    if m["preto"] > PRETO: p.append(f'tela preta {m["preto"]:.1f}s')
    if m["silencios"]: p.append(f'{m["silencios"]} silêncio(s) de {SILENCIO:.0f}s+')
    return p


def normalizar(arquivo):
    """Cria <nome>-pub.mp4 com o volume em -16 LUFS. A imagem é copiada sem recompressão; o original fica intacto."""
    destino = arquivo.with_name(arquivo.stem + "-pub.mp4")
    ganho = -16 - medir(arquivo)["lufs"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(arquivo), "-c:v", "copy", "-af", f"volume={ganho:.1f}dB,alimiter=limit=0.8:level=false",
                    "-c:a", "aac", "-b:a", "192k", str(destino)], check=True)
    return destino


def limpo(texto):
    s = unicodedata.normalize("NFD", texto.lower().replace(" / ", " "))
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in s if unicodedata.category(c) != "Mn")).split()


def parecido(texto, ouvido):
    return difflib.SequenceMatcher(None, limpo(texto), limpo(ouvido)).ratio()


def falas(nome="*"):
    ruins = 0
    for arq in sorted((VIDEO / "public" / "voz").glob(f"{nome}.json")):
        linhas = json.loads(arq.read_text()).get("linhas") if arq.read_text().lstrip().startswith("{") else None
        for n, l in enumerate(linhas or []):
            if "palavras" not in l: break
            ouvido = " ".join(w["t"] for w in l["palavras"])
            if parecido(l["texto"], ouvido) < PARECIDO:
                ruins += 1
                print(f'{arq.stem} fala {n}\n  texto:  {l["texto"].replace(" / ", " ")}\n  ouvido: {ouvido}')
    print(f"{ruins} fala(s) para ouvir. Número por extenso e nome próprio costumam ser alarme falso.")
    return ruins


def main():
    args = sys.argv[1:]
    if args == ["teste"]:
        assert parecido("Eu entrego / pra creche.", "eu entrego pra creche") == 1
        assert parecido("Eu entrego pra creche", "eu me entrego no topo") < PARECIDO
        assert problemas({"tamanho": "1080x1920", "duracao": 30, "lufs": -14, "pico": -1, "preto": 0, "silencios": 0}) == []
        assert len(problemas({"tamanho": "720x1280", "duracao": 120, "lufs": -30, "pico": 0, "preto": 2, "silencios": 1})) == 6
        return print("teste ok")
    if args[:1] == ["falas"]:
        sys.exit(1 if falas(*args[1:2]) else 0)
    if args[:1] == ["normalizar"]:
        args = [str(normalizar(Path(a))) for a in args[1:]]  # e segue para medir as cópias
    arquivos = [Path(a) for a in args] or [VIDEO / i["video"] for i in json.loads((VIDEO / "fila.json").read_text()) if not i["publicado"]]
    reprovados = 0
    for a in arquivos:
        m = medir(a)
        p = problemas(m)
        reprovados += bool(p)
        print(f'{"REPROVA" if p else "ok     "} {a.name:38} {m["duracao"]:5.1f}s  {m["lufs"]} LUFS  pico {m["pico"]}  ' + "; ".join(p))
    sys.exit(1 if reprovados else 0)


if __name__ == "__main__":
    main()
