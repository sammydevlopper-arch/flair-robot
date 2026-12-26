"""Lecture seule : les pages Facebook que voit le profil Upload-Post de Stat Terrain.
Le journal d'un dépôt public est visible de tous : on n'y écrit que la page Stat Terrain, les autres sont masquées."""
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import config, uploadpost  # noqa: E402

_txt = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "comptes.txt")).read()
PROFIL = (_txt.split("profil=")[1].split()[0] if "profil=" in _txt else None) or os.environ.get("STAT_UPLOADPOST_PROFIL") or "statterrain"
print("Profil lu :", PROFIL)
prof = next((p for p in uploadpost.profiles() if p.get("username") == PROFIL), None)
if not prof:
    noms = [p.get("username") or "" for p in uploadpost.profiles()]
    proches = [n for n in noms if "stat" in n.lower() or "terrain" in n.lower()]
    for p in uploadpost.profiles():
        soc = p.get("social_accounts") or {}
        hits = [net for net, acc in soc.items() if isinstance(acc, dict) and "stat" in str(acc.get("handle") or acc.get("display_name") or "").lower()]
        if hits:
            print(f"Comptes Stat Terrain trouvés dans le profil « {p.get('username')} » : {', '.join(hits)}")
    sys.exit(f"Profil {PROFIL} introuvable chez Upload-Post. Profils proches : {proches or 'aucun'} ; {len(noms)} profil(s) en tout.")
soc = prof.get("social_accounts") or {}
for net in ("tiktok", "youtube", "facebook", "instagram"):
    acc = soc.get(net)
    etat = "relié" if isinstance(acc, dict) else "pas relié"
    if isinstance(acc, dict) and acc.get("reauth_required"):
        etat += " (à reconnecter)"
    if net == "tiktok" and isinstance(acc, dict) and "video_privacy" not in (acc.get("capabilities") or []):
        etat += " (pas de vidéo privée possible)"
    print(f"{net:<10} : {etat}")
r = requests.get(f"{config.UPLOADPOST_API_URL}/uploadposts/facebook/pages", params={"profile": PROFIL},
                 headers=uploadpost._headers(), timeout=60)
print("Pages Facebook : HTTP", r.status_code)
j = r.json() if r.content else {}
pages = j.get("pages") or j.get("data") or (j if isinstance(j, list) else [])
autres = 0
for pg in pages:
    nom = str(pg.get("name") or pg.get("page_name") or "")
    if "stat" in nom.lower():
        print(f"  PAGE STAT TERRAIN : {nom} -> id {pg.get('id') or pg.get('page_id')}")
    else:
        autres += 1
print(f"  autres pages visibles : {autres} (masquées)")
if not pages:
    print("  réponse sans liste de pages, clés :", list(j)[:10] if isinstance(j, dict) else type(j).__name__)
