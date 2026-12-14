import { Composition, registerRoot } from "remotion";
import { Reel, metaReel } from "./Reel";

// Uma composição para todos os Reels: o plano escolhe quadros, voz e textos (--props='{"plano":"<id>"}').
const Raiz = () => (
  <Composition id="Reel" component={Reel} calculateMetadata={metaReel} defaultProps={{ plano: "exemplo-v1" }}
    durationInFrames={1} fps={30} width={1080} height={1920} />
);

registerRoot(Raiz);
