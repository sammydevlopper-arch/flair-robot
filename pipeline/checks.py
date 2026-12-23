"""Contrôles automatiques avant publication, avec correction quand c'est possible.

Chaque contrôle renvoie une liste de « problèmes » :
  {"code": ..., "msg": ..., "fix": "auto" | "rerender" | "reencode" | None}
  fix = None -> bloquant : la vidéo n'est pas publiée et Jos reçoit l'explication.

Les contrôles passent plusieurs fois :
  1. après l'écriture du script (mots interdits, longueurs, équipes) -> réécriture par Claude si besoin ;
  2. après le rendu (fichier, format, durée, son, écran noir, silence) -> nouveau rendu ou réencodage ;
  3. juste avant l'envoi (légendes, match toujours prévu, pas de doublon) -> corrections des légendes ;
  4. après l'envoi, plusieurs passages de verify.py (publié ? erreur ? -> nouvel essai).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from pathlib import Path

from . import config, guard

MIN_OCTETS = 100_000
DUREES = {"Match": (15, 90), "Rapid": (12, 90), "DeepPublic": (15, 180), "Bilan": (10, 60), "Quiz": (15, 60)}  # secondes (Shorts : 3 min max)
LIMITES = {"tiktok": 2200, "instagram": 2200, "facebook": 5000, "youtube_description": 5000}


def problem(code: str, msg: str, fix: str | None = None) -> dict:
    return {"code": code, "msg": msg, "fix": fix}


def blocking(problems: list[dict]) -> list[dict]:
    return [p for p in problems if not p.get("fix")]


def summary(problems: list[dict]) -> str:
    return "; ".join(p["msg"] for p in problems)


# ---------------------------------------------------------------- 1. script
def check_script(m: dict, s: dict) -> list[dict]:
    from . import writer
    out = []
    if s.get("_template"):
        out.append(problem("modele", "script de test (pas de clé API Claude) : jamais publié"))
    if s.get("status") != "ok":
        out.append(problem("skip", f"écarté par le rédacteur : {s.get('skip_reason')}"))
        return out
    for p in writer.validate(s):
        out.append(problem("longueur", p, "auto"))
    bad = guard.check({k: v for k, v in s.items() if not k.startswith("_") and k != "facts_used"})
    if bad:
        out.append(problem("mots", f"mots interdits {bad}", "auto"))
    text = json.dumps({k: s.get(k) for k in ("hook", "verdict", "caption_hook")}, ensure_ascii=False).lower()
    names = [m["home"]["short"], m["away"]["short"], m["home"].get("name", ""), m["away"].get("name", "")]
    if not any(n and n.lower() in text for n in names):
        out.append(problem("equipes", "ni l'accroche ni le verdict ne citent les équipes du match", "auto"))
    # Le verdict codé (pour le bilan du lendemain) doit dire la même chose que le verdict affiché.
    from . import bilan
    lines = " ".join(l["t"] for l in (s.get("verdict") or {}).get("lines", [])[:2])
    said = bilan.parse_verdict_text(lines, m["home"], m["away"])
    coded = (s.get("prediction") or {}).get("outcome")
    if said and coded and said != coded:
        out.append(problem("verdict", f"verdict codé « {coded} » différent du verdict affiché « {lines} »", "auto"))
    elif not said and not coded:
        out.append(problem("verdict", f"verdict « {lines} » impossible à vérifier demain (dire clairement qui gagne, "
                                      "ou « match nul », ou « ne perd pas »)", "auto"))
    return out


# ---------------------------------------------------------------- 2. vidéo
def _probe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:200] or "ffprobe a échoué")
    return json.loads(r.stdout)


def _detect(path: Path, flt: str, key: str) -> list[float]:
    """Durées des passages repérés par un filtre ffmpeg (blackdetect / silencedetect)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), *flt.split(), "-f", "null", "-"],
                       capture_output=True, text=True, timeout=600)
    return [float(x) for x in re.findall(rf"{key}[:=]\s*([0-9.]+)", r.stderr)]


def check_video(path: Path, fmt: str) -> list[dict]:
    if not path.exists() or path.stat().st_size < MIN_OCTETS:
        return [problem("fichier", f"{path.name} absent ou vide", "rerender")]
    try:
        info = _probe(path)
    except Exception as e:
        return [problem("fichier", f"{path.name} illisible ({e})", "rerender")]
    out = []
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    if not v:
        return [problem("image", "pas de piste vidéo", "rerender")]
    if (v.get("width"), v.get("height")) != (1080, 1920):
        out.append(problem("taille", f"format {v.get('width')}x{v.get('height')} au lieu de 1080x1920", "reencode"))
    if v.get("codec_name") != "h264" or v.get("pix_fmt") not in ("yuv420p", "yuvj420p"):
        out.append(problem("codec", f"codage {v.get('codec_name')}/{v.get('pix_fmt')} (attendu h264/yuv420p)",
                           "reencode"))
    if not a:
        out.append(problem("son", "pas de piste son", "rerender"))
    dur = float(info["format"].get("duration") or 0)
    lo, hi = DUREES.get(fmt, (10, 180))
    if not lo <= dur <= hi:
        out.append(problem("duree", f"durée {dur:.1f} s hors de {lo}-{hi} s"))
    if path.stat().st_size > 280 * 1024 * 1024:
        out.append(problem("poids", "fichier de plus de 280 Mo"))
    black = _detect(path, "-vf blackdetect=d=1.5:pix_th=0.05 -an", "black_duration")
    if black:
        out.append(problem("noir", f"écran noir de {max(black):.1f} s", "rerender"))
    if a:
        silence = _detect(path, "-af silencedetect=noise=-55dB:d=4 -vn", "silence_duration")
        if silence:
            out.append(problem("silence", f"silence de {max(silence):.1f} s", "rerender"))
    return out


def reencode(path: Path) -> None:
    """Remet la vidéo au format des réseaux (1080x1920, h264, yuv420p, son AAC, lecture rapide)."""
    tmp = path.with_name(path.stem + "_fix.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path),
                    "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart", str(tmp)], check=True)
    tmp.replace(path)


# ---------------------------------------------------------------- 3. légendes
def _cut(text: str, n: int) -> str:
    if len(text) <= n:
        return text
    cut = text[: n - 1].rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:-–") + "…"


def fix_captions(caps: dict, teams: list[str]) -> tuple[dict, list[str], list[dict]]:
    """Corrige les légendes. Renvoie (légendes corrigées, corrections faites, problèmes restants)."""
    caps, done = dict(caps), []
    for k, v in list(caps.items()):
        if not isinstance(v, str):
            continue
        if guard.find_banned(v):  # on retire la ligne fautive plutôt que de publier un mot lié aux paris
            kept = [l for l in v.split("\n") if not guard.find_banned(l)]
            caps[k] = "\n".join(kept).strip()
            done.append(f"{k} : ligne avec un mot interdit retirée")
            if len(caps[k]) < 25 and k != "youtube_title":  # presque vide : légende neutre de secours
                tags = " ".join(t for t in re.findall(r"#\w+", v) if not guard.find_banned(t))
                caps[k] = (f"{' – '.join(teams[:2]) or 'Les matchs du jour'} : mon analyse avant le match ⚽\n"
                           f"Ton score en commentaire 👇\n{tags}").strip()
                done.append(f"{k} : remplacée par une légende neutre")
        clean = caps[k].replace("<", "").replace(">", "")
        if clean != caps[k]:
            caps[k] = clean
            done.append(f"{k} : caractères < > retirés")
    for k, n in LIMITES.items():
        if k in caps and len(caps[k]) > n:
            caps[k] = _cut(caps[k], n)
            done.append(f"{k} raccourcie à {n} caractères")
    if "instagram" in caps and len(re.findall(r"#\w+", caps["instagram"])) > 30:
        tags = re.findall(r"#\w+", caps["instagram"])
        for t in tags[30:]:
            caps["instagram"] = caps["instagram"].replace(t, "", 1)
        caps["instagram"] = re.sub(r"[ \t]+", " ", caps["instagram"]).strip()
        done.append("instagram : hashtags limités à 30")
    if guard.find_banned(caps.get("youtube_title", "")) or len(caps.get("youtube_title", "")) < 2:
        caps["youtube_title"] = f"{' – '.join(teams[:2]) or 'Les matchs du jour'} : mon analyse ⚽ #shorts"
        done.append("titre YouTube remplacé par un titre neutre")
    t = caps.get("youtube_title", "")
    if len(t) > 100:
        caps["youtube_title"] = _cut(t.replace(" #shorts", ""), 92) + " #shorts"
        done.append("titre YouTube raccourci")
    if teams and "tiktok" in caps and not any(x.lower() in caps["tiktok"].lower() for x in teams):
        caps["tiktok"] = f"{' – '.join(teams[:2])}\n{caps['tiktok']}"
        done.append("tiktok : noms des équipes ajoutés")
    left = []
    for k in ("tiktok", "youtube_title", "youtube_description", "instagram", "facebook"):
        if len((caps.get(k) or "").strip()) < (2 if k == "youtube_title" else 10):
            left.append(problem("legende", f"légende {k} vide ou trop courte"))
    bad = guard.check(caps)
    if bad:
        left.append(problem("mots", f"mots interdits restants dans les légendes {bad}"))
    return caps, done, left


# ---------------------------------------------------------------- 3 bis. le match
def check_matches(matches: list[dict], margin_min: int) -> tuple[list[dict], list[dict]]:
    """Vérifie juste avant l'envoi que chaque match est toujours prévu et pas encore commencé.
    Renvoie (problèmes, matchs à jour)."""
    out, now = [], dt.datetime.now(dt.timezone.utc)
    fresh = []
    for m in matches:
        m = dict(m)
        if config.FOOTBALL_DATA_TOKEN and isinstance(m.get("id"), int):
            try:
                from . import data_football as fd
                live = fd._get(f"/matches/{m['id']}")
                st = live.get("status")
                if st not in ("SCHEDULED", "TIMED"):
                    out.append(problem("statut", f"{m['home']['short']} – {m['away']['short']} : match {st}"))
                if live.get("utcDate"):
                    m["utc"] = dt.datetime.fromisoformat(live["utcDate"].replace("Z", "+00:00")).isoformat()
            except Exception as e:  # la source est muette : on se fie à l'heure connue
                print(f"[contrôle] statut du match {m.get('id')} illisible : {e}")
        ko = dt.datetime.fromisoformat(m["utc"])
        if ko.tzinfo is None:
            ko = ko.replace(tzinfo=dt.timezone.utc)
        if ko - now < dt.timedelta(minutes=margin_min):
            out.append(problem("heure", f"{m['home']['short']} – {m['away']['short']} commence dans moins de "
                                        f"{margin_min} min (ou a commencé)"))
        fresh.append(m)
    return out, fresh
