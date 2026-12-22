"""Colle une intro et une conclusion du présentateur autour d'une autre vidéo (un quiz par exemple).

python presentateur/enrober.py intro.mp4 milieu.mp4 fin.mp4 sortie.mp4
Chaque morceau est mis au même format (1080x1920, 30 images/s, son stéréo 48 kHz) avant d'être collé.
Un morceau sans son reçoit un silence. Mettre « - » pour sauter l'intro ou la fin.
"""
import subprocess
import sys
import tempfile
from pathlib import Path


def a_du_son(f: str) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", f], capture_output=True, text=True)
    return bool(r.stdout.strip())


def normaliser(src: str, dst: Path) -> None:
    entree = ["-i", src]
    if a_du_son(src):
        carte = ["-map", "0:v:0", "-map", "0:a:0"]
    else:
        entree += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        carte = ["-map", "0:v:0", "-map", "1:a:0", "-shortest"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", *entree, *carte,
                    "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30",
                    "-af", "aresample=48000", "-ac", "2", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", str(dst)], check=True)


def main() -> None:
    *morceaux, sortie = sys.argv[1:]
    morceaux = [m for m in morceaux if m != "-"]
    with tempfile.TemporaryDirectory() as tmp:
        liste = Path(tmp) / "liste.txt"
        lignes = []
        for i, m in enumerate(morceaux):
            dst = Path(tmp) / f"m{i}.mp4"
            normaliser(m, dst)
            lignes.append(f"file '{dst}'")
        liste.write_text("\n".join(lignes) + "\n")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(liste), "-c", "copy", "-movflags", "+faststart", sortie], check=True)
    print(f"Vidéo prête : {sortie}")


if __name__ == "__main__":
    main()
