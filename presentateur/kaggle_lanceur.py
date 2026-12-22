"""Lance une étape du présentateur IA sur Kaggle (GPU T4 gratuit) et récupère les fichiers.

Utilisation :  python presentateur/kaggle_lanceur.py visages
Secrets attendus (GitHub) : KAGGLE_USERNAME + KAGGLE_KEY, ou KAGGLE_USERNAME + KAGGLE_API_TOKEN.
Le noyau presentateur/noyaux/<etape>.py est envoyé tel quel, avec les entrées de
presentateur/entrees/<etape>.json collées à la place du repère __ENTREES_JSON__.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ICI = Path(__file__).resolve().parent
ACCELERATEUR = os.environ.get("KAGGLE_ACCELERATEUR", "NvidiaTeslaT4")
ATTENTE_MAX_MIN = int(os.environ.get("KAGGLE_ATTENTE_MAX_MIN", "300"))


def sortir(msg: str, code: int = 1) -> None:
    print(msg, flush=True)
    sys.exit(code)


def kaggle(*args: str, verifier: bool = True) -> str:
    res = subprocess.run(["kaggle", *args], capture_output=True, text=True)
    texte = (res.stdout or "") + (res.stderr or "")
    if verifier and res.returncode != 0:
        sortir(f"Échec de « kaggle {' '.join(args)} » :\n{texte}")
    return texte


def preparer(etape: str, utilisateur: str, dossier: Path) -> str:
    noyau = ICI / "noyaux" / f"{etape}.py"
    if not noyau.exists():
        sortir(f"Étape inconnue : {etape} (pas de {noyau})")
    entrees_fichier = ICI / "entrees" / f"{etape}.json"
    entrees = json.loads(entrees_fichier.read_text(encoding="utf-8")) if entrees_fichier.exists() else {}
    # Sorties d'autres étapes à monter en entrée (/kaggle/input/flair-presentateur-<étape>/).
    sources = [f"{utilisateur}/flair-presentateur-{e}" for e in entrees.pop("_sources_etapes", [])]
    code = noyau.read_text(encoding="utf-8")
    code = code.replace("__ENTREES_JSON__", json.dumps(json.dumps(entrees, ensure_ascii=False)))
    (dossier / "noyau.py").write_text(code, encoding="utf-8")
    slug = f"flair-presentateur-{etape}"
    meta = {
        "id": f"{utilisateur}/{slug}",
        "title": slug,
        "code_file": "noyau.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": sources,
        "model_sources": [],
    }
    (dossier / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return f"{utilisateur}/{slug}"


def statut(ref: str) -> str:
    texte = kaggle("kernels", "status", ref, verifier=False).lower()
    for mot in ("complete", "error", "cancel", "running", "queued"):
        if mot in texte:
            return mot
    return texte.strip()[-200:]


def main() -> None:
    etape = (sys.argv[1] if len(sys.argv) > 1 else "").strip()
    if not etape:
        sortir("Indique l'étape : visages, plans ou debrief.")
    utilisateur = os.environ.get("KAGGLE_USERNAME", "").strip()
    if not utilisateur or not (os.environ.get("KAGGLE_KEY") or os.environ.get("KAGGLE_API_TOKEN")):
        sortir("Secrets Kaggle absents : ajoute KAGGLE_USERNAME et KAGGLE_KEY dans les secrets GitHub du dépôt.")

    with tempfile.TemporaryDirectory() as tmp:
        dossier = Path(tmp)
        ref = preparer(etape, utilisateur, dossier)
        print(f"Envoi du noyau {ref} (accélérateur {ACCELERATEUR})…", flush=True)
        print(kaggle("kernels", "push", "-p", str(dossier), "--accelerator", ACCELERATEUR), flush=True)

    debut = time.time()
    time.sleep(60)
    while True:
        s = statut(ref)
        minutes = int((time.time() - debut) / 60)
        print(f"[{minutes} min] statut : {s}", flush=True)
        if s in ("complete", "error", "cancel"):
            break
        if minutes >= ATTENTE_MAX_MIN:
            print("Temps d'attente dépassé : le noyau tourne encore sur Kaggle. Relance plus tard avec l'étape « recuperer:" + etape + " ».")
            break
        time.sleep(90)

    recuperer(etape, ref)
    if s != "complete":
        sortir(f"Le noyau s'est terminé avec le statut « {s} ». Voir le journal dans presentateur/sorties/{etape}/.")


def recuperer(etape: str, ref: str) -> None:
    horodatage = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    cible = ICI / "sorties" / etape / horodatage
    cible.mkdir(parents=True, exist_ok=True)
    print(kaggle("kernels", "output", ref, "-p", str(cible), verifier=False), flush=True)
    # On ne garde que les fichiers utiles et légers (images, vidéos, sons, journaux, json).
    for f in list(cible.rglob("*")):
        if f.is_file() and (f.suffix.lower() not in {".png", ".jpg", ".mp4", ".wav", ".mp3", ".json", ".log", ".txt"} or f.stat().st_size > 90_000_000):
            f.unlink()
    print("Fichiers récupérés :", flush=True)
    for f in sorted(cible.rglob("*")):
        if f.is_file():
            print(f"  {f.relative_to(ICI)}  ({f.stat().st_size // 1024} Ko)")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "attente":
        print("En attente : rien à lancer pour l'instant.")
    elif arg == "verifier":
        if not os.environ.get("KAGGLE_USERNAME") or not (os.environ.get("KAGGLE_KEY") or os.environ.get("KAGGLE_API_TOKEN")):
            sortir("Secrets Kaggle absents : ajoute KAGGLE_USERNAME et KAGGLE_KEY dans les secrets GitHub du dépôt.")
        print(kaggle("kernels", "list", "--mine", "--page-size", "5"))
        print("Connexion à Kaggle réussie.")
    elif arg.startswith("recuperer:"):
        e = arg.split(":", 1)[1]
        recuperer(e, f"{os.environ.get('KAGGLE_USERNAME', '').strip()}/flair-presentateur-{e}")
    else:
        main()
