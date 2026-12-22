# Noyau Kaggle : fabrique le débrief brut du présentateur IA.
# 1) Voix française avec Chatterbox Multilingual (licence MIT).
# 2) Plan de base en boucle (aller-retour) par segment, à partir des plans Wan 2.2.
# 3) Synchronisation des lèvres avec MuseTalk 1.5 (licence MIT), dans un environnement Python 3.10 à part.
import base64
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

ENTREES = json.loads(__ENTREES_JSON__)
TMP = "/tmp/presentateur"
os.makedirs(TMP, exist_ok=True)
journal = {"debut": time.strftime("%Y-%m-%d %H:%M:%S"), "etapes": {}}


def noter(cle, t0):
    journal["etapes"][cle] = round(time.time() - t0, 1)
    with open("journal_debrief.json", "w", encoding="utf-8") as f:
        json.dump(journal, f, ensure_ascii=False, indent=2)
    print(f"[{cle}] {journal['etapes'][cle]} s", flush=True)


def lancer(cmd, **kw):
    print("$", cmd if isinstance(cmd, str) else " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, shell=isinstance(cmd, str), **kw)


# ---------- 1) Voix ----------
t0 = time.time()
lancer([sys.executable, "-m", "pip", "install", "-q", "chatterbox-tts", "imageio", "imageio-ffmpeg"])
import torch  # noqa: E402
import torchaudio as ta  # noqa: E402
from chatterbox.mtl_tts import ChatterboxMultilingualTTS  # noqa: E402

journal["gpu"] = torch.cuda.get_device_name(0)
ref = None
if ENTREES.get("voix_reference_b64"):
    ref = f"{TMP}/reference_voix.{ENTREES.get('voix_reference_ext', 'wav')}"
    with open(ref, "wb") as f:
        f.write(base64.b64decode(ENTREES["voix_reference_b64"]))
journal["voix_reference"] = bool(ref)

modele = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
silence = torch.zeros(1, int(modele.sr * ENTREES.get("pause_s", 0.18)))
journal["segments"] = {}
for seg in ENTREES["segments"]:
    torch.manual_seed(ENTREES.get("graine_voix", 42))
    phrases = [p.strip() for p in re.split(r"(?<=[.!?…])\s+", seg["texte"].strip()) if p.strip()]
    morceaux, durees = [], []
    for ph in phrases:
        kw = {"language_id": "fr", "exaggeration": ENTREES.get("expressivite", 0.6), "cfg_weight": ENTREES.get("cfg", 0.5)}
        if ref:
            kw["audio_prompt_path"] = ref
        try:
            w = modele.generate(ph, **kw)
        except TypeError:  # anciennes versions sans exaggeration/cfg_weight
            kw.pop("exaggeration", None)
            kw.pop("cfg_weight", None)
            w = modele.generate(ph, **kw)
        w = w.detach().cpu()
        if w.dim() == 1:
            w = w.unsqueeze(0)
        morceaux += [w, silence]
        durees.append({"phrase": ph, "secondes": round((w.shape[1] + silence.shape[1]) / modele.sr, 3)})
    voix = torch.cat(morceaux, dim=1)
    ta.save(f"voix_{seg['id']}.wav", voix, modele.sr)
    journal["segments"][seg["id"]] = {"phrases": durees, "duree_voix_s": round(voix.shape[1] / modele.sr, 2)}
del modele
torch.cuda.empty_cache()
noter("voix", t0)

# ---------- 2) Plan de base en boucle aller-retour, 25 images/s ----------
t0 = time.time()
import imageio.v2 as iio  # noqa: E402

for seg in ENTREES["segments"]:
    images = []
    for nom in seg["plans"]:
        chemins = glob.glob(f"/kaggle/input/**/{nom}", recursive=True)
        if not chemins:
            raise SystemExit(f"Plan introuvable : {nom}")
        lecteur = iio.get_reader(chemins[0])
        fr = [im for im in lecteur]
        lecteur.close()
        images += fr + fr[::-1]
    cible = int((journal["segments"][seg["id"]]["duree_voix_s"] + 0.5) * 25)
    suite = []
    while len(suite) < cible:
        suite += images
    ecrivain = iio.get_writer(f"{TMP}/base_{seg['id']}.mp4", fps=25, codec="libx264", quality=9, macro_block_size=8)
    for im in suite[:cible]:
        ecrivain.append_data(im)
    ecrivain.close()
noter("plan_de_base", t0)

# ---------- 3) MuseTalk dans un Python 3.10 à part ----------
t0 = time.time()
MT = f"{TMP}/MuseTalk"
ENV = f"{TMP}/env"
PY = f"{ENV}/bin/python"
lancer([sys.executable, "-m", "pip", "install", "-q", "uv"])
lancer(f"cd {TMP} && git clone -q https://github.com/TMElyralab/MuseTalk.git")
lancer(f"uv venv --seed -p 3.10 {ENV}")
lancer(f"uv pip install -p {PY} -q torch==2.0.1 torchvision==0.15.2 torchaudio==2.0.2 --index-url https://download.pytorch.org/whl/cu118")
exclus = ("tensorflow", "tensorboard", "gradio")
reqs = [l for l in open(f"{MT}/requirements.txt").read().splitlines() if l.strip() and not l.startswith(exclus)]
open(f"{TMP}/req.txt", "w").write("\n".join(reqs))
lancer(f"uv pip install -p {PY} -q -r {TMP}/req.txt huggingface_hub[cli] gdown")
lancer(f"{ENV}/bin/pip install -q -U openmim && {ENV}/bin/mim install -q mmengine 'mmcv==2.0.1' 'mmdet==3.1.0' 'mmpose==1.1.0'")
noter("installation_musetalk", t0)

t0 = time.time()
telecharger = f"""
from huggingface_hub import hf_hub_download as h
import os
m = '{MT}/models'
for f in ['musetalk/musetalk.json','musetalk/pytorch_model.bin','musetalkV15/musetalk.json','musetalkV15/unet.pth']:
    h('TMElyralab/MuseTalk', f, local_dir=m)
for f in ['config.json','diffusion_pytorch_model.bin']:
    h('stabilityai/sd-vae-ft-mse', f, local_dir=m+'/sd-vae')
for f in ['config.json','pytorch_model.bin','preprocessor_config.json']:
    h('openai/whisper-tiny', f, local_dir=m+'/whisper')
h('yzd-v/DWPose', 'dw-ll_ucoco_384.pth', local_dir=m+'/dwpose')
h('ByteDance/LatentSync', 'latentsync_syncnet.pt', local_dir=m+'/syncnet')
os.makedirs(m+'/face-parse-bisent', exist_ok=True)
"""
open(f"{TMP}/telecharger.py", "w").write(telecharger)
lancer(f"{PY} {TMP}/telecharger.py")
lancer(f"{ENV}/bin/gdown -q 154JgKpzCPW82qINcVieuPH3fZ2e0P812 -O {MT}/models/face-parse-bisent/79999_iter.pth")
lancer(f"curl -sL https://download.pytorch.org/models/resnet18-5c106cde.pth -o {MT}/models/face-parse-bisent/resnet18-5c106cde.pth")
noter("modeles_musetalk", t0)

t0 = time.time()
with open(f"{TMP}/config.yaml", "w") as f:
    for i, seg in enumerate(ENTREES["segments"]):
        f.write(f"task_{i}:\n  video_path: {TMP}/base_{seg['id']}.mp4\n  audio_path: {os.path.abspath('voix_' + seg['id'] + '.wav')}\n")
cmd = (f"cd {MT} && {PY} -m scripts.inference --inference_config {TMP}/config.yaml --result_dir {TMP}/resultats "
       f"--unet_model_path models/musetalkV15/unet.pth --unet_config models/musetalkV15/musetalk.json --version v15 "
       f"--ffmpeg_path {os.path.dirname(shutil.which('ffmpeg') or '/usr/bin/ffmpeg')} --bbox_shift {ENTREES.get('bbox_shift', 0)}")
lancer(cmd)
for seg in ENTREES["segments"]:
    trouves = sorted(glob.glob(f"{TMP}/resultats/**/*base_{seg['id']}*.mp4", recursive=True), key=os.path.getmtime)
    if not trouves:
        raise SystemExit(f"MuseTalk n'a pas produit le segment {seg['id']}.")
    lancer(["cp", trouves[-1], f"parole_{seg['id']}.mp4"])
noter("synchro_levres", t0)
journal["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
with open("journal_debrief.json", "w", encoding="utf-8") as f:
    json.dump(journal, f, ensure_ascii=False, indent=2)
print("Terminé", flush=True)
