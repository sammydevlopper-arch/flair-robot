import React from "react";
import { AbsoluteFill, Sequence, interpolate, staticFile, useVideoConfig } from "remotion";
import { Audio } from "@remotion/media";
import { C, TITLE, BODY, Badge, Word } from "./brand";
import { Background, Card, Mark, Pill, Rise, Shine, TeamBadge, ramp, useSpr, useT } from "./fx";
import { EndCard, Subtitles } from "./Match";

const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const TR = 0.32;
const END = 1.4;

export type BilanEvent = { side: "home" | "away" | null; kind: string; t: string };
export type BilanProps = {
  handle: string;
  league: string;
  when: string;
  voice: string;
  voiceOffset: number;
  total: number;
  glow: [string, string];
  words: Word[];
  badges: [Badge, Badge];
  recall: string;
  verdictLines: { t: string; color?: string | null; small?: boolean }[];
  score: { home: number; away: number };
  events: BilanEvent[];
  ok: boolean;
  why: { title: string; text: string } | null;
  counter: { n: number; total: number; since: string };
  ctas: { t: string; light?: boolean }[];
  t: { score: number; stamp: number; why: number | null; counter: number; cta: number };
};

/* ---------------- 1. ce qu'on avait dit ---------------- */
const Recall: React.FC<{ p: BilanProps }> = ({ p }) => {
  const t = useT();
  const lab = useSpr(0, 10);
  const b1 = useSpr(0.2), b2 = useSpr(0.32);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 360 }}>
      <div style={{ scale: String(0.7 + 0.3 * lab), opacity: lab }}><Pill size={42}>LE BILAN</Pill></div>
      <Rise at={0.2} style={{ marginTop: 36 }}>
        <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 46, color: C.gris, letterSpacing: 2 }}>{p.recall}</span>
      </Rise>
      <div style={{ display: "flex", alignItems: "center", gap: 60, marginTop: 50 }}>
        {[{ b: p.badges[0], s: b1, d: -1 }, { b: p.badges[1], s: b2, d: 1 }].map((x, i) => (
          <React.Fragment key={i}>
            {i === 1 && <span style={{ fontFamily: TITLE, fontSize: 72, color: C.or, opacity: b2 }}>VS</span>}
            <div style={{ translate: `${(1 - x.s) * 300 * x.d}px ${6 * Math.sin(t * 2 + i)}px`, opacity: Math.min(1, x.s * 2) }}>
              <TeamBadge abbr={x.b.abbr} c1={x.b.c1} c2={x.b.c2} size={170} />
            </div>
          </React.Fragment>
        ))}
      </div>
      <div style={{ marginTop: 60, display: "flex", flexDirection: "column", alignItems: "center" }}>
        {p.verdictLines.map((l, i) => {
          const s = useSprAt(0.55 + 0.3 * i);
          return (
            <div key={i} style={{ scale: String(1.5 - 0.5 * s), opacity: Math.min(1, s * 2), filter: `blur(${(1 - Math.min(1, s)) * 8}px)` }}>
              <span style={{ fontFamily: TITLE, fontSize: l.small ? 72 : 150, lineHeight: 1.06, color: l.color ?? C.blanc,
                textShadow: "0 14px 40px rgba(0,0,0,0.6)" }}>{l.t}</span>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
// hook appelé dans une boucle de longueur fixe (les lignes du verdict ne changent pas pendant le rendu)
const useSprAt = (at: number) => useSpr(at, 9, 0.5);

/* ---------------- 2. le score ---------------- */
const Ball: React.FC<{ color?: string }> = ({ color = C.blanc }) => (
  <svg width={34} height={34} viewBox="0 0 34 34" style={{ flex: "none" }}>
    <circle cx={17} cy={17} r={14} fill="none" stroke={color} strokeWidth={3.5} />
    <polygon points="17,9 24,14 21.5,22 12.5,22 10,14" fill={color} />
  </svg>
);
const RedCard: React.FC = () => (
  <div style={{ width: 24, height: 34, borderRadius: 4, background: C.rouge, flex: "none", boxShadow: `0 0 14px ${C.rouge}` }} />
);
const EventLine: React.FC<{ e: BilanEvent; at: number; align: "left" | "right" }> = ({ e, at, align }) => {
  const p = useSpr(at, 13);
  const icon = e.kind === "rouge" ? <RedCard /> : <Ball color={e.kind === "penalty_rate" ? C.gris : e.kind === "csc" ? C.rouge : C.blanc} />;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 14, flexDirection: align === "left" ? "row" : "row-reverse",
      translate: `${(1 - p) * (align === "left" ? -120 : 120)}px 0px`, opacity: Math.min(1, p * 1.6) }}>
      {icon}
      <span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 32, color: e.kind === "penalty_rate" ? C.gris : C.blanc,
        textAlign: align, whiteSpace: "nowrap" }}>{e.t}</span>
    </div>
  );
};

const ScoreRow: React.FC<{ p: BilanProps; size: number; at: number }> = ({ p, size, at }) => {
  const t = useT();
  const s = useSpr(at, 10, 0.5);
  const h = Math.round(p.score.home * ramp(t, at + 0.15, 0.6));
  const a = Math.round(p.score.away * ramp(t, at + 0.15, 0.6));
  const badge = size * 0.62;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: size * 0.18, scale: String(0.7 + 0.3 * s), opacity: Math.min(1, s * 2) }}>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
        <TeamBadge abbr={p.badges[0].abbr} c1={p.badges[0].c1} c2={p.badges[0].c2} size={badge} />
        <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: size * 0.13, color: C.blanc, letterSpacing: 1.5 }}>{p.badges[0].name}</span>
      </div>
      <Shine at={at + 0.8}>
        <span style={{ fontFamily: TITLE, fontSize: size, color: C.blanc, lineHeight: 1, whiteSpace: "nowrap",
          textShadow: `0 0 50px ${C.or}55, 0 16px 40px rgba(0,0,0,0.6)` }}>{h}<span style={{ color: C.or }}> – </span>{a}</span>
      </Shine>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
        <TeamBadge abbr={p.badges[1].abbr} c1={p.badges[1].c1} c2={p.badges[1].c2} size={badge} />
        <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: size * 0.13, color: C.blanc, letterSpacing: 1.5 }}>{p.badges[1].name}</span>
      </div>
    </div>
  );
};

const Score: React.FC<{ p: BilanProps; dur: number }> = ({ p, dur }) => {
  const lab = useSpr(0, 10);
  const home = p.events.filter((e) => e.side === "home");
  const away = p.events.filter((e) => e.side === "away");
  const step = Math.min(0.35, Math.max(0.12, (dur - 1.6) / Math.max(1, p.events.length)));
  const at = (e: BilanEvent) => 1.0 + step * p.events.indexOf(e); // ordre chronologique, les deux colonnes mêlées
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 380 }}>
      <div style={{ scale: String(0.7 + 0.3 * lab), opacity: lab }}><Pill size={42}>SCORE FINAL</Pill></div>
      <div style={{ marginTop: 70 }}><ScoreRow p={p} size={250} at={0.1} /></div>
      <div style={{ display: "flex", justifyContent: "space-between", width: 940, marginTop: 70 }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 18, alignItems: "flex-start" }}>
          {home.map((e, i) => <EventLine key={i} e={e} align="left" at={at(e)} />)}
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 18, alignItems: "flex-end" }}>
          {away.map((e, i) => <EventLine key={i} e={e} align="right" at={at(e)} />)}
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- 3. validé ou raté ---------------- */
const Stamp: React.FC<{ ok: boolean }> = ({ ok }) => {
  const t = useT();
  const s = useSpr(0.05, 7, 0.7);
  const col = ok ? C.vert : C.rouge;
  const draw = ramp(t, 0.15, 0.45);
  const shake = ok ? 0 : 12 * Math.sin(t * 60) * Math.max(0, 1 - (t - 0.1) / 0.4) * (t > 0.1 ? 1 : 0);
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10,
      scale: String(2.4 - 1.4 * s), opacity: Math.min(1, s * 2.5), rotate: `${-6 * s}deg`, translate: `${shake}px 0px` }}>
      <svg width={250} height={250} viewBox="0 0 250 250" style={{ borderRadius: 250, boxShadow: `0 0 50px ${col}88` }}>
        <circle cx={125} cy={125} r={110} fill={`${col}22`} stroke={col} strokeWidth={14} />
        {ok ? (
          <path d="M70 130 L110 170 L182 88" fill="none" stroke={col} strokeWidth={22} strokeLinecap="round" strokeLinejoin="round"
            strokeDasharray={200} strokeDashoffset={200 * (1 - draw)} />
        ) : (
          <g stroke={col} strokeWidth={22} strokeLinecap="round">
            <line x1={80} y1={80} x2={170} y2={170} strokeDasharray={128} strokeDashoffset={128 * (1 - Math.min(1, draw * 2))} />
            <line x1={170} y1={80} x2={80} y2={170} strokeDasharray={128} strokeDashoffset={128 * (1 - Math.max(0, draw * 2 - 1))} />
          </g>
        )}
      </svg>
      <span style={{ fontFamily: TITLE, fontSize: 230, color: col, lineHeight: 1, letterSpacing: 4,
        textShadow: `0 0 60px ${col}99, 0 16px 40px rgba(0,0,0,0.6)` }}>{ok ? "VALIDÉ" : "RATÉ"}</span>
    </div>
  );
};

const Verdict: React.FC<{ p: BilanProps; whyAt: number | null }> = ({ p, whyAt }) => {
  const w = useSpr(whyAt ?? 999, 12);
  const col = p.ok ? C.vert : C.rouge;
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 330 }}>
      <div style={{ scale: "0.62", marginBottom: -60 }}><ScoreRow p={p} size={200} at={-1} /></div>
      <div style={{ marginTop: 40 }}><Stamp ok={p.ok} /></div>
      {p.why && whyAt !== null && (
        <div style={{ marginTop: 60, translate: `0px ${(1 - w) * 160}px`, opacity: Math.min(1, w * 1.6) }}>
          <Card accent={p.ok ? C.or : col} glow={0.6}>
            <Rise at={whyAt + 0.1}><div style={{ fontFamily: BODY, fontWeight: 900, fontSize: 38, color: p.ok ? C.or : col, letterSpacing: 2 }}>
              {p.ok ? p.why.title : `POURQUOI ? ${p.why.title}`}</div></Rise>
            <Rise at={whyAt + 0.25}><div style={{ fontFamily: TITLE, fontSize: 70, color: C.blanc, marginTop: 8, lineHeight: 1.08 }}>{p.why.text}</div></Rise>
          </Card>
        </div>
      )}
    </AbsoluteFill>
  );
};

/* ---------------- 4. le compteur ---------------- */
const Counter: React.FC<{ p: BilanProps; ctaAt: number }> = ({ p, ctaAt }) => {
  const t = useT();
  const s = useSpr(0, 10);
  const n = Math.round(p.counter.n * ramp(t, 0.3, 0.9));
  const ratio = p.counter.total ? p.counter.n / p.counter.total : 0;
  const ring = ramp(t, 0.3, 1.1) * ratio;
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 380 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 20, scale: String(0.7 + 0.3 * s), opacity: s }}>
        <Mark size={96} />
        <span style={{ fontFamily: TITLE, fontSize: 96, color: C.blanc, letterSpacing: 2 }}>LE FLAIR FOOT</span>
      </div>
      <div style={{ position: "relative", width: 520, height: 520, marginTop: 40, display: "flex", alignItems: "center", justifyContent: "center" }}>
        <svg width={520} height={520} viewBox="0 0 560 560" style={{ position: "absolute", rotate: "-90deg" }}>
          <circle cx={280} cy={280} r={240} fill="none" stroke="rgba(255,255,255,0.1)" strokeWidth={30} />
          <circle cx={280} cy={280} r={240} fill="none" stroke={C.vert} strokeWidth={30} strokeLinecap="round"
            strokeDasharray={2 * Math.PI * 240} strokeDashoffset={2 * Math.PI * 240 * (1 - ring)}
 />
        </svg>
        <span style={{ fontFamily: TITLE, fontSize: p.counter.total >= 100 ? 150 : 210, color: C.blanc, lineHeight: 1 }}>
          {n}<span style={{ color: C.gris, fontSize: p.counter.total >= 100 ? 100 : 140 }}>/{p.counter.total}</span></span>
      </div>
      <Rise at={0.45} style={{ marginTop: 26 }}>
        <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 50, color: C.vert, letterSpacing: 3 }}>VERDICTS VALIDÉS</span>
      </Rise>
      <Rise at={0.6} style={{ marginTop: 6 }}>
        <span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 44, color: C.gris, letterSpacing: 2 }}>{p.counter.since}</span>
      </Rise>
      <div style={{ marginTop: 50, display: "flex", flexDirection: "column", alignItems: "center", gap: 26 }}>
        {p.ctas.map((c, i) => {
          const at = ctaAt + i * 1.2;
          const q = ramp(t, at, 0.4);
          const pulse = 1 + 0.025 * Math.sin((t - at) * 7);
          return <div key={i} style={{ scale: String((0.7 + 0.3 * q) * pulse), opacity: q }}><Pill light={c.light} size={c.light ? 32 : 38}>{c.t}</Pill></div>;
        })}
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- habillage commun ---------------- */
const Header: React.FC<{ p: BilanProps }> = ({ p }) => {
  const t = useT();
  const a = ramp(t, 0, 0.7);
  return (
    <AbsoluteFill style={{ padding: "120px 70px 0", opacity: a }}>
      <div style={{ height: 8, borderRadius: 8, background: "rgba(255,255,255,0.14)", overflow: "hidden" }}>
        <div style={{ height: 8, width: `${Math.min(100, (t / p.total) * 100)}%`, background: `linear-gradient(90deg, ${C.or}, ${C.or2})` }} />
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 26 }}>
        <div>
          <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 32, color: C.or, letterSpacing: 2 }}>{p.league}</div>
          <div style={{ fontFamily: BODY, fontWeight: 600, fontSize: 28, color: C.gris, marginTop: 6 }}>{p.when}</div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <Mark size={72} />
          <span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 30, color: C.blanc }}>{p.handle}</span>
        </div>
      </div>
    </AbsoluteFill>
  );
};

const SceneWrap: React.FC<{ children: React.ReactNode; dur: number; first: boolean }> = ({ children, dur, first }) => {
  const t = useT();
  const inP = first ? 1 : ramp(t, 0, TR);
  const outP = interpolate(t, [dur - 0.02, dur + TR], [0, 1], cl);
  const scale = (0.86 + 0.14 * inP) * (1 + 0.28 * outP);
  const blur = (1 - inP) * 14 + outP * 14;
  return (
    <AbsoluteFill style={{ scale: String(scale), opacity: Math.min(inP * 1.4, 1 - outP), filter: blur > 0.3 ? `blur(${blur}px)` : undefined }}>
      {children}
    </AbsoluteFill>
  );
};

export const bilanDuration = (p: BilanProps) => p.total;

export const Bilan: React.FC<BilanProps> = (p) => {
  const { fps } = useVideoConfig();
  const endStart = p.total - END;
  const starts = [0, p.t.score, p.t.stamp, p.t.counter];
  const kinds = ["recall", "score", "verdict", "counter"] as const;
  const whyRel = p.why && p.t.why !== null ? p.t.why - p.t.stamp : null;
  const hits = [p.t.stamp + 0.05, ...(whyRel !== null ? [p.t.stamp + whyRel] : []), p.t.counter + 0.3];
  return (
    <AbsoluteFill style={{ backgroundColor: C.nuit }}>
      <Background glow={p.glow} />
      {kinds.map((k, i) => {
        const st = starts[i];
        const end = i + 1 < starts.length ? starts[i + 1] : endStart;
        const dur = end - st;
        return (
          <Sequence key={k} from={Math.round(st * fps)} durationInFrames={Math.max(1, Math.round((dur + TR) * fps))} layout="absolute-fill">
            <SceneWrap dur={dur} first={i === 0}>
              {k === "recall" && <Recall p={p} />}
              {k === "score" && <Score p={p} dur={dur} />}
              {k === "verdict" && <Verdict p={p} whyAt={whyRel} />}
              {k === "counter" && <Counter p={p} ctaAt={p.t.cta - p.t.counter} />}
            </SceneWrap>
          </Sequence>
        );
      })}
      <Header p={p} />
      <Subtitles words={p.words} off={p.voiceOffset} until={endStart} />
      <Sequence from={Math.round(endStart * fps)} layout="absolute-fill"><EndCard handle={p.handle} /></Sequence>

      {p.voice ? <Sequence from={Math.round(p.voiceOffset * fps)}><Audio src={staticFile(p.voice)} /></Sequence> : null}
      <Audio src={staticFile("music.wav")} volume={(f) => {
        const t = f / fps;
        const talking = !!p.voice && p.words.some((w) => t >= w[0] + p.voiceOffset - 0.1 && t <= w[1] + p.voiceOffset + 0.25);
        const fadeOut = interpolate(t, [p.total - 0.8, p.total], [1, 0], cl);
        return (talking ? 0.11 : 0.3) * fadeOut;
      }} />
      {[...starts.slice(1), endStart].map((st, i) => (
        <Sequence key={`w${i}`} from={Math.max(0, Math.round((st - 0.12) * fps))}><Audio src={staticFile("whoosh.wav")} volume={0.35} /></Sequence>
      ))}
      {hits.map((st, i) => (
        <Sequence key={`h${i}`} from={Math.round(st * fps)}><Audio src={staticFile("impact.wav")} volume={i === 0 ? 0.55 : 0.3} /></Sequence>
      ))}
    </AbsoluteFill>
  );
};
