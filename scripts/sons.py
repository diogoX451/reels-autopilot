"""Gera efeitos sonoros e a trilha de fundo do vídeo, só com a biblioteca padrão (sem direitos de terceiros).
Uso: python3 scripts/sons.py
ponytail: síntese simples (senos + ruído); trocar por trilha da Meta Sound Collection se quiser mais acabamento."""
import math, pathlib, random, struct, wave

TAXA = 44100
SAIDA = pathlib.Path(__file__).resolve().parent.parent / "public" / "sons"


def salvar(nome, amostras):
    SAIDA.mkdir(parents=True, exist_ok=True)
    pico = max(1e-9, max(abs(a) for a in amostras))
    with wave.open(str(SAIDA / nome), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(b"".join(struct.pack("<h", int(a / pico * 0.9 * 32767)) for a in amostras))


def n(seg):
    return int(seg * TAXA)


def whoosh(dur=0.35):
    random.seed(1)
    out, y = [], 0.0
    for i in range(n(dur)):
        p = i / n(dur)
        alfa = 0.02 + 0.5 * math.sin(math.pi * p)  # filtro abre e fecha
        y += alfa * (random.uniform(-1, 1) - y)
        out.append(y * math.sin(math.pi * p))
    return out


def impacto(dur=0.6):
    random.seed(2)
    return [(math.sin(2 * math.pi * (70 - 30 * i / n(dur)) * i / TAXA) + 0.4 * random.uniform(-1, 1) * math.exp(-i / n(0.03))) * math.exp(-i / n(0.15)) for i in range(n(dur))]


def pop(dur=0.12):
    return [math.sin(2 * math.pi * (700 + 900 * i / n(dur)) * i / TAXA) * math.exp(-i / n(0.04)) for i in range(n(dur))]


def ding(dur=0.9):
    return [(math.sin(2 * math.pi * 1320 * i / TAXA) + 0.6 * math.sin(2 * math.pi * 1760 * i / TAXA) * (i > n(0.09))) * math.exp(-i / n(0.25)) for i in range(n(dur))]


def tecla(dur=0.03):
    random.seed(3)
    return [random.uniform(-1, 1) * math.exp(-i / n(0.006)) for i in range(n(dur))]


def trilha(dur=33.0, virada=10.0):
    """Antes da virada: drone grave e pulso de coração (tensão). Depois: acordes em lá menor → fá → dó → sol, 100 bpm."""
    batida = 60 / 100
    acordes = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (130.81, 164.81, 196.0), (196.0, 246.94, 293.66)]
    out = []
    for i in range(n(dur)):
        t = i / TAXA
        if t < virada:
            fase = t % (batida * 2)
            coracao = sum(math.sin(2 * math.pi * 55 * (fase - d)) * math.exp(-(fase - d) / 0.08) for d in (0, 0.22) if fase >= d)
            s = 0.35 * math.sin(2 * math.pi * 55 * t) * (0.6 + 0.4 * math.sin(2 * math.pi * 0.25 * t)) + 0.8 * coracao
        else:
            tt = t - virada
            acorde = acordes[int(tt / (batida * 4)) % 4]
            pad = sum(math.sin(2 * math.pi * f * tt) for f in acorde) / 3
            fase = tt % batida
            bumbo = math.sin(2 * math.pi * (60 - 20 * fase) * fase) * math.exp(-fase / 0.09)
            chimbal = random.uniform(-1, 1) * math.exp(-((tt + batida / 2) % batida) / 0.01)
            s = 0.45 * pad * min(1, tt / 0.8) + 0.7 * bumbo + 0.08 * chimbal
        out.append(s * min(1, (dur - t) / 1.5))  # fade out
    return out


if __name__ == "__main__":
    random.seed(4)
    for nome, gerar in [("whoosh.wav", whoosh), ("impacto.wav", impacto), ("pop.wav", pop), ("ding.wav", ding), ("tecla.wav", tecla), ("trilha.wav", trilha)]:
        salvar(nome, gerar())
        print("ok", nome)
