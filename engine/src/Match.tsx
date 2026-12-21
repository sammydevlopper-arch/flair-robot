import React from "react";
import { AbsoluteFill, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Audio } from "@remotion/media";
import { C, TITLE, BODY, MatchProps, Scene, Word } from "./brand";
import { Background, Card, Mark, Pill, Rise, Shine, TeamBadge, Title, ramp, useSpr, useT } from "./fx";

const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const TR = 0.32; // transition length (s)
const END = 1.4; // end-card length (s)

/* ---------------- scenes ---------------- */
const Hook: React.FC<{ s: Extract<Scene, { kind: "hook" }> }> = ({ s }) => {
  const t = useT();
  const b1 = useSpr(0.15), b2 = useSpr(0.3), vs = useSpr(0.45, 9);
  const big = useSpr(0.0, 10, 0.5);
  const pill = useSpr(s.pillAt, 10);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 400 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 70 }}>
        {[{ b: s.badges[0], p: b1, d: -1 }, null, { b: s.badges[1], p: b2, d: 1 }].map((x, i) =>
          x ? (
            <div key={i} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 18,
              translate: `${(1 - x.p) * 400 * x.d}px ${8 * Math.sin(t * 2.2 + i)}px`, scale: String(0.6 + 0.4 * x.p), opacity: Math.min(1, x.p * 2) }}>
              <TeamBadge abbr={x.b.abbr} c1={x.b.c1} c2={x.b.c2} size={210} />
              <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 34, color: C.blanc, letterSpacing: 2 }}>{x.b.name}</span>
            </div>
          ) : (
            <span key={i} style={{ fontFamily: TITLE, fontSize: 96, color: C.or, scale: String(2.2 - 1.2 * vs), opacity: vs, textShadow: `0 0 30px ${C.or}` }}>VS</span>
          ),
        )}
      </div>
      <div style={{ marginTop: 90, scale: String(0.8 + 0.2 * big) }}>
        <Shine at={0.9}>
          <span style={{ fontFamily: TITLE, fontSize: s.big.length > 6 ? 200 : 260, lineHeight: 1, color: s.bigColor ?? C.or,
            textShadow: `0 0 60px ${C.or}66, 0 16px 40px rgba(0,0,0,0.6)` }}>{s.big}</span>
        </Shine>
      </div>
      <Rise at={0.35}>
        <span style={{ fontFamily: TITLE, fontSize: 78, color: C.blanc, letterSpacing: 1 }}>{s.sub}</span>
      </Rise>
      <div style={{ marginTop: 70, scale: String(0.7 + 0.3 * pill), opacity: pill }}>
        <Pill size={40}>{s.pill}</Pill>
      </div>
    </AbsoluteFill>
  );
};

const ReasonRow: React.FC<{ i: number; it: { l1: string; l2: string; at: number }; active: boolean }> = ({ i, it, active }) => {
  const p = useSpr(it.at, 13);
  const n = useSpr(it.at + 0.08, 8);
  return (
    <div style={{ translate: `${(1 - p) * 260}px 0px`, opacity: Math.min(1, p * 1.6) * (active ? 1 : 0.6), scale: String(active ? 1.0 : 0.96) }}>
      <Card accent={C.or} glow={active ? 1 : 0}>
        <div style={{ display: "flex", alignItems: "center", gap: 34 }}>
          <div style={{ width: 104, height: 104, flex: "none", borderRadius: 99, background: `linear-gradient(135deg, ${C.or}, ${C.or2})`,
            display: "flex", alignItems: "center", justifyContent: "center", scale: String(n), boxShadow: `0 0 30px ${C.or}88` }}>
            <span style={{ fontFamily: TITLE, fontSize: 66, color: C.nuit }}>{i + 1}</span>
          </div>
          <div>
            <Rise at={it.at + 0.12}><div style={{ fontFamily: BODY, fontWeight: 900, fontSize: 52, color: C.blanc }}>{it.l1}</div></Rise>
            <Rise at={it.at + 0.25}><div style={{ fontFamily: BODY, fontWeight: 600, fontSize: 38, color: C.gris, marginTop: 6 }}>{it.l2}</div></Rise>
          </div>
        </div>
      </Card>
    </div>
  );
};

const Reasons: React.FC<{ s: Extract<Scene, { kind: "reasons" }> }> = ({ s }) => {
  const t = useT();
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 430, gap: 40 }}>
      <Title text={s.title} at={0} size={124} />
      <div style={{ display: "flex", flexDirection: "column", gap: 46, marginTop: 40 }}>
        {s.items.map((it, i) => (
          <ReasonRow key={i} i={i} it={it} active={t >= it.at && (i === s.items.length - 1 || t < s.items[i + 1].at)} />
        ))}
      </div>
    </AbsoluteFill>
  );
};

const DangerCard: React.FC<{ c: Extract<Scene, { kind: "danger" }>["cards"][number] }> = ({ c }) => {
  const t = useT();
  const p = useSpr(c.at, 13);
  const punch = useSpr(c.at + 0.9, 7);
  const col = c.color ?? C.rouge;
  const n = c.count !== undefined ? Math.round(c.count * ramp(t, c.at + 0.1, 0.8)) : null;
  const big = n !== null ? `${c.prefix ?? ""}${n}${c.suffix ?? ""}` : c.big;
  return (
    <div style={{ translate: `0px ${(1 - p) * 160}px`, opacity: Math.min(1, p * 1.5) }}>
      <Card accent={col} glow={0.6}>
        <div style={{ display: "flex", alignItems: "center", gap: 36 }}>
          <div style={{ minWidth: 200, scale: String(1 + 0.18 * (1 - punch) * (t > c.at + 0.9 ? 1 : 0)) }}>
            <Shine at={c.at + 1.0}>
              <span style={{ fontFamily: TITLE, fontSize: 150, color: col, lineHeight: 1, textShadow: `0 0 40px ${col}77` }}>{big}</span>
            </Shine>
          </div>
          <div>
            <Rise at={c.at + 0.2}><div style={{ fontFamily: BODY, fontWeight: 900, fontSize: 44, color: C.blanc }}>{c.l1}</div></Rise>
            <Rise at={c.at + 0.35}><div style={{ fontFamily: BODY, fontWeight: 600, fontSize: 34, color: C.gris, marginTop: 6 }}>{c.l2}</div></Rise>
          </div>
        </div>
      </Card>
    </div>
  );
};

const Danger: React.FC<{ s: Extract<Scene, { kind: "danger" }> }> = ({ s }) => {
  const t = useT();
  const shake = 10 * Math.sin(t * 70) * Math.max(0, 1 - t / 0.45);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 430, gap: 40 }}>
      <div style={{ translate: `${shake}px 0px` }}><Title text={s.title} at={0} size={124} color={C.rouge} /></div>
      <div style={{ display: "flex", flexDirection: "column", gap: 56, marginTop: 50 }}>
        {s.cards.map((c, i) => <DangerCard key={i} c={c} />)}
      </div>
    </AbsoluteFill>
  );
};

const Verdict: React.FC<{ s: Extract<Scene, { kind: "verdict" }> }> = ({ s }) => {
  const lab = useSpr(0, 10);
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 430 }}>
      <div style={{ scale: String(0.7 + 0.3 * lab), opacity: lab, display: "flex", alignItems: "center", gap: 18 }}>
        <Pill size={42}>MON VERDICT</Pill>
      </div>
      <div style={{ marginTop: 50, display: "flex", flexDirection: "column", alignItems: "center" }}>
        {s.lines.map((l, i) => <VerdictLine key={i} l={l} />)}
      </div>
      <div style={{ marginTop: 60, display: "flex", flexDirection: "column", alignItems: "center", gap: 30 }}>
        {s.ctas.map((c, i) => <Cta key={i} c={c} />)}
      </div>
    </AbsoluteFill>
  );
};
const VerdictLine: React.FC<{ l: { t: string; at: number; size?: number; color?: string } }> = ({ l }) => {
  const p = useSpr(l.at, 9, 0.5);
  return (
    <div style={{ scale: String(1.6 - 0.6 * p), opacity: Math.min(1, p * 2), filter: `blur(${(1 - Math.min(1, p)) * 8}px)` }}>
      <Shine at={l.at + 0.4}>
        <span style={{ fontFamily: TITLE, fontSize: l.size ?? 160, lineHeight: 1.06, color: l.color ?? C.blanc,
          textShadow: "0 14px 40px rgba(0,0,0,0.6)" }}>{l.t}</span>
      </Shine>
    </div>
  );
};
const Cta: React.FC<{ c: { t: string; at: number; light?: boolean } }> = ({ c }) => {
  const t = useT();
  const p = useSpr(c.at, 9);
  const pulse = 1 + 0.025 * Math.sin((t - c.at) * 7);
  return <div style={{ scale: String((0.7 + 0.3 * p) * pulse), opacity: Math.min(1, p * 2) }}><Pill light={c.light} size={38}>{c.t}</Pill></div>;
};

/* ---------------- end card ---------------- */
export const EndCard: React.FC<{ handle: string }> = ({ handle }) => {
  const m = useSpr(0.05, 9);
  const t = useT();
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", background: `radial-gradient(circle at 50% 45%, #1B2748, ${C.nuit} 70%)`,
      opacity: interpolate(t, [0, 0.15], [0, 1], cl) }}>
      <div style={{ scale: String(0.4 + 0.6 * m), rotate: `${(1 - m) * -25}deg` }}><Mark size={460} /></div>
      <Rise at={0.25}><span style={{ fontFamily: TITLE, fontSize: 150, color: C.blanc, letterSpacing: 3 }}>LE FLAIR FOOT</span></Rise>
      <Rise at={0.4}><span style={{ fontFamily: BODY, fontWeight: 800, fontSize: 44, color: C.or, letterSpacing: 4 }}>{handle}</span></Rise>
      <Rise at={0.55}><span style={{ fontFamily: BODY, fontWeight: 600, fontSize: 36, color: C.gris, marginTop: 20, display: "block" }}>Abonne-toi pour la prochaine analyse</span></Rise>
    </AbsoluteFill>
  );
};

/* ---------------- header & subtitles ---------------- */
const Header: React.FC<{ p: MatchProps }> = ({ p }) => {
  const t = useT();
  const a = ramp(t, 0, 0.7);
  return (
    <AbsoluteFill style={{ padding: "120px 70px 0", opacity: a }}>
      <div style={{ height: 8, borderRadius: 8, background: "rgba(255,255,255,0.14)", overflow: "hidden" }}>
        <div style={{ height: 8, width: `${Math.min(100, (t / p.total) * 100)}%`, background: `linear-gradient(90deg, ${C.or}, ${C.or2})`, boxShadow: `0 0 16px ${C.or}` }} />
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

const groupLines = (w: Word[]) => {
  const out: Word[][] = []; let cur: Word[] = [];
  for (const x of w) { cur.push(x); if (cur.length === 3 || /[.,?!:…]$/.test(x[2])) { out.push(cur); cur = []; } }
  if (cur.length) out.push(cur);
  return out;
};
export const Subtitles: React.FC<{ words: Word[]; off: number; until: number }> = ({ words, off, until }) => {
  const t = useT();
  const { fps } = useVideoConfig();
  const f = useCurrentFrame();
  const lines = React.useMemo(() => groupLines(words.map((x) => [x[0] + off, x[1] + off, x[2]] as Word)), [words, off]);
  if (t > until) return null;
  const line = lines.filter((l) => l[0][0] - 0.05 <= t && t <= l[l.length - 1][1] + 0.2).pop();
  if (!line) return null;
  const pin = Math.min(1, interpolate(f, [line[0][0] * fps, line[0][0] * fps + 5], [0.7, 1], cl));
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "flex-start", paddingTop: 1470 }}>
      <div style={{ display: "flex", gap: 18, scale: String(pin) }}>
        {line.map((w, i) => {
          const next = i + 1 < line.length ? line[i + 1][0] : w[1] + 0.2;
          const on = t >= w[0] && t < Math.min(w[1] + 0.12, next);
          return (
            <span key={i} style={{
              fontFamily: BODY, fontWeight: 900, fontSize: 58, textTransform: "uppercase",
              color: on ? C.nuit : C.blanc, background: on ? C.or : "transparent", borderRadius: 18, padding: "4px 16px",
              WebkitTextStroke: on ? "0px" : "2px #000", paintOrder: "stroke fill",
              textShadow: on ? "none" : "0 6px 18px rgba(0,0,0,0.8)", scale: on ? "1.08" : "1",
              boxShadow: on ? `0 0 28px ${C.or}88` : "none",
            }}>{w[2]}</span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- scene wrapper with zoom-through transitions ---------------- */
const SceneWrap: React.FC<{ children: React.ReactNode; dur: number; first: boolean }> = ({ children, dur, first }) => {
  const t = useT();
  const inP = first ? 1 : ramp(t, 0, TR);
  const outP = interpolate(t, [dur - 0.02, dur + TR], [0, 1], cl);
  const push = 1 + 0.035 * Math.min(1, t / Math.max(1, dur));
  const scale = (0.86 + 0.14 * inP) * (1 + 0.28 * outP) * push;
  const blur = (1 - inP) * 14 + outP * 14;
  return (
    <AbsoluteFill style={{ scale: String(scale), opacity: Math.min(inP * 1.4, 1 - outP), filter: blur > 0.3 ? `blur(${blur}px)` : undefined }}>
      {children}
    </AbsoluteFill>
  );
};

const Flash: React.FC = () => {
  const t = useT();
  const a = Math.sin(Math.PI * Math.min(1, t / TR)) * 0.22;
  return <AbsoluteFill style={{ background: `radial-gradient(circle at 50% 40%, rgba(255,230,180,${a}), rgba(255,200,58,${a * 0.4}) 60%, transparent)` }} />;
};

export const Match: React.FC<MatchProps> = (p) => {
  const { fps } = useVideoConfig();
  const endStart = p.total - END;
  const starts = p.scenes.map((s) => s.start);
  const sfxHits: number[] = [];
  p.scenes.forEach((s) => {
    if (s.kind === "reasons") s.items.forEach((x) => sfxHits.push(s.start + x.at + 0.08));
    if (s.kind === "danger") s.cards.forEach((x) => sfxHits.push(s.start + x.at + 0.9));
    if (s.kind === "verdict") s.lines.forEach((x) => sfxHits.push(s.start + x.at));
    if (s.kind === "hook") sfxHits.push(0.45);
  });
  return (
    <AbsoluteFill style={{ backgroundColor: C.nuit }}>
      <Background glow={p.glow} />
      {p.scenes.map((s, i) => {
        const end = i + 1 < starts.length ? starts[i + 1] : endStart;
        const dur = end - s.start;
        return (
          <Sequence key={i} from={Math.round(s.start * fps)} durationInFrames={Math.round((dur + TR) * fps)} layout="absolute-fill">
            <SceneWrap dur={dur} first={i === 0}>
              {s.kind === "hook" && <Hook s={s} />}
              {s.kind === "reasons" && <Reasons s={s} />}
              {s.kind === "danger" && <Danger s={s} />}
              {s.kind === "verdict" && <Verdict s={s} />}
            </SceneWrap>
          </Sequence>
        );
      })}
      {[...starts.slice(1), endStart].map((st, i) => (
        <Sequence key={`f${i}`} from={Math.round(st * fps)} durationInFrames={Math.round(TR * fps)} layout="absolute-fill"><Flash /></Sequence>
      ))}
      <Header p={p} />
      <Subtitles words={p.words} off={p.voiceOffset} until={endStart} />
      <Sequence from={Math.round(endStart * fps)} layout="absolute-fill"><EndCard handle={p.handle} /></Sequence>

      {/* audio */}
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
      {sfxHits.map((st, i) => (
        <Sequence key={`h${i}`} from={Math.round(st * fps)}><Audio src={staticFile("impact.wav")} volume={0.3} /></Sequence>
      ))}
    </AbsoluteFill>
  );
};
