/* « Bilan de nos avis » (2e compte) : même look que les avant-match, chaque avis tamponné réussi ou raté. */
import React from "react";
import { AbsoluteFill, Audio, Easing, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

type Eq = { nom: string; abbr: string; c1: string; c2: string; logo?: string | null };
type Ligne = { home: Eq; away: Eq; sh: number; sa: number; avis: string; ok: boolean };
export type BilanAvisProps = { titre: string; bons: number; total_avis: number; handle: string; marque: string; lignes: Ligne[];
  tl: { lignes: number[]; fin: number; total: number }; voixOff?: { src: string; at: number }[]; musique?: string };

// palette « vert terrain » du 2e compte (Stat Terrain) ; TF/GF = texte posé sur le fond vert, TXT = texte sur les cartes blanches
const BLEU = "#B8F22B", SUR_P = "#0B2A1F", VERT = "#14A35A", ROUGE = "#E5364B", TXT = "#121826", TF = "#FFFFFF", GF = "#9FD3B8", FONT = "Montserrat";
const cl = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ramp = (t: number, a: number, d = 0.35) => interpolate(t, [a, a + d], [0, 1], { ...cl, easing: Easing.bezier(0.16, 1, 0.3, 1) });
const ressort = (t: number, at: number) => spring({ frame: Math.max(0, (t - at) * 30), fps: 30, config: { damping: 13, stiffness: 180, mass: 0.6 } });

const Logo: React.FC<{ e: Eq; size: number }> = ({ e, size }) => e.logo ? (
  <Img src={staticFile(e.logo)} style={{ width: size, height: size, objectFit: "contain" }} />
) : (
  <div style={{ width: size, height: size, borderRadius: size, background: e.c1, border: `3px solid ${e.c2}`, display: "flex", alignItems: "center",
    justifyContent: "center", fontFamily: "Anton", fontSize: size * 0.34, color: "#fff" }}>{e.abbr}</div>
);

export const BilanAvis: React.FC<BilanAvisProps> = (p) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const n = p.lignes.length;
  const rowH = Math.min(118, 1180 / Math.max(1, n));
  const faits = p.lignes.filter((_, i) => t >= p.tl.lignes[i] + 0.4);
  const bonsVus = faits.filter((l) => l.ok).length;
  const enFin = t >= p.tl.fin;
  return (
    <AbsoluteFill style={{ background: `radial-gradient(120% 80% at 50% 35%, #1C6B4A 0%, #0F4A33 55%, #082A1D 100%)` }}>
      <AbsoluteFill style={{ alignItems: "center", opacity: 1 - ramp(t, p.tl.fin - 0.3, 0.3) }}>
        <div style={{ marginTop: 120, fontFamily: FONT, fontWeight: 900, fontSize: 58, color: TF, textAlign: "center", width: 960,
          opacity: ramp(t, 0.05), transform: `translateY(${(1 - ramp(t, 0.05)) * -30}px)` }}>
          {p.titre.split(" DE ")[0]} <span style={{ color: BLEU }}>DE {p.titre.split(" DE ").slice(1).join(" DE ")}</span>
        </div>
        <div style={{ marginTop: 18, display: "flex", alignItems: "baseline", gap: 14, transform: `scale(${0.7 + 0.3 * ressort(t, 0.4)})` }}>
          <span style={{ fontFamily: FONT, fontWeight: 900, fontSize: 150, color: BLEU }}>{t < (p.tl.lignes[0] ?? 3) ? "?" : bonsVus}</span>
          <span style={{ fontFamily: FONT, fontWeight: 900, fontSize: 70, color: TF }}>sur {p.total_avis}</span>
        </div>
        <div style={{ marginTop: 20, display: "flex", flexDirection: "column", gap: 12, width: 960 }}>
          {p.lignes.map((l, i) => {
            const a = ressort(t, 0.6 + 0.08 * i);
            const actif = t >= p.tl.lignes[i] && (i + 1 >= n || t < p.tl.lignes[i + 1]);
            const tampon = ressort(t, p.tl.lignes[i] + 0.4);
            return (
              <div key={i} style={{ height: rowH, borderRadius: 18, background: "#fff", display: "flex", alignItems: "center", gap: 14, padding: "0 18px",
                boxShadow: actif ? "0 10px 30px rgba(184,242,43,0.35)" : "0 4px 14px rgba(20,27,45,0.08)", border: actif ? `3px solid ${BLEU}` : "3px solid transparent",
                opacity: a, transform: `translateX(${(1 - a) * 140}px) scale(${actif ? 1.03 : 1})` }}>
                <Logo e={l.home} size={rowH * 0.5} />
                <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: rowH * 0.3, color: TXT, minWidth: rowH * 1.1, textAlign: "center" }}>{l.sh}-{l.sa}</div>
                <Logo e={l.away} size={rowH * 0.5} />
                <div style={{ flex: 1, fontFamily: FONT, fontWeight: 800, fontSize: Math.min(30, rowH * 0.27), color: TXT, lineHeight: 1.1 }}>{l.avis}</div>
                <div style={{ width: rowH * 0.62, height: rowH * 0.62, borderRadius: rowH, background: l.ok ? VERT : ROUGE, color: "#fff", display: "flex",
                  alignItems: "center", justifyContent: "center", fontSize: rowH * 0.36, fontWeight: 900, transform: `scale(${tampon}) rotate(${(1 - tampon) * -40}deg)` }}>
                  {l.ok ? "✓" : "✗"}</div>
              </div>
            );
          })}
        </div>
      </AbsoluteFill>
      {enFin ? (
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: 36 }}>
          <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 96, color: TF, transform: `scale(${0.7 + 0.3 * ressort(t, p.tl.fin)})` }}>ABONNE-TOI</div>
          <div style={{ background: BLEU, color: SUR_P, borderRadius: 22, padding: "24px 44px", fontFamily: FONT, fontWeight: 900, fontSize: 52,
            transform: `translateY(${(1 - ressort(t, p.tl.fin + 0.4)) * 200}px)` }}>LIEN EN BIO 👆</div>
          <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: 34, color: GF }}>{p.handle}</div>
        </AbsoluteFill>
      ) : null}
      <div style={{ position: "absolute", bottom: 46, left: 0, right: 0, textAlign: "center", fontFamily: FONT, fontWeight: 700, fontSize: 24, color: GF }}>
        {p.marque} · contenu créé avec l'IA</div>
      {p.musique ? <Audio src={staticFile(p.musique)} volume={0.08} loop /> : null}
      {(p.voixOff || []).map((v, i) => <Sequence key={i} from={Math.round(v.at * fps)}><Audio src={staticFile(v.src)} /></Sequence>)}
    </AbsoluteFill>
  );
};
