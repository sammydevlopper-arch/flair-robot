"""Copie de secours d'une vidéo déjà envoyée : l'artefact GitHub Actions du passage qui l'a fabriquée.

Upload-Post ne garde le fichier que quelques heures : une relance le lendemain peut échouer avec
« retry_media_expired ». Le robot reprend alors la vidéo dans l'artefact de son passage d'origine
(gardé 7 jours par GitHub) et la renvoie lui-même sur les réseaux qui attendent.
"""
from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

import requests

API = "https://api.github.com"


def trace() -> dict | None:
    """Ce qu'il faut garder dans la trace d'une publication pour retrouver la vidéo plus tard."""
    run, repo = os.environ.get("GITHUB_RUN_ID"), os.environ.get("GITHUB_REPOSITORY")
    return {"run": run, "repo": repo} if run and repo else None


def _headers() -> dict:
    tok = os.environ.get("GITHUB_TOKEN") or ""
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


def fetch(copy: dict | None, name: str, dest: Path) -> Path | None:
    """Télécharge la vidéo `name` depuis les artefacts du passage `copy['run']`. None si introuvable."""
    if not copy or not copy.get("run") or not copy.get("repo") or not name:
        return None
    r = requests.get(f"{API}/repos/{copy['repo']}/actions/runs/{copy['run']}/artifacts",
                     headers=_headers(), params={"per_page": 100}, timeout=60)
    if r.status_code != 200:
        return None
    for art in r.json().get("artifacts") or []:
        if art.get("expired"):
            continue
        z = requests.get(art["archive_download_url"], headers=_headers(), timeout=300)
        if z.status_code != 200:
            continue
        with zipfile.ZipFile(io.BytesIO(z.content)) as zf:
            member = next((m for m in zf.namelist() if Path(m).name == name), None)
            if member:
                dest.mkdir(parents=True, exist_ok=True)
                out = dest / name
                out.write_bytes(zf.read(member))
                return out
    return None
