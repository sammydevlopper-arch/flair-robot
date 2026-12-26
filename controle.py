"""Contrôle quotidien : prévient Jos sur Telegram AVANT qu'un crédit ou un abonnement n'arrête le robot.

Ce qui est lu chaque matin (lectures seules, rien n'est payé ni publié) :
  - OpenRouter (textes écrits par Claude) : solde restant et jours d'usage au rythme actuel.
      GET https://openrouter.ai/api/v1/key      (clé normale : limite de la clé, usage du jour/semaine/mois)
      GET https://openrouter.ai/api/v1/credits  (seulement avec une « management key », secret
                                                 OPENROUTER_CLE_GESTION : vrai solde du compte)
  - ElevenLabs (voix de l'analyse) : caractères restants, état de l'abonnement, prochain paiement.
      GET https://api.elevenlabs.io/v1/user/subscription  (la clé doit avoir le droit « User : Read »)
  - Upload-Post (publication) : offre en cours et envois restants.
      GET https://api.upload-post.com/api/uploadposts/me
      L'API ne donne PAS la date de renouvellement : rappel par date (variable
      UPLOADPOST_JOUR_RENOUVELLEMENT, jour du mois, 21 par défaut : Link annonce le renouvellement le 21 janv.).
  - football-data.org : la clé marche encore.
  - GitHub : workflows désactivés, passages qui n'ont pas tourné, pannes des dernières 24 h.

Rien n'est envoyé quand tout va bien, sauf un court récap le dimanche.
Les montants partent seulement sur Telegram, jamais dans le journal (le dépôt est public).

  python controle.py            # contrôle normal
  python controle.py --essai    # envoie l'état complet sur Telegram, même si tout va bien
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
from zoneinfo import ZoneInfo

import requests

from pipeline import config, notify

TZ = ZoneInfo("Africa/Porto-Novo")

# Seuils (modifiables par variables GitHub du même nom)
SEUIL_OR_DOLLARS = float(os.environ.get("SEUIL_OR_DOLLARS") or "3")      # OpenRouter : moins de 3 $
SEUIL_OR_JOURS = float(os.environ.get("SEUIL_OR_JOURS") or "7")          # ... ou moins de 7 jours d'usage
SEUIL_EL_POURCENT = float(os.environ.get("SEUIL_EL_POURCENT") or "20")   # ElevenLabs : moins de 20 %
SEUIL_UP_POURCENT = float(os.environ.get("SEUIL_UP_POURCENT") or "15")   # Upload-Post : moins de 15 %
RAPPEL_JOURS = (3, 1, 0)                                                 # J-3, J-1, le jour même

# Passages programmés qui doivent avoir tourné récemment (fichier, nombre d'heures max sans passage)
PASSAGES = [("flair-daily.yml", "vidéos du matin", 26),
            ("flair-quiz.yml", "quiz de 16 h", 26),
            ("flair-soir.yml", "passage du soir (bilans)", 14)]


class Etat:
    def __init__(self):
        self.alertes: list[str] = []   # à envoyer tout de suite
        self.infos: list[str] = []     # pour le récap (dimanche ou --essai)

    def alerte(self, txt: str):
        self.alertes.append(txt)

    def info(self, txt: str):
        self.infos.append(txt)


def _get(url: str, **kw):
    try:
        return requests.get(url, timeout=kw.pop("timeout", 30), **kw)
    except requests.RequestException as e:
        return e


def _jour(d: dt.date) -> str:
    mois = ["janv.", "févr.", "mars", "avril", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
    return f"{d.day} {mois[d.month - 1]}"


def _rappel(etat: Etat, nom: str, echeance: dt.date, aujourd_hui: dt.date, conseil: str, estimee: bool):
    j = (echeance - aujourd_hui).days
    precision = " (date estimée)" if estimee else ""
    if j in RAPPEL_JOURS:
        quand = "aujourd'hui" if j == 0 else ("demain" if j == 1 else f"dans {j} jours")
        etat.alerte(f"📅 {nom} : renouvellement {quand}, le {_jour(echeance)}{precision}. {conseil}")
    etat.info(f"{nom} : prochain renouvellement le {_jour(echeance)}{precision}.")


# ---------------------------------------------------------------- OpenRouter
def openrouter(etat: Etat, maintenant: dt.datetime):
    cle = config.OPENROUTER_API_KEY
    if not cle:
        if not config.ANTHROPIC_API_KEY:
            etat.alerte("🔑 OpenRouter : aucune clé dans le robot, les textes ne peuvent pas être écrits.")
        return
    r = _get("https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {cle}"})
    if isinstance(r, Exception) or r.status_code >= 500:
        etat.info("OpenRouter : site injoignable ce matin, contrôle refait demain.")
        print("[controle] OpenRouter injoignable")
        return
    if r.status_code in (401, 403):
        etat.alerte("🔑 OpenRouter refuse la clé du robot (clé supprimée ou expirée). Les textes ne seront "
                    "plus écrits : crée une nouvelle clé sur openrouter.ai et remplace le secret OPENROUTER_API_KEY.")
        print("[controle] OpenRouter : clé refusée")
        return
    d = (r.json() or {}).get("data") or {}

    # Rythme de dépense : le plus élevé entre la moyenne de la semaine et celle du mois (prudent).
    jours_semaine = maintenant.weekday() + 1
    rythme = max(float(d.get("usage_weekly") or 0) / jours_semaine,
                 float(d.get("usage_monthly") or 0) / maintenant.day,
                 float(d.get("usage_daily") or 0) if maintenant.hour >= 20 else 0)

    reste, source = None, ""
    gestion = os.environ.get("OPENROUTER_CLE_GESTION", "")
    if gestion:
        g = _get("https://openrouter.ai/api/v1/credits", headers={"Authorization": f"Bearer {gestion}"})
        if not isinstance(g, Exception) and g.status_code == 200:
            gd = (g.json() or {}).get("data") or {}
            reste, source = float(gd.get("total_credits") or 0) - float(gd.get("total_usage") or 0), "compte"
        else:
            etat.info("OpenRouter : la clé de gestion n'a pas pu lire le solde (vérifie OPENROUTER_CLE_GESTION).")
    if d.get("limit_remaining") is not None:
        lim = float(d["limit_remaining"])
        if reste is None or lim < reste:
            reste, source = lim, "limite de la clé"

    if reste is None:
        etat.info("OpenRouter : solde pas lisible avec la clé normale. Pour le suivre, ajoute le secret "
                  "OPENROUTER_CLE_GESTION (voir LISEZMOI). En attendant, une panne de crédit sera signalée "
                  "dès le premier texte refusé.")
    else:
        jours = (reste / rythme) if rythme > 0 else None
        txt = f"{reste:.2f} $ restants ({source})"
        if jours is not None:
            txt += f", environ {jours:.0f} jours au rythme actuel ({rythme:.2f} $/jour)"
        if reste <= 0:
            etat.alerte(f"🛑 OpenRouter : plus de crédit. Les textes ne s'écrivent plus. Recharge sur openrouter.ai.")
        elif reste < SEUIL_OR_DOLLARS or (jours is not None and jours < SEUIL_OR_JOURS):
            etat.alerte(f"⚠️ OpenRouter : {txt}. Pense à recharger sur openrouter.ai avant que ça s'arrête.")
        etat.info(f"OpenRouter : {txt}.")

    if d.get("expires_at"):
        try:
            fin = dt.datetime.fromisoformat(d["expires_at"].replace("Z", "+00:00")).astimezone(TZ).date()
            _rappel(etat, "Clé OpenRouter", fin, maintenant.date(), "Crée une nouvelle clé avant cette date.", False)
        except ValueError:
            pass
    print("[controle] OpenRouter : lu")


# ---------------------------------------------------------------- ElevenLabs
def elevenlabs(etat: Etat, maintenant: dt.datetime):
    cle = config.ELEVENLABS_API_KEY
    if not cle:
        return
    r = _get("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": cle})
    if isinstance(r, Exception) or r.status_code >= 500:
        etat.info("ElevenLabs : site injoignable ce matin, contrôle refait demain.")
        print("[controle] ElevenLabs injoignable")
        return
    if r.status_code in (401, 403):
        corps = r.text.lower()
        if "permission" in corps or "missing" in corps:
            etat.info("ElevenLabs : la clé du robot n'a pas le droit de lire l'abonnement. Pour suivre tes "
                      "caractères, coche « User : Read » sur la clé (elevenlabs.io > Developers > API Keys).")
        else:
            etat.alerte("🔑 ElevenLabs refuse la clé du robot. La voix de l'analyse ne marchera plus : "
                        "vérifie le secret ELEVENLABS_API_KEY.")
        print("[controle] ElevenLabs : clé refusée ou droit manquant")
        return
    d = r.json() or {}
    statut = (d.get("status") or "").lower()
    if statut in ("past_due", "incomplete"):
        etat.alerte("🛑 ElevenLabs : le dernier paiement n'est pas passé. La voix va s'arrêter : "
                    "règle le paiement sur elevenlabs.io (Abonnement).")
    elif statut in ("free", "free_disabled"):
        etat.alerte("⚠️ ElevenLabs : ton compte est repassé en offre gratuite. Vérifie ton abonnement sur elevenlabs.io.")

    limite, utilises = int(d.get("character_limit") or 0), int(d.get("character_count") or 0)
    if limite > 0:
        reste = max(limite - utilises, 0)
        pct = 100 * reste / limite
        remise = ""
        if d.get("next_character_count_reset_unix"):
            remise = " Remise à zéro le " + _jour(dt.datetime.fromtimestamp(
                int(d["next_character_count_reset_unix"]), TZ).date()) + "."
        txt = f"{reste:,} caractères restants sur {limite:,} ({pct:.0f} %).".replace(",", " ")
        if pct < SEUIL_EL_POURCENT:
            etat.alerte(f"⚠️ ElevenLabs : {txt}{remise}")
        etat.info(f"ElevenLabs : {txt}{remise}")

    facture = d.get("next_invoice") or {}
    if facture.get("next_payment_attempt_unix"):
        jour = dt.datetime.fromtimestamp(int(facture["next_payment_attempt_unix"]), TZ).date()
        montant = facture.get("amount_due_cents")
        devise = (d.get("currency") or "").upper()
        somme = f" de {montant / 100:.2f} {devise}".rstrip() if montant else ""
        _rappel(etat, "ElevenLabs", jour, maintenant.date(),
                f"Le paiement{somme} se fait sur ta carte : vérifie qu'elle a assez d'argent.", False)
    print("[controle] ElevenLabs : lu")


# ---------------------------------------------------------------- Upload-Post
def _prochain_jour_du_mois(jour: int, aujourd_hui: dt.date) -> dt.date:
    import calendar
    a, m = aujourd_hui.year, aujourd_hui.month
    for _ in range(2):
        j = min(jour, calendar.monthrange(a, m)[1])
        d = dt.date(a, m, j)
        if d >= aujourd_hui:
            return d
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return d


def uploadpost(etat: Etat, maintenant: dt.datetime):
    cle = config.UPLOADPOST_API_KEY
    if not cle:
        return
    r = _get(f"{config.UPLOADPOST_API_URL}/uploadposts/me", headers={"Authorization": f"Apikey {cle}"})
    if isinstance(r, Exception) or r.status_code >= 500:
        etat.info("Upload-Post : site injoignable ce matin, contrôle refait demain.")
        print("[controle] Upload-Post injoignable")
    elif r.status_code in (401, 403):
        etat.alerte("🔑 Upload-Post refuse la clé du robot. Plus rien ne sera publié : vérifie ton compte "
                    "Upload-Post et le secret UPLOADPOST_API_KEY.")
        print("[controle] Upload-Post : clé refusée")
    else:
        d = r.json() or {}
        offre = (d.get("plan") or "").strip()
        if offre.lower() in ("", "default", "free"):
            etat.alerte(f"🛑 Upload-Post : ton offre payante n'est plus active (offre lue : « {offre or 'aucune'} »). "
                        "La publication va s'arrêter : renouvelle l'abonnement sur upload-post.com.")
        else:
            etat.info(f"Upload-Post : offre {offre} active.")
        u = d.get("api_usage") or {}
        if not u.get("unlimited") and u.get("limit"):
            limite, reste = int(u["limit"]), int(u.get("remaining") or 0)
            pct = 100 * reste / limite
            remise = ""
            if u.get("resets_at"):
                try:
                    remise = " Remise à zéro le " + _jour(dt.datetime.fromisoformat(
                        str(u["resets_at"]).replace("Z", "+00:00")).astimezone(TZ).date()) + "."
                except ValueError:
                    pass
            txt = f"{reste} envois restants sur {limite} ({pct:.0f} %).{remise}"
            if pct < SEUIL_UP_POURCENT:
                etat.alerte(f"⚠️ Upload-Post : {txt}")
            etat.info(f"Upload-Post : {txt}")
        print("[controle] Upload-Post : lu")

    try:
        jour = int(os.environ.get("UPLOADPOST_JOUR_RENOUVELLEMENT") or "21")
    except ValueError:
        jour = 21
    if 1 <= jour <= 31:
        _rappel(etat, "Upload-Post", _prochain_jour_du_mois(jour, maintenant.date()), maintenant.date(),
                "Le paiement de l'abonnement (19 € par Link) se fait seul : vérifie que ta carte a assez d'argent.", False)


# ---------------------------------------------------------------- football-data.org
def football_data(etat: Etat):
    cle = config.FOOTBALL_DATA_TOKEN
    if not cle:
        etat.alerte("🔑 football-data.org : aucune clé dans le robot, les matchs du jour ne peuvent pas être lus.")
        return
    r = _get("https://api.football-data.org/v4/competitions/PL", headers={"X-Auth-Token": cle})
    if isinstance(r, Exception) or r.status_code >= 500:
        etat.info("football-data.org : site injoignable ce matin.")
    elif r.status_code in (400, 401, 403):
        etat.alerte("🔑 football-data.org refuse la clé du robot. Les matchs du jour ne seront plus lus : "
                    "vérifie le secret FOOTBALL_DATA_TOKEN.")
    else:
        etat.info("football-data.org : clé valable (offre gratuite, sans date de fin).")
    print("[controle] football-data.org : lu")


# ---------------------------------------------------------------- GitHub
def github(etat: Etat, maintenant: dt.datetime):
    jeton, depot = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not (jeton and depot):
        return
    h = {"Authorization": f"Bearer {jeton}", "Accept": "application/vnd.github+json"}
    base = f"https://api.github.com/repos/{depot}/actions"
    r = _get(f"{base}/workflows?per_page=100", headers=h)
    if isinstance(r, Exception) or r.status_code != 200:
        etat.info("GitHub : liste des workflows illisible ce matin.")
        return
    flux = {w["path"].split("/")[-1]: w for w in r.json().get("workflows", [])}
    for fichier, nom, heures in PASSAGES:
        w = flux.get(fichier)
        if not w:
            continue
        if w.get("state") != "active":
            etat.alerte(f"🛑 GitHub : le workflow « {nom} » est désactivé ({w.get('state')}). Réactive-le dans "
                        "l'onglet Actions du dépôt (bouton « Enable workflow »).")
            continue
        runs = _get(f"{base}/workflows/{w['id']}/runs?per_page=1&event=schedule", headers=h)
        if isinstance(runs, Exception) or runs.status_code != 200:
            continue
        liste = runs.json().get("workflow_runs") or []
        if not liste:
            continue
        dernier = dt.datetime.fromisoformat(liste[0]["created_at"].replace("Z", "+00:00"))
        if maintenant - dernier > dt.timedelta(hours=heures):
            etat.alerte(f"🛑 GitHub : le {nom} n'a pas tourné depuis {int((maintenant - dernier).total_seconds() // 3600)} h. "
                        "GitHub l'a peut-être bloqué : regarde l'onglet Actions du dépôt.")

    depuis = (maintenant - dt.timedelta(hours=24)).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    r = _get(f"{base}/runs", headers=h, params={"per_page": 100, "created": f">={depuis}"})
    if not isinstance(r, Exception) and r.status_code == 200:
        rates = [x for x in r.json().get("workflow_runs", [])
                 if x.get("conclusion") in ("failure", "timed_out", "startup_failure")]
        if rates:
            noms = sorted({x.get("name") or "?" for x in rates})
            etat.alerte(f"⚠️ GitHub : {len(rates)} passage(s) en panne ces dernières 24 h ({', '.join(noms)}). "
                        f"Détail : https://github.com/{depot}/actions")
        else:
            etat.info("GitHub : aucun passage en panne ces dernières 24 h.")
    print("[controle] GitHub : lu")


MEMOIRE = os.environ.get("CONTROLE_MEMOIRE") or ".controle_memoire.json"


def _pas_encore_envoyees(alertes: list[str], jour: dt.date) -> list[str]:
    """Garde les alertes pas encore envoyées aujourd'hui et les note (empreinte seulement, pas le texte)."""
    import hashlib
    import json
    import re
    from pathlib import Path
    p = Path(MEMOIRE)
    try:
        memoire = json.loads(p.read_text())
    except (OSError, ValueError):
        memoire = {}
    cle = jour.isoformat()
    deja = set(memoire.get(cle, []))
    nouvelles = []
    for a in alertes:
        # sans les chiffres : « 2,95 $ restants » et « 2,40 $ restants » comptent comme la même alerte
        empreinte = hashlib.sha256(re.sub(r"\d+", "#", a).encode()).hexdigest()[:16]
        if empreinte not in deja:
            nouvelles.append(a)
            deja.add(empreinte)
    p.write_text(json.dumps({cle: sorted(deja)}))  # on ne garde que le jour en cours
    return nouvelles


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--essai", action="store_true", help="envoie l'état complet, même si tout va bien")
    args = ap.parse_args()

    maintenant = dt.datetime.now(TZ)
    etat = Etat()
    for f in (openrouter, elevenlabs, uploadpost):
        try:
            f(etat, maintenant)
        except Exception as e:  # un service qui change sa réponse ne doit pas bloquer les autres
            etat.info(f"{f.__name__} : contrôle impossible ({type(e).__name__}).")
            print(f"[controle] {f.__name__} : erreur {type(e).__name__}")
    for f in (football_data,):
        try:
            f(etat)
        except Exception as e:
            print(f"[controle] {f.__name__} : erreur {type(e).__name__}")
    try:
        github(etat, maintenant)
    except Exception as e:
        print(f"[controle] github : erreur {type(e).__name__}")

    if not (config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID):
        print("[controle] Telegram pas relié : rien envoyé. Alertes trouvées :", len(etat.alertes))
        return 0

    if maintenant.hour >= 12:  # passage du soir : seulement l'urgent (le matin a déjà donné le reste)
        etat.alertes = [a for a in etat.alertes if a.startswith(("🛑", "🔑"))]
    # Une même alerte part au plus une fois par jour (mémoire gardée entre les passages, voir workflow).
    if not args.essai:
        etat.alertes = _pas_encore_envoyees(etat.alertes, maintenant.date())
    recap = args.essai or (maintenant.weekday() == 6 and maintenant.hour < 12)  # dimanche matin
    parties = []
    if etat.alertes:
        parties.append("Le Flair Foot – à faire avant que le robot s'arrête :\n\n" + "\n\n".join(etat.alertes))
    if recap:
        titre = "✅ Essai d'alerte réussi : ton Telegram est bien relié au robot." if args.essai \
            else "Le Flair Foot – point de la semaine :"
        parties.append(titre + "\n\n" + "\n".join("• " + i for i in etat.infos))
    if parties:  # un seul message par passage
        notify.send_text("\n\n———\n\n".join(parties), journal=False)
    print(f"[controle] {len(etat.alertes)} alerte(s) envoyée(s), récap : {'oui' if recap else 'non'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
