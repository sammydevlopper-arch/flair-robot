"""2e compte : vidéo « Bilan de nos avis » du lendemain (réussi / raté pour chaque avis publié). Ne publie rien.

Lit les avis des vidéos avant-match (avantmatch/sorties/*/avis.json) des matchs joués à la date demandée,
va chercher le score final et celui de la mi-temps (football-data.org), et monte la vidéo.
  python run_bilan_avis.py --date 2026-12-26
Un même match peut avoir deux avis (deux vidéos différentes) : les deux sont comptés.
"""
from __future__ import annotations

import argparse
import os
import datetime as dt
import json
from pathlib import Path

from pipeline import avantmatch as am
from pipeline import config, data_football, quiz_voix, render
from run_avantmatch import BANQUE, banque_vers_moteur, choisir_voix
from run_recap import duree, estimer

SORTIES = config.ROOT / "bilan_avis" / "sorties"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="jour des matchs (défaut : hier)")
    ap.add_argument("--max", type=int, default=12)
    ap.add_argument("--jours", type=int, default=7, help="nombre de jours couverts (7 = bilan de la semaine, 1 = la veille)")
    ap.add_argument("--handle", default=os.environ.get("HANDLE_2E") or "@statterrain")
    ap.add_argument("--marque", default=os.environ.get("MARQUE_2E") or "Stat Terrain")
    ap.add_argument("--avis-dossier", help="dossier des avis publiés (*.json) ; défaut : avis de toutes les vidéos avant-match")
    ap.add_argument("--essai", help="code ligue : essai du montage sur la dernière journée jouée, avis fictifs (jamais publié)")
    a = ap.parse_args()
    jour = dt.date.fromisoformat(a.date) if a.date else dt.date.today() - dt.timedelta(days=1)

    avis, vus = [], set()
    if a.essai:
        fins = data_football._get(f"/competitions/{a.essai}/matches", {"status": "FINISHED"}).get("matches", [])
        der = max(fins, key=lambda m: m["utcDate"])
        jour = dt.date.fromisoformat(der["utcDate"][:10])
        choix = ["les_deux_marquent", "nonperd_home", "plus3", "gagne_away", "moins3", "marque_home"]
        textes = {"les_deux_marquent": "Les deux équipes marquent", "plus3": "Au moins 3 buts dans le match", "moins3": "Moins de 3 buts dans le match"}
        for k, m in enumerate([m for m in fins if m["utcDate"][:10] == jour.isoformat()][:8]):
            v = choix[k % len(choix)]
            h, aw = m["homeTeam"].get("shortName"), m["awayTeam"].get("shortName")
            txt = textes.get(v) or {"nonperd_home": f"{h} ne perd pas", "gagne_away": f"{aw} gagne", "marque_home": f"{h} marque au moins un but"}[v]
            avis.append({"match_id": m["id"], "date": m["utcDate"], "avis": txt, "verif": v})
    for f in ([] if a.essai else (sorted((config.ROOT / a.avis_dossier).glob("*.json")) if a.avis_dossier else sorted((config.ROOT / "avantmatch" / "sorties").glob("*/avis.json")))):
        for x in json.loads(f.read_text(encoding="utf-8")):
            dj = dt.date.fromisoformat(x["date"][:10])
            if jour - dt.timedelta(days=a.jours - 1) <= dj <= jour and (x["match_id"], x["avis"]) not in vus:
                vus.add((x["match_id"], x["avis"]))
                avis.append(x)
    if not avis:
        raise SystemExit(f"Aucun avis publié pour les matchs du {jour}.")

    lignes = []
    cache: dict[int, dict] = {}
    for x in avis:
        if x["match_id"] not in cache:
            cache[x["match_id"]] = data_football._get(f"/matches/{x['match_id']}")
        m = cache[x["match_id"]]
        if m.get("status") != "FINISHED":
            continue
        ft, ht = m["score"].get("fullTime") or {}, m["score"].get("halfTime") or {}
        ok = am.verifier(x["verif"], ft, ht)
        if ok is None:
            continue
        mm = am._match(m)
        lignes.append({"home": mm["home"], "away": mm["away"], "sh": ft["home"], "sa": ft["away"], "avis": x["avis"], "ok": ok})
    if not lignes:
        raise SystemExit("Aucun avis vérifiable (matchs pas encore finis ?).")
    # bilan de la semaine : d'abord les avis réussis les plus marquants, sans cacher les ratés
    lignes = lignes[: a.max]
    bons = sum(1 for l in lignes if l["ok"])
    jt = "la semaine" if a.jours > 1 and not a.essai else f"{JOURS[jour.weekday()]}"

    # façon de raconter relevée sur les vidéos modèles : défi d'abord, score qui monte, ratés assumés, question finale
    quand = "cette semaine" if jt == "la semaine" else f"{jt}"
    accroche = f"{quand.capitalize()}, on t'a donné {len(lignes)} avis. Devine combien sont tombés ?"
    phrases, cumul = [], 0
    for k, l in enumerate(lignes):
        cumul += l["ok"]
        dit = l["avis"] if l["avis"].startswith((l["home"]["nom"], l["away"]["nom"])) else l["avis"][0].lower() + l["avis"][1:]
        score = f"{l['sh']} à {l['sa']}" if l["sh"] != l["sa"] else f"{l['sh']} partout"
        if l["ok"]:
            phrases.append(f"{l['home']['nom']} contre {l['away']['nom']}, {dit} : {score}, réussi.")
        else:
            phrases.append(f"⟨posé⟩{l['home']['nom']} contre {l['away']['nom']}, on avait dit {dit}. {score}, raté, celui-là on l'assume.")
    fin = (f"⟨posé⟩Au total, {bons} sur {len(lignes)}. Tous ces avis sortent de nos chiffres, le lien est dans la bio. "
           f"Et toi, tu en avais combien ?")
    morceaux = [accroche, *phrases, fin]
    notes: list[str] = []
    moteur = choisir_voix(sum(len(m) for m in morceaux), notes)
    quiz_voix.EDGE_DEBIT = os.environ.get("AVANT_VOIX_DEBIT") or "+16%"
    v = quiz_voix.Voix(config.ROOT / ".cache" / "voix_bilan_avis", moteur)
    pistes, durs = {}, {}
    try:
        for t, f in v.dire_tout(morceaux).items():
            pistes[t], durs[t] = render.stage_voice(f), duree(f)
    except Exception as e:
        notes.append(f"Voix impossible ({e})")
    D = lambda s: durs.get(s) or estimer(s)  # noqa: E731

    t = max(3.6, D(accroche) + 0.7)
    voix = [(accroche, 0.3)]
    debuts = []
    for s in phrases:
        debuts.append(round(t, 2))
        voix.append((s, t + 0.2))
        t += max(2.2, D(s) + 0.45)
    tfin = round(t, 2)
    voix.append((fin, t + 0.2))
    total = round(t + max(3.2, D(fin) + 0.7), 2)

    credits = banque_vers_moteur()
    from run_avantmatch import habiller
    photos: list[str] = []
    props = {"titre": f"BILAN DE NOS AVIS DE {jt.upper()}", "bons": bons, "total_avis": len(lignes), "handle": a.handle, "marque": a.marque,
             "lignes": [{**l, "home": habiller(l["home"], credits, photos), "away": habiller(l["away"], credits, photos)} for l in lignes],
             "tl": {"lignes": debuts, "fin": tfin, "total": total},
             "voixOff": [{"src": pistes[s], "at": round(at, 2)} for s, at in voix if s in pistes], "musique": "sons2/musique_epique.mp3"}
    dossier = SORTIES / f"{jour}"
    dossier.mkdir(parents=True, exist_ok=True)
    out = render.render("BilanAvis", props, dossier / f"bilan_avis_{jour}.mp4")
    leg = (f"Bilan de nos avis de {jt} : {bons}/{len(lignes)} ✅\n\n" + "\n".join(
        f"{'✅' if l['ok'] else '❌'} {l['home']['nom']} {l['sh']}-{l['sa']} {l['away']['nom']} : {l['avis']}" for l in lignes)
        + "\n\nContenu créé avec l'IA.\n#foot #football #analysefoot")
    (dossier / "legende.txt").write_text(leg, encoding="utf-8")
    (dossier / "resume.json").write_text(json.dumps({"jour": f"{jour}", "bons": bons, "total": len(lignes), "notes": notes,
                                                     "voix": sorted(v.utilise)}, ensure_ascii=False, indent=2), encoding="utf-8")
    (dossier / f"bilan_avis_{jour}.props.json").unlink(missing_ok=True)
    print(f"Vidéo prête : {out} ({total:.1f} s, {bons}/{len(lignes)})")


if __name__ == "__main__":
    main()
