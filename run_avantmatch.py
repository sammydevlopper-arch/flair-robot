"""2e compte : fabrique une vidéo « avant-match » (style de la vidéo modèle). Ne publie rien.

Exemples :
  python run_avantmatch.py --format journee --ligue PL          # toute la prochaine journée de Premier League
  python run_avantmatch.py --format soiree --ligue CL --date 2027-01-20
  python run_avantmatch.py --format gros --date 2026-12-26
  python run_avantmatch.py --format pieges --date 2026-12-26

Voix (variable AVANT_VOIX) : « henri » (gratuite, par défaut) ou « elevenlabs ». ElevenLabs ne sert que si
ELEVENLABS_VOICE_ID_2 (une voix différente de celle du Flair Foot) est réglée ET que le solde du mois reste
au-dessus de la réserve laissée au Flair Foot (AVANT_RESERVE, défaut 8000 caractères). Dans les 3 derniers
jours avant la remise à zéro, la réserve tombe à AVANT_RESERVE_FIN (défaut 1500) pour ne rien perdre.
Sinon, la vidéo part avec Henri, sans erreur.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import time
from pathlib import Path

import requests

from pipeline import avantmatch as am
from pipeline import config, quiz_voix, render
from run_recap import duree, estimer

SORTIES = config.ROOT / "avantmatch" / "sorties"
BANQUE = config.ROOT / "banque"


def banque_vers_moteur() -> dict:
    """Copie la banque d'images dans le moteur vidéo (engine/public/banque) et renvoie les crédits."""
    import shutil
    dst = config.ENGINE / "public" / "banque"
    for sous in ("logos", "joueurs"):
        if (BANQUE / sous).exists():
            shutil.copytree(BANQUE / sous, dst / sous, dirs_exist_ok=True)
    f = BANQUE / "credits.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def apercu(props: dict, themes: list[str], dossier: Path, fmt: str) -> None:
    """Quelques images clés par palette, côte à côte (pour choisir les couleurs sans tout rendre)."""
    import subprocess
    from PIL import Image
    tl = props["tl"]
    b0, bl = tl["blocs"][0], tl["blocs"][-1]
    moments = [min(3.6, tl["hook"] - 0.4), b0["debut"] + 1.2]
    if b0.get("derniers"):
        moments.append(b0["derniers"][0] + 1.6)
    if b0["stats"]:
        moments.append(b0["stats"][0] + 1.9)
    moments.append(b0["avis"] + 1.3)
    if bl.get("revele"):
        moments.append(bl["revele"] + 2.0)
    moments.append(tl["fin"] + 1.6)
    moments = moments[:6]
    for th in themes:
        props["theme"] = th
        pf = dossier / f"apercu_{th}.props.json"
        pf.write_text(json.dumps(props, ensure_ascii=False))
        ims = []
        for k, m in enumerate(moments):
            png = dossier / f"_a_{th}_{k}.png"
            subprocess.run(["npx", "remotion", "still", "AvantMatch", str(png.resolve()), f"--props={pf.resolve()}",
                            f"--frame={int(m * 30)}", "--log=error"], cwd=config.ENGINE, check=True)
            ims.append(Image.open(png).convert("RGB").resize((360, 640)))
            png.unlink()
        planche = Image.new("RGB", (360 * len(ims) + 10 * (len(ims) - 1), 640), "white")
        for k, im in enumerate(ims):
            planche.paste(im, (k * 370, 0))
        planche.save(dossier / f"apercu_{fmt}_{th}.jpg", quality=86)
        pf.unlink()
        print(f"Aperçu {th} : {len(ims)} images", flush=True)


FORMATS = ["journee", "soiree", "gros", "pieges", "chocs", "match"]


def choisir_musique(fmt: str, jour) -> str:
    """Une musique de la banque (sons/sons_2e.py), qui change d'un jour et d'un format à l'autre."""
    liste = json.loads((config.ROOT / "sons" / "sons_2e.json").read_text())["musiques"]
    n = (jour.toordinal() if jour else 0) * 3 + (FORMATS.index(fmt) if fmt in FORMATS else 0)
    return liste[n % len(liste)]


def bruitages(tl: dict) -> list[dict]:
    """Bruitages calés sur les scènes : passage à chaque scène, impact quand un chiffre ou un score se révèle,
    montée puis révélation pour l'équipe mystère, petit son sur chaque avis."""
    out = [{"src": "sons2/impact.wav", "at": 0.05, "vol": 0.45}]
    def add(src, at, vol):
        if at is not None and at >= 0:
            out.append({"src": f"sons2/{src}.wav", "at": round(at, 2), "vol": vol})
    for b in tl["blocs"]:
        add("passage", b["debut"] - 0.12, 0.35)
        for d in b.get("derniers") or []:
            add("passage", d - 0.12, 0.3)
            add("impact", d + 1.1, 0.35)
        for x in b["stats"]:
            add("passage", x - 0.12, 0.3)
            add("impact", x + 1.0, 0.4)
        if b.get("revele"):
            add("montee", b["revele"] - 0.5, 0.45)
            add("revelation", b["revele"] + 1.1, 0.6)
        add("avis", b["avis"] + 0.15, 0.45)
        if b.get("avis2"):
            add("avis", b["avis2"] + 0.15, 0.45)
    add("passage", tl["fin"] - 0.12, 0.35)
    return out


def cartes_chiffres(b: dict) -> list[dict]:
    """Une carte par chiffre dit à la voix, dans le même ordre que am.script (sinon écran vide pendant une phrase)."""
    st = list(b["avis"]["stats"][: b["nb_stats"]])
    if b.get("avis2"):
        st += [s for s in b["avis2"]["stats"][:1] if s["voix"] not in [x["voix"] for x in st]]
    return st


def cacher(st: dict, b: dict, mys: dict | None) -> dict:
    """Dans le match de l'équipe mystère, son nom ne s'affiche pas sur les cartes de chiffres."""
    if b.get("mystere") and mys:
        nm = mys["equipe"]["nom"]
        st = {k: (v.replace(nm, "Équipe mystère") if isinstance(v, str) else v) for k, v in st.items()}
    return st


def habiller(e: dict, credits: dict, utilises: list) -> dict:
    """Ajoute logo et photo du joueur phare si la banque les a."""
    out = {k: e[k] for k in ("nom", "abbr", "c1", "c2")}
    tid = str(e.get("id", ""))
    if (BANQUE / "logos" / f"{tid}.png").exists():
        out["logo"] = f"banque/logos/{tid}.png"
    js = (credits.get(tid) or {}).get("joueurs") or []
    if js:
        j = js[0]
        out["joueur"] = f"banque/joueurs/{tid}/{j['fichier']}"
        utilises.append(f"{j['joueur']} : {j['auteur']}, {j['licence']}")
    return out


def solde_elevenlabs() -> dict | None:
    if not config.ELEVENLABS_API_KEY:
        return None
    try:
        r = requests.get("https://api.elevenlabs.io/v1/user/subscription", timeout=20,
                         headers={"xi-api-key": config.ELEVENLABS_API_KEY})
        r.raise_for_status()
        d = r.json()
        return {"reste": d["character_limit"] - d["character_count"], "limite": d["character_limit"],
                "remise": d.get("next_character_count_reset_unix")}
    except Exception as e:
        print(f"  solde ElevenLabs illisible ({e})", flush=True)
        return None


def choisir_voix(nb_car: int, notes: list[str]) -> str:
    # Choix de Jos (26 déc. 2026) : Stat Terrain garde la voix gratuite Henri (Edge fr-FR-HenriNeural).
    # ElevenLabs seulement si la variable AVANT_VOIX vaut « elevenlabs » (rien ne la règle aujourd'hui).
    voulu = (os.environ.get("AVANT_VOIX") or "henri").strip().lower()
    v2 = (os.environ.get("ELEVENLABS_VOICE_ID_2") or "").strip()
    if voulu != "elevenlabs":
        return "edge"
    if not v2:
        notes.append("ElevenLabs demandé mais ELEVENLABS_VOICE_ID_2 n'est pas réglée : voix Henri.")
        return "edge"
    s = solde_elevenlabs()
    if not s:
        notes.append("Solde ElevenLabs illisible : voix Henri.")
        return "edge"
    jours = (s["remise"] - time.time()) / 86400 if s.get("remise") else 99
    reserve = int(os.environ.get("AVANT_RESERVE_FIN", "1500") if jours <= 3 else os.environ.get("AVANT_RESERVE", "8000"))
    if s["reste"] - nb_car < reserve:
        notes.append(f"ElevenLabs : {s['reste']} caractères restants, réserve {reserve}, vidéo {nb_car} : voix Henri.")
        return "edge"
    config.ELEVENLABS_VOICE_ID = v2  # voix du 2e compte, jamais celle du Flair Foot
    notes.append(f"ElevenLabs : {nb_car} caractères utilisés, il en restait {s['reste']} (remise dans {jours:.0f} j).")
    return "elevenlabs"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--format", default="journee", choices=["journee", "soiree", "gros", "pieges", "chocs", "match"])
    ap.add_argument("--ligue", default="PL")
    ap.add_argument("--date")
    ap.add_argument("--journee", type=int)
    ap.add_argument("--max", type=int)
    ap.add_argument("--sans-voix", action="store_true")
    ap.add_argument("--marque", default=os.environ.get("MARQUE_2E") or "Stat Terrain")
    ap.add_argument("--handle", default=os.environ.get("HANDLE_2E") or "@statterrain")
    ap.add_argument("--theme", default=os.environ.get("AVANT_THEME") or "terrain", help="palette : terrain, braise, violet (modele = l'ancienne)")
    ap.add_argument("--apres-minutes", type=int, help="ne garder que les matchs qui commencent dans plus de N minutes")
    ap.add_argument("--apercu", help="liste de palettes séparées par des virgules : images clés seulement, pas de vidéo")
    a = ap.parse_args()

    jour = dt.date.fromisoformat(a.date) if a.date else None
    if a.format == "journee":
        ms = am.matchs_journee(a.ligue, a.journee)
        jour = jour or (dt.date.fromisoformat(ms[0]["utc"][:10]) if ms else None)
    else:
        jour = jour or dt.date.today()
        ms = am.matchs_date(jour, [a.ligue] if a.format == "soiree" else None)
    if a.apres_minutes is not None:  # publication du jour : pas de match déjà commencé ou trop proche
        limite = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=a.apres_minutes)
        ms = [m for m in ms if dt.datetime.fromisoformat(m["utc"].replace("Z", "+00:00")) > limite]
    if not ms:
        raise SystemExit("Aucun match à venir trouvé pour cette demande.")
    ligue = am.NOMS_LIGUE.get(a.ligue, a.ligue) if a.format in ("journee", "soiree") else ""
    maxi = a.max or {"journee": 10, "soiree": 9, "gros": 5, "pieges": 4, "chocs": 3, "match": 1}[a.format]
    print(f"{len(ms)} matchs trouvés ; préparation des chiffres (10 derniers matchs par équipe)…", flush=True)
    blocs, mys, _ = am.preparer(a.format, ms, maxi, f"{a.format}-{a.ligue}-{jour}")
    if not blocs:
        raise SystemExit("Aucun match retenu pour ce format.")
    sc = am.script(a.format, ligue, jour, blocs, mys)

    morceaux = [sc["accroche"]] + [x for b in sc["blocs"] for x in (b["intro"], *b["derniers"], *b["stats"], *b["revele"], b["avis"], b["avis2"]) if x] + [sc["fin"]]
    nb_car = sum(len(m) for m in dict.fromkeys(morceaux))
    notes: list[str] = []
    pistes, durs, moteur = {}, {}, "aucune"
    if not a.sans_voix:
        moteur = choisir_voix(nb_car, notes)
        if moteur == "elevenlabs":  # voix du 2e compte : plus d'émotion et de relief que celle de Le Flair Foot
            os.environ.setdefault("ELEVENLABS_STABILITE", os.environ.get("AVANT_EL_STABILITE") or "0.36")
            os.environ.setdefault("ELEVENLABS_STYLE", os.environ.get("AVANT_EL_STYLE") or "0.5")
        # débit relevé sur les vidéos modèles : environ 3,9 mots par seconde quand la voix parle
        quiz_voix.EDGE_DEBIT = os.environ.get("AVANT_VOIX_DEBIT") or "+16%"
        v = quiz_voix.Voix(config.ROOT / ".cache" / "voix_avantmatch", moteur)
        try:
            for t, f in v.dire_tout(morceaux).items():
                pistes[t], durs[t] = render.stage_voice(f), duree(f)
            moteur = ",".join(sorted(v.utilise))
        except Exception as e:
            notes.append(f"Voix impossible ({e}) : vidéo sans voix.")
        notes += v.notes
    D = lambda txt: durs.get(txt) or estimer(txt)  # noqa: E731
    if durs:
        mots = sum(len(quiz_voix.sans_ton(x).split()) for x in durs)
        notes.append(f"Débit de la voix : {mots / max(1e-6, sum(durs.values())):.2f} mots par seconde de parole (modèle : 3,9).")

    voix_off, tl_blocs = [], []
    t = 0.0
    hook = max(4.5, D(sc["accroche"]) + 0.5)
    voix_off.append((sc["accroche"], 0.2))
    t = hook
    for b, s in zip(blocs, sc["blocs"]):
        seg = {"debut": round(t, 2)}
        voix_off.append((s["intro"], t + 0.2))
        t += max(2.6, D(s["intro"]) + 0.4)
        seg["derniers"] = []
        for x in s["derniers"]:
            seg["derniers"].append(round(t, 2))
            voix_off.append((x, t + 0.3))
            t += max(3.0, D(x) + 0.6)
        seg["stats"] = []
        for x in s["stats"]:
            seg["stats"].append(round(t, 2))
            voix_off.append((x, t + 0.35))
            t += max(3.0, D(x) + 0.55)
        seg["revele"] = None
        if s["revele"]:
            seg["revele"] = round(t, 2)
            for x in s["revele"]:
                voix_off.append((x, t + 0.15))
                t += D(x) + 0.3
            t = max(t, seg["revele"] + 3.2)
        seg["avis"] = round(t, 2)
        voix_off.append((s["avis"], t + 0.25))
        t += max(2.6, D(s["avis"]) + 0.6)
        seg["avis2"] = None
        if s["avis2"]:
            seg["avis2"] = round(t, 2)
            voix_off.append((s["avis2"], t + 0.25))
            t += max(2.6, D(s["avis2"]) + 0.6)
        seg["fin"] = round(t, 2)
        tl_blocs.append(seg)
    fin = round(t, 2)
    voix_off.append((sc["fin"], t + 0.25))
    t += max(3.4, D(sc["fin"]) + 0.8)
    total = round(t, 2)

    credits = banque_vers_moteur()
    photos: list[str] = []
    eq = lambda e: habiller(e, credits, photos)  # noqa: E731
    num_avis, n = [], 0  # le numéro affiché suit celui de la voix (« deuxième avis ») : les matchs sans avis ne comptent pas
    for b in blocs:
        n += b["avis"]["type"] != "aucun"
        num_avis.append(n)
    props = {
        "pastille": sc["pastille"], "ecran": sc["ecran"], "handle": a.handle, "marque": a.marque, "format": a.format, "theme": a.theme,
        "matchs": [{"heure": b["heure"], "ligue": b["ligue"], "home": eq(b["home"]), "away": eq(b["away"]),
                    "piege": b.get("piege"), "mystere": bool(b.get("mystere")), "cartes": b["cartes"],
                    "stats": [cacher({k: s[k] for k in ("titre", "onglet", "k", "n", "cle")}, b, mys) for s in cartes_chiffres(b)],
                    "avis": {"texte": b["avis"]["texte"], "preuve": b["avis"].get("preuve", ""), "aucun": b["avis"]["type"] == "aucun"},
                    "avis2": ({"texte": b["avis2"]["texte"], "preuve": b["avis2"].get("preuve", ""), "aucun": False} if b.get("avis2") else None),
                    "derniers": [{"titre": d["titre"], "comp": d["comp"], "home": habiller(d["home"], credits, []), "away": habiller(d["away"], credits, []), "sh": d["sh"], "sa": d["sa"]}
                                 for d in b.get("derniers", [])],
                    "num": i + 1, "numAvis": num_avis[i]} for i, b in enumerate(blocs)],
        "mystere": ({"equipe": eq(mys["equipe"]), "adversaire": eq(mys["adversaire"]), "libelle": mys["libelle"],
                     "valeur": mys["valeur"], "serie": mys["serie"], "heure": mys["heure"]} if mys else None),
        "tl": {"hook": hook, "blocs": tl_blocs, "fin": fin, "total": total},
        "voixOff": [{"src": pistes[x], "at": round(at, 2)} for x, at in voix_off if x in pistes],
        "musique": choisir_musique(a.format, jour),
        "bruitages": bruitages({"hook": hook, "blocs": tl_blocs, "fin": fin}),
    }
    nom = f"{a.format}_{a.ligue if a.format in ('journee', 'soiree') else 'toutes'}_{jour}"
    dossier = SORTIES / nom
    dossier.mkdir(parents=True, exist_ok=True)
    if a.apercu:
        apercu(props, a.apercu.split(","), dossier, a.format)
        return
    out = render.render("AvantMatch", props, dossier / f"{nom}.mp4")
    leg = am.legende(a.format, ligue, blocs, jour)
    if photos:
        leg += "\n\nPhotos (Wikimedia Commons) : " + " ; ".join(dict.fromkeys(photos))
    (dossier / "legende.txt").write_text(leg, encoding="utf-8")
    registre = [{"match_id": b["id"], "ligue": b["ligue"], "date": b["utc"], "home": b["home"]["nom"], "away": b["away"]["nom"],
                 "avis": x["texte"], "verif": x["verif"], "video": nom}
                for b in blocs for x in (b["avis"], b.get("avis2")) if x and x.get("verif")]
    (dossier / "avis.json").write_text(json.dumps(registre, ensure_ascii=False, indent=2), encoding="utf-8")
    (dossier / "resume.json").write_text(json.dumps({"format": a.format, "jour": f"{jour}", "matchs": len(blocs),
                                                     "caracteres_voix": nb_car, "voix": moteur, "texte": sc, "notes": notes},
                                                    ensure_ascii=False, indent=2), encoding="utf-8")
    (dossier / f"{nom}.props.json").unlink(missing_ok=True)
    print(f"Vidéo prête : {out} ({total:.1f} s, voix {moteur}, {nb_car} caractères)")
    for n in notes:
        print("Note :", n)


if __name__ == "__main__":
    main()
