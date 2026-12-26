#!/usr/bin/env python3
"""Robot Le Flair Foot : de la liste des matchs du jour aux vidéos prêtes à publier.

Il produit dans out/AAAA-MM-JJ/ :
  match_<équipes>.mp4   vidéo « Match » (voix off si la clé ElevenLabs est là)
  rapid.mp4             vidéo « 5 matchs en 30 s » (musique seule)
  legendes.txt          légendes prêtes à coller pour chaque plateforme
  rapport.json          scripts, sources, contrôles, corrections, publications, alertes

Contrôles automatiques (pipeline/checks.py), à plusieurs étapes, avec correction quand c'est possible :
script (réécrit par Claude si besoin), vidéo (nouveau rendu ou réencodage), légendes, match toujours
prévu, doublons. Si la variable FLAIR_PUBLICATION vaut « oui », chaque vidéo qui passe tout est
publiée seule via Upload-Post (ou Postiz, au choix) ; verify.py contrôle ensuite, en plusieurs passages, qu'elle est bien en ligne.

Les vidéos « Bilan » (ce qu'on avait dit, le vrai score, VALIDÉ ou RATÉ) ne sont PAS faites ici :
elles partent le soir même, peu après la fin du match, avec run_bilan.py (workflow « Le Flair Foot - soir »).

Exemples :
  python run_daily.py                          # journée normale (toutes les clés en variables)
  python run_daily.py --no-voice               # test sans dépenser de crédits ElevenLabs
  python run_daily.py --data samples/dossier.json --script samples/script.json --no-voice
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import traceback
from pathlib import Path

from pipeline import bilan, captions, checks, clean, config, guard, notify, props, publisher, render, results, select_matches, voice, writer


def slug(m: dict) -> str:
    s = f"{m['home']['short']}_{m['away']['short']}".lower()
    return re.sub(r"[^a-z0-9_]+", "", s.replace(" ", "-"))


def load_matches(args, day: dt.date) -> list[dict]:
    if args.data:
        return json.loads(Path(args.data).read_text())
    from pipeline import data_football as fd
    ms = fd.matches_of_day(day)
    for comp in {m["competition"] for m in ms}:  # positions pour le tri (classement en cache)
        rows = {r["team"]["id"]: r for r in fd.standings(comp)}
        for m in ms:
            for side in ("home", "away"):
                r = rows.get(m[side]["id"])
                if r and m["competition"] == comp:
                    m[side]["position"], m[side]["points"] = r["position"], r["points"]
    picks = select_matches.pick(ms, 5)
    return [fd.build_dossier(m) for m in picks]


def get_script(m: dict, args, prewritten: dict, with_research: bool, alerts: list) -> dict:
    key = str(m["id"])
    if key in prewritten:
        return prewritten[key]
    if not config.LLM_OK:
        msg = "Pas de clé ANTHROPIC_API_KEY ni OPENROUTER_API_KEY : scripts de test construits avec les données seules (à ne pas publier)."
        if msg not in alerts:
            alerts.append(msg)
        t = writer.template_match(m)
        t["_template"] = True
        return t
    notes = ""
    if with_research:
        try:
            notes = writer.research(m, dt.datetime.fromisoformat(m["utc"]).date().isoformat())
        except Exception as e:  # la vidéo peut se faire sans les notes, avec les seules données
            alerts.append(f"Recherche web impossible pour {slug(m)} : {e}")
    s = writer.write_match(m, notes, props.when_label(m["utc"]))
    s["_research_notes"] = notes
    return s


def checked_script(m: dict, s: dict, alerts: list) -> dict:
    """Contrôle n°1 : le script. Les mots liés aux paris sont d'abord remplacés automatiquement,
    puis les problèmes restants sont renvoyés à Claude (2 essais)."""
    s = clean.scrub(s, skip=())
    pbs = checks.check_script(m, s)
    tries = 0
    while [p for p in pbs if p["fix"]] and config.LLM_OK and not s.get("_template") and tries < 2:
        tries += 1
        notes = (s.get("_research_notes") or "") + "\n\nCORRECTIONS OBLIGATOIRES (version précédente refusée) :\n- " \
            + "\n- ".join(p["msg"] for p in pbs) + "\nN'emploie aucun mot lié aux paris (pari, cote, mise, prono, " \
            "ticket, bonus...). Cite les deux équipes dans l'accroche."
        try:
            s2 = writer.write_match(m, notes, props.when_label(m["utc"]))
        except Exception as e:
            alerts.append(f"Réécriture impossible pour {slug(m)} : {e}")
            break
        s2["_research_notes"] = s.get("_research_notes", "")
        s2["_corrections"] = s.get("_corrections", []) + [checks.summary(pbs)]
        s2 = clean.scrub(s2, skip=())
        s, pbs = s2, checks.check_script(m, s2)
    s["_checks"] = pbs
    # FLAIR_TEST_MODELE (mode privé seulement) : le script de test peut partir, pour vérifier l'envoi.
    s["_publiable"] = not [p for p in pbs if not (config.TEST_MODELE and p["code"] == "modele")]
    return s


def checked_render(comp: str, p: dict, path: Path, fmt: str, alerts: list) -> list[dict]:
    """Contrôle n°2 : la vidéo rendue. Nouveau rendu ou réencodage si besoin. Renvoie les problèmes restants."""
    render.render(comp, p, path)
    pbs = checks.check_video(path, fmt)
    if any(x["fix"] == "rerender" for x in pbs):
        alerts.append(f"{path.name} : {checks.summary(pbs)} -> nouveau rendu.")
        render.render(comp, p, path)
        pbs = checks.check_video(path, fmt)
    if any(x["fix"] == "reencode" for x in pbs):
        checks.reencode(path)
        alerts.append(f"{path.name} : réencodée au format des réseaux.")
        pbs = checks.check_video(path, fmt)
    return pbs


def _publieur_pret(alerts: list) -> bool:
    if config.PUBLIEUR == "postiz" and not (config.POSTIZ_API_KEY and config.POSTIZ_CANAUX):
        alerts.append("Publication activée mais secret POSTIZ_API_KEY ou variable POSTIZ_CANAUX absent : rien n'est publié.")
        return False
    if config.PUBLIEUR != "postiz" and not (config.UPLOADPOST_API_KEY and config.UPLOADPOST_PROFIL):
        alerts.append("Publication activée mais secret UPLOADPOST_API_KEY ou variable UPLOADPOST_PROFIL absent : "
                      "rien n'est publié.")
        return False
    return True


def run_bilan(day: dt.date, out: Path, args, alerts: list, report: dict, publish_on: bool,
              records: list[dict] | None = None, quiet_hours: float = 0) -> None:
    """Vidéos Bilan : une par analyse Match publiée dont le match est terminé (pipeline/bilan.py).
    quiet_hours : pas d'alerte « en attente » tant que le match a commencé depuis moins de N heures
    (le passage suivant réessaie, 30 min plus tard)."""
    hist = bilan.load_history()
    now = dt.datetime.now(dt.timezone.utc)
    todo = bilan.pending(publisher.load_all() if records is None else records, hist, now)
    report["bilans"] = []
    for item in todo:
        rec, mm = item["record"], item["match"]
        info = rec.get("match_info") or {}
        m = {"id": mm["id"], "utc": mm["utc"], **info}
        res = results.final_result(m)
        line = {"analyse": (rec.get("label") or "").replace(" (Match)", ""), "etat": res["state"], "notes": res.get("notes", [])}
        report["bilans"].append(line)
        if res["state"] == "pas_fini":
            continue
        if res["state"] == "annule":
            bilan.record_verdict(hist, {"match_id": mm["id"], "date": mm["utc"][:10], "match": rec.get("label"),
                                        "etat": "annule", "video": "abandon", "raison": res.get("why")})
            bilan.save_history(hist)
            alerts.append(f"Bilan {rec.get('label')} : {res.get('why')} -> pas de verdict, rien n'est compté.")
            continue
        if res["state"] == "attente":
            ko = dt.datetime.fromisoformat(mm["utc"])
            ko = ko if ko.tzinfo else ko.replace(tzinfo=dt.timezone.utc)
            if now - ko >= dt.timedelta(hours=quiet_hours):
                alerts.append(f"Bilan {rec.get('label')} en attente : {res.get('why')} (nouvel essai au prochain passage).")
            continue
        mi = res["match"]
        if not (mi.get("home") and mi.get("away")):
            alerts.append(f"Bilan {rec.get('label')} : équipes inconnues, rien n'est fait.")
            continue
        pred = rec.get("prediction") if (rec.get("prediction") or {}).get("outcome") in bilan.OUTCOMES \
            else bilan.prediction_from_record(rec, mi["home"], mi["away"])
        if not pred:  # signalé une seule fois, jamais compté
            bilan.record_verdict(hist, {"match_id": mi["id"], "date": mm["utc"][:10], "match": rec.get("label"),
                                        "etat": "illisible", "video": "abandon"})
            bilan.save_history(hist)
            alerts.append(f"⛔ Bilan {rec.get('label')} : verdict de l'analyse illisible. À juger à la main, "
                          "rien n'est publié.")
            continue
        pred = {**pred, "home": mi["home"], "away": mi["away"]}
        entry_old = next((e for e in hist["entrees"] if e["match_id"] == mi["id"]), None)
        b = bilan.build(rec, pred, res, hist, day)
        if entry_old:  # déjà jugé hier (vidéo pas encore publiée) : on garde le même jugement
            b["entry"] = entry_old
        hist = b["history"]
        bilan.save_history(hist)  # le verdict compte, que la vidéo parte ou non
        line.update(verdict=b["entry"]["verdict"], score=b["entry"]["score"], valide=b["ok"],
                    raison=(b["why"] or {}).get("text"), source=res["source"])
        name = f"bilan_{slug(mi)}"
        text = bilan.voice_text(b)
        voice_file, words = "", None
        if not args.no_voice:
            try:
                mp3 = out / f"{name}.mp3"
                words = voice.elevenlabs(text, mp3)
                voice_file = render.stage_voice(mp3)
            except Exception as e:
                alerts.append(f"Voix du bilan impossible ({e}) : vidéo sans voix.")
        if words is None:
            words = voice.estimate(text)
        p = clean.scrub(bilan.bilan_props(b, words, voice_file))
        caps = clean.scrub(bilan.bilan_captions(b))
        bad = guard.check(p, caps)
        label = f"{mi['home']['short']} – {mi['away']['short']} (Bilan)"
        if bad:
            alerts.append(f"⛔ Bilan {label} bloqué : mots interdits {bad}")
            continue
        vid_pb = []
        if args.no_render:
            (out / f"{name}.props.json").write_text(json.dumps(p, ensure_ascii=False, indent=1))
        else:
            vid_pb = checked_render("Bilan", p, out / f"{name}.mp4", "Bilan", alerts)
        report["videos"].append({"file": f"{name}.mp4", "format": "Bilan", "voice": bool(voice_file), "label": label,
                                 "matches": [mi], "publiable": not checks.blocking(vid_pb), "checks": vid_pb,
                                 "captions": caps, "bilan_match_id": mi["id"],
                                 "extra": {"bilan": {k: b["entry"][k] for k in ("verdict", "score", "etat")}},
                                 "script_voix": text})


def finish(day: dt.date, out: Path, report: dict, alerts: list, caps_txt: list, publish_on: bool,
           scripted: list, args) -> None:
    """Légendes, rapport, publication automatique (contrôle n°3 dans publisher.publish), message à Jos."""
    for v in report["videos"]:
        if v["format"] == "Bilan":
            caps_txt.insert(0, captions.as_text(v["label"], v["captions"]))
    (out / "legendes.txt").write_text("\n".join(caps_txt))
    (out / "rapport.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str))
    results_ = []
    if publish_on:
        hist = bilan.load_history()
        for v in report["videos"]:
            f = out / v["file"]
            if not v.get("publiable"):
                why = checks.summary(checks.blocking(v.get("checks", []))) or "script de test ou script non conforme"
                r = {"ok": False, "label": v["label"], "message": f"non publiée : {why}"}
            else:
                r = None
            r = r or publisher.publish(f, v["format"], v["label"], v["captions"], v["matches"], v.get("extra"))
            v["publication"] = {k: r[k] for k in ("ok", "message") if k in r}
            if r.get("record"):
                v["publication"]["trace"] = r["record"]["id"]
            results_.append(r)
            if v["format"] == "Bilan" and not config.TEST_PRIVE:
                for e in hist["entrees"]:
                    if e["match_id"] != v["bilan_match_id"]:
                        continue
                    if r.get("ok") or "déjà publiée" in r.get("message", ""):
                        e["video"] = "publiee"
                    else:  # nouvel essai au passage suivant, 3 essais au plus (le verdict reste compté)
                        e["essais"] = e.get("essais", 0) + 1
                        if e["essais"] >= 3:
                            e["video"] = "abandon"
                            alerts.append(f"Bilan {v['label']} : vidéo abandonnée après 3 essais "
                                          "(le verdict reste dans le compteur).")
        bilan.save_history(hist) if hist["entrees"] else None
    report["publications"] = [{k: r.get(k) for k in ("label", "ok", "message", "fixes")} for r in results_]
    for v in report["videos"]:
        v.pop("matches", None)
        v.pop("extra", None)
    (out / "rapport.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str))

    n = len(report["videos"])
    if publish_on:
        nb = sum(r["ok"] for r in results_)
        lines = [f"Le Flair Foot {day} : {n} vidéo(s) prête(s), {nb} envoyée(s) à la publication."]
        for r in results_:
            lines.append(f"{'✅' if r['ok'] else '⛔'} {r['label']} : {r['message']}")
            for fx in r.get("fixes") or []:
                lines.append(f"   corrigé : {fx}")
        if nb:
            lines.append("Je vérifie ensuite que chaque réseau l'a bien mise en ligne et je te préviens.")
    else:
        lines = [f"Le Flair Foot {day} : {n} vidéo(s) prête(s), rien n'est publié (publication éteinte)."]
    for bl in report.get("bilans") or []:
        if "valide" in bl:
            lines.append(f"\nBilan {bl['analyse']} : {bl['score']}, verdict « {bl['verdict']} » "
                         f"{'VALIDÉ' if bl['valide'] else 'RATÉ'}" + (f" ({bl['raison']})" if bl.get("raison") else "")
                         + f" [source : {bl['source']}]")
    c = bilan.counter(bilan.load_history())
    if c["total"]:
        lines.append(f"Compteur : {c['n']} sur {c['total']} depuis le {bilan.since_label(c['since'])}.")
    if scripted:
        m, s = scripted[0]
        lines.append(f"\nScript {m['home']['short']} – {m['away']['short']} :\n{props.voice_text(s)}")
    if alerts:
        lines.append("\nContrôles et alertes :\n- " + "\n- ".join(alerts))
    # un seul compte rendu + un seul album de vidéos (limites de Telegram)
    notify.send_album("\n".join(lines), [(out / v["file"], v["captions"]["tiktok"]) for v in report["videos"]])
    print(json.dumps({"videos": [v["file"] for v in report["videos"]], "alerts": alerts},
                     ensure_ascii=False, indent=1))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="AAAA-MM-JJ (par défaut : aujourd'hui, heure d'Abidjan)")
    ap.add_argument("--data", help="dossier de matchs JSON (test sans football-data.org)")
    ap.add_argument("--script", help="scripts déjà écrits, JSON {id_match: script} (test sans Claude)")
    ap.add_argument("--no-voice", action="store_true", help="sans voix off (aucun crédit ElevenLabs)")
    ap.add_argument("--no-rapid", action="store_true", help="ne pas faire la vidéo Rapid")
    ap.add_argument("--no-render", action="store_true", help="scripts et props seulement, sans rendu")
    ap.add_argument("--no-publish", action="store_true", help="ne rien publier même si la publication est allumée")
    ap.add_argument("--out", default="out")
    args = ap.parse_args()

    day = dt.date.fromisoformat(args.date) if args.date else dt.datetime.utcnow().date()
    out = Path(args.out) / day.isoformat()
    out.mkdir(parents=True, exist_ok=True)
    alerts: list[str] = []
    report: dict = {"date": day.isoformat(), "videos": [], "alerts": alerts, "scripts": {}}
    prewritten = json.loads(Path(args.script).read_text()) if args.script else {}

    publish_on = config.PUBLICATION and not args.no_publish and not args.no_render and _publieur_pret(alerts)
    try:
        matches = load_matches(args, day)
    except Exception as e:
        notify.send_text(f"⚠️ Le Flair Foot {day} : impossible de récupérer les matchs du jour ({e}). "
                         "Pas d'analyse aujourd'hui.")
        raise
    if not matches:
        notify.send_text(f"Le Flair Foot {day} : aucun match des compétitions suivies aujourd'hui. "
                         "Un quiz part à la place (étape suivante du workflow).")
        # Repère lu par le workflow : les jours sans match, le passage de 9h publie un quiz à la place.
        (Path(args.out) / "aucun_match").write_text(day.isoformat())
        return 0

    # 1) scripts (le 1er match reçoit la recherche web et la vidéo Match)
    scripted: list[tuple[dict, dict]] = []
    for i, m in enumerate(matches):
        try:
            s = get_script(m, args, prewritten, with_research=(i == 0), alerts=alerts)
        except Exception as e:
            alerts.append(f"Script impossible pour {slug(m)} : {e}")
            continue
        s = checked_script(m, s, alerts)
        report["scripts"][slug(m)] = s
        hard = [x for x in s["_checks"] if x["code"] != "modele"]
        if hard:
            alerts.append(f"⛔ {slug(m)} écarté : {checks.summary(hard)}")
            continue
        if s.get("_corrections"):
            alerts.append(f"{slug(m)} : script réécrit automatiquement ({'; '.join(s['_corrections'])}).")
        scripted.append((m, s))

    caps_txt = []
    # 2) vidéo Match (voix + rendu)
    if scripted:
        m, s = scripted[0]
        name = f"match_{slug(m)}"
        text = props.voice_text(s)
        voice_file, words = "", None
        if not args.no_voice:
            try:
                mp3 = out / f"{name}.mp3"
                words = voice.elevenlabs(text, mp3)
                voice_file = render.stage_voice(mp3)
            except Exception as e:
                alerts.append(f"Voix ElevenLabs impossible ({e}) : vidéo sans voix.")
        if words is None:
            words = voice.estimate(text)
        p = props.match_props(m, s, words, voice_file)
        caps = captions.match_captions(m, s)
        p, caps = clean.scrub(p), clean.scrub(caps)
        bad = guard.check(p, caps)
        if bad:
            alerts.append(f"⛔ Vidéo {name} bloquée : mots interdits {bad}")
        else:
            caps_txt.append(captions.as_text(f"{m['home']['short']} – {m['away']['short']} (Match)", caps))
            vid_pb = []
            if args.no_render:
                (out / f"{name}.props.json").write_text(json.dumps(p, ensure_ascii=False, indent=1))
            else:
                vid_pb = checked_render("Match", p, out / f"{name}.mp4", "Match", alerts)
            pred = bilan.prediction_from_script(m, s)
            extra = {"match_info": {k: m[k] for k in ("home", "away", "competition") if k in m}}
            if pred:
                extra["prediction"] = pred
            else:
                alerts.append(f"{name} : verdict impossible à relire pour le bilan de demain.")
            report["videos"].append({"file": f"{name}.mp4", "format": "Match", "voice": bool(voice_file),
                                     "label": f"{m['home']['short']} – {m['away']['short']} (Match)",
                                     "matches": [m], "publiable": s["_publiable"] and not checks.blocking(vid_pb),
                                     "checks": vid_pb, "captions": caps, "extra": extra})

    # 3) vidéo Rapid (3 à 5 matchs, musique seule)
    if not args.no_rapid:
        if len(scripted) >= 3:
            items = scripted[:5]
            p = props.rapid_props(items)
            caps = captions.rapid_captions(items)
            p, caps = clean.scrub(p), clean.scrub(caps)
            bad = guard.check(p, caps)
            if bad:
                alerts.append(f"⛔ Vidéo Rapid bloquée : mots interdits {bad}")
            else:
                caps_txt.append(captions.as_text("Rapid (matchs du jour)", caps))
                vid_pb = []
                if args.no_render:
                    (out / "rapid.props.json").write_text(json.dumps(p, ensure_ascii=False, indent=1))
                else:
                    vid_pb = checked_render("Rapid", p, out / "rapid.mp4", "Rapid", alerts)
                report["videos"].append({"file": "rapid.mp4", "format": "Rapid", "label": "Rapid (matchs du jour)",
                                         "matches": [mm for mm, _ in items],
                                         "publiable": all(ss["_publiable"] for _, ss in items)
                                         and not checks.blocking(vid_pb),
                                         "checks": vid_pb, "captions": caps})
        else:
            alerts.append(f"Rapid non fait : seulement {len(scripted)} match(s) exploitable(s), il en faut 3.")

    finish(day, out, report, alerts, caps_txt, publish_on, scripted, args)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(1)
