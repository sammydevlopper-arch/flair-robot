import { CalculateMetadataFunction, Composition } from "remotion";
import { Match, EndCard } from "./Match";
import { AbsoluteFill } from "remotion";
import { Background } from "./fx";
import { MatchProps, fontsReady } from "./brand";
import demo from "../props/demo.json";

const calculateMetadata: CalculateMetadataFunction<MatchProps> = async ({ props }) => {
  await fontsReady;
  return { durationInFrames: Math.round(props.total * 30) };
};

export const MyComposition = () => (
  <Composition
    id="Match"
    component={Match}
    durationInFrames={900}
    fps={30}
    width={1080}
    height={1920}
    defaultProps={demo as unknown as MatchProps}
    calculateMetadata={calculateMetadata}
  />
);

const StingComp: React.FC = () => (
  <AbsoluteFill>
    <Background glow={["#1F3A8C", "#8C6A1A"]} />
    <EndCard handle="@leflairfoot" />
  </AbsoluteFill>
);
export const Sting = () => (
  <Composition id="Sting" component={StingComp} durationInFrames={75} fps={30} width={1080} height={1920}
    calculateMetadata={async () => { await fontsReady; return {}; }} />
);

import { Picks, PicksProps, picksDuration } from "./Picks";
import picksDemo from "../props/picks_wa.json";
export const PicksComp = () => (
  <Composition id="Picks" component={Picks} durationInFrames={600} fps={30} width={1080} height={1920}
    defaultProps={picksDemo as unknown as PicksProps}
    calculateMetadata={async ({ props }) => { await fontsReady; return { durationInFrames: Math.round(picksDuration(props.picks.length) * 30) }; }} />
);

import { Rapid, RapidProps, rapidDuration } from "./Rapid";
import rapidDemo from "../props/rapid_26nov.json";
export const RapidComp = () => (
  <Composition id="Rapid" component={Rapid} durationInFrames={900} fps={30} width={1080} height={1920}
    defaultProps={rapidDemo as unknown as RapidProps}
    calculateMetadata={async ({ props }) => { await fontsReady; return { durationInFrames: Math.round(rapidDuration(props.matches.length, props.total) * 30) }; }} />
);

import { Deep, DeepProps, DeepPublic, toPublicDeep } from "./Deep";
import deepDemo from "../props/barca_celta.json";
export const DeepComp = () => (
  <Composition id="Deep" component={Deep} durationInFrames={1800} fps={30} width={1080} height={1920}
    defaultProps={deepDemo as unknown as DeepProps}
    calculateMetadata={async ({ props }) => { await fontsReady; return { durationInFrames: Math.round(props.total * 30) }; }} />
);

import deepPublicDemo from "../props/barca_celta_v2.json";
export const DeepPublicComp = () => (
  <Composition id="DeepPublic" component={DeepPublic} durationInFrames={1800} fps={30} width={1080} height={1920}
    defaultProps={deepPublicDemo as unknown as DeepProps}
    calculateMetadata={async ({ props }) => { await fontsReady; return { durationInFrames: Math.round(toPublicDeep(props).total * 30) }; }} />
);

import { Bilan, BilanProps } from "./Bilan";
import bilanDemo from "../props/bilan_demo.json";
export const BilanComp = () => (
  <Composition id="Bilan" component={Bilan} durationInFrames={600} fps={30} width={1080} height={1920}
    defaultProps={bilanDemo as unknown as BilanProps}
    calculateMetadata={async ({ props }) => { await fontsReady; return { durationInFrames: Math.round(props.total * 30) }; }} />
);

import { Quiz, QuizProps, quizFonts } from "./Quiz";
import quizDemo from "../props/quiz_demo.json";
export const QuizComp = () => (
  <Composition id="Quiz" component={Quiz} durationInFrames={900} fps={30} width={1080} height={1920}
    defaultProps={quizDemo as unknown as QuizProps}
    calculateMetadata={async ({ props }) => { await quizFonts; return { durationInFrames: Math.round(props.total * 30) }; }} />
);

import { Recap, RecapProps, recapFonts } from "./Recap";
import recapDemo from "../props/recap_demo.json";
export const RecapComp = () => (
  <Composition id="Recap" component={Recap} durationInFrames={900} fps={30} width={1080} height={1920}
    defaultProps={recapDemo as unknown as RecapProps}
    calculateMetadata={async ({ props }) => { await recapFonts; return { durationInFrames: Math.round(((props.intro?.dur || 0) + props.tl.total + (props.outroClip?.dur || 0)) * 30) }; }} />
);

import { AvantMatch, AvantMatchProps, avantFonts } from "./AvantMatch";
import avantDemo from "../props/avantmatch_demo.json";
export const AvantMatchComp = () => (
  <Composition id="AvantMatch" component={AvantMatch} durationInFrames={900} fps={30} width={1080} height={1920}
    defaultProps={avantDemo as unknown as AvantMatchProps}
    calculateMetadata={async ({ props }) => { await avantFonts; return { durationInFrames: Math.round(props.tl.total * 30) }; }} />
);

import { BilanAvis, BilanAvisProps } from "./BilanAvis";
const bilanAvisDemo: BilanAvisProps = { titre: "BILAN DE NOS AVIS DE VENDREDI", bons: 1, total_avis: 2, handle: "@lerecapfoot", marque: "Le Récap Foot",
  lignes: [{ home: { nom: "Arsenal", abbr: "ARS", c1: "#EF0107", c2: "#FFFFFF" }, away: { nom: "Brighton", abbr: "BHA", c1: "#0057B8", c2: "#FFFFFF" }, sh: 2, sa: 1, avis: "Arsenal ne perd pas", ok: true },
    { home: { nom: "Liverpool", abbr: "LIV", c1: "#C8102E", c2: "#F6EB61" }, away: { nom: "Man City", abbr: "MCI", c1: "#6CABDD", c2: "#1C2C5B" }, sh: 0, sa: 0, avis: "Les deux équipes marquent", ok: false }],
  tl: { lignes: [4, 7], fin: 10, total: 13 } };
export const BilanAvisComp = () => (
  <Composition id="BilanAvis" component={BilanAvis} durationInFrames={390} fps={30} width={1080} height={1920} defaultProps={bilanAvisDemo}
    calculateMetadata={async ({ props }) => { await avantFonts; return { durationInFrames: Math.round(props.tl.total * 30) }; }} />
);
