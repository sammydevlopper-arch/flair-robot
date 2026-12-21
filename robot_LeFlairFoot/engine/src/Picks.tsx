import React from "react";
import { AbsoluteFill, Sequence, interpolate, staticFile, useVideoConfig } from "remotion";
import { Audio } from "@remotion/media";
import { C, TITLE, BODY } from "./brand";
import { Background, Card, Mark, Pill, Rise, Shine, TeamBadge, Title, ramp, useSpr, useT } from "./fx";
import { EndCard } from "./Match";

export type Team = { abbr: string; name: string; c1: string; c2: string };
export type Pick = { home: Team; away: Team; time: string; pick: string; odd?: string; stars: number; reason: string };
export type PicksProps = {
  league: string; when: string; handle: string; showOdds: boolean;
  hookBig: string; hookSub: string; picks: Pick[]; totalOdd?: string; cta: string; glow: [string, string];
};

const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const HOOK = 2.6, PER = 3.7, SUM = 3.8, END = 1.4, TR = 0.3;
export const picksDuration = (n: number) => HOOK + n * PER + SUM + END;

const Wrap: React.FC<{ dur: number; children: React.ReactNode; first?: boolean }> = ({ dur, children, first }) => {
  const t = useT();
  const inP = first ? 1 : ramp(t, 0, TR);
  const outP = interpolate(t, [dur - 0.02, dur + TR], [0, 1], cl);
  const s = (0.86 + 0.14 * inP) * (1 + 0.28 * outP) * (1 + 0.03 * Math.min(1, t / dur));
  const blur = (1 - inP) * 14 + outP * 14;
  return <AbsoluteFill style={{ scale: String(s), opacity: Math.min(inP * 1.4, 1 - outP), filter: blur > 0.3 ? `blur(${blur}px)` : undefined }}>{children}</AbsoluteFill>;
};

const Stars: React.FC<{ n: number; at: number; size?: number }> = ({ n, at, size = 64 }) => (
  <div style={{ display: "flex", gap: 14 }}>
    {[0, 1, 2].map((i) => <Star key={i} on={i < n} at={at + i * 0.12} size={size} />)}
  </div>
);
const Star: React.FC<{ on: boolean; at: number; size: number }> = ({ on, at, size }) => {
  const p = useSpr(at, 8);
  return <span style={{ fontSize: size, lineHeight: 1, color: on ? C.or : "rgba(255,255,255,0.18)", scale: String(0.3 + 0.7 * p), opacity: p,
    textShadow: on ? `0 0 24px ${C.or}` : "none", fontFamily: "DejaVu Sans, sans-serif" }}>★</span>;
};

const Hook: React.FC<{ p: PicksProps }> = ({ p }) => {
  const big = useSpr(0, 9, 0.5);
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", paddingBottom: 120 }}>
      <div style={{ scale: String(0.8 + 0.2 * big) }}>
        <Shine at={0.7}><span style={{ fontFamily: TITLE, fontSize: 240, color: C.or, lineHeight: 0.95, textShadow: `0 0 70px ${C.or}66` }}>{p.hookBig}</span></Shine>
      </div>
      <Rise at={0.25}><span style={{ fontFamily: TITLE, fontSize: 96, color: C.blanc }}>{p.hookSub}</span></Rise>
      <div style={{ marginTop: 50, opacity: ramp(useT(), 0.9, 0.4) }}><Pill size={40}>{p.when}</Pill></div>
    </AbsoluteFill>
  );
};

const PickScene: React.FC<{ k: number; pk: Pick; showOdds: boolean }> = ({ k, pk, showOdds }) => {
  const t = useT();
  const b1 = useSpr(0.05), b2 = useSpr(0.15), vs = useSpr(0.25, 9), pick = useSpr(0.55, 9, 0.5), odd = useSpr(1.0, 8);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 400 }}>
      <Pill size={34}>{`${showOdds ? "PRONO" : "MATCH"} ${k + 1}  •  ${pk.time}`}</Pill>
      <div style={{ display: "flex", alignItems: "center", gap: 60, marginTop: 60 }}>
        {[{ tm: pk.home, p: b1, d: -1 }, null, { tm: pk.away, p: b2, d: 1 }].map((x, i) => x ? (
          <div key={i} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 16, translate: `${(1 - x.p) * 360 * x.d}px ${7 * Math.sin(t * 2.2 + i)}px`, opacity: Math.min(1, x.p * 2) }}>
            <TeamBadge abbr={x.tm.abbr} c1={x.tm.c1} c2={x.tm.c2} size={190} />
            <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 34, color: C.blanc, letterSpacing: 1 }}>{x.tm.name}</span>
          </div>
        ) : <span key={i} style={{ fontFamily: TITLE, fontSize: 84, color: C.or, scale: String(2 - vs), opacity: vs }}>VS</span>)}
      </div>
      <div style={{ marginTop: 70, scale: String(1.5 - 0.5 * pick), opacity: Math.min(1, pick * 2), filter: `blur(${(1 - Math.min(1, pick)) * 8}px)` }}>
        <Card accent={C.vert} glow={1} style={{ width: 900, padding: "36px 40px 36px 60px" }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <div>
              <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 30, color: C.gris, letterSpacing: 3 }}>{showOdds ? "MON PRONO" : "MON AVIS"}</div>
              <Shine at={1.1}><div style={{ fontFamily: TITLE, fontSize: 92, color: C.blanc, lineHeight: 1.05 }}>{pk.pick}</div></Shine>
            </div>
            {showOdds && pk.odd ? (
              <div style={{ scale: String(0.5 + 0.5 * odd), opacity: odd, textAlign: "center" }}>
                <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 24, color: C.gris, letterSpacing: 2 }}>COTE</div>
                <div style={{ fontFamily: TITLE, fontSize: 96, color: C.or, lineHeight: 1, textShadow: `0 0 30px ${C.or}77` }}>{pk.odd}</div>
              </div>
            ) : null}
          </div>
        </Card>
      </div>
      <div style={{ marginTop: 50, display: "flex", flexDirection: "column", alignItems: "center", gap: 22 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 22 }}>
          <span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 32, color: C.gris, letterSpacing: 2, opacity: ramp(t, 1.2, 0.3) }}>CONFIANCE</span>
          <Stars n={pk.stars} at={1.3} />
        </div>
        <Rise at={1.7}><span style={{ fontFamily: BODY, fontWeight: 700, fontSize: 40, color: C.blanc, textAlign: "center", display: "block", maxWidth: 900 }}>{pk.reason}</span></Rise>
      </div>
    </AbsoluteFill>
  );
};

const Summary: React.FC<{ p: PicksProps }> = ({ p }) => {
  const t = useT();
  const tot = useSpr(1.3, 8, 0.5);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 400 }}>
      <Title text={p.showOdds ? "LE COMBINÉ DU SOIR" : "MES PICKS DU SOIR"} at={0} size={100} />
      <div style={{ display: "flex", flexDirection: "column", gap: 24, marginTop: 50 }}>
        {p.picks.map((pk, i) => <SumRow key={i} pk={pk} at={0.2 + i * 0.18} showOdds={p.showOdds} />)}
      </div>
      {p.showOdds && p.totalOdd ? (
        <div style={{ marginTop: 50, scale: String(0.5 + 0.5 * tot), opacity: tot, display: "flex", alignItems: "center", gap: 26 }}>
          <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 40, color: C.gris, letterSpacing: 2 }}>COTE TOTALE</span>
          <Shine at={1.8}><span style={{ fontFamily: TITLE, fontSize: 130, color: C.or, lineHeight: 1, textShadow: `0 0 40px ${C.or}88` }}>{p.totalOdd}</span></Shine>
        </div>
      ) : null}
      <div style={{ marginTop: 50, scale: String(0.8 + 0.2 * useSpr(2.0, 9)), opacity: ramp(t, 2.0, 0.3) }}><Pill size={38}>{p.cta}</Pill></div>
    </AbsoluteFill>
  );
};
const SumRow: React.FC<{ pk: Pick; at: number; showOdds: boolean }> = ({ pk, at, showOdds }) => {
  const p = useSpr(at, 12);
  return (
    <div style={{ translate: `${(1 - p) * 300}px 0px`, opacity: Math.min(1, p * 1.5) }}>
      <Card accent={C.vert} style={{ width: 920, padding: "24px 36px 24px 52px" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div>
            <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 30, color: C.gris }}>{`${pk.home.name} – ${pk.away.name}  •  ${pk.time}`}</div>
            <div style={{ fontFamily: TITLE, fontSize: 60, color: C.blanc, lineHeight: 1.1 }}>{pk.pick}</div>
          </div>
          {showOdds && pk.odd ? <span style={{ fontFamily: TITLE, fontSize: 70, color: C.or }}>{pk.odd}</span> : <Stars n={pk.stars} at={at + 0.2} size={44} />}
        </div>
      </Card>
    </div>
  );
};

const Header: React.FC<{ p: PicksProps; total: number }> = ({ p, total }) => {
  const t = useT();
  return (
    <AbsoluteFill style={{ padding: "120px 70px 0", opacity: ramp(t, 0, 0.5) }}>
      <div style={{ height: 8, borderRadius: 8, background: "rgba(255,255,255,0.14)", overflow: "hidden" }}>
        <div style={{ height: 8, width: `${Math.min(100, (t / total) * 100)}%`, background: `linear-gradient(90deg, ${C.or}, ${C.or2})` }} />
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 26 }}>
        <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 32, color: C.or, letterSpacing: 2 }}>{p.league}</div>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}><Mark size={72} /><span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 30, color: C.blanc }}>{p.handle}</span></div>
      </div>
    </AbsoluteFill>
  );
};

const Footer: React.FC<{ showOdds: boolean }> = ({ showOdds }) => (
  <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 330 }}>
    <span style={{ fontFamily: BODY, fontWeight: 600, fontSize: 26, color: "rgba(255,255,255,0.55)" }}>
      {showOdds ? "Cotes indicatives • 18+ • Joue de façon responsable" : "Avis personnel • 18+"}
    </span>
  </AbsoluteFill>
);

export const Picks: React.FC<PicksProps> = (p) => {
  const { fps } = useVideoConfig();
  const total = picksDuration(p.picks.length);
  const starts = [0, ...p.picks.map((_, i) => HOOK + i * PER), HOOK + p.picks.length * PER];
  const endStart = total - END;
  const hits: number[] = [0.05];
  p.picks.forEach((_, i) => { const s = HOOK + i * PER; hits.push(s + 0.55, s + 1.0); });
  hits.push(starts[starts.length - 1] + 1.3);
  return (
    <AbsoluteFill style={{ backgroundColor: C.nuit }}>
      <Background glow={p.glow} />
      {starts.map((st, i) => {
        const en = i + 1 < starts.length ? starts[i + 1] : endStart;
        return (
          <Sequence key={i} from={Math.round(st * fps)} durationInFrames={Math.round((en - st + TR) * fps)} layout="absolute-fill">
            <Wrap dur={en - st} first={i === 0}>
              {i === 0 ? <Hook p={p} /> : i <= p.picks.length ? <PickScene k={i - 1} pk={p.picks[i - 1]} showOdds={p.showOdds} /> : <Summary p={p} />}
            </Wrap>
          </Sequence>
        );
      })}
      <Header p={p} total={total} />
      <Sequence durationInFrames={Math.round(endStart * fps)} layout="absolute-fill"><Footer showOdds={p.showOdds} /></Sequence>
      <Sequence from={Math.round(endStart * fps)} layout="absolute-fill"><EndCard handle={p.handle} /></Sequence>
      <Audio src={staticFile("music.wav")} volume={(f) => 0.42 * interpolate(f / fps, [total - 0.8, total], [1, 0], cl)} />
      {starts.slice(1).concat([endStart]).map((st, i) => (
        <Sequence key={`w${i}`} from={Math.max(0, Math.round((st - 0.12) * fps))}><Audio src={staticFile("whoosh.wav")} volume={0.4} /></Sequence>
      ))}
      {hits.map((st, i) => <Sequence key={`h${i}`} from={Math.round(st * fps)}><Audio src={staticFile("impact.wav")} volume={0.32} /></Sequence>)}
    </AbsoluteFill>
  );
};
