/* Vidéo « Récap » (2e compte, Le Récap Foot) : les résultats de la nuit, sans paris.
   Aucune photo, aucun logo : couleurs des clubs, noms et chiffres. Fond clair, cartes bleues (style « appli »).
   Le présentateur IA peut ouvrir et fermer la vidéo (props intro / outroClip). */
import React from "react";
import { AbsoluteFill, Audio, Easing, OffthreadVideo, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/fonts";

export const recapFonts = Promise.all([
  loadFont({ family: "Anton", url: staticFile("Anton.ttf") }),
  loadFont({ family: "Montserrat", url: staticFile("Montserrat.ttf"), weight: "100 900" }),
]);

type Eq = { nom: string; abbr: string; c1: string; c2: string };
type Bloc = { ligue: string; home: Eq; away: Eq; sh: number; sa: number; butsH: string[]; butsA: string[]; verdict: string };
export type RecapProps = {
  titre: string; date: string; handle: string; marque: string;
  liste: { ligue: string; home: Eq; away: Eq; sh: number; sa: number }[];
  mystere: { indice: string; equipe: Eq };
  blocs: Bloc[];
  top: string; flop: string;
  tl: { hook: number; blocs: number[]; topflop: number; mystere: number; fin: number; total: number };
  total: number;
  voixOff?: { src: string; at: number }[];
  musique?: string;
  intro?: { src: string; dur: number } | null;
  outroClip?: { src: string; dur: number } | null;
};

const BLEU = "#2350FF", NUIT = "#0D1530", OR = "#F2B705", FOND = "#F2F4FA", ROUGE = "#E5364B", VERT = "#13A35B", GRIS = "#6B7390";
const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const OUTE = Easing.bezier(0.16, 1, 0.3, 1);
const useT = () => { const f = useCurrentFrame(); const { fps } = useVideoConfig(); return f / fps; };
const ramp = (t: number, a: number, d = 0.35) => interpolate(t, [a, a + d], [0, 1], { ...cl, easing: OUTE });
const Spr = (t: number, at: number, fps: number) => spring({ frame: (t - at) * fps, fps, config: { damping: 12, stiffness: 170, mass: 0.6 } });

const Fond: React.FC = () => {
  const t = useT();
  return (
    <AbsoluteFill style={{ background: `linear-gradient(180deg, #FFFFFF 0%, ${FOND} 60%, #E6EBF7 100%)` }}>
      <AbsoluteFill style={{ opacity: 0.35, background: `radial-gradient(circle at ${50 + 20 * Math.sin(t / 3)}% 30%, rgba(35,80,255,0.18), transparent 55%)` }} />
    </AbsoluteFill>
  );
};

const Pastille: React.FC<{ e: Eq; size: number }> = ({ e, size }) => (
  <div style={{ width: size, height: size, borderRadius: size, background: `linear-gradient(145deg, ${e.c1}, ${e.c1}DD)`,
    border: `${Math.round(size / 18)}px solid ${e.c2}`, boxShadow: "0 10px 30px rgba(13,21,48,0.18)",
    display: "flex", alignItems: "center", justifyContent: "center" }}>
    <span style={{ fontFamily: "Anton", fontSize: size * 0.32, color: contraste(e.c1), letterSpacing: 1 }}>{e.abbr}</span>
  </div>
);

function contraste(hex: string): string {
  const h = hex.replace("#", "");
  const r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
  return (r * 299 + g * 587 + b * 114) / 1000 > 150 ? NUIT : "#FFFFFF";
}

const Entete: React.FC<{ p: RecapProps; actif: number }> = ({ p, actif }) => (
  <div style={{ position: "absolute", top: 70, left: 0, right: 0, display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
    <div style={{ display: "flex", gap: 10 }}>
      {p.blocs.map((b, i) => (
        <div key={i} style={{ padding: "6px 12px", borderRadius: 14, background: i === actif ? BLEU : "#FFFFFF",
          color: i === actif ? "#fff" : GRIS, fontFamily: "Montserrat", fontWeight: 800, fontSize: 24,
          boxShadow: "0 4px 12px rgba(13,21,48,0.08)" }}>{b.home.abbr}·{b.away.abbr}</div>
      ))}
    </div>
    <div style={{ fontFamily: "Montserrat", fontWeight: 700, fontSize: 26, color: GRIS }}>{p.marque} · créé avec l'IA</div>
  </div>
);

/* ------------------------------------------------ accroche : liste + équipe mystère */
const Accroche: React.FC<{ p: RecapProps }> = ({ p }) => {
  const t = useT();
  const n = p.liste.length;
  const rowH = Math.min(92, 760 / Math.max(1, n));
  return (
    <AbsoluteFill style={{ alignItems: "center" }}>
      <div style={{ marginTop: 150, padding: "10px 26px", borderRadius: 40, background: BLEU, color: "#fff",
        fontFamily: "Montserrat", fontWeight: 800, fontSize: 34, opacity: ramp(t, 0.05), transform: `scale(${0.8 + 0.2 * ramp(t, 0.05)})` }}>
        {p.date.toUpperCase()}
      </div>
      <div style={{ marginTop: 24, textAlign: "center", fontFamily: "Anton", fontSize: 112, lineHeight: 1.02, color: NUIT,
        opacity: ramp(t, 0.15), transform: `translateY(${30 * (1 - ramp(t, 0.15))}px)` }}>
        {p.titre.split(" ").slice(0, 2).join(" ")}<br /><span style={{ color: BLEU }}>{p.titre.split(" ").slice(2).join(" ")}</span>
      </div>
      <div style={{ marginTop: 30, width: 920, display: "flex", flexDirection: "column", gap: 10 }}>
        {p.liste.map((m, i) => {
          const a = ramp(t, 0.5 + i * 0.12, 0.3);
          return (
            <div key={i} style={{ height: rowH, borderRadius: 18, background: "#fff", display: "flex", alignItems: "center",
              padding: "0 22px", boxShadow: "0 6px 18px rgba(13,21,48,0.08)", opacity: a, transform: `translateX(${(1 - a) * 80}px)` }}>
              <div style={{ width: 150, fontFamily: "Montserrat", fontWeight: 700, fontSize: Math.min(22, rowH * 0.3), color: GRIS }}>{m.ligue}</div>
              <div style={{ flex: 1, textAlign: "right", fontFamily: "Montserrat", fontWeight: 800, fontSize: Math.min(32, rowH * 0.42), color: NUIT }}>{m.home.nom}</div>
              <div style={{ margin: "0 18px", minWidth: 120, textAlign: "center", padding: "4px 12px", borderRadius: 12, background: NUIT, color: "#fff",
                fontFamily: "Anton", fontSize: Math.min(40, rowH * 0.5) }}>{m.sh} - {m.sa}</div>
              <div style={{ flex: 1, fontFamily: "Montserrat", fontWeight: 800, fontSize: Math.min(32, rowH * 0.42), color: NUIT }}>{m.away.nom}</div>
            </div>
          );
        })}
      </div>
      <Mystere p={p} at={0.6 + n * 0.12} />
    </AbsoluteFill>
  );
};

const Mystere: React.FC<{ p: RecapProps; at: number }> = ({ p, at }) => {
  const t = useT();
  const a = ramp(t, at, 0.4);
  return (
    <div style={{ position: "absolute", bottom: 300, width: 920, left: 80, borderRadius: 28, background: BLEU, padding: "26px 30px",
      display: "flex", alignItems: "center", gap: 26, boxShadow: "0 18px 40px rgba(35,80,255,0.35)", opacity: a,
      transform: `translateY(${(1 - a) * 60}px) scale(${0.92 + 0.08 * a})` }}>
      <div style={{ width: 120, height: 120, borderRadius: 120, border: `6px dashed ${OR}`, display: "flex", alignItems: "center", justifyContent: "center",
        fontFamily: "Anton", fontSize: 78, color: OR, transform: `rotate(${Math.sin(t * 3) * 6}deg)` }}>?</div>
      <div style={{ flex: 1 }}>
        <div style={{ fontFamily: "Anton", fontSize: 50, color: "#fff" }}>L'ÉQUIPE MYSTÈRE</div>
        <div style={{ fontFamily: "Montserrat", fontWeight: 700, fontSize: 34, color: "#DCE4FF" }}>{p.mystere.indice}</div>
      </div>
    </div>
  );
};

/* ------------------------------------------------ un match */
const BlocMatch: React.FC<{ b: Bloc; dur: number }> = ({ b, dur }) => {
  const t = useT();
  const { fps } = useVideoConfig();
  const s1 = Spr(t, 0.05, fps), s2 = Spr(t, 0.35, fps);
  const compte = (v: number) => Math.round(v * ramp(t, 0.4, 0.6));
  const vAt = Math.max(1.2, dur * 0.62);
  const sv = Spr(t, vAt, fps);
  const coulV = b.verdict === "MATCH NUL" ? GRIS : b.verdict === "CORRECTION" ? ROUGE : "#D9480F";
  const lignes = (l: string[], side: "home" | "away") => l.slice(0, 4).map((x, i) => (
    <div key={i} style={{ fontFamily: "Montserrat", fontWeight: 700, fontSize: 30, color: NUIT, opacity: ramp(t, 0.9 + i * 0.25),
      textAlign: side === "home" ? "right" : "left" }}>⚽ {x}</div>
  ));
  return (
    <AbsoluteFill style={{ alignItems: "center" }}>
      <div style={{ marginTop: 250, padding: "10px 26px", borderRadius: 40, background: "#fff", color: BLEU, fontFamily: "Montserrat",
        fontWeight: 800, fontSize: 36, boxShadow: "0 6px 18px rgba(13,21,48,0.1)", opacity: ramp(t, 0) }}>{b.ligue.toUpperCase()}</div>
      <div style={{ marginTop: 60, width: 960, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        {[b.home, b.away].map((e, i) => (
          <div key={i} style={{ width: 300, display: "flex", flexDirection: "column", alignItems: "center", gap: 18,
            transform: `translateX(${(1 - s1) * (i ? 300 : -300)}px)`, opacity: s1 }}>
            <Pastille e={e} size={210} />
            <div style={{ fontFamily: "Anton", fontSize: e.nom.length > 11 ? 46 : 60, color: NUIT, textAlign: "center", lineHeight: 1 }}>{e.nom.toUpperCase()}</div>
          </div>
        ))}
      </div>
      <div style={{ position: "absolute", top: 560, fontFamily: "Anton", fontSize: 190, color: NUIT, transform: `scale(${0.6 + 0.4 * s2})`, opacity: s2 }}>
        {compte(b.sh)}<span style={{ color: BLEU, margin: "0 18px" }}>-</span>{compte(b.sa)}
      </div>
      <div style={{ position: "absolute", top: 930, width: 960, display: "flex", justifyContent: "space-between", gap: 40 }}>
        <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 8 }}>{lignes(b.butsH, "home")}</div>
        <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 8 }}>{lignes(b.butsA, "away")}</div>
      </div>
      <div style={{ position: "absolute", top: 1220, padding: "18px 44px", borderRadius: 22, border: `8px solid ${coulV}`, color: coulV,
        fontFamily: "Anton", fontSize: 96, background: "rgba(255,255,255,0.9)", transform: `rotate(-6deg) scale(${1.6 - 0.6 * sv})`, opacity: sv }}>
        {b.verdict}
      </div>
    </AbsoluteFill>
  );
};

/* ------------------------------------------------ top / flop */
const TopFlop: React.FC<{ p: RecapProps }> = ({ p }) => {
  const t = useT();
  const carte = (titre: string, txt: string, c: string, at: number) => {
    const a = ramp(t, at, 0.4);
    return (
      <div style={{ width: 920, borderRadius: 30, background: "#fff", padding: "30px 36px", boxShadow: "0 14px 36px rgba(13,21,48,0.12)",
        borderLeft: `22px solid ${c}`, opacity: a, transform: `translateX(${(1 - a) * 120}px)` }}>
        <div style={{ fontFamily: "Anton", fontSize: 84, color: c }}>{titre}</div>
        <div style={{ fontFamily: "Montserrat", fontWeight: 800, fontSize: 46, color: NUIT }}>{txt}</div>
      </div>
    );
  };
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: 50 }}>
      <div style={{ fontFamily: "Anton", fontSize: 100, color: NUIT, opacity: ramp(t, 0) }}>LA NUIT EN <span style={{ color: BLEU }}>2 MOTS</span></div>
      {carte("TOP", p.top, VERT, 0.3)}
      {carte("FLOP", p.flop, ROUGE, 1.6)}
    </AbsoluteFill>
  );
};

/* ------------------------------------------------ réponse de l'équipe mystère */
const Reponse: React.FC<{ p: RecapProps }> = ({ p }) => {
  const t = useT();
  const { fps } = useVideoConfig();
  const s = Spr(t, 0.4, fps);
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: 40 }}>
      <div style={{ fontFamily: "Anton", fontSize: 96, color: NUIT }}>L'ÉQUIPE <span style={{ color: BLEU }}>MYSTÈRE</span></div>
      <div style={{ fontFamily: "Montserrat", fontWeight: 700, fontSize: 38, color: GRIS, width: 900, textAlign: "center" }}>{p.mystere.indice}</div>
      <div style={{ transform: `scale(${s}) rotateY(${(1 - s) * 180}deg)` }}><Pastille e={p.mystere.equipe} size={360} /></div>
      <div style={{ fontFamily: "Anton", fontSize: 110, color: BLEU, opacity: s }}>{p.mystere.equipe.nom.toUpperCase()}</div>
    </AbsoluteFill>
  );
};

/* ------------------------------------------------ fin : renvoi vers la chaîne */
const Fin: React.FC<{ p: RecapProps }> = ({ p }) => {
  const t = useT();
  const a = ramp(t, 0.1, 0.4);
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: 36 }}>
      <div style={{ width: 940, borderRadius: 36, background: VERT, padding: "46px 40px", textAlign: "center", opacity: a,
        transform: `scale(${0.9 + 0.1 * a})`, boxShadow: "0 20px 50px rgba(19,163,91,0.35)" }}>
        <div style={{ fontFamily: "Anton", fontSize: 78, color: "#fff", lineHeight: 1.05 }}>TOUS LES SCORES<br />EN DIRECT</div>
        <div style={{ marginTop: 18, fontFamily: "Montserrat", fontWeight: 800, fontSize: 44, color: "#E9FFF3" }}>sur notre chaîne WhatsApp</div>
      </div>
      <div style={{ fontFamily: "Anton", fontSize: 92, color: NUIT, opacity: ramp(t, 0.6) }}>LIEN EN BIO 👆</div>
      <div style={{ fontFamily: "Montserrat", fontWeight: 800, fontSize: 40, color: BLEU, opacity: ramp(t, 0.9) }}>{p.handle}</div>
    </AbsoluteFill>
  );
};

export const Recap: React.FC<RecapProps> = (p) => {
  const { fps } = useVideoConfig();
  const f = (s: number) => Math.round(s * fps);
  const tl = p.tl;
  const pre = f(p.intro?.dur || 0);
  const corps = f(tl.total);
  const post = f(p.outroClip?.dur || 0);
  const bornes = [...tl.blocs, tl.topflop];
  return (
    <AbsoluteFill style={{ background: FOND }}>
      {pre ? <Sequence durationInFrames={pre}><OffthreadVideo src={staticFile(p.intro!.src)} /></Sequence> : null}
      <Sequence from={pre} durationInFrames={corps}>
        <Fond />
        {p.musique ? <Audio src={staticFile(p.musique)} loop volume={0.07} /> : null}
        {(p.voixOff || []).map((v, i) => <Sequence key={`v${i}`} from={f(v.at)}><Audio src={staticFile(v.src)} /></Sequence>)}
        <Sequence durationInFrames={f(tl.blocs[0] ?? tl.topflop)}><Accroche p={p} /></Sequence>
        {p.blocs.map((b, i) => (
          <Sequence key={i} from={f(tl.blocs[i])} durationInFrames={f(bornes[i + 1] - tl.blocs[i])}>
            <Entete p={p} actif={i} />
            <BlocMatch b={b} dur={bornes[i + 1] - tl.blocs[i]} />
          </Sequence>
        ))}
        <Sequence from={f(tl.topflop)} durationInFrames={f(tl.mystere - tl.topflop)}><TopFlop p={p} /></Sequence>
        <Sequence from={f(tl.mystere)} durationInFrames={f(tl.fin - tl.mystere)}><Reponse p={p} /></Sequence>
        <Sequence from={f(tl.fin)} durationInFrames={f(tl.total - tl.fin)}><Fin p={p} /></Sequence>
      </Sequence>
      {post ? <Sequence from={pre + corps} durationInFrames={post}><OffthreadVideo src={staticFile(p.outroClip!.src)} /></Sequence> : null}
    </AbsoluteFill>
  );
};
