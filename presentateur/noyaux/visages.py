# Noyau Kaggle : fabrique les visages candidats du présentateur IA (personnes inventées).
# Modèle : RealVisXL V5.0 (SDXL, licence CreativeML OpenRAIL++-M), VAE sdxl-vae-fp16-fix.
import json
import subprocess
import sys
import time

ENTREES = json.loads(__ENTREES_JSON__)

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers>=0.31", "transformers", "accelerate", "safetensors"], check=True)

import torch  # noqa: E402
from diffusers import AutoencoderKL, DPMSolverMultistepScheduler, StableDiffusionXLPipeline  # noqa: E402

journal = {"debut": time.strftime("%Y-%m-%d %H:%M:%S"), "images": [], "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "aucun"}
print("GPU :", journal["gpu"], flush=True)

vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=torch.float16)
modele = ENTREES.get("modele", "SG161222/RealVisXL_V5.0")
try:
    pipe = StableDiffusionXLPipeline.from_pretrained(modele, vae=vae, torch_dtype=torch.float16, use_safetensors=True)
except Exception as e:  # repli sur le SDXL officiel
    print("Repli sur SDXL base :", e, flush=True)
    modele = "stabilityai/stable-diffusion-xl-base-1.0"
    pipe = StableDiffusionXLPipeline.from_pretrained(modele, vae=vae, torch_dtype=torch.float16, use_safetensors=True, variant="fp16")
journal["modele"] = modele
pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
pipe.to("cuda")
pipe.enable_vae_slicing()

commun = ENTREES["commun"]
negatif = ENTREES["negatif"]
largeur, hauteur = ENTREES.get("largeur", 832), ENTREES.get("hauteur", 1216)
for p in ENTREES["personnes"]:
    for graine in p.get("graines", [11, 22]):
        t0 = time.time()
        image = pipe(
            prompt=f"{p['description']}, {commun}",
            negative_prompt=negatif,
            width=largeur,
            height=hauteur,
            num_inference_steps=ENTREES.get("etapes", 30),
            guidance_scale=ENTREES.get("guidage", 5.0),
            generator=torch.Generator("cuda").manual_seed(graine),
        ).images[0]
        nom = f"visage_{p['id']}_graine{graine}.png"
        image.save(nom)
        duree = round(time.time() - t0, 1)
        journal["images"].append({"fichier": nom, "personne": p["id"], "graine": graine, "secondes": duree})
        print(f"{nom} fait en {duree} s", flush=True)

journal["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
with open("journal_visages.json", "w", encoding="utf-8") as f:
    json.dump(journal, f, ensure_ascii=False, indent=2)
print("Terminé", flush=True)
