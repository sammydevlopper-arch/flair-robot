/* Vidéo « avant-match » du 2e compte, sur le modèle envoyé par Jos : liste des matchs, équipe mystère,
   puis pour chaque match une carte « appli », un chiffre caché puis révélé, et le carton NOTRE AVIS.
   Aucune photo ni écusson : pastilles aux couleurs des clubs. Pas de mot de pari. */
import React from "react";
import { AbsoluteFill, Audio, Easing, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { recapFonts } from "./Recap";

export const avantFonts = recapFonts;

type Eq = { nom: string; abbr: string; c1: string; c2: string; logo?: string | null; joueur?: string | null };
type Carte = { titre: string; sous: string; vh: number; va: number; n: number };
type Stat = { titre: string; onglet: string; k: number; n: number; cle: string };
type Dernier = { titre: string; comp: string; home: Eq; away: Eq; sh: number; sa: number };
type Avis = { texte: string; preuve: string; aucun: boolean };
type Match = { numAvis?: number; heure: string; ligue: string; home: Eq; away: Eq; piege?: string | null; mystere: boolean; cartes: Carte[];
  stats: Stat[]; avis: Avis; avis2?: Avis | null; derniers?: Dernier[]; num: number };
type Seg = { debut: number; derniers?: number[]; stats: number[]; revele?: number | null; avis: number; avis2?: number | null; fin: number };
export type AvantMatchProps = {
  pastille: string; ecran: string; handle: string; marque: string; format?: string; theme?: string;
  bruitages?: { src: string; at: number; vol: number }[];
  matchs: Match[];
  mystere: { equipe: Eq; adversaire: Eq; libelle: string; valeur: number; serie: boolean[]; heure: string } | null;
  tl: { hook: number; blocs: Seg[]; fin: number; total: number };
  voixOff?: { src: string; at: number }[];
  musique?: string;
};

/* Palettes du 2e compte (aucune ne reprend le gris clair + bleu du compte modèle ni le bleu nuit + or de Le Flair Foot).
   P = couleur principale, SUR_P = texte posé sur P, A = accent, ENT = en-tête des cartes, F1..F3 = fond,
   TF = texte posé sur le fond, GF = texte discret sur le fond. Les cartes restent blanches (TXT, GRIS). */
export const THEMES: Record<string, { P: string; SUR_P: string; A: string; ENT: string; ENT2: string; F1: string; F2: string; F3: string; TF: string; GF: string }> = {
  modele: { P: "#2F5BFF", SUR_P: "#FFFFFF", A: "#E8B400", ENT: "#141B2D", ENT2: "#232C45", F1: "#FFFFFF", F2: "#F1F2F6", F3: "#E4E7EF", TF: "#121826", GF: "#8A90A2" },
  terrain: { P: "#B8F22B", SUR_P: "#0B2A1F", A: "#FFFFFF", ENT: "#0B2A1F", ENT2: "#16432F", F1: "#1C6B4A", F2: "#0F4A33", F3: "#082A1D", TF: "#FFFFFF", GF: "#9FD3B8" },
  braise: { P: "#E8402F", SUR_P: "#FFFFFF", A: "#1B1B1B", ENT: "#1B1B1B", ENT2: "#3A3330", F1: "#FFF8EF", F2: "#FCE9D6", F3: "#F6D3B4", TF: "#1B1B1B", GF: "#9A7B66" },
  violet: { P: "#FF3D8B", SUR_P: "#FFFFFF", A: "#2DE2E6", ENT: "#2B1658", ENT2: "#43217F", F1: "#3A1A78", F2: "#24104A", F3: "#12082A", TF: "#FFFFFF", GF: "#B9A6E6" },
};
let BLEU = "#2F5BFF", NUIT = "#141B2D", NUIT2 = "#232C45", OR = "#E8B400", FOND = "#F1F2F6", FOND1 = "#FFFFFF", FOND3 = "#E4E7EF",
  SUR_P = "#FFFFFF", TF = "#121826", GF = "#8A90A2";
const GRIS = "#8A90A2", TXT = "#121826";
function appliquerTheme(nom?: string) {
  const th = THEMES[nom || "terrain"] || THEMES.terrain;
  BLEU = th.P; SUR_P = th.SUR_P; OR = th.A; NUIT = th.ENT; NUIT2 = th.ENT2; FOND1 = th.F1; FOND = th.F2; FOND3 = th.F3; TF = th.TF; GF = th.GF;
}
const PT = () => (contraste(BLEU) === TXT ? NUIT : BLEU); // couleur principale lisible sur une carte blanche
const alpha = (hex: string, a: number) => {
  const h = hex.replace("#", "");
  return `rgba(${parseInt(h.slice(0, 2), 16)},${parseInt(h.slice(2, 4), 16)},${parseInt(h.slice(4, 6), 16)},${a})`;
};
const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const OUTE = Easing.bezier(0.16, 1, 0.3, 1);
const useT = () => { const f = useCurrentFrame(); const { fps } = useVideoConfig(); return f / fps; };
const ramp = (t: number, a: number, d = 0.4) => interpolate(t, [a, a + d], [0, 1], { ...cl, easing: OUTE });
const ressort = (t: number, at: number, fps = 30, raide = 170) => spring({ frame: Math.max(0, (t - at) * fps), fps, config: { damping: 14, stiffness: raide, mass: 0.7 } });
const FONT = "Montserrat";

function contraste(hex: string): string {
  const h = hex.replace("#", "");
  const r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
  return (r * 299 + g * 587 + b * 114) / 1000 > 150 ? TXT : "#FFFFFF";
}

const Pastille: React.FC<{ e: Eq | null; size: number }> = ({ e, size }) => e && e.logo ? (
  <Img src={staticFile(e.logo)} style={{ width: size, height: size, objectFit: "contain", flexShrink: 0, filter: "drop-shadow(0 3px 6px rgba(20,27,45,0.18))" }} />
) : e ? (
  <div style={{ width: size, height: size, borderRadius: size, background: e.c1, border: `${Math.max(2, Math.round(size / 14))}px solid ${e.c2}`,
    boxShadow: "0 4px 14px rgba(20,27,45,0.18)", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
    <span style={{ fontFamily: "Anton", fontSize: size * 0.34, color: contraste(e.c1), letterSpacing: 0.5 }}>{e.abbr}</span>
  </div>
) : (
  <div style={{ width: size, height: size, borderRadius: size, border: `${Math.max(2, Math.round(size / 16))}px dashed ${BLEU}`,
    background: "#fff", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
    <span style={{ fontFamily: FONT, fontWeight: 900, fontSize: size * 0.5, color: PT() }}>?</span>
  </div>
);

/* Titre avec les parties [entre crochets] en bleu */
const Bicolore: React.FC<{ txt: string; size: number }> = ({ txt, size }) => (
  <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: size, color: TF, textAlign: "center", lineHeight: 1.12, letterSpacing: -0.5 }}>
    {txt.split(/(\[[^\]]+\])/).map((p, i) => p.startsWith("[") ? <span key={i} style={{ color: BLEU }}>{p.slice(1, -1)}</span> : <span key={i}>{p}</span>)}
  </div>
);

const Fond: React.FC = () => {
  const t = useT();
  return (
    <AbsoluteFill style={{ background: `radial-gradient(120% 80% at 50% 35%, ${FOND1} 0%, ${FOND} 55%, ${FOND3} 100%)` }}>
      <AbsoluteFill style={{ opacity: 0.5, background: `radial-gradient(circle at ${50 + 25 * Math.sin(t / 4)}% ${40 + 10 * Math.cos(t / 5)}%, ${alpha(BLEU, 0.10)}, transparent 50%)` }} />
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------ carte de l'équipe mystère (accroche) */
const CarteMystere: React.FC<{ p: AvantMatchProps; t: number; revele: boolean; at: number }> = ({ p, t, revele, at }) => {
  const m = p.mystere!;
  const n = m.serie.length || 10;
  const pulse = 1 + 0.025 * Math.sin(t * 5);
  return (
    <div style={{ width: 820, transform: `scale(${pulse})` }}>
      <div style={{ background: BLEU, borderRadius: 26, padding: "18px 22px", display: "flex", alignItems: "center", gap: 18,
        boxShadow: `0 0 0 6px ${alpha(BLEU, 0.15)}, 0 18px 50px ${alpha(BLEU, 0.35 + 0.15 * Math.sin(t * 4))}` }}>
        <div style={{ background: "#fff", color: PT(), borderRadius: 12, padding: "6px 12px", fontFamily: FONT, fontWeight: 900, fontSize: 30 }}>{m.heure}</div>
        <Pastille e={m.adversaire} size={62} />
        <div style={{ flex: 1, color: SUR_P, fontFamily: FONT, fontWeight: 900, fontSize: 40 }}>{m.adversaire.nom} - {revele ? m.equipe.nom : "?"}</div>
        <Pastille e={revele ? m.equipe : null} size={62} />
      </div>
      <div style={{ margin: "0 26px", background: "#fff", borderRadius: "0 0 22px 22px", padding: "16px 20px 14px", boxShadow: "0 10px 30px rgba(20,27,45,0.10)" }}>
        <div style={{ display: "flex", justifyContent: "center", gap: 12 }}>
          {Array.from({ length: n }).map((_, i) => {
            const on = ramp(t, at + 0.15 * i, 0.25);
            const ok = m.serie[i];
            return <div key={i} style={{ width: 46, height: 46, borderRadius: 46, border: `4px solid ${BLEU}`, background: on && ok ? BLEU : "#fff",
              display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${0.85 + 0.15 * on})` }}>
              {on > 0.5 && ok ? <span style={{ color: SUR_P, fontSize: 26, fontWeight: 900, fontFamily: FONT }}>✓</span> : null}</div>;
          })}
        </div>
        <div style={{ textAlign: "center", fontFamily: FONT, fontWeight: 700, fontSize: 18, color: GRIS, marginTop: 10, letterSpacing: 2 }}>TOUTES COMPÉTITIONS</div>
        <div style={{ marginTop: 10, background: BLEU, color: SUR_P, borderRadius: 10, padding: "10px 0", textAlign: "center",
          fontFamily: FONT, fontWeight: 900, fontSize: 30 }}>{m.libelle} : {revele || t > at + 0.15 * n + 0.6 ? m.valeur : "?"}</div>
      </div>
    </div>
  );
};

/* ------------------------------------------------------------ accroche : titre + liste + mystère */
const Accroche: React.FC<{ p: AvantMatchProps }> = ({ p }) => {
  const t = useT();
  const liste = p.matchs.filter((m) => !m.mystere);
  const n = liste.length;
  const rowH = Math.min(72, 640 / Math.max(1, n));
  const sortie = ramp(t, p.tl.hook - 0.45, 0.45);
  return (
    <AbsoluteFill style={{ alignItems: "center", opacity: 1 - sortie, filter: `blur(${sortie * 12}px)`, transform: `scale(${1 + 0.06 * sortie})` }}>
      <div style={{ marginTop: 130, display: "flex", alignItems: "center", gap: 12, padding: "10px 22px", borderRadius: 16, background: "#fff",
        boxShadow: "0 6px 20px rgba(20,27,45,0.10)", opacity: ramp(t, 0.05), transform: `translateY(${(1 - ramp(t, 0.05)) * -30}px)` }}>
        <div style={{ width: 34, height: 34, borderRadius: 9, background: BLEU, display: "flex", alignItems: "center", justifyContent: "center",
          color: "#fff", fontFamily: FONT, fontWeight: 900, fontSize: 22 }}>⚽</div>
        <span style={{ fontFamily: FONT, fontWeight: 900, fontSize: 32, color: PT() }}>{p.pastille}</span>
      </div>
      <div style={{ marginTop: 34, width: 960, opacity: ramp(t, 0.2), transform: `translateY(${(1 - ramp(t, 0.2)) * 30}px)` }}>
        <Bicolore txt={p.ecran} size={54} />
      </div>
      <div style={{ marginTop: 40, display: "flex", flexDirection: "column", gap: 12, width: 900 }}>
        {liste.map((m, i) => {
          const a = ressort(t, 0.5 + 0.09 * i);
          return (
            <div key={i} style={{ height: rowH, borderRadius: 16, background: "linear-gradient(180deg,#FFFFFF,#F4F5F9)", display: "flex", alignItems: "center",
              padding: "0 16px", gap: 16, boxShadow: "0 4px 14px rgba(20,27,45,0.10)", opacity: a, transform: `translateX(${(1 - a) * 120}px)` }}>
              <div style={{ background: BLEU, color: SUR_P, borderRadius: 8, padding: "4px 10px", fontFamily: FONT, fontWeight: 800, fontSize: rowH * 0.32, minWidth: 74, textAlign: "center" }}>{m.heure}</div>
              <Pastille e={m.home} size={rowH * 0.62} />
              <div style={{ flex: 1, textAlign: "center", fontFamily: FONT, fontWeight: 800, fontSize: Math.min(32, rowH * 0.42), color: TXT }}>{m.home.nom} - {m.away.nom}</div>
              <Pastille e={m.away} size={rowH * 0.62} />
            </div>
          );
        })}
      </div>
      {p.mystere ? (
        <div style={{ marginTop: 36, opacity: ressort(t, 0.6 + 0.09 * n), transform: `translateY(${(1 - ressort(t, 0.6 + 0.09 * n)) * 80}px)` }}>
          <CarteMystere p={p} t={t} revele={false} at={1.2 + 0.09 * n} />
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------ bandeau du haut : tous les matchs */
const Bandeau: React.FC<{ p: AvantMatchProps; actif: number; reveleMystere: boolean }> = ({ p, actif, reveleMystere }) => {
  const m = p.matchs[actif];
  const cache = m.mystere && !reveleMystere;
  const mys = p.mystere;
  const nomH = cache && mys && mys.equipe.nom === m.home.nom ? "?" : m.home.nom;
  const nomA = cache && mys && mys.equipe.nom === m.away.nom ? "?" : m.away.nom;
  return (
    <div style={{ position: "absolute", top: 60, left: 0, right: 0, display: "flex", flexDirection: "column", alignItems: "center", gap: 18 }}>
      <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
        {p.matchs.map((x, i) => {
          const on = i === actif;
          const cacheX = x.mystere && !reveleMystere;
          const hh = cacheX && mys && mys.equipe.nom === x.home.nom ? null : x.home;
          const aa = cacheX && mys && mys.equipe.nom === x.away.nom ? null : x.away;
          return (
            <div key={i} style={{ display: "flex", gap: 3, padding: on ? "6px 8px" : "2px", borderRadius: 14, background: on ? "#fff" : "transparent",
              border: on ? `3px solid ${BLEU}` : "3px solid transparent", opacity: on ? 1 : 0.55, boxShadow: on ? `0 4px 14px ${alpha(BLEU, 0.25)}` : "none" }}>
              <Pastille e={hh} size={on ? 40 : 26} /><Pastille e={aa} size={on ? 40 : 26} />
            </div>
          );
        })}
      </div>
      <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 36, color: TF }}>{nomH} - {nomA}</div>
    </div>
  );
};

/* ------------------------------------------------------------ carte « appli » de stats (fond des scènes) */
const Anneau: React.FC<{ v: number; n: number; c: string; size: number; prog: number }> = ({ v, n, c, size, prog }) => {
  const r = size / 2 - 7, C = 2 * Math.PI * r;
  return (
    <svg width={size} height={size}>
      <circle cx={size / 2} cy={size / 2} r={r} stroke="#E7E9F0" strokeWidth={9} fill="none" />
      <circle cx={size / 2} cy={size / 2} r={r} stroke={c} strokeWidth={9} fill="none" strokeLinecap="round"
        strokeDasharray={C} strokeDashoffset={C * (1 - (v / Math.max(1, n)) * prog)} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      <text x="50%" y="54%" textAnchor="middle" dominantBaseline="middle" fontFamily={FONT} fontWeight={800} fontSize={size * 0.22} fill={TXT}>{Math.round(v * prog)}/{n}</text>
    </svg>
  );
};

const CarteStats: React.FC<{ m: Match; t: number; at: number; flou: number; surligne?: number; onglet?: string; teteSombre?: boolean; cache?: string | null }> = ({ m, t, at, flou, surligne = -1, onglet, teteSombre, cache }) => {
  const home = cache === m.home.nom ? null : m.home, away = cache === m.away.nom ? null : m.away;
  return (
    <div style={{ width: 900, position: "relative" }}>
      {onglet ? (
        <div style={{ position: "absolute", top: -78, left: 0, background: BLEU, color: SUR_P, borderRadius: "20px 20px 0 0", padding: "16px 28px",
          fontFamily: FONT, fontWeight: 900, fontSize: 36, boxShadow: `0 -6px 20px ${alpha(BLEU, 0.25)}` }}>{onglet}</div>
      ) : null}
      <div style={{ background: "#0B0F14", padding: 14, borderRadius: onglet ? "0 54px 54px 54px" : 54, boxShadow: "0 30px 70px rgba(0,0,0,0.35)" }}>
      <div style={{ background: "#fff", borderRadius: onglet ? "0 42px 42px 42px" : 42, overflow: "hidden" }}>
        <div style={{ height: 46, background: NUIT, display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0 34px", position: "relative" }}>
          <span style={{ color: "#fff", fontFamily: FONT, fontWeight: 800, fontSize: 22 }}>{m.heure.replace("h", ":")}</span>
          <div style={{ position: "absolute", left: "50%", top: 8, transform: "translateX(-50%)", width: 150, height: 30, borderRadius: 20, background: "#0B0F14" }} />
          <div style={{ display: "flex", gap: 6, alignItems: "center" }}>{[10, 14, 18].map((h) => <div key={h} style={{ width: 5, height: h, borderRadius: 2, background: "#fff" }} />)}<div style={{ marginLeft: 6, width: 34, height: 16, borderRadius: 4, border: "2px solid #fff", padding: 2 }}><div style={{ width: "70%", height: "100%", background: "#fff", borderRadius: 2 }} /></div></div>
        </div>
        {teteSombre ? (
          <div style={{ background: `linear-gradient(180deg, ${NUIT}, ${NUIT2})`, padding: "26px 40px 22px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10, width: 220 }}>
              <Pastille e={home} size={110} /><span style={{ color: "#fff", fontFamily: FONT, fontWeight: 700, fontSize: 26 }}>{home ? home.nom : "?"}</span>
            </div>
            <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
              <span style={{ color: "#AEB6CC", fontFamily: FONT, fontWeight: 700, fontSize: 24 }}>{m.ligue}</span>
              <span style={{ color: "#fff", fontFamily: FONT, fontWeight: 900, fontSize: 56, opacity: 0.0 }}>{m.heure}</span>
            </div>
            <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10, width: 220 }}>
              <Pastille e={away} size={110} /><span style={{ color: "#fff", fontFamily: FONT, fontWeight: 700, fontSize: 26 }}>{away ? away.nom : "?"}</span>
            </div>
          </div>
        ) : null}
        {m.cartes.slice(0, 4).map((c, i) => {
          const net = i === surligne;
          const prog = ramp(t, at + 0.25 + 0.12 * i, 0.9);
          return (
            <div key={i} style={{ padding: "22px 30px", borderTop: i ? "2px solid #EEF0F5" : "none", display: "flex", alignItems: "center", gap: 20,
              filter: net ? "none" : `blur(${flou}px)`, opacity: net || flou === 0 ? 1 : 0.75 }}>
              <Pastille e={home} size={44} />
              <Anneau v={c.vh} n={c.n} c={BLEU} size={118} prog={prog} />
              <div style={{ flex: 1, textAlign: "center" }}>
                <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: 30, color: TXT }}>{c.titre}</div>
                <div style={{ fontFamily: FONT, fontWeight: 600, fontSize: 22, color: GRIS, marginTop: 4 }}>{c.sous}</div>
              </div>
              <Anneau v={c.va} n={c.n} c={OR} size={118} prog={prog} />
              <Pastille e={away} size={44} />
            </div>
          );
        })}
      </div>
      </div>
    </div>
  );
};

/* ------------------------------------------------------------ scènes d'un match */
const SceneIntro: React.FC<{ p: AvantMatchProps; m: Match; t0: number; t1: number; revealAt?: number }> = ({ p, m, t0, t1, revealAt }) => {
  const t = useT();
  const a = ressort(t, t0 + 0.05, 30, 120);
  const sortie = ramp(t, t1 - 0.22, 0.22);
  const mys = p.mystere;
  const revele = m.mystere && mys ? ramp(t, revealAt ?? t0 + 1.3, 0.5) : 1;
  const cache = m.mystere && mys && revele < 0.5 ? mys.equipe.nom : null;
  const eqs: (Eq | null)[] = [cache === m.home.nom ? null : m.home, cache === m.away.nom ? null : m.away];
  return (
    <AbsoluteFill style={{ alignItems: "center", opacity: 1 - sortie, filter: `blur(${sortie * 10}px)` }}>
      <div style={{ position: "absolute", top: 700, transform: `translateY(${(1 - a) * 700}px) perspective(1600px) rotateX(${(1 - a) * 25}deg)` }}>
        <CarteStats m={m} t={t} at={t0} flou={4} teteSombre cache={cache} />
      </div>
      <div style={{ position: "absolute", top: 205, left: 0, right: 0, display: "flex", justifyContent: "center", gap: 20, alignItems: "flex-end" }}>
        {eqs.map((e, i) => {
          const ph = ressort(t, t0 + 0.2 + 0.1 * i, 30, 110);
          return e && e.joueur ? (
            <Img key={i} src={staticFile(e.joueur)} style={{ height: 325, width: 340, objectFit: "contain", objectPosition: "bottom",
              transform: `translateY(${(1 - ph) * 260}px) scale(${0.9 + 0.1 * ph})`, opacity: ph, filter: "drop-shadow(4px 0 0 #fff) drop-shadow(-4px 0 0 #fff) drop-shadow(0 4px 0 #fff) drop-shadow(0 -4px 0 #fff) drop-shadow(0 20px 30px rgba(20,27,45,0.35))" }} />
          ) : <div key={i} style={{ width: 340, height: 325 }} />;
        })}
      </div>
      <div style={{ position: "absolute", top: 380, display: "flex", gap: 40, alignItems: "center" }}>
        {eqs.map((e, i) => {
          const b = ressort(t, t0 + 0.35 + 0.12 * i, 30, 200);
          const flip = m.mystere && i === (mys && mys.equipe.nom === m.home.nom ? 0 : 1) ? Math.abs(Math.cos(Math.PI * revele)) : 1;
          return (
            <div key={i} style={{ width: 300, height: 340, background: "#fff", borderRadius: 30, boxShadow: "0 30px 70px rgba(20,27,45,0.25)",
              display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 22,
              transform: `translateY(${(1 - b) * 400}px) rotate(${(i ? 4 : -4) * b}deg) scaleX(${flip})` }}>
              <Pastille e={e} size={160} />
              <span style={{ fontFamily: FONT, fontWeight: 900, fontSize: 34, color: e ? TXT : PT() }}>{e ? e.nom : "?"}</span>
            </div>
          );
        })}
        <div style={{ position: "absolute", left: "50%", top: 270, transform: `translateX(-50%) scale(${ressort(t, t0 + 0.6)})`, background: BLEU, color: SUR_P,
          borderRadius: 14, padding: "8px 16px", fontFamily: FONT, fontWeight: 900, fontSize: 32, boxShadow: `0 8px 24px ${alpha(BLEU, 0.4)}` }}>{m.heure}</div>
      </div>
      {m.piege ? (
        <div style={{ position: "absolute", top: 1660, background: OR, color: contraste(OR), borderRadius: 16, padding: "14px 30px", fontFamily: FONT, fontWeight: 900, fontSize: 40,
          transform: `scale(${ressort(t, t0 + 0.9)}) rotate(-3deg)`, boxShadow: "0 10px 30px rgba(232,180,0,0.4)" }}>⚠ LE MATCH PIÈGE</div>
      ) : null}
    </AbsoluteFill>
  );
};

const SceneStat: React.FC<{ m: Match; s: Stat; idx: number; t0: number; t1: number; cache?: string | null }> = ({ m, s, idx, t0, t1, cache }) => {
  const t = useT();
  const entree = ressort(t, t0, 30, 140);
  const sortie = ramp(t, t1 - 0.3, 0.3);
  const rev = ramp(t, t0 + 1.0, 0.6);
  const val = Math.round(s.k * rev);
  const points = Math.min(s.n, 10);
  return (
    <AbsoluteFill style={{ alignItems: "center", opacity: 1 - sortie, filter: `blur(${sortie * 10}px)` }}>
      <div style={{ position: "absolute", top: 250, width: 960, textAlign: "center", opacity: ramp(t, t0 + 0.1), transform: `translateY(${(1 - ramp(t, t0 + 0.1)) * 20}px)` }}>
        <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: 46, color: TF }}>{s.titre}</div>
        <div style={{ marginTop: 6, display: "flex", justifyContent: "center", alignItems: "baseline", gap: 16, height: 190 }}>
          {rev < 0.05 ? (
            <span style={{ fontFamily: FONT, fontWeight: 900, fontSize: 190, color: OR, transform: `rotate(${6 * Math.sin(t * 8)}deg)`, display: "inline-block" }}>?</span>
          ) : (
            <>
              <span style={{ fontFamily: FONT, fontWeight: 900, fontSize: 190, color: BLEU, transform: `scale(${1 + 0.15 * (1 - rev)})`, display: "inline-block" }}>{val}</span>
              <span style={{ fontFamily: FONT, fontWeight: 900, fontSize: 74, color: TF }}>sur {s.n}</span>
            </>
          )}
        </div>
        <div style={{ display: "flex", justifyContent: "center", gap: 10, marginTop: 4 }}>
          {Array.from({ length: points }).map((_, i) => {
            const on = ramp(t, t0 + 1.0 + 0.07 * i, 0.2) * (i < s.k ? 1 : 0);
            return <div key={i} style={{ width: 30, height: 30, borderRadius: 30, background: on > 0.5 ? OR : "#fff", border: `3px solid ${on > 0.5 ? OR : "#D9DCE5"}`,
              transform: `scale(${0.8 + 0.3 * on})` }} />;
          })}
        </div>
      </div>
      <div style={{ position: "absolute", top: 760, transform: `translateY(${(1 - entree) * 260}px) perspective(1600px) rotateX(${(1 - entree) * 18}deg)` }}>
        <CarteStats m={m} t={t} at={t0} flou={5} surligne={idx % 4} onglet={s.onglet} cache={cache} />
      </div>
    </AbsoluteFill>
  );
};

const SceneAvis: React.FC<{ m: Match; t0: number; t1: number; a?: Avis; label?: string }> = ({ m, t0, t1, a, label }) => {
  const t = useT();
  const sortie = ramp(t, t1 - 0.3, 0.3);
  const titre = ressort(t, t0, 30, 200);
  const boite = ressort(t, t0 + 0.35, 30, 150);
  const ligne = ressort(t, t0 + 0.75, 30, 150);
  const coche = ramp(t, t0 + 1.1, 0.3);
  const av = a || m.avis;
  const aucun = av.aucun;
  const etiquette = label || `Avis ${m.numAvis ?? m.num}`;
  return (
    <AbsoluteFill style={{ alignItems: "center", opacity: 1 - sortie, filter: `blur(${sortie * 10}px)` }}>
      <div style={{ position: "absolute", top: 300, fontFamily: FONT, fontWeight: 900, fontSize: 112, color: aucun ? TF : BLEU, letterSpacing: -2,
        transform: `scale(${0.6 + 0.4 * titre})`, opacity: titre }}>{aucun ? "PAS D'AVIS" : "NOTRE AVIS"}</div>
      <div style={{ position: "absolute", top: 480, width: 860, transform: `translateY(${(1 - boite) * 300}px)`, opacity: boite }}>
        <div style={{ background: aucun ? "#9AA0B2" : BLEU, borderRadius: "24px 24px 24px 0", padding: "26px 34px", color: SUR_P, fontFamily: FONT, fontWeight: 900,
          fontSize: 50, lineHeight: 1.15, boxShadow: `0 20px 50px ${aucun ? "rgba(0,0,0,0.15)" : `${alpha(BLEU, 0.35)}`}` }}>
          {aucun ? "Les chiffres ne tranchent pas" : `${etiquette} : ${av.texte}`}
        </div>
        {!aucun ? (
          <div style={{ marginTop: 18, background: "#fff", borderRadius: 18, padding: "20px 26px", display: "flex", alignItems: "center", gap: 16,
            boxShadow: "0 12px 34px rgba(20,27,45,0.14)", transform: `translateX(${(1 - ligne) * -200}px)`, opacity: ligne }}>
            <span style={{ flex: 1, fontFamily: FONT, fontWeight: 800, fontSize: 36, color: PT() }}>{av.texte}</span>
            <div style={{ width: 54, height: 54, borderRadius: 54, background: BLEU, color: SUR_P, display: "flex", alignItems: "center", justifyContent: "center",
              fontSize: 34, fontWeight: 900, transform: `scale(${coche})` }}>✓</div>
          </div>
        ) : null}
        {!aucun && av.preuve ? (
          <div style={{ marginTop: 26, display: "flex", justifyContent: "center", opacity: ramp(t, t0 + 1.3) }}>
            <div style={{ background: "#fff", borderRadius: 14, padding: "12px 22px", boxShadow: "0 8px 24px rgba(20,27,45,0.10)", fontFamily: FONT, fontWeight: 800, fontSize: 30, color: TXT }}>
              <span style={{ color: PT() }}>{av.preuve.split(" · ")[0]}</span> {av.preuve.split(" · ").slice(1).join(" · ")}
            </div>
          </div>
        ) : null}
      </div>
      <div style={{ position: "absolute", top: 1060, opacity: 0.35, filter: "blur(3px)" }}>
        <CarteStats m={m} t={t} at={t0 - 2} flou={3} />
      </div>
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------ dernier match : score caché puis révélé */
const SceneDernier: React.FC<{ d: Dernier; t0: number; t1: number }> = ({ d, t0, t1 }) => {
  const t = useT();
  const entree = ressort(t, t0, 30, 150);
  const sortie = ramp(t, t1 - 0.25, 0.25);
  const rev = ramp(t, t0 + 1.1, 0.35);
  const score = (v: number) => rev < 0.5 ? "?" : String(v);
  return (
    <AbsoluteFill style={{ alignItems: "center", opacity: 1 - sortie, filter: `blur(${sortie * 10}px)` }}>
      <div style={{ position: "absolute", top: 380, width: 900, transform: `translateY(${(1 - entree) * 400}px) scale(${0.9 + 0.1 * entree})`, opacity: entree }}>
        <div style={{ display: "inline-block", background: BLEU, color: SUR_P, borderRadius: "22px 22px 0 0", padding: "16px 28px", fontFamily: FONT,
          fontWeight: 900, fontSize: 44, lineHeight: 1.1, maxWidth: 760, boxShadow: `0 -6px 20px ${alpha(BLEU, 0.25)}` }}>{d.titre}</div>
        <div style={{ background: "#fff", borderRadius: "0 26px 26px 26px", boxShadow: "0 26px 60px rgba(20,27,45,0.16)", padding: "26px 30px 34px" }}>
          <div style={{ textAlign: "center", fontFamily: FONT, fontWeight: 700, fontSize: 26, color: GRIS }}>Dernier match · {d.comp}</div>
          <div style={{ marginTop: 22, display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <div style={{ width: 230, display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
              <Pastille e={d.home} size={130} /><span style={{ fontFamily: FONT, fontWeight: 800, fontSize: 30, color: TXT, textAlign: "center" }}>{d.home.nom}</span>
            </div>
            <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 130, color: rev < 0.5 ? PT() : TXT, transform: `scale(${1 + 0.25 * Math.sin(Math.PI * rev)})`,
              display: "flex", gap: 18 }}>
              <span>{score(d.sh)}</span><span style={{ color: GRIS }}>–</span><span>{score(d.sa)}</span>
            </div>
            <div style={{ width: 230, display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
              <Pastille e={d.away} size={130} /><span style={{ fontFamily: FONT, fontWeight: 800, fontSize: 30, color: TXT, textAlign: "center" }}>{d.away.nom}</span>
            </div>
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------ accroche d'un seul gros match (photos des deux joueurs) */
const AccrocheMatch: React.FC<{ p: AvantMatchProps }> = ({ p }) => {
  const t = useT();
  const m = p.matchs[0];
  const sortie = ramp(t, p.tl.hook - 0.45, 0.45);
  const a = ressort(t, 0.1, 30, 120);
  return (
    <AbsoluteFill style={{ alignItems: "center", opacity: 1 - sortie, filter: `blur(${sortie * 12}px)` }}>
      <AbsoluteFill style={{ background: `linear-gradient(120deg, ${m.home.c1}33 0%, transparent 45%, transparent 55%, ${m.away.c1}33 100%)` }} />
      <div style={{ marginTop: 150, textAlign: "center", opacity: ramp(t, 0.05) }}>
        <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 44, color: TF }}>{m.home.nom} - {m.away.nom}</div>
        <div style={{ fontFamily: FONT, fontWeight: 700, fontSize: 30, color: BLEU, marginTop: 6 }}>{p.pastille.charAt(0) + p.pastille.slice(1).toLowerCase()} · {m.ligue}</div>
      </div>
      <div style={{ position: "absolute", top: 330, left: 0, right: 0, display: "flex", justifyContent: "center", gap: 10 }}>
        {[m.home, m.away].map((e, i) => e.joueur ? (
          <Img key={i} src={staticFile(e.joueur)} style={{ width: 430, height: 540, objectFit: "contain", objectPosition: "bottom",
            transform: `translateX(${(1 - a) * (i ? 300 : -300)}px)`, opacity: a, filter: "drop-shadow(4px 0 0 #fff) drop-shadow(-4px 0 0 #fff) drop-shadow(0 4px 0 #fff) drop-shadow(0 -4px 0 #fff) drop-shadow(0 24px 30px rgba(20,27,45,0.35))" }} />
        ) : (
          <div key={i} style={{ width: 430, height: 540, display: "flex", alignItems: "flex-end", justifyContent: "center", paddingBottom: 60 }}>
            <div style={{ transform: `scale(${a})` }}><Pastille e={e} size={300} /></div>
          </div>
        ))}
      </div>
      <div style={{ position: "absolute", top: 850, width: 900, transform: `scale(${0.8 + 0.2 * ressort(t, 0.4)})` }}>
        <div style={{ background: BLEU, borderRadius: 30, padding: "30px 20px", textAlign: "center", boxShadow: `0 24px 60px ${alpha(BLEU, 0.4)}` }}>
          <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 92, color: SUR_P, lineHeight: 1 }}>ON ANALYSE</div>
          <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 58, color: SUR_P, marginTop: 12 }}>{m.home.nom.toUpperCase()} - {m.away.nom.toUpperCase()}</div>
        </div>
        <div style={{ margin: "0 30px", background: "#fff", borderRadius: "0 0 22px 22px", padding: "18px 24px", display: "flex", alignItems: "center",
          justifyContent: "space-between", boxShadow: "0 10px 30px rgba(20,27,45,0.10)" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}><Pastille e={m.home} size={60} /><span style={{ fontFamily: FONT, fontWeight: 800, fontSize: 30 }}>{m.home.nom}</span></div>
          <div style={{ background: BLEU, color: SUR_P, borderRadius: 12, padding: "6px 14px", fontFamily: FONT, fontWeight: 900, fontSize: 32 }}>{m.heure}</div>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}><span style={{ fontFamily: FONT, fontWeight: 800, fontSize: 30 }}>{m.away.nom}</span><Pastille e={m.away} size={60} /></div>
        </div>
        {m.avis2 ? (
          <div style={{ marginTop: 26, textAlign: "center", fontFamily: FONT, fontWeight: 900, fontSize: 40, color: TF, opacity: ramp(t, 1.0) }}>
            2 avis <span style={{ color: BLEU }}>? ?</span></div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

const Fin: React.FC<{ p: AvantMatchProps; t0: number }> = ({ p, t0 }) => {
  const t = useT();
  const a = ressort(t, t0 + 0.1, 30, 140);
  return (
    <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: 40 }}>
      <div style={{ transform: `scale(${0.7 + 0.3 * a})`, opacity: a, textAlign: "center" }}>
        <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 96, color: TF, lineHeight: 1.05 }}>ABONNE-TOI</div>
        <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 60, color: BLEU, marginTop: 12 }}>une analyse chaque jour</div>
      </div>
      <div style={{ background: BLEU, color: SUR_P, borderRadius: 22, padding: "24px 44px", fontFamily: FONT, fontWeight: 900, fontSize: 52,
        transform: `translateY(${(1 - ressort(t, t0 + 0.5)) * 200}px) scale(${1 + 0.03 * Math.sin(t * 5)})`, boxShadow: `0 18px 50px ${alpha(BLEU, 0.4)}` }}>
        LIEN EN BIO 👆
      </div>
      <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: 34, color: GF, opacity: ramp(t, t0 + 0.8) }}>{p.handle}</div>
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------ vidéo complète */
export const AvantMatch: React.FC<AvantMatchProps> = (p) => {
  appliquerTheme(p.theme);  // avant tout le reste : les scènes lisent les couleurs du thème
  const t = useT();
  const { fps } = useVideoConfig();
  const blocs = p.tl.blocs;
  const actif = blocs.findIndex((b) => t >= b.debut && t < b.fin);
  const derive = 1 + 0.012 * Math.sin(t / 3);
  const enFin = t >= p.tl.fin;
  return (
    <AbsoluteFill style={{ background: FOND }}>
      <Fond />
      <AbsoluteFill style={{ transform: `scale(${derive})` }}>
        {t < p.tl.hook ? (p.format === "match" ? <AccrocheMatch p={p} /> : <Accroche p={p} />) : null}
        {actif >= 0 ? (() => {
          const b = blocs[actif];
          const m = p.matchs[actif];
          const ders = b.derniers || [];
          const tApresDerniers = b.stats.length ? b.stats[0] : b.avis;
          const tFinIntro = ders.length ? ders[0] : tApresDerniers;
          const scenes: React.ReactNode[] = [];
          // équipe mystère : cachée pendant tout le match, révélée à la fin de son bloc (après les chiffres)
          const tRevele = b.revele ?? null;
          if (t < tFinIntro) scenes.push(<SceneIntro key="i" p={p} m={m} t0={b.debut} t1={tFinIntro} revealAt={tRevele !== null ? 1e9 : undefined} />);
          if (tRevele !== null && t >= tRevele && t < b.avis) scenes.push(<SceneIntro key="r" p={p} m={m} t0={tRevele} t1={b.avis} revealAt={tRevele + 1.1} />);
          ders.forEach((d0, j) => {
            const d1 = j + 1 < ders.length ? ders[j + 1] : tApresDerniers;
            if (t >= d0 && t < d1 && m.derniers && m.derniers[j]) scenes.push(<SceneDernier key={`d${j}`} d={m.derniers[j]} t0={d0} t1={d1} />);
          });
          b.stats.forEach((s0, j) => {
            const s1 = j + 1 < b.stats.length ? b.stats[j + 1] : (b.revele ?? b.avis);
            if (t >= s0 && t < s1 && m.stats[j]) scenes.push(<SceneStat key={`s${j}`} m={m} s={m.stats[j]} idx={j} t0={s0} t1={s1} cache={m.mystere && p.mystere ? p.mystere.equipe.nom : null} />);
          });
          const finAvis1 = b.avis2 && m.avis2 ? b.avis2 : b.fin;
          if (t >= b.avis && t < finAvis1) scenes.push(<SceneAvis key="a" m={m} t0={b.avis} t1={finAvis1} label={m.avis2 ? "Avis 1" : undefined} />);
          if (b.avis2 && m.avis2 && t >= b.avis2) scenes.push(<SceneAvis key="a2" m={m} t0={b.avis2} t1={b.fin} a={m.avis2} label="Avis 2" />);
          const revele = !m.mystere || t > (b.revele != null ? b.revele + 1.1 : b.debut + 1.3);
          return (<>
            <Bandeau p={p} actif={actif} reveleMystere={revele} />
            {scenes}
          </>);
        })() : null}
        {enFin ? <Fin p={p} t0={p.tl.fin} /> : null}
      </AbsoluteFill>
      <div style={{ position: "absolute", bottom: 46, left: 0, right: 0, textAlign: "center", fontFamily: FONT, fontWeight: 700, fontSize: 24, color: GF, letterSpacing: 1 }}>
        {p.marque} · contenu créé avec l'IA
      </div>
      {p.musique ? <Audio src={staticFile(p.musique)} volume={0.1} loop /> : null}
      {(p.bruitages || []).map((b, i) => (
        <Sequence key={`b${i}`} from={Math.max(0, Math.round(b.at * fps))}><Audio src={staticFile(b.src)} volume={b.vol} /></Sequence>
      ))}
      {(p.voixOff || []).map((v, i) => (
        <Sequence key={i} from={Math.round(v.at * fps)}><Audio src={staticFile(v.src)} volume={1} /></Sequence>
      ))}
    </AbsoluteFill>
  );
};
