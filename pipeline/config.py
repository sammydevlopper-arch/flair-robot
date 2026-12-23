"""Réglages du robot Le Flair Foot.

Tout ce qui est secret (clés) vient des variables d'environnement, jamais de ce fichier.
Sur GitHub, ces variables sont les « secrets » du dépôt.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "engine"

HANDLE = os.environ.get("FLAIR_HANDLE") or "@leflairfoot"

# --- Clés (secrets GitHub) ---
FOOTBALL_DATA_TOKEN = os.environ.get("FOOTBALL_DATA_TOKEN", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
# Autre chemin vers Claude : OpenRouter (clé sk-or-...). Utilisé si la clé Anthropic est absente.
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL") or "anthropic/claude-sonnet-5.6"
# Vrai si le robot peut écrire de vrais scripts (Anthropic directement ou via OpenRouter).
LLM_OK = bool(ANTHROPIC_API_KEY or OPENROUTER_API_KEY)
ELEVENLABS_API_KEY = os.environ.get("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.environ.get("ELEVENLABS_VOICE_ID", "")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
POSTIZ_API_KEY = os.environ.get("POSTIZ_API_KEY", "")
UPLOADPOST_API_KEY = os.environ.get("UPLOADPOST_API_KEY", "")


def _oui(name: str, default: str = "non") -> bool:
    return (os.environ.get(name) or default).strip().lower() in ("oui", "yes", "true", "1", "on")


# --- Publication automatique (désactivée par défaut) ---
# Variable GitHub FLAIR_PUBLICATION = oui : chaque vidéo qui passe TOUS les contrôles automatiques
# (pipeline/checks.py) est publiée seule via Postiz, sans validation manuelle.
PUBLICATION = _oui("FLAIR_PUBLICATION")
# Service de publication : « uploadpost » (par défaut) ou « postiz » (gardé en secours).
PUBLIEUR = (os.environ.get("FLAIR_PUBLIEUR") or "uploadpost").strip().lower()
# Upload-Post : adresse de l'API, profil du concept (Le Flair Foot), Page Facebook (facultatif),
# réseaux à utiliser (facultatif, par défaut tiktok,youtube,instagram,facebook).
UPLOADPOST_API_URL = (os.environ.get("UPLOADPOST_API_URL") or "https://api.upload-post.com/api").rstrip("/")
UPLOADPOST_PROFIL = (os.environ.get("UPLOADPOST_PROFIL") or "").strip()
UPLOADPOST_PAGE_FB = (os.environ.get("UPLOADPOST_PAGE_FB") or "").strip()
UPLOADPOST_RESEAUX = [r.strip().lower() for r in (os.environ.get("UPLOADPOST_RESEAUX") or "").split(",") if r.strip()]
# Adresse de l'API Postiz : le cloud par défaut, ou https://ton-domaine/api/public/v1 si auto-hébergé.
POSTIZ_API_URL = (os.environ.get("POSTIZ_API_URL") or "https://api.postiz.com/public/v1").rstrip("/")
# Comptes Postiz où publier (identifiants séparés par des virgules, donnés par « Postiz - mes comptes »).
POSTIZ_CANAUX = [c.strip() for c in (os.environ.get("POSTIZ_CANAUX") or "").split(",") if c.strip()]
# Test : vidéos visibles par toi seul sur TikTok et en privé sur YouTube (Instagram et Facebook
# n'ont pas de mode privé : ils ne reçoivent rien en mode test).
TEST_PRIVE = _oui("FLAIR_TEST_PRIVE")
# Test seulement : autorise l'envoi des scripts de test (sans clé Claude), et uniquement en mode privé.
TEST_MODELE = TEST_PRIVE and _oui("FLAIR_TEST_MODELE")
# Mention « contenu créé avec l'IA » (voix de synthèse) sur TikTok, YouTube et Instagram.
LABEL_IA = _oui("FLAIR_LABEL_IA", "oui")
# Plus de publication si le match commence dans moins de N minutes.
MIN_AVANT_MATCH = int(os.environ.get("FLAIR_MIN_AVANT_MATCH") or "30")
# Nouveaux essais automatiques quand un réseau refuse une vidéo.
ESSAIS_EN_PLUS = int(os.environ.get("FLAIR_ESSAIS") or "2")
# Formats autorisés sur les réseaux. Picks et Deep complet restent pour WhatsApp / Telegram.
FORMATS_PUBLICS = {"Match", "Rapid", "DeepPublic", "Bilan", "Quiz"}
# Vidéo Bilan le lendemain de chaque analyse publiée (validé / raté). Variable FLAIR_BILAN = non pour l'arrêter.
BILAN = _oui("FLAIR_BILAN", "oui")
# Dossier des traces de publication. Le compte quiz a le sien (variable FLAIR_ETAT=etat/quiz/publications
# dans son workflow) : ses vidéos ne se mélangent jamais à celles de Le Flair Foot.
ETAT = ROOT / (os.environ.get("FLAIR_ETAT") or "etat/publications")

# --- Modèles ---
# Haiku 5.5 : le moins cher (choix du cahier des charges). Mettre claude-sonnet-5-5
# dans la variable CLAUDE_MODEL pour des textes plus fins (environ 20 fois plus cher).
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL") or "claude-haiku-5-5"
ELEVENLABS_MODEL = os.environ.get("ELEVENLABS_MODEL") or "eleven_multilingual_v2"
ELEVENLABS_SPEED = float(os.environ.get("ELEVENLABS_SPEED") or "1.1")

# --- Fuseaux affichés dans les vidéos (Abidjan = UTC+0, Cotonou = UTC+1) ---
TIMEZONES = [("Abidjan", 0), ("Cotonou", 1)]

# --- Compétitions suivies (codes football-data.org, offre gratuite) et leur poids ---
COMPETITIONS = {
    "CL": ("LIGUE DES CHAMPIONS", 10),
    "PL": ("PREMIER LEAGUE", 9),
    "PD": ("LIGA", 8),
    "SA": ("SERIE A", 7),
    "BL1": ("BUNDESLIGA", 7),
    "FL1": ("LIGUE 1", 7),
    "EC": ("EURO", 9),
    "WC": ("COUPE DU MONDE", 10),
    "PPL": ("LIGA PORTUGAL", 4),
    "DED": ("EREDIVISIE", 3),
    "ELC": ("CHAMPIONSHIP", 2),
    "BSA": ("BRASILEIRÃO", 2),
}

# --- Sites fiables pour la recherche web (absents, compositions, contexte) ---
TRUSTED_DOMAINS = [
    "premierleague.com", "laliga.com", "legaseriea.it", "ligue1.com", "bundesliga.com",
    "uefa.com", "fifa.com", "bbc.com", "skysports.com", "espn.com", "theguardian.com",
    "lequipe.fr", "rmcsport.bfmtv.com", "francefootball.fr", "eurosport.fr", "footmercato.net",
    "marca.com", "as.com", "mundodeportivo.com", "gazzetta.it", "football-italia.net",
    "kicker.de", "transfermarkt.com", "fotmob.com", "sofascore.com", "reuters.com", "apnews.com",
]

# --- Clubs : abréviation, nom court affiché, couleur fond, couleur texte ---
# Clé = nom court football-data.org (shortName) ou nom fréquent. Ajoute des clubs ici au besoin.
TEAMS = {
    "Arsenal": ("ARS", "ARSENAL", "#EF0107", "#FFFFFF"),
    "Man United": ("MUN", "MAN UNITED", "#DA291C", "#FBE122"),
    "Man City": ("MCI", "MAN CITY", "#6CABDD", "#FFFFFF"),
    "Liverpool": ("LIV", "LIVERPOOL", "#C8102E", "#FFFFFF"),
    "Chelsea": ("CHE", "CHELSEA", "#034694", "#FFFFFF"),
    "Tottenham": ("TOT", "TOTTENHAM", "#FFFFFF", "#132257"),
    "Newcastle": ("NEW", "NEWCASTLE", "#111111", "#FFFFFF"),
    "Aston Villa": ("AVL", "ASTON VILLA", "#670E36", "#95BFE5"),
    "Brighton Hove": ("BHA", "BRIGHTON", "#0057B8", "#FFFFFF"),
    "Brighton": ("BHA", "BRIGHTON", "#0057B8", "#FFFFFF"),
    "West Ham": ("WHU", "WEST HAM", "#7A263A", "#1BB1E7"),
    "Everton": ("EVE", "EVERTON", "#003399", "#FFFFFF"),
    "Nottingham": ("NFO", "FOREST", "#DD0000", "#FFFFFF"),
    "Crystal Palace": ("CRY", "PALACE", "#1B458F", "#C4122E"),
    "Bournemouth": ("BOU", "BOURNEMOUTH", "#DA291C", "#111111"),
    "Brentford": ("BRE", "BRENTFORD", "#E30613", "#FFFFFF"),
    "Fulham": ("FUL", "FULHAM", "#FFFFFF", "#111111"),
    "Sunderland": ("SUN", "SUNDERLAND", "#EB172B", "#FFFFFF"),
    "Barça": ("FCB", "BARÇA", "#004D98", "#EDBB00"),
    "Real Madrid": ("RMA", "REAL MADRID", "#FFFFFF", "#FEBE10"),
    "Atleti": ("ATM", "ATLÉTICO", "#CB3524", "#FFFFFF"),
    "Athletic": ("ATH", "BILBAO", "#EE2523", "#FFFFFF"),
    "Real Sociedad": ("RSO", "LA REAL", "#0067B1", "#FFFFFF"),
    "Real Betis": ("RBB", "BETIS", "#0BB363", "#FFFFFF"),
    "Villarreal": ("VIL", "VILLARREAL", "#FFE667", "#005187"),
    "Sevilla FC": ("SEV", "SÉVILLE", "#FFFFFF", "#D4021D"),
    "Valencia": ("VAL", "VALENCE", "#FFFFFF", "#EE3524"),
    "Celta": ("CEL", "CELTA", "#8FC9F0", "#C8102E"),
    "Inter": ("INT", "INTER", "#0068A8", "#111111"),
    "Milan": ("MIL", "AC MILAN", "#111111", "#E30613"),
    "Juventus": ("JUV", "JUVENTUS", "#111111", "#FFFFFF"),
    "Napoli": ("NAP", "NAPLES", "#12A0D7", "#FFFFFF"),
    "Roma": ("ROM", "ROMA", "#8E1F2F", "#F0BC42"),
    "Lazio": ("LAZ", "LAZIO", "#87D8F7", "#FFFFFF"),
    "Atalanta": ("ATA", "ATALANTA", "#1E71B8", "#111111"),
    "Fiorentina": ("FIO", "FIORENTINA", "#482E92", "#FFFFFF"),
    "Bayern": ("FCB", "BAYERN", "#FFFFFF", "#DC0032"),
    "Dortmund": ("BVB", "DORTMUND", "#FDE100", "#111111"),
    "Leverkusen": ("B04", "LEVERKUSEN", "#E32221", "#111111"),
    "RB Leipzig": ("RBL", "LEIPZIG", "#FFFFFF", "#DD0741"),
    "Frankfurt": ("SGE", "FRANCFORT", "#111111", "#E1000F"),
    "Stuttgart": ("VFB", "STUTTGART", "#FFFFFF", "#E32219"),
    "PSG": ("PSG", "PSG", "#004170", "#DA291C"),
    "Marseille": ("OM", "MARSEILLE", "#FFFFFF", "#2FAEE0"),
    "Olympique Lyon": ("OL", "LYON", "#FFFFFF", "#1B3D8F"),
    "Lyon": ("OL", "LYON", "#FFFFFF", "#1B3D8F"),
    "Monaco": ("ASM", "MONACO", "#E2001A", "#FFFFFF"),
    "Lille": ("LIL", "LILLE", "#C8142D", "#FFFFFF"),
    "Lens": ("RCL", "LENS", "#FFD100", "#E30613"),
    "Nice": ("NIC", "NICE", "#111111", "#E30613"),
    "Rennes": ("REN", "RENNES", "#E30613", "#111111"),
    "Benfica": ("SLB", "BENFICA", "#E30613", "#FFFFFF"),
    "Porto": ("POR", "PORTO", "#003893", "#FFFFFF"),
    "Sporting CP": ("SCP", "SPORTING", "#008057", "#FFFFFF"),
    "Ajax": ("AJA", "AJAX", "#FFFFFF", "#D2122E"),
    "PSV": ("PSV", "PSV", "#ED1C24", "#FFFFFF"),
}

# Clubs « vitrines » : un match où ils jouent attire beaucoup de vues.
BIG_CLUBS = {
    "Arsenal", "Man United", "Man City", "Liverpool", "Chelsea", "Tottenham", "Newcastle",
    "Barça", "Real Madrid", "Atleti", "Inter", "Milan", "Juventus", "Napoli", "Roma",
    "Bayern", "Dortmund", "Leverkusen", "PSG", "Marseille", "Monaco", "Lyon", "Olympique Lyon",
    "Benfica", "Porto", "Sporting CP", "Ajax",
}

# Couleurs de fond (deux lueurs) par défaut si l'équipe n'a pas de couleur connue
DEFAULT_GLOW = ["#1F3A8C", "#8C6A1A"]
