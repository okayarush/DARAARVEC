import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile } from "remotion";
import { FontGate } from "./components/kit";
import { Act01Tragedy } from "./Act01Tragedy";
import { Act03Reveal } from "./Act02Act03";
import { Act02Reported } from "./Act02Reported";
import { Act04Product, Act05Proof } from "./Act04Act05";
import { Act06Retro, Act07Manifesto } from "./Act06Act07";
import { Act08Arva } from "./Act08Arva";
import TL from "../assets/timeline.json";

const ACTS: [keyof typeof TL.acts, React.FC][] = [
  ["tragedy", Act01Tragedy], ["reported", Act02Reported], ["reveal", Act03Reveal], ["product", Act04Product],
  ["proof", Act05Proof], ["retro", Act06Retro], ["manifesto", Act07Manifesto], ["arva", Act08Arva],
];

export const Film: React.FC = () => (
  <FontGate>
    <AbsoluteFill style={{ background: "#0d0c0b" }}>
      {ACTS.map(([k, A]) => (
        <Sequence key={k} from={TL.acts[k][0]} durationInFrames={TL.acts[k][1] - TL.acts[k][0]} name={k}>
          <A />
        </Sequence>
      ))}
      <Audio src={staticFile("audio/mix.wav")} />
    </AbsoluteFill>
  </FontGate>
);
