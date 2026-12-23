"""Diagnostic : joueurs d'un club par une requête Wikidata, popularité, photos libres."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, "banque")
import construire_banque as cb
rep = {}
for club in ["Arsenal FC", "FC Barcelona", "Paris Saint-Germain FC"]:
    t = time.time()
    q = cb.qid_club(club)
    js = cb.joueurs_club_sparql(q) if q else []
    top = []
    for j in js[:8]:
        j["vues"] = cb.vues_recentes(j["titre_en"]) if j["titre_en"] else 0
        top.append((j["nom"], j["vues"], j["sl"], bool(j["fichier"])))
    top.sort(key=lambda x: -x[1])
    rep[club] = {"qid": q, "nb": len(js), "s": round(time.time() - t, 1), "top": top}
    print(club, rep[club], flush=True)
Path("sonde/sorties").mkdir(parents=True, exist_ok=True)
Path("sonde/sorties/diag_banque.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
