import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, random, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, TITLE, BODY } from "./brand";

const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
export const OUT = Easing.bezier(0.16, 1, 0.3, 1);

/** spring 0→1 starting at second `at` */
export const useSpr = (at: number, damping = 14, mass = 0.6) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: f - at * fps, fps, config: { damping, mass, stiffness: 140 } });
};
export const useT = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  return f / fps;
};
export const ramp = (t: number, a: number, d: number) => interpolate(t, [a, a + d], [0, 1], { ...cl, easing: OUT });

/* ---------------- background ---------------- */
export const Background: React.FC<{ glow: [string, string] }> = ({ glow }) => {
  const t = useT();
  const parts = new Array(46).fill(0).map((_, i) => ({
    x: random(`x${i}`) * 1080, y: random(`y${i}`) * 1920, r: 1.5 + random(`r${i}`) * 3.5,
    sp: 14 + random(`s${i}`) * 50, ph: random(`p${i}`) * 6.28, z: 0.35 + random(`z${i}`) * 0.65,
  }));
  return (
    <AbsoluteFill style={{ backgroundColor: C.nuit, overflow: "hidden" }}>
      <AbsoluteFill style={{
        background: `radial-gradient(900px 900px at ${30 + 8 * Math.sin(t * 0.3)}% ${18 + 5 * Math.cos(t * 0.25)}%, ${glow[0]}AA, transparent 70%),
                     radial-gradient(900px 900px at ${75 + 8 * Math.cos(t * 0.22)}% ${85 + 4 * Math.sin(t * 0.3)}%, ${glow[1]}99, transparent 70%)`,
      }} />
      {/* pitch motif */}
      <svg width={1080} height={1920} style={{ position: "absolute", opacity: 0.07 }}>
        <g transform={`translate(${540 + 30 * Math.sin(t * 0.25)} 1180) rotate(${t * 2})`} fill="none" stroke="#fff" strokeWidth={3}>
          <circle r={260} /><circle r={560} /><line x1={-1200} x2={1200} y1={0} y2={0} />
        </g>
      </svg>
      {/* light beams */}
      {[0, 1].map((k) => {
        const x = ((t * 160 + k * 720) % 2000) - 700;
        return <div key={k} style={{ position: "absolute", left: x, top: -200, width: 160, height: 2400, rotate: "24deg",
          background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.05), transparent)" }} />;
      })}
      {parts.map((p, i) => {
        const y = (((p.y - t * p.sp * p.z) % 1920) + 1920) % 1920;
        const x = p.x + 20 * Math.sin(t * 0.8 + p.ph);
        const a = (0.3 + 0.3 * Math.sin(t * 1.7 + p.ph)) * p.z;
        return <div key={i} style={{ position: "absolute", left: x, top: y, width: p.r * 2 * p.z, height: p.r * 2 * p.z,
          borderRadius: 99, background: C.or, opacity: a, filter: "blur(0.5px)" }} />;
      })}
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 45%, transparent 55%, rgba(0,0,0,0.65) 100%)" }} />
    </AbsoluteFill>
  );
};

/* ---------------- text helpers ---------------- */
export const Rise: React.FC<{ at: number; children: React.ReactNode; style?: React.CSSProperties; dist?: number }> = ({ at, children, style, dist = 110 }) => {
  const t = useT();
  const p = ramp(t, at, 0.55);
  return (
    <div style={{ overflow: "hidden", paddingBottom: 6, ...style }}>
      <div style={{ translate: `0px ${(1 - p) * dist}%`, opacity: p > 0 ? 1 : 0 }}>{children}</div>
    </div>
  );
};

/** words rising one by one */
export const Title: React.FC<{ text: string; at: number; size?: number; color?: string }> = ({ text, at, size = 110, color = C.blanc }) => {
  const t = useT();
  const u = ramp(t, at + 0.3, 0.6);
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
      <div style={{ display: "flex", gap: size * 0.22, justifyContent: "center", flexWrap: "wrap" }}>
        {text.split(" ").map((w, i) => (
          <Rise key={i} at={at + i * 0.07}>
            <span style={{ fontFamily: TITLE, fontSize: size, color, lineHeight: 1.05, textShadow: "0 10px 30px rgba(0,0,0,0.5)" }}>{w}</span>
          </Rise>
        ))}
      </div>
      <div style={{ width: 150 * u, height: 8, borderRadius: 8, background: C.or, marginTop: 6, boxShadow: `0 0 24px ${C.or}` }} />
    </div>
  );
};

/** sweeping shine over text */
export const Shine: React.FC<{ at: number; children: React.ReactNode }> = ({ at, children }) => {
  const t = useT();
  const p = interpolate(t, [at, at + 0.8], [-40, 140], cl);
  return (
    <div style={{ position: "relative", display: "inline-block" }}>
      {children}
      {p > -40 && p < 140 && (
        <div style={{ position: "absolute", inset: 0, pointerEvents: "none", mixBlendMode: "overlay",
          background: `linear-gradient(110deg, transparent ${p - 18}%, rgba(255,255,255,0.95) ${p}%, transparent ${p + 18}%)` }} />
      )}
    </div>
  );
};

export const Card: React.FC<{ accent: string; children: React.ReactNode; style?: React.CSSProperties; glow?: number }> = ({ accent, children, style, glow = 0 }) => (
  <div style={{
    position: "relative", width: 920, borderRadius: 34, padding: "34px 40px 34px 56px",
    background: "linear-gradient(160deg, rgba(30,42,72,0.92), rgba(14,20,38,0.92))",
    border: "2px solid rgba(255,255,255,0.08)",
    boxShadow: `0 24px 50px rgba(0,0,0,0.45), 0 0 ${40 * glow}px ${accent}66`, ...style,
  }}>
    <div style={{ position: "absolute", left: 0, top: 26, bottom: 26, width: 10, borderRadius: 8, background: accent, boxShadow: `0 0 18px ${accent}` }} />
    {children}
  </div>
);

export const Pill: React.FC<{ children: React.ReactNode; light?: boolean; size?: number }> = ({ children, light, size = 42 }) => (
  <div style={{
    display: "inline-flex", alignItems: "center", padding: `${size * 0.5}px ${size * 1.1}px`, borderRadius: 999,
    background: light ? C.blanc : `linear-gradient(90deg, ${C.or}, ${C.or2})`,
    color: C.nuit, fontFamily: BODY, fontWeight: 900, fontSize: size, letterSpacing: 0.5,
    boxShadow: `0 14px 34px rgba(0,0,0,0.45), 0 0 30px ${light ? "rgba(255,255,255,0.25)" : C.or + "66"}`,
  }}>{children}</div>
);

export const TeamBadge: React.FC<{ abbr: string; c1: string; c2: string; size?: number }> = ({ abbr, c1, c2, size = 200 }) => (
  <div style={{
    width: size, height: size, borderRadius: size, background: `radial-gradient(circle at 35% 30%, ${c1}, ${c1} 55%, rgba(0,0,0,0.35) 140%)`,
    border: `${size * 0.045}px solid ${c2}`, outline: `4px solid rgba(255,255,255,0.12)`, outlineOffset: 8,
    display: "flex", alignItems: "center", justifyContent: "center",
    boxShadow: `0 0 60px ${c1}88, 0 20px 40px rgba(0,0,0,0.5)`,
  }}>
    <span style={{ fontFamily: TITLE, fontSize: size * 0.36, color: c2, letterSpacing: 1 }}>{abbr}</span>
  </div>
);

export const Mark: React.FC<{ size: number; style?: React.CSSProperties }> = ({ size, style }) => (
  <Img src={staticFile("flair_mark.png")} style={{ width: size, height: size, ...style }} />
);
