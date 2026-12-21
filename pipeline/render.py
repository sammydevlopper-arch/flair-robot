"""Rendu Remotion en 1080x1920 puis normalisation du son (-14 LUFS, le niveau des réseaux)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from . import config


def render(composition: str, props: dict, out_mp4: Path, concurrency: int | None = None) -> Path:
    out_mp4 = Path(out_mp4).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    props_file = out_mp4.with_suffix(".props.json")
    props_file.write_text(json.dumps(props, ensure_ascii=False, indent=1))
    tmp = out_mp4.with_name(out_mp4.stem + "_raw.mp4")
    cmd = ["npx", "remotion", "render", composition, str(tmp), f"--props={props_file}",
           "--log=error", f"--concurrency={concurrency or os.cpu_count() or 2}"]
    if os.environ.get("REMOTION_BROWSER_EXECUTABLE"):
        cmd.append(f"--browser-executable={os.environ['REMOTION_BROWSER_EXECUTABLE']}")
    subprocess.run(cmd, cwd=config.ENGINE, check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                    str(out_mp4)], check=True)
    tmp.unlink(missing_ok=True)
    return out_mp4


def stage_voice(mp3: Path) -> str:
    """Copie la voix dans engine/public (Remotion lit les fichiers depuis ce dossier)."""
    dest = config.ENGINE / "public" / "voix" / mp3.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(mp3, dest)
    return f"voix/{mp3.name}"
