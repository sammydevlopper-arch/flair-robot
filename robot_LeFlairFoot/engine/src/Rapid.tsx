import React from "react";
import { AbsoluteFill, Sequence, interpolate, staticFile, useVideoConfig } from "remotion";
import { Audio } from "@remotion/media";
import { C, TITLE, BODY } from "./brand";
import { Background, Card, Mark, Pill, Rise, Shine, TeamBadge, ramp, useSpr, useT } from "./fx";
import { EndCard, Subtitles } from "./Match";
import { Word } from "./brand";

type Team = { abbr: string; name: string; c1: string; c2: string };
export type RapidMatch = { home: Team; away: Team; time: string; comp: string; verdict: string; stars: number;
  stat: { n: number; prefix?: string; suffix?: string; label: string; color?: string } };
export type RapidProps = { voice?: string; voiceOffset?: number; words?: Word[]; starts?: number[]; total?: number; handle: string; day: string; hookBig: string; hookSub: string; cta: string; glow: [string, string]; matches: RapidMatch[]; publicMode?: boolean };

const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const R_HOOK = 2.2, R_PER = 4.6, R_SUM = 3.2, R_END = 1.4, R_TR = 0.28;
export const rapidDuration = (n: number, total?: number) => total ?? R_HOOK + n * R_PER + R_SUM + R_END;

const Wrap: React.FC<{ dur: number; children: React.ReactNode; first?: boolean }> = ({ dur, children, first }) => {
  const t = useT();
  const inP = first ? 1 : ramp(t, 0, R_TR);
  const outP = interpolate(t, [dur - 0.02, dur + R_TR], [0, 1], cl);
  const s = (0.86 + 0.14 * inP) * (1 + 0.28 * outP) * (1 + 0.03 * Math.min(1, t / dur));
  const blur = (1 - inP) * 14 + outP * 14;
  return <AbsoluteFill style={{ scale: String(s), opacity: Math.min(inP * 1.4, 1 - outP), filter: blur > 0.3 ? `blur(${blur}px)` : undefined }}>{children}</AbsoluteFill>;
};

const Star: React.FC<{ on: boolean; at: number; size: number }> = ({ on, at, size }) => {
  const p = useSpr(at, 8);
  return <span style={{ fontSize: size, lineHeight: 1, color: on ? C.or : "rgba(255,255,255,0.18)", scale: String(0.3 + 0.7 * p), opacity: p,
    textShadow: on ? `0 0 22px ${C.or}` : "none", fontFamily: "DejaVu Sans, sans-serif" }}>★</span>;
};
const Stars: React.FC<{ n: number; at: number; size?: number }> = ({ n, at, size = 58 }) => (
  <div style={{ display: "flex", gap: 12 }}>{[0, 1, 2].map((i) => <Star key={i} on={i < n} at={at + i * 0.1} size={size} />)}</div>
);

/* step dots 1..5 */
const Steps: React.FC<{ n: number; cur: number }> = ({ n, cur }) => (
  <div style={{ display: "flex", gap: 14 }}>
    {new Array(n).fill(0).map((_, i) => (
      <div key={i} style={{ width: i === cur ? 70 : 22, height: 22, borderRadius: 22,
        background: i < cur ? C.or + "88" : i === cur ? `linear-gradient(90deg, ${C.or}, ${C.or2})` : "rgba(255,255,255,0.16)",
        boxShadow: i === cur ? `0 0 18px ${C.or}` : "none" }} />
    ))}
  </div>
);

const Hook: React.FC<{ p: RapidProps }> = ({ p }) => {
  const t = useT();
  const big = useSpr(0, 9, 0.5);
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", paddingBottom: 140 }}>
      <div style={{ display: "flex", gap: 12, marginBottom: 40 }}>
        {p.matches.map((m, i) => {
          const s = useSpr(0.1 + i * 0.07, 10);
          return <div key={i} style={{ scale: String(s), opacity: s }}><TeamBadge abbr={m.home.abbr} c1={m.home.c1} c2={m.home.c2} size={110} /></div>;
        })}
      </div>
      <div style={{ scale: String(0.8 + 0.2 * big) }}>
        <Shine at={0.6}><span style={{ fontFamily: TITLE, fontSize: 250, color: C.or, lineHeight: 0.95, textShadow: `0 0 70px ${C.or}66` }}>{p.hookBig}</span></Shine>
      </div>
      <Rise at={0.2}><span style={{ fontFamily: TITLE, fontSize: 92, color: C.blanc }}>{p.hookSub}</span></Rise>
      <div style={{ marginTop: 40, opacity: ramp(t, 0.7, 0.3) }}><Pill size={38}>{p.day}</Pill></div>
    </AbsoluteFill>
  );
};

const MatchScene: React.FC<{ k: number; n: number; m: RapidMatch }> = ({ k, n, m }) => {
  const t = useT();
  const b1 = useSpr(0.0, 12), b2 = useSpr(0.08, 12), v = useSpr(0.3, 9, 0.5), st = useSpr(0.75, 11);
  const num = Math.round(m.stat.n * ramp(t, 0.8, 0.7));
  const col = m.stat.color ?? C.or;
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 350 }}>
      <Steps n={n} cur={k} />
      <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 30, color: C.gris, letterSpacing: 2, marginTop: 30 }}>{`${m.comp}  •  ${m.time}`}</div>
      <div style={{ display: "flex", alignItems: "center", gap: 46, marginTop: 30 }}>
        {[{ tm: m.home, p: b1, d: -1 }, null, { tm: m.away, p: b2, d: 1 }].map((x, i) => x ? (
          <div key={i} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 14,
            translate: `${(1 - x.p) * 320 * x.d}px ${6 * Math.sin(t * 2.4 + i)}px`, opacity: Math.min(1, x.p * 2) }}>
            <TeamBadge abbr={x.tm.abbr} c1={x.tm.c1} c2={x.tm.c2} size={190} />
            <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 32, color: C.blanc }}>{x.tm.name}</span>
          </div>
        ) : <span key={i} style={{ fontFamily: TITLE, fontSize: 70, color: C.or }}>VS</span>)}
      </div>
      <div style={{ marginTop: 46, scale: String(1.45 - 0.45 * v), opacity: Math.min(1, v * 2), filter: `blur(${(1 - Math.min(1, v)) * 8}px)` }}>
        <Card accent={C.vert} glow={1} style={{ width: 920, padding: "26px 36px 28px 56px" }}>
          <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 28, color: C.gris, letterSpacing: 3 }}>MON AVIS</div>
          <Shine at={0.9}><span style={{ fontFamily: TITLE, fontSize: m.verdict.length > 18 ? 86 : 100, color: C.blanc, lineHeight: 1.05, whiteSpace: "nowrap" }}>{m.verdict}</span></Shine>
          <div style={{ display: "flex", alignItems: "center", gap: 18, marginTop: 8 }}>
            <span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 26, color: C.gris, letterSpacing: 2 }}>CONFIANCE</span>
            <Stars n={m.stars} at={0.7} size={50} />
          </div>
        </Card>
      </div>
      <div style={{ marginTop: 34, translate: `0px ${(1 - st) * 120}px`, opacity: Math.min(1, st * 1.5) }}>
        <Card accent={col} style={{ width: 920, padding: "22px 36px 22px 56px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 30 }}>
            <span style={{ fontFamily: TITLE, fontSize: 110, color: col, lineHeight: 1, minWidth: 150, textShadow: `0 0 30px ${col}66` }}>{`${m.stat.prefix ?? ""}${num}${m.stat.suffix ?? ""}`}</span>
            <span style={{ fontFamily: BODY, fontWeight: 700, fontSize: 36, color: C.blanc, lineHeight: 1.2 }}>{m.stat.label}</span>
          </div>
        </Card>
      </div>
    </AbsoluteFill>
  );
};

const Recap: React.FC<{ p: RapidProps }> = ({ p }) => {
  const t = useT();
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 330 }}>
      <Rise at={0}><span style={{ fontFamily: TITLE, fontSize: 104, color: C.blanc }}>RÉCAP DU SOIR</span></Rise>
      <div style={{ display: "flex", flexDirection: "column", gap: 16, marginTop: 30 }}>
        {p.matches.map((m, i) => <RecapRow key={i} m={m} at={0.15 + i * 0.1} />)}
      </div>
      <div style={{ marginTop: 40, opacity: ramp(t, 1.0, 0.3), scale: String(1 + 0.03 * Math.sin(t * 7)) }}><Pill size={38}>{p.cta}</Pill></div>
    </AbsoluteFill>
  );
};
const RecapRow: React.FC<{ m: RapidMatch; at: number }> = ({ m, at }) => {
  const p = useSpr(at, 12);
  return (
    <div style={{ translate: `${(1 - p) * 280}px 0px`, opacity: Math.min(1, p * 1.5) }}>
      <Card accent={C.vert} style={{ width: 920, padding: "16px 30px 16px 50px" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div>
            <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 26, color: C.gris }}>{`${m.home.name} – ${m.away.name}  •  ${m.time}`}</div>
            <div style={{ fontFamily: TITLE, fontSize: 52, color: C.blanc, lineHeight: 1.1 }}>{m.verdict}</div>
          </div>
          <Stars n={m.stars} at={at + 0.15} size={40} />
        </div>
      </Card>
    </div>
  );
};

const Header: React.FC<{ p: RapidProps; total: number }> = ({ p, total }) => {
  const t = useT();
  return (
    <AbsoluteFill style={{ padding: "120px 70px 0", opacity: ramp(t, 0, 0.4) }}>
      <div style={{ height: 8, borderRadius: 8, background: "rgba(255,255,255,0.14)", overflow: "hidden" }}>
        <div style={{ height: 8, width: `${Math.min(100, (t / total) * 100)}%`, background: `linear-gradient(90deg, ${C.or}, ${C.or2})` }} />
      </div>
      <div style={{ display: "flex", justifyContent: "flex-end", alignItems: "center", gap: 10, marginTop: 22 }}>
        <Mark size={64} /><span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 30, color: C.blanc }}>{p.handle}</span>
      </div>
    </AbsoluteFill>
  );
};

export const Rapid: React.FC<RapidProps> = (p) => {
  const { fps } = useVideoConfig();
  const n = p.matches.length;
  const total = rapidDuration(n, p.total);
  const starts = p.starts ?? [0, ...p.matches.map((_, i) => R_HOOK + i * R_PER), R_HOOK + n * R_PER];
  const endStart = total - R_END;
  const off = p.voiceOffset ?? 0.2;
  const words = p.words ?? [];
  const hits = [0.05, ...starts.slice(1, n + 1).flatMap((s) => [s + 0.3, s + 1.5])];
  return (
    <AbsoluteFill style={{ backgroundColor: C.nuit }}>
      <Background glow={p.glow} />
      {starts.map((st, i) => {
        const en = i + 1 < starts.length ? starts[i + 1] : endStart;
        return (
          <Sequence key={i} from={Math.round(st * fps)} durationInFrames={Math.round((en - st + R_TR) * fps)} layout="absolute-fill">
            <Wrap dur={en - st} first={i === 0}>
              {i === 0 ? <Hook p={p} /> : i <= n ? <MatchScene k={i - 1} n={n} m={p.matches[i - 1]} /> : <Recap p={p} />}
            </Wrap>
          </Sequence>
        );
      })}
      <Header p={p} total={total} />
      {p.publicMode ? null : (
        <Sequence durationInFrames={Math.round(endStart * fps)} layout="absolute-fill">
          <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 250 }}>
            <span style={{ fontFamily: BODY, fontWeight: 600, fontSize: 26, color: "rgba(255,255,255,0.55)" }}>Avis personnel • 18+</span>
          </AbsoluteFill>
        </Sequence>
      )}
      <Sequence from={Math.round(endStart * fps)} layout="absolute-fill"><EndCard handle={p.handle} /></Sequence>
      {p.voice ? <Sequence from={Math.round(off * fps)}><Audio src={staticFile(p.voice)} /></Sequence> : null}
      <Subtitles words={words} off={off} until={endStart} />
      <Audio src={staticFile("music.wav")} volume={(f) => {
        const t = f / fps;
        const talking = !!p.voice && words.some((w) => t >= w[0] + off - 0.1 && t <= w[1] + off + 0.25);
        return (talking ? 0.12 : 0.38) * interpolate(t, [total - 0.8, total], [1, 0], cl);
      }} />
      {starts.slice(1).concat([endStart]).map((st, i) => (
        <Sequence key={`w${i}`} from={Math.max(0, Math.round((st - 0.12) * fps))}><Audio src={staticFile("whoosh.wav")} volume={0.4} /></Sequence>
      ))}
      {hits.map((st, i) => <Sequence key={`h${i}`} from={Math.round(st * fps)}><Audio src={staticFile("impact.wav")} volume={0.3} /></Sequence>)}
    </AbsoluteFill>
  );
};
