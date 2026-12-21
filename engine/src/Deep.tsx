import React from "react";
import { AbsoluteFill, Img, Sequence, interpolate, random, staticFile, useVideoConfig } from "remotion";
import { Audio } from "@remotion/media";
import { C, TITLE, BODY, Word } from "./brand";
import { Background, Card, Mark, Pill, Rise, Shine, TeamBadge, Title, ramp, useSpr, useT } from "./fx";
import { EndCard, Subtitles } from "./Match";

type Team = { abbr: string; name: string; c1: string; c2: string };
type Stat = { n: number; prefix?: string; suffix?: string; l1: string; l2?: string; color?: string; at: number };
export type DeepScene =
  | { kind: "hook"; home: Team; away: Team; big: string; sub: string; pill: string }
  | { kind: "stats"; title: string; titleColor?: string; stats: Stat[] }
  | { kind: "absents"; title: string; names: { n: string; note?: string; at: number }[]; warn?: { t: string; at: number } }
  | { kind: "tactic"; title: string; dangerAt: number; keyAt: number; key: string; attacker?: { name: string; c1: string; c2: string }; counter?: { c1: string; c2: string } }
  | { kind: "verdict"; lines: { t: string; stars?: number; at: number; color?: string; size?: number }[]; score: string; scoreAt: number }
  | { kind: "bets"; title: string; items: { label: string; odd: string; tag: string; stars: number; color?: string; at: number }[]; note: string; noteAt: number }
  | { kind: "proof"; title: string; hero: string; strip: string; stripAt: number; code: string; codeAt: number; note: string; noteAt: number }
  | { kind: "promo"; code: string; bonus: string; at: number; closing: string; closingAt: number };
export type DeepProps = { handle: string; league: string; voice?: string; voiceOffset: number; words: Word[]; starts: number[]; total: number; glow: [string, string]; scenes: DeepScene[] };

const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const TR = 0.3, END = 1.6;

const Wrap: React.FC<{ dur: number; children: React.ReactNode; first?: boolean }> = ({ dur, children, first }) => {
  const t = useT();
  const inP = first ? 1 : ramp(t, 0, TR);
  const outP = interpolate(t, [dur - 0.02, dur + TR], [0, 1], cl);
  const s = (0.86 + 0.14 * inP) * (1 + 0.28 * outP) * (1 + 0.03 * Math.min(1, t / Math.max(1, dur)));
  const blur = (1 - inP) * 14 + outP * 14;
  return <AbsoluteFill style={{ scale: String(s), opacity: Math.min(inP * 1.4, 1 - outP), filter: blur > 0.3 ? `blur(${blur}px)` : undefined }}>{children}</AbsoluteFill>;
};

const Star: React.FC<{ on: boolean; at: number; size: number }> = ({ on, at, size }) => {
  const p = useSpr(at, 8);
  return <span style={{ fontSize: size, lineHeight: 1, color: on ? C.or : "rgba(255,255,255,0.18)", scale: String(0.3 + 0.7 * p), opacity: p,
    textShadow: on ? `0 0 22px ${C.or}` : "none", fontFamily: "DejaVu Sans, sans-serif" }}>★</span>;
};
const Stars: React.FC<{ n: number; at: number; size?: number }> = ({ n, at, size = 54 }) => (
  <div style={{ display: "flex", gap: 10 }}>{[0, 1, 2].map((i) => <Star key={i} on={i < n} at={at + i * 0.1} size={size} />)}</div>
);

/* ---------- scenes ---------- */
const Hook: React.FC<{ s: Extract<DeepScene, { kind: "hook" }> }> = ({ s }) => {
  const t = useT();
  const b1 = useSpr(0.1), b2 = useSpr(0.22), big = useSpr(0, 9, 0.5), pill = useSpr(1.4, 10);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 380 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 60 }}>
        <div style={{ translate: `${(1 - b1) * -360}px ${7 * Math.sin(t * 2.2)}px`, opacity: b1 }}><TeamBadge {...s.home} size={200} /></div>
        <span style={{ fontFamily: TITLE, fontSize: 84, color: C.or }}>VS</span>
        <div style={{ translate: `${(1 - b2) * 360}px ${7 * Math.sin(t * 2.2 + 1)}px`, opacity: b2 }}><TeamBadge {...s.away} size={200} /></div>
      </div>
      <div style={{ marginTop: 70, scale: String(0.8 + 0.2 * big) }}>
        <Shine at={0.8}><span style={{ fontFamily: TITLE, fontSize: s.big.length > 9 ? 170 : 210, whiteSpace: "nowrap", color: C.or, lineHeight: 1, textShadow: `0 0 70px ${C.or}66` }}>{s.big}</span></Shine>
      </div>
      <Rise at={0.3}><span style={{ fontFamily: TITLE, fontSize: 90, color: C.blanc }}>{s.sub}</span></Rise>
      <div style={{ marginTop: 50, scale: String(0.8 + 0.2 * pill), opacity: pill }}><Pill size={36}>{s.pill}</Pill></div>
    </AbsoluteFill>
  );
};

const StatRow: React.FC<{ st: Stat }> = ({ st }) => {
  const t = useT();
  const p = useSpr(st.at, 12);
  const col = st.color ?? C.or;
  const n = Math.round(st.n * ramp(t, st.at + 0.05, 0.7));
  return (
    <div style={{ translate: `${(1 - p) * 260}px 0px`, opacity: Math.min(1, p * 1.5) }}>
      <Card accent={col} glow={0.5} style={{ width: 920, padding: "22px 36px 22px 56px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 30 }}>
          <div style={{ minWidth: 210 }}>
            <Shine at={st.at + 0.8}><span style={{ fontFamily: TITLE, fontSize: 112, color: col, lineHeight: 1, textShadow: `0 0 30px ${col}66` }}>{`${st.prefix ?? ""}${n}${st.suffix ?? ""}`}</span></Shine>
          </div>
          <div>
            <div style={{ fontFamily: BODY, fontWeight: 900, fontSize: 42, color: C.blanc }}>{st.l1}</div>
            {st.l2 ? <div style={{ fontFamily: BODY, fontWeight: 600, fontSize: 32, color: C.gris, marginTop: 4 }}>{st.l2}</div> : null}
          </div>
        </div>
      </Card>
    </div>
  );
};
const Stats: React.FC<{ s: Extract<DeepScene, { kind: "stats" }> }> = ({ s }) => (
  <AbsoluteFill style={{ alignItems: "center", paddingTop: 360 }}>
    <Title text={s.title} at={0} size={112} color={s.titleColor ?? C.blanc} />
    <div style={{ display: "flex", flexDirection: "column", gap: 26, marginTop: 44 }}>{s.stats.map((st, i) => <StatRow key={i} st={st} />)}</div>
  </AbsoluteFill>
);

const AbsentCard: React.FC<{ a: { n: string; note?: string; at: number } }> = ({ a }) => {
  const p = useSpr(a.at, 12), x = useSpr(a.at + 0.25, 7);
  return (
    <div style={{ scale: String(0.7 + 0.3 * p), opacity: Math.min(1, p * 1.5), position: "relative" }}>
      <Card accent={C.rouge} style={{ width: 440, padding: "22px 20px 22px 44px" }}>
        <div style={{ fontFamily: TITLE, fontSize: a.n.length > 8 ? 50 : 64, color: C.blanc, lineHeight: 1.1 }}>{a.n}</div>
        <div style={{ fontFamily: BODY, fontWeight: 700, fontSize: 26, color: a.note ? C.rouge : C.gris, marginTop: 6 }}>{a.note ?? "Absent"}</div>
      </Card>
      <span style={{ position: "absolute", right: 22, top: 30, fontSize: 60, color: C.rouge, fontFamily: "DejaVu Sans, sans-serif", fontWeight: 900,
        scale: String(2.2 - 1.2 * x), opacity: Math.min(1, x * 2), rotate: `${(1 - x) * -25}deg`, textShadow: `0 0 20px ${C.rouge}` }}>✕</span>
    </div>
  );
};
const Absents: React.FC<{ s: Extract<DeepScene, { kind: "absents" }> }> = ({ s }) => {
  const w = s.warn ? useSpr(s.warn.at, 9) : 0;
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 360 }}>
      <Title text={s.title} at={0} size={112} color={C.rouge} />
      <div style={{ display: "grid", gridTemplateColumns: "440px 440px", gap: 26, marginTop: 44 }}>
        {s.names.map((a, i) => <AbsentCard key={i} a={a} />)}
      </div>
      {s.warn ? <div style={{ marginTop: 44, scale: String(0.7 + 0.3 * w), opacity: w }}><Pill size={38}>{s.warn.t}</Pill></div> : null}
    </AbsoluteFill>
  );
};

const Tactic: React.FC<{ s: Extract<DeepScene, { kind: "tactic" }> }> = ({ s }) => {
  const t = useT();
  const pitch = ramp(t, 0.1, 0.6);
  const line = ramp(t, 0.8, 1.2); // Barça line pushes up
  const arrow = ramp(t, s.dangerAt, 1.4);
  const key = useSpr(s.keyAt, 9);
  const W = 860, H = 740, X0 = 110, Y0 = 500;
  const defY = 560 - 200 * line; // Barça back line (higher = smaller y)
  const barca = [{ x: 190, y: defY }, { x: 360, y: defY + 10 }, { x: 500, y: defY + 10 }, { x: 670, y: defY }, { x: 300, y: defY - 130 }, { x: 560, y: defY - 130 }, { x: 200, y: defY - 250 }, { x: 430, y: defY - 275 }, { x: 660, y: defY - 250 }];
  const pathLen = 620;
  const att = s.attacker ?? { name: "BARÇA", c1: "#A50044", c2: "#004D98" };
  const ctr = s.counter ?? { c1: "#8FC9F0", c2: "#fff" };
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 360 }}>
      <Title text={s.title} at={0} size={112} />
      <svg width={W} height={H} style={{ position: "absolute", left: X0, top: Y0, opacity: pitch }} viewBox={`0 0 ${W} ${H}`}>
        <defs>
          <linearGradient id="grass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0E3B2A" /><stop offset="1" stopColor="#0A2B20" /></linearGradient>
          <marker id="ah" markerWidth="10" markerHeight="10" refX="6" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill={C.rouge} /></marker>
        </defs>
        <rect x={0} y={0} width={W} height={H} rx={30} fill="url(#grass)" stroke="rgba(255,255,255,0.35)" strokeWidth={4} />
        {[1, 3, 5].map((k) => <rect key={k} x={0} y={(k * H) / 7} width={W} height={H / 7} fill="rgba(255,255,255,0.03)" />)}
        <line x1={0} y1={H / 2} x2={W} y2={H / 2} stroke="rgba(255,255,255,0.35)" strokeWidth={3} />
        <circle cx={W / 2} cy={H / 2} r={90} fill="none" stroke="rgba(255,255,255,0.35)" strokeWidth={3} />
        <rect x={W / 2 - 200} y={H - 150} width={400} height={150} fill="none" stroke="rgba(255,255,255,0.35)" strokeWidth={3} />
        <rect x={W / 2 - 200} y={0} width={400} height={150} fill="none" stroke="rgba(255,255,255,0.35)" strokeWidth={3} />
        {/* label: Barça attacks upward */}
        <text x={24} y={H - 24} fill={C.gris} fontFamily={BODY} fontWeight={800} fontSize={24}>↑ {att.name} ATTAQUE</text>
        {/* space behind the line */}
        <rect x={20} y={defY + 30} width={W - 40} height={Math.max(0, H - 170 - defY)} rx={20} fill={`rgba(255,71,87,${0.18 * arrow})`} />
        {/* Barça back line */}
        <line x1={150} y1={defY} x2={710} y2={defY} stroke={C.or} strokeWidth={4} strokeDasharray="14 10" opacity={0.8} />
        <text x={150} y={defY - 16} fill={C.or} fontFamily={BODY} fontWeight={800} fontSize={26} opacity={line}>{`LIGNE HAUTE ${att.name === "BARÇA" ? "DU BARÇA" : "DE " + att.name}`}</text>
        {barca.map((p, i) => <circle key={i} cx={p.x} cy={p.y} r={20} fill={att.c1} stroke={att.c2} strokeWidth={6} />)}
        {/* Celta counter: long ball path */}
        <path d={`M 640 ${defY - 40} C 600 ${defY + 120}, 470 ${defY + 230}, 420 ${H - 150}`} fill="none" stroke={C.rouge} strokeWidth={8}
          strokeDasharray={pathLen} strokeDashoffset={pathLen * (1 - arrow)} markerEnd={arrow > 0.95 ? "url(#ah)" : undefined} />
        <circle cx={640} cy={defY - 40} r={20} fill={ctr.c1} stroke={ctr.c2} strokeWidth={5} opacity={Math.min(1, arrow * 3)} />
      </svg>
      <div style={{ position: "absolute", top: Y0 + H - 210, width: "100%", display: "flex", justifyContent: "center", opacity: ramp(t, s.dangerAt + 0.8, 0.4) }}>
        <Pill size={34} light>⚠ DANGER : LA PROFONDEUR</Pill>
      </div>
      <div style={{ position: "absolute", top: Y0 + H + 30, width: "100%", display: "flex", justifyContent: "center", scale: String(0.7 + 0.3 * key), opacity: key }}>
        <Pill size={40}>{s.key}</Pill>
      </div>
    </AbsoluteFill>
  );
};

const VLine: React.FC<{ l: { t: string; stars?: number; at: number; color?: string; size?: number } }> = ({ l }) => {
  const p = useSpr(l.at, 9, 0.5);
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 26, scale: String(1.5 - 0.5 * p), opacity: Math.min(1, p * 2), filter: `blur(${(1 - Math.min(1, p)) * 8}px)` }}>
      <Shine at={l.at + 0.4}><span style={{ fontFamily: TITLE, fontSize: l.size ?? 104, color: l.color ?? C.blanc, lineHeight: 1.08 }}>{l.t}</span></Shine>
      {l.stars ? <Stars n={l.stars} at={l.at + 0.3} size={50} /> : null}
    </div>
  );
};
const Verdict: React.FC<{ s: Extract<DeepScene, { kind: "verdict" }> }> = ({ s }) => {
  const lab = useSpr(0, 10), sc = useSpr(s.scoreAt, 8, 0.5);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 380 }}>
      <div style={{ scale: String(0.7 + 0.3 * lab), opacity: lab }}><Pill size={42}>MON VERDICT</Pill></div>
      <div style={{ marginTop: 40, display: "flex", flexDirection: "column", alignItems: "center", gap: 6 }}>{s.lines.map((l, i) => <VLine key={i} l={l} />)}</div>
      <div style={{ marginTop: 40, scale: String(1.8 - 0.8 * sc), opacity: Math.min(1, sc * 2), display: "flex", flexDirection: "column", alignItems: "center" }}>
        <span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 32, color: C.gris, letterSpacing: 4 }}>MON SCORE</span>
        <Shine at={s.scoreAt + 0.5}><span style={{ fontFamily: TITLE, fontSize: 220, color: C.or, lineHeight: 1, textShadow: `0 0 60px ${C.or}88` }}>{s.score}</span></Shine>
      </div>
    </AbsoluteFill>
  );
};

const BetRow: React.FC<{ b: { label: string; odd: string; tag: string; stars: number; color?: string; at: number } }> = ({ b }) => {
  const p = useSpr(b.at, 12), o = useSpr(b.at + 0.25, 8);
  const col = b.color ?? C.vert;
  return (
    <div style={{ translate: `${(1 - p) * 280}px 0px`, opacity: Math.min(1, p * 1.5) }}>
      <Card accent={col} glow={0.5} style={{ width: 920, padding: "20px 34px 20px 54px" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
              <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 24, color: C.nuit, background: col, borderRadius: 10, padding: "4px 12px", letterSpacing: 2 }}>{b.tag}</span>
              <Stars n={b.stars} at={b.at + 0.3} size={34} />
            </div>
            <div style={{ fontFamily: TITLE, fontSize: 52, color: C.blanc, lineHeight: 1.15, marginTop: 6 }}>{b.label}</div>
          </div>
          <div style={{ textAlign: "center", scale: String(0.5 + 0.5 * o), opacity: o }}>
            <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 22, color: C.gris, letterSpacing: 2 }}>COTE</div>
            <Shine at={b.at + 0.8}><span style={{ fontFamily: TITLE, fontSize: 84, color: C.or, lineHeight: 1, textShadow: `0 0 24px ${C.or}77` }}>{b.odd}</span></Shine>
          </div>
        </div>
      </Card>
    </div>
  );
};
const Bets: React.FC<{ s: Extract<DeepScene, { kind: "bets" }> }> = ({ s }) => {
  const t = useT();
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 350 }}>
      <Title text={s.title} at={0} size={100} />
      <div style={{ display: "flex", flexDirection: "column", gap: 20, marginTop: 36 }}>{s.items.map((b, i) => <BetRow key={i} b={b} />)}</div>
      <div style={{ marginTop: 30, opacity: ramp(t, s.noteAt, 0.4), fontFamily: BODY, fontWeight: 800, fontSize: 28, color: C.gris, textAlign: "center" }}>{s.note}</div>
    </AbsoluteFill>
  );
};

const Embers: React.FC<{ n?: number; x0: number; x1: number; yBase: number; height: number }> = ({ n = 46, x0, x1, yBase, height }) => {
  const t = useT();
  return (
    <>
      {new Array(n).fill(0).map((_, i) => {
        const sp = 70 + random(`es${i}`) * 140, ph = random(`ep${i}`) * 10, sz = 4 + random(`ez${i}`) * 9;
        const life = ((t * sp / height + ph) % 1);
        const x = x0 + random(`ex${i}`) * (x1 - x0) + 30 * Math.sin(t * 2 + i);
        const y = yBase - life * height;
        const a = Math.sin(Math.PI * life) * (0.55 + 0.45 * Math.sin(t * 13 + i));
        const col = i % 3 === 0 ? "#FF6A1A" : i % 3 === 1 ? C.or : "#FFE7A0";
        return <div key={i} style={{ position: "absolute", left: x, top: y, width: sz, height: sz, borderRadius: 99, background: col, opacity: Math.max(0, a),
          boxShadow: `0 0 ${sz * 2.5}px ${col}`, filter: "blur(0.4px)" }} />;
      })}
    </>
  );
};
const Proof: React.FC<{ s: Extract<DeepScene, { kind: "proof" }> }> = ({ s }) => {
  const t = useT();
  const inP = useSpr(0.2, 11, 0.8), st = useSpr(s.stripAt, 11), cd = useSpr(s.codeAt, 8, 0.5);
  const rx = 6 * Math.sin(t * 0.9), ry = 9 * Math.sin(t * 0.7 + 1), fy = 14 * Math.sin(t * 1.3);
  const ang = (t * 90) % 360;
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 350 }}>
      <Title text={s.title} at={0} size={108} color={C.or} />
      <Embers x0={120} x1={960} yBase={1380} height={900} />
      <div style={{ marginTop: 50, perspective: 1600 }}>
        <div style={{ transform: `translateY(${(1 - inP) * 700 + fy}px) rotateX(${rx + (1 - inP) * 40}deg) rotateY(${ry}deg) scale(${0.7 + 0.3 * inP})`,
          opacity: Math.min(1, inP * 1.6), position: "relative", borderRadius: 34, padding: 6,
          background: `conic-gradient(from ${ang}deg, ${C.or}, #FF6A1A, transparent 40%, ${C.or} 60%, transparent 80%, ${C.or})`,
          boxShadow: `0 0 70px ${C.or}88, 0 40px 80px rgba(0,0,0,0.6)` }}>
          <Img src={staticFile(s.hero)} style={{ width: 840, display: "block", borderRadius: 30 }} />
          <div style={{ position: "absolute", inset: 6, borderRadius: 30, overflow: "hidden", pointerEvents: "none" }}>
            <div style={{ position: "absolute", top: 0, bottom: 0, width: 220, left: `${((t * 40) % 160) - 30}%`, rotate: "18deg",
              background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.22), transparent)" }} />
          </div>
        </div>
      </div>
      <div style={{ marginTop: 34, translate: `${(1 - st) * 500}px 0px`, opacity: Math.min(1, st * 1.5), rotate: `${(1 - st) * 6}deg` }}>
        <Img src={staticFile(s.strip)} style={{ width: 860, borderRadius: 22, border: `3px solid ${C.vert}`, boxShadow: `0 0 40px ${C.vert}66` }} />
      </div>
      <div style={{ marginTop: 36, scale: String(1.6 - 0.6 * cd), opacity: Math.min(1, cd * 2), display: "flex", alignItems: "center", gap: 22 }}>
        <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 36, color: C.gris, letterSpacing: 3 }}>CODE COUPON</span>
        <div style={{ padding: "10px 34px", borderRadius: 22, border: `4px dashed ${C.or}`, background: "rgba(255,200,58,0.1)", boxShadow: `0 0 40px ${C.or}66` }}>
          <Shine at={s.codeAt + 0.5}><span style={{ fontFamily: TITLE, fontSize: 96, color: C.or, letterSpacing: 6, lineHeight: 1.05 }}>{s.code}</span></Shine>
        </div>
      </div>
      <div style={{ marginTop: 22, opacity: ramp(t, s.noteAt, 0.4), fontFamily: BODY, fontWeight: 800, fontSize: 30, color: C.blanc, textAlign: "center" }}>{s.note}</div>
    </AbsoluteFill>
  );
};

const Promo: React.FC<{ s: Extract<DeepScene, { kind: "promo" }> }> = ({ s }) => {
  const t = useT();
  const c = useSpr(s.at, 8, 0.5), cl2 = useSpr(s.closingAt, 9);
  const pulse = 1 + 0.03 * Math.sin(t * 6);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 420 }}>
      <Rise at={0}><span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 46, color: C.gris, letterSpacing: 6 }}>CODE PROMO</span></Rise>
      <div style={{ marginTop: 20, scale: String((0.6 + 0.4 * c) * pulse), opacity: Math.min(1, c * 2) }}>
        <div style={{ padding: "30px 80px", borderRadius: 40, border: `6px dashed ${C.or}`, background: "rgba(255,200,58,0.08)", boxShadow: `0 0 60px ${C.or}55` }}>
          <Shine at={s.at + 0.6}><span style={{ fontFamily: TITLE, fontSize: 230, color: C.or, lineHeight: 1, letterSpacing: 8 }}>{s.code}</span></Shine>
        </div>
      </div>
      <Rise at={s.at + 0.5}><div style={{ fontFamily: BODY, fontWeight: 900, fontSize: 52, color: C.blanc, textAlign: "center", marginTop: 40, lineHeight: 1.25, whiteSpace: "pre-line" }}>{s.bonus}</div></Rise>
      <div style={{ marginTop: 50, scale: String(0.7 + 0.3 * cl2), opacity: cl2 }}><Pill size={44}>{s.closing}</Pill></div>
      <div style={{ marginTop: 40, opacity: ramp(t, s.at + 1, 0.4), fontFamily: BODY, fontWeight: 700, fontSize: 30, color: C.gris }}>18+ • Joue de façon responsable</div>
    </AbsoluteFill>
  );
};

const Header: React.FC<{ p: DeepProps }> = ({ p }) => {
  const t = useT();
  return (
    <AbsoluteFill style={{ padding: "120px 70px 0", opacity: ramp(t, 0, 0.4) }}>
      <div style={{ height: 8, borderRadius: 8, background: "rgba(255,255,255,0.14)", overflow: "hidden" }}>
        <div style={{ height: 8, width: `${Math.min(100, (t / p.total) * 100)}%`, background: `linear-gradient(90deg, ${C.or}, ${C.or2})` }} />
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 24 }}>
        <span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 30, color: C.or, letterSpacing: 2 }}>{p.league}</span>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}><Mark size={64} /><span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 30, color: C.blanc }}>{p.handle}</span></div>
      </div>
    </AbsoluteFill>
  );
};

export const Deep: React.FC<DeepProps> = (p) => {
  const { fps } = useVideoConfig();
  const endStart = p.total - END;
  const starts = p.starts;
  const hits: number[] = [];
  p.scenes.forEach((s, i) => {
    const st = starts[i];
    if (s.kind === "stats") s.stats.forEach((x) => hits.push(st + x.at + 0.75));
    if (s.kind === "absents") s.names.forEach((x) => hits.push(st + x.at + 0.25));
    if (s.kind === "verdict") { s.lines.forEach((x) => hits.push(st + x.at)); hits.push(st + s.scoreAt); }
    if (s.kind === "promo") hits.push(st + s.at);
    if (s.kind === "bets") s.items.forEach((x) => hits.push(st + x.at + 0.25));
    if (s.kind === "hook") hits.push(0.05);
  });
  return (
    <AbsoluteFill style={{ backgroundColor: C.nuit }}>
      <Background glow={p.glow} />
      {p.scenes.map((s, i) => {
        const en = i + 1 < starts.length ? starts[i + 1] : endStart;
        return (
          <Sequence key={i} from={Math.round(starts[i] * fps)} durationInFrames={Math.round((en - starts[i] + TR) * fps)} layout="absolute-fill">
            <Wrap dur={en - starts[i]} first={i === 0}>
              {s.kind === "hook" && <Hook s={s} />}
              {s.kind === "stats" && <Stats s={s} />}
              {s.kind === "absents" && <Absents s={s} />}
              {s.kind === "tactic" && <Tactic s={s} />}
              {s.kind === "verdict" && <Verdict s={s} />}
              {s.kind === "promo" && <Promo s={s} />}
              {s.kind === "bets" && <Bets s={s} />}
              {s.kind === "proof" && <Proof s={s} />}
            </Wrap>
          </Sequence>
        );
      })}
      <Header p={p} />
      <Subtitles words={p.words} off={p.voiceOffset} until={endStart} />
      <Sequence from={Math.round(endStart * fps)} layout="absolute-fill"><EndCard handle={p.handle} /></Sequence>
      {p.voice ? (
        <Sequence from={Math.round(p.voiceOffset * fps)} durationInFrames={Math.max(1, Math.round((endStart - p.voiceOffset) * fps))}>
          <Audio src={staticFile(p.voice)} volume={(f) => interpolate(f / fps + p.voiceOffset, [endStart - 0.35, endStart], [1, 0], cl)} />
        </Sequence>
      ) : null}
      <Audio src={staticFile("music.wav")} loop volume={(f) => {
        const t = f / fps;
        const talking = !!p.voice && p.words.some((w) => t >= w[0] + p.voiceOffset - 0.1 && t <= w[1] + p.voiceOffset + 0.25);
        return (talking ? 0.1 : 0.3) * interpolate(t, [p.total - 0.8, p.total], [1, 0], cl);
      }} />
      {[...starts.slice(1), endStart].map((st, i) => <Sequence key={`w${i}`} from={Math.max(0, Math.round((st - 0.12) * fps))}><Audio src={staticFile("whoosh.wav")} volume={0.35} /></Sequence>)}
      {hits.map((st, i) => <Sequence key={`h${i}`} from={Math.round(st * fps)}><Audio src={staticFile("impact.wav")} volume={0.28} /></Sequence>)}
    </AbsoluteFill>
  );
};

/* ---------- version publique (comptes publics) ----------
   Garde seulement les scènes d'analyse. Coupe la vidéo (et la voix) au début
   de la première scène de pari (bets, proof, promo) et retire les sous-titres
   qui suivent. Les scènes de pari doivent donc venir après l'analyse. */
export const PUBLIC_KINDS: DeepScene["kind"][] = ["hook", "stats", "absents", "tactic", "verdict"];
export const toPublicDeep = (p: DeepProps): DeepProps => {
  const cut = p.scenes.findIndex((s) => !PUBLIC_KINDS.includes(s.kind));
  if (cut < 0) return p;
  const cutAt = p.starts[cut];
  return {
    ...p,
    scenes: p.scenes.slice(0, cut),
    starts: p.starts.slice(0, cut),
    total: cutAt + END,
    words: p.words.filter((w) => w[1] + p.voiceOffset < cutAt - 0.05),
  };
};
export const DeepPublic: React.FC<DeepProps> = (p) => <Deep {...toPublicDeep(p)} />;
