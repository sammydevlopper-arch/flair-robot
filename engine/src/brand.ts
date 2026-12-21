import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";

export const C = {
  nuit: "#070B14",
  ardoise: "#111A2E",
  or: "#FFC83A",
  or2: "#FF9F1C",
  blanc: "#FFFFFF",
  vert: "#22E39A",
  rouge: "#FF4757",
  gris: "#9AA6C2",
};

export const TITLE = "Anton";
export const BODY = "Montserrat";

export const fontsReady = Promise.all([
  loadFont({ family: TITLE, url: staticFile("Anton.ttf") }),
  loadFont({ family: BODY, url: staticFile("Montserrat.ttf"), weight: "100 900" }),
]);

export type Badge = { abbr: string; name: string; c1: string; c2: string };
export type Word = [number, number, string];

export type Scene =
  | { kind: "hook"; start: number; badges: [Badge, Badge]; big: string; bigColor?: string; sub: string; pill: string; pillAt: number }
  | { kind: "reasons"; start: number; title: string; items: { l1: string; l2: string; at: number }[] }
  | { kind: "danger"; start: number; title: string; cards: { big: string; count?: number; prefix?: string; suffix?: string; l1: string; l2: string; at: number; color?: string }[] }
  | { kind: "verdict"; start: number; lines: { t: string; at: number; size?: number; color?: string }[]; ctas: { t: string; at: number; light?: boolean }[] };

export type MatchProps = {
  league: string;
  when: string;
  handle: string;
  voice: string;
  voiceOffset: number;
  total: number;
  glow: [string, string];
  words: Word[];
  scenes: Scene[];
};
