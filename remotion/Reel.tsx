/* Reel 9:16: quadros do Blender (blender/render3d.py) + voz (scripts/locucao_deepgram.py) + textos da marca por cima.
 * Tudo sai de dois arquivos, sem editar este código:
 *   public/blender/<plano>/ancoras.json  (o render grava: quadros, âncoras dos rótulos e o plano inteiro, com "tela")
 *   public/voz/<plano.dados.voz>.json     (tempos de cada fala e de cada palavra)
 * Render: npx remotion render remotion/index.ts Reel out/<id>.mp4 --props='{"plano":"<id>"}'
 * Texto entre y=264 e y=1470 e fora dos 150 px da direita: zona segura do Reels (scripts/conferir_3d.py confere). */
import type { CSSProperties } from "react";
import { AbsoluteFill, Audio, Img, Sequence, spring, staticFile, useCurrentFrame, type CalculateMetadataFunction } from "remotion";
import { loadFont as loadTitulo } from "@remotion/google-fonts/Poppins";
import { loadFont as loadCorpo } from "@remotion/google-fonts/Inter";
import marca from "../marca.json";
import rosto from "../blender/rosto.json";

// Fontes: troque aqui (qualquer fonte de @remotion/google-fonts).
const { fontFamily: TITULO } = loadTitulo("normal", { weights: ["700", "800"], subsets: ["latin", "latin-ext"] });
const { fontFamily: CORPO } = loadCorpo("normal", { weights: ["400", "700"], subsets: ["latin", "latin-ext"] });

const FPS = 30;
const C = { primaria: "#3F3D99", tinta: "#1E1B3A", texto: "#5E5A7A", pastel: "#F1F0FA", claro: "#DEDCF3", branco: "#FFFFFF",
  acento: "#FF8F6B", marfim: "#FFFDF8", ...(marca.cores as Record<string, string>) };
const AREA: CSSProperties = { position: "absolute", left: 80, right: 150 };
const CONTORNO = [[0, 3], [0, -3], [3, 0], [-3, 0], [3, 3], [-3, -3], [3, -3], [-3, 3]].map(([x, y]) => `${x}px ${y}px 0 #0B1E20`).join(", ") + ", 0 10px 26px rgba(0,0,0,.45)";
const NOMES = Object.fromEntries(Object.entries(rosto.personagens as Record<string, { nome?: string }>).map(([k, v]) => [k, v.nome ?? k]));

type Bloco = { texto: string; ini: number; fim: number };
type Linha = { quem?: string; nota?: string; audio: number; ini: number; fim: number; blocos: Bloco[] };
type Voz = { linhas: Linha[]; fim: number };
export type Ancora = { texto: string; estilo: "callout" | "valor" | "rotulo"; ini: number; fim: number | null; pontos: [number, number][] };
type Fecho = { titulo: string; destaque: string; botao: string };
type Plano = { id: string; dinamico?: boolean; dados: { voz: string; ritmo?: number; elenco?: string[] };
  tela?: { titulo?: string; chave?: string[]; fonte?: string; fecho?: Fecho } };
export type PropsReel = { plano: string; quadros?: number; ancoras?: Ancora[]; p?: Plano; voz?: Voz };

const suave = (x: number) => { const k = Math.min(1, Math.max(0, x)); return k * k * (3 - 2 * k); };
const entre = (t: number, a: number, b: number) => suave((t - a) / (b - a));
const mola = (t: number, t0: number, stiffness = 170, damping = 16) => (t < t0 ? 0 : spring({ frame: (t - t0) * FPS, fps: FPS, config: { damping, stiffness, mass: 1 } }));
const surge = (t: number, t0: number, dy = 40): CSSProperties => { const i = mola(t, t0, 200, 18); return { opacity: Math.min(1, i * 1.6), transform: `translateY(${(1 - i) * dy}px)`, visibility: t < t0 ? "hidden" : "visible" }; };
const limpa = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}%$]/gu, "");

function preparar(voz: Voz, ritmo: number, vivo: boolean) {
  const r = (x: number) => x / ritmo;  // a voz toca acelerada pelo ritmo
  const L = voz.linhas.map((l) => ({ ...l, audio: r(l.audio), ini: r(l.ini), fim: r(l.fim), blocos: l.blocos.map((b) => ({ texto: b.texto, ini: r(b.ini), fim: r(b.fim) })) }));
  const blocos = L.flatMap((l, n) => l.blocos.map((b, i) => ({ ...b, n, fim: i === l.blocos.length - 1 ? l.fim + 0.2 : b.fim })));
  return { L, blocos, fim: r(voz.fim) + (vivo ? 1.2 : 2.5) };
}

export const metaReel: CalculateMetadataFunction<PropsReel> = async ({ props }) => {
  const { quadros, ancoras, plano: p } = await (await fetch(staticFile(`blender/${props.plano}/ancoras.json`))).json();
  const voz: Voz = await (await fetch(staticFile(`voz/${p.dados.voz}.json`))).json();
  const { fim } = preparar(voz, p.dados.ritmo ?? 1, !!p.dinamico);
  return { durationInFrames: Math.ceil(fim * FPS), props: { ...props, quadros, ancoras, p, voz } };
};

export function Reel({ quadros = 1, ancoras = [], p, voz }: PropsReel) {
  const f = useCurrentFrame(), t = f / FPS;
  if (!p || !voz) return null;
  const ritmo = p.dados.ritmo ?? 1, vivo = !!p.dinamico, tela = p.tela ?? {};
  const fecho: Fecho = tela.fecho ?? (marca.fecho as Fecho);
  const chave = new Set((tela.chave ?? []).map(limpa));
  const primeiro = p.dados.elenco?.[0] ?? "lia";
  const { L, blocos } = preparar(voz, ritmo, vivo);
  const ult = L.length - 1, tFecho = L[ult].ini - 0.15;
  const bloco = blocos.find((x, n) => t >= (n === 0 ? 0 : x.ini) && t < x.fim);
  const fala = bloco ? L[bloco.n] : undefined;
  const fim = L[ult].blocos, aFecho = entre(t, tFecho, tFecho + 0.4), botao = fim[fim.length - 1].ini;
  const tDestaque = fim.length > 2 ? fim[1].ini - 0.1 : tFecho + 0.1;  // cada trecho falado do fecho revela um elemento
  const cortes = L.slice(1, ult).map((l) => l.audio - 0.08);
  return (
    <AbsoluteFill style={{ background: C.marfim, overflow: "hidden" }}>
      <Img src={staticFile(`blender/${p.id}/${String(Math.min(f + 1, quadros)).padStart(4, "0")}.jpg`)} style={{ width: "100%", height: "100%" }} />
      {t < tFecho && ancoras.map((a, i) => <Rotulo key={i} a={a} f={f} />)}
      {t < tFecho && (
        <>
          {tela.titulo && (
            <div style={{ ...AREA, top: 264, background: "rgba(255,253,248,.94)", borderRadius: 30, padding: "22px 30px 26px", boxShadow: "0 12px 40px rgba(17,41,43,.18)" }}>
              <Img src={staticFile(marca.logo)} style={{ height: 40, display: "block" }} />
              <div style={{ fontFamily: TITULO, fontWeight: 800, fontSize: 66, lineHeight: 1.02, letterSpacing: -0.5, color: C.primaria, marginTop: 12 }}>{tela.titulo}</div>
            </div>
          )}
          {bloco && fala && (
            <>
              {fala.quem && (
                <div style={{ ...AREA, top: 1090, textAlign: "center" }}>
                  <span style={{ display: "inline-block", background: fala.quem === primeiro ? C.primaria : C.acento, color: fala.quem === primeiro ? C.branco : C.tinta, borderRadius: 14, padding: "8px 22px", fontFamily: CORPO, fontWeight: 700, fontSize: 32, letterSpacing: 1, ...surge(t, fala.audio - 0.05, 16) }}>{NOMES[fala.quem] ?? fala.quem}</span>
                </div>
              )}
              <div style={{ ...AREA, top: 1160, fontFamily: TITULO, fontWeight: 800, fontSize: 96, lineHeight: 1.04, letterSpacing: -1, textAlign: "center", color: C.branco, textShadow: CONTORNO, transform: `scale(${0.9 + 0.1 * mola(t, bloco.ini, 420, 22)})` }}>
                {bloco.texto.split(" ").map((w, n) => <span key={n} style={{ color: chave.has(limpa(w)) ? C.acento : C.branco }}>{w} </span>)}
              </div>
            </>
          )}
          {fala?.nota && (
            <div style={{ ...AREA, top: 1420, textAlign: "center", ...surge(t, fala.audio + 0.25, 24) }}>
              <span style={{ display: "inline-block", background: C.branco, color: C.texto, borderRadius: 14, padding: "10px 22px", fontFamily: CORPO, fontWeight: 700, fontSize: 30, boxShadow: "0 6px 20px rgba(17,41,43,.15)" }}>{fala.nota}</span>
            </div>
          )}
        </>
      )}
      {t >= tFecho && (
        <AbsoluteFill style={{ background: C.pastel, opacity: aFecho }}>
          {vivo && <Confete t={t - tFecho} />}
          <div style={{ ...AREA, top: 330, transformOrigin: "0 0", transform: vivo ? `scale(${1 + 0.035 * entre(t, tFecho, tFecho + 6)})` : undefined }}>
            <Img src={staticFile(marca.logo)} style={{ height: 80, display: "block" }} />
            <div style={{ fontFamily: TITULO, fontWeight: 800, fontSize: 100, lineHeight: 1, letterSpacing: -2, color: C.tinta, marginTop: 44, ...surge(t, tFecho + 0.1) }}>
              {fecho.titulo}<span style={{ display: "block", color: C.primaria, marginTop: 18, ...surge(t, tDestaque, 30) }}>{fecho.destaque}</span>
            </div>
            <div style={{ display: "inline-block", background: C.primaria, color: C.branco, borderRadius: 26, padding: "22px 38px", marginTop: 44, fontFamily: TITULO, fontWeight: 800, fontSize: 52, ...surge(t, botao - 0.1, 30), ...(vivo && t > botao + 0.4 ? { transform: `scale(${1 + 0.07 * Math.sin((t - botao) * 6)})` } : {}) }}>{fecho.botao}</div>
            <div style={{ fontFamily: CORPO, fontSize: 28, lineHeight: 1.32, color: C.tinta, marginTop: 56 }}>{[tela.fonte, marca.aviso].filter(Boolean).join(" ")}</div>
          </div>
        </AbsoluteFill>
      )}
      {L.map((l, n) => (
        <Sequence key={n} from={Math.round(l.audio * FPS)}>
          <Audio src={staticFile(`voz/${p.dados.voz}/${String(n).padStart(2, "0")}.mp3`)} playbackRate={ritmo} />
        </Sequence>
      ))}
      <Audio src={staticFile("sons/trilha.wav")} volume={0.09} loop />
      {cortes.map((c, n) => (
        <Sequence key={n} from={Math.round(c * FPS)} durationInFrames={FPS * 2}>
          <Audio src={staticFile("sons/whoosh.wav")} volume={0.18} />
        </Sequence>
      ))}
      <Sequence from={Math.round(tFecho * FPS)} durationInFrames={FPS * 2}>
        <Audio src={staticFile("sons/ding.wav")} volume={0.35} />
      </Sequence>
    </AbsoluteFill>
  );
}

/* Rótulo que acompanha um ponto do 3D quadro a quadro. callout: ponto e linha até uma coluna fora do objeto;
 * valor e rotulo: texto preso ao ponto. O lado do callout é decidido uma vez, para não pular no meio do vídeo. */
function Rotulo({ a, f }: { a: Ancora; f: number }) {
  const f0 = Math.round(a.ini * FPS);
  if (f < f0 || (a.fim != null && f >= a.fim * FPS)) return null;
  const [x, y] = a.pontos[Math.min(f, a.pontos.length - 1)];
  const k = spring({ frame: f - f0, fps: FPS, config: { damping: 18, stiffness: 200 } });
  if (a.estilo !== "callout") {
    const valor = a.estilo === "valor";
    return (
      <div style={{ position: "absolute", left: x, top: y, transform: `translate(-50%, ${valor ? "-100%" : "0"}) translateY(${(1 - k) * 16}px)`, opacity: Math.min(1, k * 1.6), whiteSpace: "nowrap",
        fontFamily: valor ? TITULO : CORPO, fontWeight: valor ? 800 : 700, fontSize: valor ? 52 : 30, color: valor ? C.tinta : C.primaria }}>{a.texto}</div>
    );
  }
  const COLUNA = 300, margem = 80, xCol = 1080 - 150 - COLUNA;
  const direita = Math.max(...a.pontos.slice(f0).map((q) => q[0])) < xCol - 40;
  const fimLinha = x + ((direita ? xCol - 14 : margem + COLUNA + 14) - x) * k;
  return (
    <>
      <div style={{ position: "absolute", left: x - 9, top: y - 9, width: 18, height: 18, borderRadius: 9, background: C.primaria, boxShadow: `0 0 0 5px ${C.primaria}33`, transform: `scale(${k})` }} />
      <div style={{ position: "absolute", left: Math.min(x, fimLinha), top: y - 1.5, width: Math.abs(fimLinha - x), height: 3, background: C.primaria }} />
      <div style={{ position: "absolute", top: y, width: COLUNA, ...(direita ? { left: xCol } : { left: margem, textAlign: "right" as const }),
        transform: `translateY(-50%) translateX(${(1 - k) * (direita ? -12 : 12)}px)`, opacity: Math.min(1, k * 1.6),
        fontFamily: TITULO, fontWeight: 700, fontSize: 42, lineHeight: 1.08, color: C.branco, textShadow: CONTORNO }}>{a.texto}</div>
    </>
  );
}

/* Confete 2D do cartão final: mantém o quadro vivo até o fim. */
function Confete({ t }: { t: number }) {
  const cores = [C.primaria, C.acento, "#C93B3B", C.branco];
  return (
    <>
      {Array.from({ length: 46 }, (_, i) => {
        const r = (n: number) => ((Math.sin(i * 12.9898 + n * 78.233) * 43758.5453) % 1 + 1) % 1;  // pseudoaleatório fixo
        const y = -80 + ((r(1) * 2100 + t * (260 + 220 * r(2))) % 2100);
        const x = r(3) * 1080 + 40 * Math.sin(t * (1 + r(4) * 2) + i);
        return <div key={i} style={{ position: "absolute", left: x, top: y, width: 18 + 14 * r(5), height: 10 + 6 * r(6), borderRadius: 3,
          background: cores[i % cores.length], opacity: 0.85, transform: `rotate(${(r(7) * 360 + t * (120 + 240 * r(8))) % 360}deg)` }} />;
      })}
    </>
  );
}
