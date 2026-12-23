"""Sonde : quelles sources gratuites de matchs répondent depuis GitHub Actions, et ce qu'elles donnent.
Écrit sonde/sorties/rapport.json (extraits courts). Ne publie rien."""
import json, os, sys, time
from pathlib import Path
import requests

OUT = Path("sonde/sorties"); OUT.mkdir(parents=True, exist_ok=True)
jours = sys.argv[1:] or ["2026-12-23"]
rep = {}

def essai(nom, url, headers=None, garder=4000):
    try:
        r = requests.get(url, headers=headers or {}, timeout=30)
        txt = r.text
        rep[nom] = {"code": r.status_code, "taille": len(txt), "extrait": txt[:garder]}
        print(nom, r.status_code, len(txt), flush=True)
        return r.json() if r.ok else None
    except Exception as e:
        rep[nom] = {"erreur": str(e)}; print(nom, "ERREUR", e, flush=True); return None

TSDB = "https://www.thesportsdb.com/api/v1/json/123"
for j in jours:
    d = essai(f"tsdb_jour_{j}", f"{TSDB}/eventsday.php?d={j}&s=Soccer", garder=2000)
    if d and d.get("events"):
        rep[f"tsdb_jour_{j}_ligues"] = sorted({(e.get("strLeague"), e.get("idLeague")) for e in d["events"]})
        rep[f"tsdb_jour_{j}_nb"] = len(d["events"])
essai("tsdb_saoudie_prochains", f"{TSDB}/eventsnextleague.php?id=4668", garder=3000)
essai("tsdb_saoudie_passes", f"{TSDB}/eventspastleague.php?id=4668", garder=3000)
essai("tsdb_saoudie_saison", f"{TSDB}/eventsseason.php?id=4668&s=2026-2027", garder=1500)
essai("tsdb_equipe_alhilal_derniers", f"{TSDB}/eventslast.php?id=134292", garder=3000)

tok = os.environ.get("FOOTBALL_DATA_TOKEN", "")
H = {"X-Auth-Token": tok}
FD = "https://api.football-data.org/v4"
if tok:
    for j in jours:
        essai(f"fd_matchs_{j}", f"{FD}/matches?date={j}", H, garder=3000); time.sleep(7)
    essai("fd_pl_prochains", f"{FD}/competitions/PL/matches?status=SCHEDULED&limit=12", H, garder=2500); time.sleep(7)
    essai("fd_arsenal_derniers", f"{FD}/teams/57/matches?status=FINISHED&limit=10", H, garder=3500); time.sleep(7)
    essai("fd_cl_prochains", f"{FD}/competitions/CL/matches?status=SCHEDULED", H, garder=1500)
else:
    rep["fd"] = "pas de clé"

(OUT / "rapport.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=list))
