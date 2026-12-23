"""Chronomètre les étapes de la banque d'images sur 2 joueurs (diagnostic de lenteur)."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, "banque")
import construire_banque as cb
rep = []
def chrono(nom, f, *a):
    t = time.time()
    try:
        r = f(*a); ok = True
    except Exception as e:
        r, ok = str(e), False
    rep.append({"etape": nom, "s": round(time.time() - t, 2), "ok": ok, "res": str(r)[:300]})
    print(rep[-1], flush=True)
    return r if ok else None
for nom in ["Bukayo Saka", "Erling Haaland"]:
    f = chrono(f"wikidata {nom}", cb.fiche_wikidata, nom)
    if f:
        fs = chrono("commons recherche", cb.photos_recentes, f["qid"]) or []
        img = None
        for x in fs[:6]:
            img = chrono(f"imageinfo {x[:40]}", cb.image_libre, x)
            if img: break
        if img:
            import requests
            data = chrono("telechargement", lambda u: requests.get(u, headers=cb.UA, timeout=60).content, img["url"])
            if data:
                chrono("detourage", cb.detourer, data)
Path("sonde/sorties").mkdir(parents=True, exist_ok=True)
Path("sonde/sorties/diag_banque.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
