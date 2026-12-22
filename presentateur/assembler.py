"""Habille le débrief brut (sortie Kaggle) en vidéo verticale 1080x1920 prête à vérifier.

python presentateur/assembler.py <dossier_sortie_debrief> <fichier_final.mp4> [segment]
segment : debrief (défaut), intro_quiz, fin_quiz…
Ajoute : sous-titres phrase par phrase, mention « Contenu généré par IA », musique discrète ;
pour le débrief, le bandeau du score et le rappel de la chaîne à la fin. Ne publie rien.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
POLICE_TITRE = RACINE / "engine/public/Anton.ttf"
POLICE_TEXTE = RACINE / "engine/public/Montserrat.ttf"
MUSIQUE = RACINE / "engine/public/music.wav"


def duree(fichier: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(fichier)], capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def t_ass(s: float) -> str:
    h, rest = divmod(s, 3600)
    m, sec = divmod(rest, 60)
    return f"{int(h)}:{int(m):02d}:{sec:05.2f}"


def decouper(phrase: str, maxi: int = 34) -> list[str]:
    """Coupe une phrase en morceaux courts (lisibles sur téléphone)."""
    mots, lignes, cur = phrase.split(), [], ""
    for m in mots:
        if len(cur) + len(m) + 1 > maxi and cur:
            lignes.append(cur)
            cur = m
        else:
            cur = f"{cur} {m}".strip()
    if cur:
        lignes.append(cur)
    return lignes


def sous_titres(phrases: list[dict], chemin: Path) -> None:
    entete = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: ST,Montserrat,62,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,5,2,2,60,60,560,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    lignes, t = [], 0.0
    for p in phrases:
        morceaux = decouper(p["phrase"])
        total = sum(len(m) for m in morceaux) or 1
        for m in morceaux:
            d = p["secondes"] * len(m) / total
            texte = m.replace("{", "(").replace("}", ")")
            lignes.append(f"Dialogue: 0,{t_ass(t)},{t_ass(t + d)},ST,,0,0,0,,{texte}")
            t += d
    chemin.write_text(entete + "\n".join(lignes) + "\n", encoding="utf-8")


def echapper(txt: str) -> str:
    return txt.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\u2019").replace("%", "\\%")


def main() -> None:
    dossier, final = Path(sys.argv[1]), Path(sys.argv[2])
    segment = sys.argv[3] if len(sys.argv) > 3 else "debrief"
    brut = dossier / f"parole_{segment}.mp4"
    journal = json.loads((dossier / "journal_debrief.json").read_text(encoding="utf-8"))
    entrees = json.loads((RACINE / "presentateur/entrees/debrief.json").read_text(encoding="utf-8"))
    titre = entrees.get("bandeau") or entrees.get("match", "").split(",")[0]
    avec_bandeau = segment == "debrief" and titre
    d = duree(brut)
    with tempfile.TemporaryDirectory() as tmp:
        ass = Path(tmp) / "st.ass"
        sous_titres(journal.get("segments", {}).get(segment, {}).get("phrases", []), ass)
        fin = max(0.0, d - 3.0) if segment == "debrief" else d + 10
        bandeau = (
            f"drawbox=x=0:y=150:w=iw:h=130:color=black@0.55:t=fill,"
            f"drawtext=fontfile='{POLICE_TITRE}':text='{echapper(titre.upper())}':fontsize=70:fontcolor=white:x=(w-tw)/2:y=180,"
        ) if avec_bandeau else ""
        filtres = (
            f"[0:v]scale=1080:-2:flags=lanczos,crop=1080:1920,setsar=1,"
            f"{bandeau}"
            f"drawtext=fontfile='{POLICE_TITRE}':text='CONTENU GÉNÉRÉ PAR IA':fontsize=36:fontcolor=white@0.85:box=1:boxcolor=black@0.45:boxborderw=12:x=40:y=60,"
            f"subtitles='{ass}':fontsdir='{POLICE_TEXTE.parent}',"
            f"drawbox=x=0:y=820:w=iw:h=220:color=0x0b7a3e@0.92:t=fill:enable='gte(t,{fin})',"
            f"drawtext=fontfile='{POLICE_TITRE}':text='REJOINS LA CHAÎNE WHATSAPP':fontsize=72:fontcolor=white:x=(w-tw)/2:y=850:enable='gte(t,{fin})',"
            f"drawtext=fontfile='{POLICE_TITRE}':text='LIEN EN BIO':fontsize=54:fontcolor=white:x=(w-tw)/2:y=955:enable='gte(t,{fin})'[v];"
            f"[1:a]volume=0.10,afade=t=out:st={max(0.0, d - 1.5)}:d=1.5[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]"
        )
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(brut), "-stream_loop", "-1", "-i", str(MUSIQUE),
               "-filter_complex", filtres, "-map", "[v]", "-map", "[a]", "-t", f"{d:.2f}",
               "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
               "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(final)]
        subprocess.run(cmd, check=True)
    print(f"Vidéo prête : {final} ({duree(final):.1f} s)")


if __name__ == "__main__":
    main()
