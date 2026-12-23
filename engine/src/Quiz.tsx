/* Vidéo « Quiz » (défis foot). Nom, @, couleurs et police viennent des props : quiz/marque.json pour le 2e compte,
   quiz/marque_leflairfoot.json quand le quiz est publié sur Le Flair Foot (variable QUIZ_COMPTE).
   Aucune photo de joueur, aucun logo : texte, formes et silhouette dessinées. */
import React from "react";
import { AbsoluteFill, Audio, Easing, Img, OffthreadVideo, Sequence, interpolate, random, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/fonts";

export const Q_TITLE = "ArchivoBlack";
export const Q_BODY = "Montserrat";
export const quizFonts = Promise.all([
  loadFont({ family: Q_TITLE, url: staticFile("quiz/ArchivoBlack.woff2") }),
  loadFont({ family: Q_TITLE, url: staticFile("quiz/ArchivoBlack-ext.woff2") }),
  loadFont({ family: Q_BODY, url: staticFile("Montserrat.ttf"), weight: "100 900" }),
  loadFont({ family: "Anton", url: staticFile("Anton.ttf") }),
]);
/* Police des titres : Archivo Black (2e compte) ou celle de la marque (props.police, ex. « Anton » pour Le Flair Foot). */
const QT = "var(--qt), ArchivoBlack";

type Couleurs = { fond: string; fond2: string; accent: string; accent2: string; texte: string; doux: string; carte: string };
type QTL = { start: number; options: number; countdown: number; reveal: number; end: number };
type TL = {
  hook: number; steps?: number[]; clubA?: number; clubB?: number; clubs?: number[]; indices?: number[]; questions?: QTL[];
  countdown: number; countdownLen: number; reveal: number; outro: number; total: number;
};
export type QuizProps = {
  type: "carriere" | "deux_clubs" | "qui_suis_je" | "trois_clubs" | "histoire";
  nom: string; handle: string; couleurs: Couleurs;
  hook: { big: string; sub: string };
  tl: TL; total: number;
  voixAccroche: string; voixReponse: string; voixOff?: { src: string; at: number }[];
  cta: string; outro: [string, string]; abonne: string; police?: string; titre?: string;
  steps?: { annees: string; club: string }[];
  reponse?: { nom: string; details: string };
  clubs?: [string, string];
  reponses?: { nom: string; detail: string }[];
  plus?: string;
  indices?: { titre: string; lignes: string[] }[];
  questions?: { q: string; options: string[]; bonne: number }[];
  photo?: { src: string; credit: string } | null;
  intro?: { src: string; dur: number } | null;
  outroClip?: { src: string; dur: number } | null;
};

const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const OUTE = Easing.bezier(0.16, 1, 0.3, 1);
const useT = () => { const f = useCurrentFrame(); const { fps } = useVideoConfig(); return f / fps; };
const useSpr = (at: number, damping = 12, stiffness = 160) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  return spring({ frame: f - at * fps, fps, config: { damping, stiffness, mass: 0.6 } });
};
const ramp = (t: number, a: number, d: number) => interpolate(t, [a, a + d], [0, 1], { ...cl, easing: OUTE });
const fit = (text: string, width: number, max: number, k = 0.66) => Math.min(max, width / Math.max(1, text.length * k));

/* ---------------------------------------------------------------- fond */
const Fond: React.FC<{ c: Couleurs }> = ({ c }) => {
  const t = useT();
  const marks = new Array(18).fill(0).map((_, i) => ({
    x: random(`qx${i}`) * 1080, y: random(`qy${i}`) * 1920, s: 60 + random(`qs${i}`) * 120,
    r: random(`qr${i}`) * 40 - 20, v: 10 + random(`qv${i}`) * 30, ph: random(`qp${i}`) * 6.28,
  }));
  return (
    <AbsoluteFill style={{ background: `linear-gradient(160deg, ${c.fond} 0%, ${c.fond2} 55%, ${c.fond} 100%)`, overflow: "hidden" }}>
      {/* bandes diagonales qui défilent */}
      <AbsoluteFill style={{
        opacity: 0.08,
        backgroundImage: `repeating-linear-gradient(135deg, ${c.accent} 0 4px, transparent 4px 90px)`,
        backgroundPosition: `${(t * 40) % 127}px 0px`,
      }} />
      {marks.map((m, i) => {
        const y = (((m.y - t * m.v) % 2100) + 2100) % 2100 - 100;
        return <div key={i} style={{ position: "absolute", left: m.x, top: y, fontFamily: QT, fontSize: m.s,
          color: i % 3 === 0 ? c.accent2 : c.accent, opacity: 0.07 + 0.04 * Math.sin(t + m.ph), rotate: `${m.r + 6 * Math.sin(t * 0.7 + m.ph)}deg` }}>?</div>;
      })}
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 40%, transparent 50%, rgba(0,0,0,0.6) 100%)" }} />
    </AbsoluteFill>
  );
};

/* ---------------------------------------------------------------- en-tête */
const Marque: React.FC<{ p: QuizProps }> = ({ p }) => {
  const s = useSpr(0.05);
  const { couleurs: c } = p;
  return (
    <div style={{ position: "absolute", top: 90, width: 1080, display: "flex", justifyContent: "center" }}>
      <div style={{ scale: `${s}`, rotate: "-2deg", background: c.accent, color: c.fond, fontFamily: QT, fontSize: 40,
        padding: "10px 30px", borderRadius: 14, letterSpacing: 2, boxShadow: `0 10px 0 ${c.accent2}` }}>{p.nom}</div>
    </div>
  );
};

/* Coupe l'accroche en 2 lignes équilibrées si elle est longue (texte plus gros, lu d'un coup d'œil). */
const deuxLignes = (s: string): string[] => {
  const w = s.split(" ");
  if (s.length <= 12 || w.length < 2) return [s];
  let best = 1, gap = Infinity;
  for (let i = 1; i < w.length; i++) {
    const d = Math.abs(w.slice(0, i).join(" ").length - w.slice(i).join(" ").length);
    if (d < gap) { gap = d; best = i; }
  }
  return [w.slice(0, best).join(" "), w.slice(best).join(" ")];
};

const Accroche: React.FC<{ p: QuizProps; end: number }> = ({ p, end }) => {
  const t = useT();
  const { couleurs: c } = p;
  const pop = useSpr(0, 9, 240); // texte lisible dès la 1re image (miniature, arrêt du scroll)
  const k = ramp(t, end - 0.35, 0.5); // 0 = grand écran, 1 = rangé en haut
  const shake = t < 1.4 ? Math.sin(t * 50) * 6 * Math.max(0, 1.4 - t) : 0;
  const lignes = deuxLignes(p.hook.big);
  const kw = p.police === "Anton" ? 0.47 : 0.7;
  const bigSize = Math.min(...lignes.map((l) => fit(l, 960, 175, kw)));
  const sub = k < 0.5 ? p.hook.sub : (p.titre || p.hook.sub);
  return (
    <div style={{ position: "absolute", width: 1080, top: interpolate(k, [0, 1], [560, 205]), display: "flex",
      flexDirection: "column", alignItems: "center", gap: 26 }}>
      <div style={{ opacity: 1 - k, height: interpolate(k, [0, 1], [bigSize * 1.08 * lignes.length, 0]), overflow: "visible" }}>
        <div style={{ fontFamily: QT, fontSize: bigSize, color: c.accent, scale: `${0.82 + 0.18 * pop}`, translate: `${shake}px 0px`,
          textAlign: "center", lineHeight: 1.02, textShadow: `0 8px 0 ${c.accent2}, 0 20px 40px rgba(0,0,0,0.5)` }}>
          {lignes.map((l, i) => <div key={i}>{l}</div>)}
        </div>
      </div>
      <div style={{ fontFamily: QT, fontSize: interpolate(k, [0, 1], [70, 44]), color: c.texte, textAlign: "center",
        width: 960, lineHeight: 1.12, opacity: ramp(t, 0.1, 0.25) * (k > 0.35 && k < 0.65 ? 0 : 1) }}>{sub}</div>
    </div>
  );
};

/* ---------------------------------------------------------------- blocs */
const Carte: React.FC<{ c: Couleurs; at: number; children: React.ReactNode; style?: React.CSSProperties; from?: "left" | "right" | "up" }> =
  ({ c, at, children, style, from = "left" }) => {
    const s = useSpr(at, 13, 170);
    const off = (1 - s) * (from === "up" ? 0 : from === "left" ? -700 : 700);
    return (
      <div style={{ translate: `${off}px ${from === "up" ? (1 - s) * 200 : 0}px`, opacity: s > 0.02 ? 1 : 0,
        background: c.carte, borderRadius: 26, border: `3px solid ${c.accent}55`, boxShadow: "0 18px 40px rgba(0,0,0,0.45)", ...style }}>
        {children}
      </div>
    );
  };

const Carriere: React.FC<{ p: QuizProps }> = ({ p }) => {
  const c = p.couleurs;
  const steps = p.steps || [];
  const times = p.tl.steps || [];
  const top = 380;
  const avail = 910;
  const rowH = Math.min(128, avail / steps.length);
  const fs = Math.min(56, rowH * 0.44);
  return (
    <div style={{ position: "absolute", top, left: 70, width: 940 }}>
      {steps.map((s, i) => (
        <div key={i} style={{ height: rowH, display: "flex", alignItems: "center" }}>
          <Carte c={c} at={times[i]} from={i % 2 ? "right" : "left"} style={{ width: 940, height: rowH - 16, display: "flex", alignItems: "center",
            borderLeft: `14px solid ${i % 2 ? c.accent2 : c.accent}` }}>
            <div style={{ width: 300, paddingLeft: 26, fontFamily: QT, fontSize: fs * 0.86, color: i % 2 ? c.accent2 : c.accent }}>{s.annees}</div>
            <div style={{ flex: 1, fontFamily: Q_BODY, fontWeight: 800, fontSize: fit(s.club, 600, fs, 0.6), color: c.texte,
              whiteSpace: "nowrap", overflow: "hidden" }}>{s.club}</div>
          </Carte>
        </div>
      ))}
    </div>
  );
};

const Clubs: React.FC<{ p: QuizProps }> = ({ p }) => {
  const c = p.couleurs;
  const t = useT();
  const list = p.clubs || [];
  const times = p.tl.clubs || [p.tl.clubA || 0, p.tl.clubB || 0];
  const n: number = list.length;
  const up = ramp(t, p.tl.reveal - 0.1, 0.6);
  const plus0 = useSpr((times[0] || 0) + 0.5, 8, 220);
  const h0 = n === 3 ? 170 : 230;
  const box = (name: string, at: number, col: string, from: "left" | "right") => (
    <Carte c={c} at={at} from={from} style={{ width: 900, height: interpolate(up, [0, 1], [h0, n === 3 ? 92 : 130]), display: "flex",
      alignItems: "center", justifyContent: "center", border: `5px solid ${col}` }}>
      <div style={{ fontFamily: QT, fontSize: interpolate(up, [0, 1], [fit(name, 820, n === 3 ? 84 : 96, 0.72), fit(name, 820, n === 3 ? 48 : 64, 0.72)]),
        color: c.texte, textAlign: "center" }}>{name}</div>
    </Carte>
  );
  const cols = [c.accent, c.accent2, c.accent];
  return (
    <div style={{ position: "absolute", top: interpolate(up, [0, 1], [n === 3 ? 400 : 470, 380]), width: 1080, display: "flex",
      flexDirection: "column", alignItems: "center", gap: interpolate(up, [0, 1], [n === 3 ? 14 : 30, 8]) }}>
      {list.map((name, i) => (
        <React.Fragment key={i}>
          {i > 0 ? <div style={{ fontFamily: QT, fontSize: interpolate(up, [0, 1], [n === 3 ? 80 : 110, 44]), color: c.accent2,
            scale: `${plus0}`, lineHeight: 1 }}>+</div> : null}
          {box(name, times[i] || 0, cols[i % 3], i % 2 ? "right" : "left")}
        </React.Fragment>
      ))}
    </div>
  );
};

const Indices: React.FC<{ p: QuizProps }> = ({ p }) => {
  const c = p.couleurs;
  const list = p.indices || [];
  const times = p.tl.indices || [];
  return (
    <div style={{ position: "absolute", top: 390, left: 70, width: 940, display: "flex", flexDirection: "column", gap: 26 }}>
      {list.map((ind, i) => (
        <Carte key={i} c={c} at={times[i]} from="up" style={{ padding: "26px 34px", borderLeft: `14px solid ${i === 1 ? c.accent2 : c.accent}` }}>
          <div style={{ display: "inline-block", background: i === 1 ? c.accent2 : c.accent, color: c.fond, fontFamily: QT,
            fontSize: 34, padding: "4px 16px", borderRadius: 10, marginBottom: 12 }}>{ind.titre}</div>
          {ind.lignes.map((l, j) => (
            <div key={j} style={{ fontFamily: Q_BODY, fontWeight: 800, fontSize: fit(l, 860, 54, 0.58), color: c.texte, lineHeight: 1.25 }}>{l}</div>
          ))}
        </Carte>
      ))}
    </div>
  );
};

const Histoire: React.FC<{ p: QuizProps }> = ({ p }) => {
  const t = useT();
  const c = p.couleurs;
  const qs = p.questions || [];
  const tls = p.tl.questions || [];
  const i = tls.findIndex((q) => t >= q.start - 0.05 && t < q.end);
  const s = useSpr(tls[Math.max(0, i)]?.start ?? 0, 12, 170);  // appelé à chaque image (règle des hooks)
  if (i < 0) return null;
  const q = qs[i];
  const tq = tls[i];
  const shown = t >= tq.reveal;
  const out = ramp(t, tq.end - 0.35, 0.35);
  const letters = ["A", "B", "C", "D"];
  return (
    <div style={{ position: "absolute", top: 360, left: 60, width: 960, opacity: 1 - out }}>
      <div style={{ textAlign: "center", fontFamily: QT, fontSize: 38, color: c.accent2, marginBottom: 16 }}>QUESTION {i + 1}/{qs.length}</div>
      <Carte c={c} at={tq.start} from="up" style={{ padding: "30px 34px", scale: `${0.9 + 0.1 * s}`, border: `4px solid ${c.accent}` }}>
        <div style={{ fontFamily: Q_BODY, fontWeight: 800, fontSize: fit(q.q, 2400, 54, 0.6), color: c.texte, textAlign: "center", lineHeight: 1.2 }}>{q.q}</div>
      </Carte>
      <div style={{ marginTop: 30, display: "flex", flexDirection: "column", gap: 18 }}>
        {q.options.map((o, j) => {
          const good = j === q.bonne;
          const bg = shown ? (good ? c.accent : `${c.carte}`) : c.carte;
          return (
            <Carte key={j} c={c} at={tq.options + j * 0.12} from={j % 2 ? "right" : "left"} style={{ display: "flex", alignItems: "center",
              height: 104, background: bg, opacity: shown && !good ? 0.45 : 1, border: `3px solid ${shown && good ? c.accent : c.accent + "55"}` }}>
              <div style={{ width: 96, height: 104, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: QT,
                fontSize: 50, color: shown && good ? c.fond : c.accent2 }}>{letters[j]}</div>
              <div style={{ flex: 1, fontFamily: Q_BODY, fontWeight: 800, fontSize: fit(o, 760, 50, 0.6), color: shown && good ? c.fond : c.texte }}>{o}</div>
              {shown && good ? <div style={{ paddingRight: 30, fontFamily: QT, fontSize: 54, color: c.fond }}>✓</div> : null}
            </Carte>
          );
        })}
      </div>
    </div>
  );
};

/* ---------------------------------------------------------------- compte à rebours */
const Rebours: React.FC<{ p: QuizProps; y: number; at?: number; len?: number; cta?: string }> = ({ p, y, at, len, cta }) => {
  const t = useT();
  const c = p.couleurs;
  const a = at ?? p.tl.countdown;
  const n = len ?? p.tl.countdownLen;
  if (t < a - 0.3 || t >= a + n - 0.02) return null;
  const left = Math.max(0, n - (t - a));
  const num = Math.min(n, Math.ceil(left - 1e-6));
  const frac = left - Math.floor(left);
  const pulse = 1 + 0.12 * Math.max(0, frac - 0.75) / 0.25;
  const appear = ramp(t, a - 0.3, 0.35);
  const R = 108;
  const circ = 2 * Math.PI * R;
  const urgent = num <= 3;
  return (
    <div style={{ position: "absolute", top: y, width: 1080, display: "flex", flexDirection: "column", alignItems: "center", opacity: appear }}>
      <div style={{ position: "relative", width: 2 * R + 40, height: 2 * R + 40, scale: `${pulse}` }}>
        <svg width={2 * R + 40} height={2 * R + 40} style={{ position: "absolute" }}>
          <circle cx={R + 20} cy={R + 20} r={R} fill={c.carte} stroke={`${c.texte}22`} strokeWidth={22} />
          <circle cx={R + 20} cy={R + 20} r={R} fill="none" stroke={urgent ? c.accent2 : c.accent} strokeWidth={22}
            strokeDasharray={circ} strokeDashoffset={circ * (1 - left / n)} strokeLinecap="round"
            transform={`rotate(-90 ${R + 20} ${R + 20})`} />
        </svg>
        <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center",
          fontFamily: QT, fontSize: 124, color: urgent ? c.accent2 : c.texte }}>{num}</div>
      </div>
      {cta !== "" ? <div style={{ marginTop: 26, fontFamily: QT, fontSize: 40, color: c.texte, textAlign: "center", width: 900 }}>{cta ?? p.cta}</div> : null}
    </div>
  );
};

/* ---------------------------------------------------------------- réponse */
const Silhouette: React.FC<{ c: Couleurs; size: number }> = ({ c, size }) => (
  <svg width={size} height={size} viewBox="0 0 200 200">
    <circle cx={100} cy={100} r={96} fill={c.fond2} stroke={c.accent} strokeWidth={6} />
    <circle cx={100} cy={78} r={34} fill={`${c.texte}30`} />
    <path d="M40 176 C46 128 74 116 100 116 C126 116 154 128 160 176 Z" fill={`${c.texte}30`} />
    <text x={100} y={92} textAnchor="middle" fontFamily={Q_TITLE} fontSize={56} fill={c.accent}>?</text>
  </svg>
);

const Reponse: React.FC<{ p: QuizProps }> = ({ p }) => {
  const t = useT();
  const c = p.couleurs;
  const at = p.tl.reveal;
  const s = useSpr(at, 10, 180);
  const dim = ramp(t, at, 0.3);
  const flash = interpolate(t, [at, at + 0.08, at + 0.4], [0, 0.85, 0], cl);
  const burst = new Array(26).fill(0).map((_, i) => ({ a: (i / 26) * Math.PI * 2 + random(`ba${i}`), d: 300 + random(`bd${i}`) * 420,
    col: i % 2 ? c.accent : c.accent2, z: 10 + random(`bz${i}`) * 18 }));
  const go = ramp(t, at, 1.1);
  const multi = p.type === "deux_clubs" || p.type === "trois_clubs";
  if (t < at - 0.05) return null;
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ background: `${c.fond}`, opacity: dim * (multi ? 0.6 : 0.95) }} />
      <AbsoluteFill style={{ background: c.texte, opacity: flash }} />
      {burst.map((b, i) => (
        <div key={i} style={{ position: "absolute", left: 540 + Math.cos(b.a) * b.d * go - b.z / 2, top: 960 + Math.sin(b.a) * b.d * go - b.z / 2,
          width: b.z, height: b.z, borderRadius: i % 3 ? 99 : 3, background: b.col, opacity: 1 - go * 0.9, rotate: `${go * 300}deg` }} />
      ))}
      {multi ? <Reponses p={p} /> : (
        <div style={{ position: "absolute", top: 560, width: 1080, display: "flex", flexDirection: "column", alignItems: "center", gap: 28, scale: `${s}` }}>
          <div style={{ background: c.accent2, color: c.texte, fontFamily: QT, fontSize: 40, padding: "8px 26px", borderRadius: 12, rotate: "-2deg" }}>C'ÉTAIT…</div>
          {p.photo ? <Photo p={p} size={300} /> : <Silhouette c={c} size={250} />}
          <div style={{ fontFamily: QT, fontSize: fit(p.reponse?.nom || "", 980, 112, 0.74), color: c.accent, textAlign: "center",
            textShadow: `0 7px 0 ${c.accent2}`, lineHeight: 1.05, width: 1000 }}>{p.reponse?.nom}</div>
          <div style={{ fontFamily: Q_BODY, fontWeight: 700, fontSize: 38, color: c.doux, textAlign: "center", width: 900, lineHeight: 1.3 }}>{p.reponse?.details}</div>
        </div>
      )}
    </AbsoluteFill>
  );
};

const Photo: React.FC<{ p: QuizProps; size: number }> = ({ p, size }) => (
  <div style={{ width: size, height: size, borderRadius: size, overflow: "hidden", border: `8px solid ${p.couleurs.accent}`,
    boxShadow: `0 0 0 8px ${p.couleurs.accent2}` }}>
    <Img src={staticFile(p.photo!.src)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 20%" }} />
  </div>
);

const Credit: React.FC<{ p: QuizProps }> = ({ p }) => {
  const t = useT();
  if (!p.photo || t < p.tl.reveal) return null;
  return <div style={{ position: "absolute", bottom: 40, width: 1080, textAlign: "center", fontFamily: Q_BODY, fontWeight: 600,
    fontSize: 22, color: p.couleurs.doux, opacity: 0.85 }}>{p.photo.credit}</div>;
};

const Reponses: React.FC<{ p: QuizProps }> = ({ p }) => {
  const c = p.couleurs;
  const at = p.tl.reveal;
  const t = useT();
  return (
    <div style={{ position: "absolute", top: p.type === "trois_clubs" ? 760 : 820, left: 70, width: 940, display: "flex", flexDirection: "column", gap: 22 }}>
      {p.photo && p.type === "trois_clubs" ? <div style={{ alignSelf: "center", scale: `${ramp(t, at, 0.4)}` }}><Photo p={p} size={220} /></div> : null}
      <div style={{ alignSelf: "center", background: c.accent2, color: c.texte, fontFamily: QT, fontSize: 40, padding: "8px 26px",
        borderRadius: 12, opacity: ramp(t, at, 0.3) }}>{p.type === "trois_clubs" ? ((p.reponses || []).length > 1 ? "LES BONNES RÉPONSES" : "LA RÉPONSE") : "QUELQUES BONNES RÉPONSES"}</div>
      {(p.reponses || []).map((r, i) => (
        <Carte key={i} c={c} at={at + 0.35 + i * 0.55} from={i % 2 ? "right" : "left"} style={{ padding: "18px 28px", borderLeft: `14px solid ${c.accent}` }}>
          <div style={{ fontFamily: QT, fontSize: fit(r.nom, 860, 66, 0.72), color: c.accent }}>{r.nom}</div>
          <div style={{ fontFamily: Q_BODY, fontWeight: 700, fontSize: 32, color: c.doux }}>{r.detail}</div>
        </Carte>
      ))}
      {p.plus ? <div style={{ alignSelf: "center", fontFamily: QT, fontSize: 38, color: c.texte, marginTop: 6,
        opacity: ramp(t, at + 2.2, 0.4) }}>{p.plus}</div> : null}
    </div>
  );
};

const Fin: React.FC<{ p: QuizProps }> = ({ p }) => {
  const t = useT();
  const c = p.couleurs;
  const at = p.tl.outro;
  const s = useSpr(at, 12, 170);
  const s2 = useSpr(at + 0.5, 12, 170);
  if (t < at - 0.05) return null;
  return (
    <AbsoluteFill style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "flex-end",
      paddingBottom: p.type === "deux_clubs" || p.type === "trois_clubs" ? 110 : 230, gap: 22 }}>
      <div style={{ scale: `${s}`, background: c.accent, color: c.fond, fontFamily: QT, fontSize: 54, padding: "16px 34px",
        borderRadius: 18, textAlign: "center", lineHeight: 1.15, boxShadow: `0 10px 0 ${c.accent2}` }}>{p.outro[0]}<br />{p.outro[1]}</div>
      <div style={{ scale: `${s2}`, fontFamily: QT, fontSize: 40, color: c.texte, textAlign: "center" }}>{p.abonne}</div>
      {p.handle ? <div style={{ scale: `${s2}`, fontFamily: Q_BODY, fontWeight: 800, fontSize: 38, color: c.doux }}>{p.handle}</div> : null}
    </AbsoluteFill>
  );
};

const Progression: React.FC<{ p: QuizProps }> = ({ p }) => {
  const t = useT();
  const k = Math.min(1, t / Math.max(0.1, p.tl.reveal));
  return (
    <div style={{ position: "absolute", top: 0, left: 0, width: 1080, height: 14, background: `${p.couleurs.texte}18` }}>
      <div style={{ width: 1080 * k, height: 14, background: k < 1 ? p.couleurs.accent : p.couleurs.accent2 }} />
    </div>
  );
};

/* ---------------------------------------------------------------- sons */
const Sons: React.FC<{ p: QuizProps }> = ({ p }) => {
  const { fps } = useVideoConfig();
  const f = (s: number) => Math.max(0, Math.round(s * fps));
  const tl = p.tl;
  const qs = tl.questions || [];
  const pops = tl.steps || tl.indices || tl.clubs || (qs.length ? qs.map((q) => q.start) : [tl.clubA || 0, tl.clubB || 0]);
  const cds = qs.length ? qs.map((q) => ({ a: q.countdown, r: q.reveal })) : [{ a: tl.countdown, r: tl.reveal }];
  const voiceEnd = (p.voixReponse ? tl.reveal + 3 : tl.reveal);
  const off = p.voixOff || [];
  return (
    <>
      <Audio src={staticFile("quiz/musique.wav")} loop
        volume={(fr) => { const s = fr / fps; if (off.length) return 0.09;
          return (s < 3.4 || (s > tl.reveal && s < voiceEnd)) && (p.voixAccroche || p.voixReponse) ? 0.12 : 0.26; }} />
      {off.map((v, i) => <Sequence key={`v${i}`} from={f(v.at)}><Audio src={staticFile(v.src)} /></Sequence>)}
      {p.voixAccroche ? <Sequence from={f(0.25)}><Audio src={staticFile(p.voixAccroche)} /></Sequence> : null}
      {pops.map((s, i) => <Sequence key={`w${i}`} from={f(s)} durationInFrames={f(0.6)}><Audio src={staticFile("quiz/swoosh.wav")} volume={0.5} /></Sequence>)}
      {cds.map((cd, k) => (
        <React.Fragment key={`c${k}`}>
          {new Array(tl.countdownLen).fill(0).map((_, i) => (
            <Sequence key={`t${k}-${i}`} from={f(cd.a + i)} durationInFrames={f(0.3)}>
              <Audio src={staticFile(i >= tl.countdownLen - 3 ? "quiz/tac.wav" : "quiz/tic.wav")} volume={0.8} />
            </Sequence>
          ))}
          <Sequence from={f(cd.r)} durationInFrames={f(1.4)}><Audio src={staticFile("quiz/ding.wav")} volume={0.8} /></Sequence>
        </React.Fragment>
      ))}
      {p.voixReponse ? <Sequence from={f(tl.reveal + (qs.length ? 0.1 : 0.45))}><Audio src={staticFile(p.voixReponse)} /></Sequence> : null}
      <Sequence from={f(tl.outro)} durationInFrames={f(0.6)}><Audio src={staticFile("quiz/swoosh.wav")} volume={0.5} /></Sequence>
    </>
  );
};

/* ---------------------------------------------------------------- vidéo */
export const Quiz: React.FC<QuizProps> = (p) => {
  const { fps } = useVideoConfig();
  const pre = Math.round((p.intro?.dur || 0) * fps);
  const body = Math.round(p.tl.total * fps);
  const post = Math.round((p.outroClip?.dur || 0) * fps);
  if (!pre && !post) return <QuizBody {...p} />;
  return (
    <AbsoluteFill style={{ backgroundColor: p.couleurs.fond }}>
      {pre ? <Sequence durationInFrames={pre}><OffthreadVideo src={staticFile(p.intro!.src)} /></Sequence> : null}
      <Sequence from={pre} durationInFrames={body}><QuizBody {...p} /></Sequence>
      {post ? <Sequence from={pre + body} durationInFrames={post}><OffthreadVideo src={staticFile(p.outroClip!.src)} /></Sequence> : null}
    </AbsoluteFill>
  );
};

/* Le quiz lui-même (sans les clips du présentateur). */
const QuizBody: React.FC<QuizProps> = (p) => {
  const t = useT();
  const firstBlock = p.tl.steps?.[0] ?? p.tl.indices?.[0] ?? p.tl.clubs?.[0] ?? p.tl.questions?.[0]?.start ?? p.tl.clubA ?? 3.4;
  const hideContent = t >= p.tl.reveal + 0.5 && p.type !== "deux_clubs";
  const yCd = p.type === "carriere" ? 1300 : p.type === "deux_clubs" ? 1130 : p.type === "trois_clubs" ? 1230 : 1170;
  return (
    <AbsoluteFill style={{ fontFamily: Q_BODY, ["--qt" as string]: p.police || Q_TITLE } as React.CSSProperties}>
      <Fond c={p.couleurs} />
      <Progression p={p} />
      <Marque p={p} />
      <Accroche p={p} end={firstBlock} />
      {!hideContent && p.type === "carriere" ? <Carriere p={p} /> : null}
      {p.type === "deux_clubs" || p.type === "trois_clubs" ? <Clubs p={p} /> : null}
      {p.type === "histoire" ? <Histoire p={p} /> : null}
      {!hideContent && p.type === "qui_suis_je" ? <Indices p={p} /> : null}
      {p.type === "histoire"
        ? (p.tl.questions || []).map((q, i) => <Rebours key={i} p={p} y={1340} at={q.countdown} len={p.tl.countdownLen} cta="" />)
        : <Rebours p={p} y={yCd} />}
      {p.type !== "histoire" ? <Reponse p={p} /> : null}
      <Credit p={p} />
      <Fin p={p} />
      <Sons p={p} />
    </AbsoluteFill>
  );
};
