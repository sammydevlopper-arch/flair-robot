#!/usr/bin/env python3
"""Robot du compte quiz (2e compte) : un défi foot par passage, vérifié sur Wikidata, rendu en vidéo.

Le workflow « Quiz foot - défi du jour » le lance 2 fois par jour. À chaque passage :
  1. choix du type de défi (celui qui a servi le moins récemment : carrière, 2 clubs, qui suis-je) ;
  2. données Wikidata contrôlées (pipeline/quiz_data.py) ; aucun défi si rien n'est sûr ;
  3. voix courte ElevenLabs : accroche (gardée en cache, payée une seule fois) + réponse ;
  4. rendu 1080x1920, contrôles vidéo, légendes par réseau sans aucun mot lié aux paris ;
  5. publication sur le profil Upload-Post du compte quiz si QUIZ_PUBLICATION = oui (mode test privé possible).

Exemples :
  python run_quiz.py                                   # passage normal (Wikidata en direct)
  python run_quiz.py --no-voice --no-publish           # essai sans crédit ElevenLabs, rien publié
  python run_quiz.py --data samples/quiz --type carriere --joueur Q48892 --no-voice --exemple
  python run_quiz.py --data samples/quiz --type deux_clubs --paire Q7156,Q631 --exemple
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path

from pipeline import checks, config, guard, notify, publisher, quiz, quiz_data, quiz_voix, render, voice

VOIX_CACHE = quiz.ETAT / "voix"
PHOTOS = config.ENGINE / "public" / "quiz_photos"
PRESENTATEUR = config.ENGINE / "public" / "presentateur"
SECOURS = config.ROOT / "samples" / "quiz"          # réponses Wikidata enregistrées et vérifiées
SECOURS_TYPES = ("carriere", "qui_suis_je", "histoire")  # types que la banque de secours peut fournir


def photo_for(src: quiz_data.Source, qid: str, alerts: list) -> dict | None:
    """Photo libre (Wikimedia Commons) du joueur de la réponse, avec son crédit ; None si aucune ne convient.
    Jamais de photo de presse : seulement les fichiers Commons dont la licence permet l'usage commercial."""
    try:
        files = src.images([qid]).get(qid, [])
        if not files:
            return None
        metas = src.commons(files)
    except Exception as e:
        alerts.append(f"Photo : Wikidata/Commons illisible ({e}), réponse avec la silhouette.")
        return None
    for f in files:
        meta = metas.get(f)
        if not meta:
            continue
        ok, why = quiz_data.photo_ok(meta)
        if not ok:
            alerts.append(f"Photo « {f} » écartée : {why}.")
            continue
        if src.dossier:  # mode hors ligne : pas de téléchargement possible
            alerts.append("Photo trouvée mais non téléchargée (mode hors ligne) : réponse avec la silhouette.")
            return None
        try:
            import requests
            r = requests.get(meta["thumb"], headers={"User-Agent": quiz_data.UA}, timeout=60)
            r.raise_for_status()
            if not r.headers.get("content-type", "").startswith("image/"):
                raise ValueError("ce n'est pas une image")
            PHOTOS.mkdir(parents=True, exist_ok=True)
            ext = ".png" if "png" in r.headers.get("content-type", "") else ".jpg"
            (PHOTOS / f"{qid}{ext}").write_bytes(r.content)
            return {"src": f"quiz_photos/{qid}{ext}", "credit": quiz_data.credit(meta), "fichier": f}
        except Exception as e:
            alerts.append(f"Photo « {f} » non téléchargée ({e}).")
    return None


def presenter_clip(name: str) -> dict | None:
    """Clip du présentateur (engine/public/presentateur/intro.mp4 ou conclusion.mp4), s'il existe."""
    f = PRESENTATEUR / f"{name}.mp4"
    if not f.exists():
        return None
    return {"src": f"presentateur/{f.name}", "dur": round(duration(f), 3)}


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out or 0)


def voice_clip(text: str, alerts: list, stats: dict) -> tuple[str, float]:
    """Voix d'une phrase, depuis le cache si elle a déjà été payée. Renvoie (fichier pour Remotion, durée)."""
    key = hashlib.sha1(f"{config.ELEVENLABS_VOICE_ID}|{config.ELEVENLABS_MODEL}|{config.ELEVENLABS_SPEED}|{text}"
                       .encode()).hexdigest()[:16]
    mp3 = VOIX_CACHE / f"{key}.mp3"
    if mp3.exists():
        stats["cache"] += len(text)
    else:
        VOIX_CACHE.mkdir(parents=True, exist_ok=True)
        voice.elevenlabs(text, mp3)
        stats["payes"] += len(text)
    return render.stage_voice(mp3), duration(mp3)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="AAAA-MM-JJ (par défaut : aujourd'hui, UTC)")
    ap.add_argument("--type", choices=quiz.TYPES, help="forcer un type de défi")
    ap.add_argument("--data", help="réponses Wikidata enregistrées (dossier), au lieu de Wikidata en direct")
    ap.add_argument("--joueur", help="forcer un joueur (identifiant Wikidata, ex. Q48892)")
    ap.add_argument("--paire", help="forcer une paire de clubs pour « 2 clubs » (ex. Q7156,Q631)")
    ap.add_argument("--no-voice", action="store_true", help="sans voix (aucun crédit ElevenLabs)")
    ap.add_argument("--no-render", action="store_true", help="défi et props seulement, sans rendu")
    ap.add_argument("--no-publish", action="store_true", help="ne rien publier même si la publication est allumée")
    ap.add_argument("--exemple", action="store_true", help="vidéo d'exemple : historique non modifié, rien publié")
    ap.add_argument("--seed", type=int, help="tirage reproductible")
    ap.add_argument("--out", default="out/quiz")
    args = ap.parse_args()

    now = dt.datetime.now(dt.timezone.utc)
    today = dt.date.fromisoformat(args.date) if args.date else now.date()
    out = Path(args.out) / today.isoformat()
    out.mkdir(parents=True, exist_ok=True)
    m = quiz.marque()
    nom = m.get("nom_court") or m["nom"]
    alerts: list[str] = []
    rng = random.Random(args.seed if args.seed is not None else f"{today}|{now.hour}")
    hist = quiz.load_history()
    src = quiz_data.Source(args.data)

    publish_on = (config.PUBLICATION and not (args.no_publish or args.no_render or args.exemple)
                  and bool(config.UPLOADPOST_API_KEY and config.UPLOADPOST_PROFIL))
    if config.PUBLICATION and not publish_on and not (args.no_publish or args.no_render or args.exemple):
        alerts.append("Publication activée mais secret UPLOADPOST_API_KEY ou variable QUIZ_UPLOADPOST_PROFIL absent : "
                      "rien n'est publié.")

    # 1-2) défi vérifié
    order = [args.type] if args.type else quiz.next_type(hist)
    defi = None
    for kind in order:
        try:
            pairs = [tuple(args.paire.split(","))] if (args.paire and kind in ("deux_clubs", "trois_clubs")) else None
            players = [args.joueur] if (args.joueur and kind in ("carriere", "qui_suis_je")) else None
            defi, notes = quiz.build(kind, src, today, rng, hist, pairs=pairs, players=players)
            alerts += notes
        except quiz_data.SourceError as e:
            alerts.append(f"{kind} : {e}")
            defi = None
        if defi:
            break
    if not defi and not args.data and not (args.joueur or args.paire):
        # Wikidata injoignable ou rien de sûr : banque de secours (réponses Wikidata déjà vérifiées, dans le dépôt).
        secours = quiz_data.Source(SECOURS)
        for kind in ([args.type] if args.type else quiz.next_type(hist)):
            if kind not in SECOURS_TYPES:
                continue
            try:
                defi, notes = quiz.build(kind, secours, today, rng, hist)
            except quiz_data.SourceError as e:
                notes, defi = [f"secours {kind} : {e}"], None
            if defi:
                src = secours
                alerts.append(f"Wikidata en direct sans défi sûr : défi pris dans la banque de secours ({kind}).")
                break
            alerts += notes[:2]
    if not defi:
        notify.send_text(f"⚠️ {nom} {today} : aucun défi sûr aujourd'hui, rien n'est publié.\n- " + "\n- ".join(alerts))
        print(json.dumps({"defi": None, "alerts": alerts}, ensure_ascii=False, indent=1))
        return 0

    # 3) voix off complète, gratuite (quiz_voix : voix Microsoft Edge, Piper en secours ; ElevenLabs seulement si
    #    QUIZ_TTS=elevenlabs). Chaque morceau est dit au moment où son bloc apparaît.
    stats = {"payes": 0, "cache": 0}
    hook_file = rev_file = ""
    hook_dur = rev_dur = 0.0
    mode = "non" if args.no_voice else quiz.VOIX
    voix_props, voix_credit, moteur = None, "", ""
    sc = quiz_voix.script(defi, m.get("fin_voix") or "")
    if mode != "non":
        try:
            v = quiz_voix.Voix(out / "voix")
            files = v.dire_tout(quiz_voix.textes(sc))
            alerts += v.notes
            moteur = ",".join(sorted(v.utilise))
            voix_credit = v.credit()
            pistes: dict = {}
            durs: dict = {}
            for k, val in sc.items():
                if isinstance(val, list):
                    pistes[k] = [render.stage_voice(files[x]) for x in val]
                    durs[k] = [duration(files[x]) for x in val]
                elif val:
                    pistes[k], durs[k] = render.stage_voice(files[val]), duration(files[val])
            voix_props = {"src": pistes, "dur": durs}
            if "elevenlabs" in v.utilise:
                stats["payes"] = quiz_voix.nb_caracteres(sc)
        except Exception as e:
            alerts.append(f"Voix off impossible ({e}) : vidéo sans voix.")

    # 4) photo libre, clips du présentateur, vidéo + légendes
    photo = None
    if defi.get("photo_id") and quiz.PHOTOS_ON:
        photo = photo_for(src, defi["photo_id"], alerts)
    intro, outro = presenter_clip("intro"), presenter_clip("conclusion")
    p = quiz.props(defi, hook_file, hook_dur, rev_file, rev_dur,
                   photo={k: photo[k] for k in ("src", "credit")} if photo else None, intro=intro, outro=outro,
                   voix=voix_props)
    credits = "\n".join(x for x in ((photo["credit"] if photo else ""), voix_credit) if x)
    caps = quiz.captions(defi, credits)
    bad = guard.check(p, caps)
    name = f"quiz_{defi['type']}_{now.strftime('%H%M')}"
    report = {"date": today.isoformat(), "defi": {k: v for k, v in defi.items()}, "props": p, "legendes": caps,
              "photo": photo, "presentateur": {"intro": bool(intro), "conclusion": bool(outro)},
              "voix": {"mode": mode, "moteur": moteur, "texte": quiz_voix.textes(sc),
                       "caracteres_payes": stats["payes"], "caracteres_en_cache": stats["cache"]},
              "alerts": alerts}
    if bad:
        alerts.append(f"⛔ défi bloqué : mots interdits {bad}")
        (out / f"{name}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
        notify.send_text(f"⛔ {nom} {today} : défi bloqué (mots interdits {bad}), rien n'est publié.")
        return 0
    video = out / f"{name}.mp4"
    vid_pb: list[dict] = []
    if args.no_render:
        (out / f"{name}.props.json").write_text(json.dumps(p, ensure_ascii=False, indent=1))
    else:
        render.render("Quiz", p, video)
        vid_pb = checks.check_video(video, "Quiz")
        if any(x["fix"] == "rerender" for x in vid_pb):
            render.render("Quiz", p, video)
            vid_pb = checks.check_video(video, "Quiz")
        if any(x["fix"] == "reencode" for x in vid_pb):
            checks.reencode(video)
            vid_pb = checks.check_video(video, "Quiz")
    report["controles_video"] = vid_pb
    (out / f"{name}.txt").write_text("\n\n".join(f"--- {k} ---\n{v}" for k, v in caps.items()))

    # 5) publication
    pub = None
    if publish_on:
        if checks.blocking(vid_pb):
            pub = {"ok": False, "message": "non publiée : " + checks.summary(checks.blocking(vid_pb))}
        else:
            match = {"id": defi["id"], "utc": now.isoformat(timespec="seconds")}
            label = f"Quiz {defi['type'].replace('_', ' ')} : {defi['reponse_courte']}"
            pub = publisher.publish(video, "Quiz", label, caps, [match],
                                    {"quiz": {"type": defi["type"], "reponse": defi["reponse_courte"],
                                              "sources": defi["sources"]}})
        report["publication"] = {k: pub.get(k) for k in ("ok", "message")}

    if not args.exemple and (args.no_render or not checks.blocking(vid_pb)):
        quiz.save_history(quiz.record(hist, defi, today, now))
    (out / f"{name}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str))

    # message à Jos
    lines = [f"{nom} {today} : défi « {defi['question']} »", f"Réponse : {defi['reponse_courte']} (source : Wikidata)",
             f"Voix off : {moteur or 'aucune'}" + (f" ({stats['payes']} caractères ElevenLabs payés)" if stats["payes"] else "")]
    if pub:
        lines.append(f"{'✅' if pub['ok'] else '⛔'} {pub['message']}")
    elif not args.exemple:
        lines.append("Rien n'est publié (publication du quiz éteinte).")
    if alerts:
        lines.append("\nRemarques :\n- " + "\n- ".join(alerts))
    if not args.exemple:
        # un seul message : la vidéo avec le compte rendu en légende (limites de Telegram)
        notify.send_album("\n".join(lines), [(video, caps["tiktok"])])
    print(json.dumps({"video": str(video) if video.exists() else None, "type": defi["type"],
                      "reponse": defi["reponse_courte"], "voix": report["voix"], "alerts": alerts},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
