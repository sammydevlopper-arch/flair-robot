"""Chronomètre la version groupée de la banque (diagnostic)."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, "banque")
import construire_banque as cb
rep = {}
t = time.time()
f = cb.fiches_wikidata(["Bukayo Saka", "Declan Rice", "Martin Ødegaard", "Gabriel Martinelli", "Viktor Gyökeres", "Eberechi Eze"])
rep["fiches_s"] = round(time.time() - t, 1); rep["fiches"] = f
for n, x in list(f.items())[:3]:
    t = time.time()
    libres = cb.images_libres(cb.photos_recentes(x["qid"]) + ([x["fichier"]] if x.get("fichier") else []))
    rep[n] = {"s": round(time.time() - t, 1), "premiere": libres[0] if libres else None, "nb": len(libres)}
print(json.dumps(rep, ensure_ascii=False, indent=1))
Path("sonde/sorties").mkdir(parents=True, exist_ok=True)
Path("sonde/sorties/diag_banque.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
# relance 1798036584
