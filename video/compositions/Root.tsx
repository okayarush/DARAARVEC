import { Composition } from "remotion";
import { Film } from "./Film";
import TL from "../assets/timeline.json";

export const Root = () => (
  <Composition id="Film" component={Film} durationInFrames={TL.total} fps={TL.fps} width={1920} height={1080} />
);
