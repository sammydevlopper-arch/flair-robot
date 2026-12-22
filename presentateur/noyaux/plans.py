# Noyau Kaggle : à partir du visage choisi, fabrique des plans de base du présentateur
# (tête qui bouge, clignements, petits gestes) avec Wan 2.2 TI2V-5B (licence Apache 2.0).
# Ces plans servent ensuite de support à la synchronisation des lèvres (MuseTalk).
import glob
import json
import subprocess
import sys
import time

ENTREES = json.loads(__ENTREES_JSON__)

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U",
                "git+https://github.com/huggingface/diffusers", "transformers", "accelerate", "ftfy", "imageio", "imageio-ffmpeg", "sentencepiece"], check=True)

import torch  # noqa: E402
from diffusers import AutoencoderKLWan, WanImageToVideoPipeline  # noqa: E402
from diffusers.utils import export_to_video, load_image  # noqa: E402
from transformers import AutoTokenizer, UMT5EncoderModel  # noqa: E402

MID = ENTREES.get("modele", "Wan-AI/Wan2.2-TI2V-5B-Diffusers")
journal = {"debut": time.strftime("%Y-%m-%d %H:%M:%S"), "gpu": torch.cuda.get_device_name(0), "plans": []}
print("GPU :", journal["gpu"], flush=True)

# 1) Texte encodé sur le processeur en bfloat16 (le T4 n'a pas de bf16 et le fp16 fait déborder T5).
tok = AutoTokenizer.from_pretrained(MID, subfolder="tokenizer")
te = UMT5EncoderModel.from_pretrained(MID, subfolder="text_encoder", torch_dtype=torch.bfloat16)
LONG = 512


def encoder(texte):
    ids = tok([texte], padding="max_length", max_length=LONG, truncation=True, add_special_tokens=True, return_attention_mask=True, return_tensors="pt")
    with torch.no_grad():
        h = te(ids.input_ids, ids.attention_mask).last_hidden_state
    n = int(ids.attention_mask.sum())
    h = h[:, :n]
    h = torch.cat([h, h.new_zeros(1, LONG - n, h.size(2))], dim=1)
    return h.to(torch.float16)


negatif = encoder(ENTREES["negatif"])
embeds = [encoder(p["prompt"]) for p in ENTREES["plans"]]
del te
import gc  # noqa: E402
gc.collect()

# 2) Modèle vidéo en fp16 sur le GPU, VAE en fp32, déchargement automatique entre les étapes.
vae = AutoencoderKLWan.from_pretrained(MID, subfolder="vae", torch_dtype=torch.float32)
pipe = WanImageToVideoPipeline.from_pretrained(MID, vae=vae, text_encoder=None, tokenizer=None, torch_dtype=torch.float16)
pipe.enable_model_cpu_offload()
try:
    pipe.vae.enable_tiling()
except Exception as e:
    print("Pas de tuilage VAE :", e, flush=True)

dossier = glob.glob("/kaggle/input/*")
print("Entrées disponibles :", dossier, flush=True)
chemins = glob.glob(f"/kaggle/input/**/{ENTREES['visage']}", recursive=True)
if not chemins:
    raise SystemExit(f"Visage introuvable : {ENTREES['visage']}")
image = load_image(chemins[0])
L, H = ENTREES.get("largeur", 704), ENTREES.get("hauteur", 1280)
image = image.resize((L, H))

for i, (p, emb) in enumerate(zip(ENTREES["plans"], embeds)):
    t0 = time.time()
    images = pipe(
        image=image,
        prompt_embeds=emb.to("cuda"),
        negative_prompt_embeds=negatif.to("cuda"),
        height=H,
        width=L,
        num_frames=ENTREES.get("images", 121),
        num_inference_steps=ENTREES.get("etapes", 30),
        guidance_scale=ENTREES.get("guidage", 5.0),
        generator=torch.Generator("cuda").manual_seed(p.get("graine", 1000 + i)),
    ).frames[0]
    nom = f"plan_{p['id']}.mp4"
    export_to_video(images, nom, fps=ENTREES.get("ips", 24))
    duree = round(time.time() - t0, 1)
    journal["plans"].append({"fichier": nom, "secondes": duree})
    print(f"{nom} fait en {duree} s", flush=True)
    with open("journal_plans.json", "w", encoding="utf-8") as f:
        json.dump(journal, f, ensure_ascii=False, indent=2)

journal["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
with open("journal_plans.json", "w", encoding="utf-8") as f:
    json.dump(journal, f, ensure_ascii=False, indent=2)
print("Terminé", flush=True)
