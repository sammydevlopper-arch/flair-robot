"""Rédaction des scripts par l'API Claude.

Deux appels par match principal :
1. recherche web limitée aux sites fiables (absents, suspensions, contexte du jour) ;
2. écriture du script au format Match + la ligne du format Rapid, en JSON strict.

Les faits viennent uniquement du dossier football-data.org et des notes de recherche.
Si les sources se contredisent ou manquent, le rédacteur répond « skip » et le robot
passe au match suivant (et le signale à Jos).
"""
from __future__ import annotations

import json

from . import config

STYLE = """Tu écris pour « Le Flair Foot », une page d'analyses foot avant-match pour un public
d'Afrique francophone (Bénin, Côte d'Ivoire...). Ton : direct, punchy, tutoiement, phrases courtes,
français simple. Chaque phrase doit tenir sur un écran de téléphone.

RÈGLE ABSOLUE (comptes publics) : aucun mot lié aux paris. Interdits notamment : pari, parier,
paris sportifs, cote, mise, miser, ticket, coupon, prono, pronostic, bookmaker, bonus, code promo,
dépôt, combiné, handicap, over/under, « +2,5 », 18+, et tout nom de site de paris.
N'écris jamais « Paris » seul : écris « PSG » pour le club, et évite la ville.
On parle de foot : forme, chiffres, absents, tactique, verdict sportif (« Arsenal gagne »,
« les deux équipes marquent » est interdit, écris plutôt « United va marquer »).

FAITS : utilise SEULEMENT les faits fournis (dossier de données et notes de recherche).
N'invente aucun chiffre, aucun absent, aucun résultat. Si un fait n'est pas fourni, ne l'écris pas.
Si les faits sont trop maigres ou se contredisent sur un point important, réponds status="skip"
avec la raison."""

MATCH_FORMAT = """Format « Match » (vidéo verticale de 25 à 30 s, une voix off lit les textes « voice ») :
- hook : accroche. big = 1 à 2 mots-choc en MAJUSCULES (10 caractères max, ex. « INVAINCU »,
  « EN CRISE »), sub = complément en MAJUSCULES (24 car. max), pill = « 3 RAISONS : ... » en
  MAJUSCULES (34 car. max). voice = phrase d'accroche (12 à 20 mots). pill_voice = la phrase qui
  annonce les 3 raisons (ex. « 3 raisons pour lesquelles Arsenal va gagner. »).
  RÈGLES D'ACCROCHE (ce qui marche en ce moment sur TikTok foot en français) :
  * La 1re phrase (hook.voice) est une AFFIRMATION forte, jamais une question. Elle annonce le
    verdict ou un chiffre-choc dès la première seconde : « Chelsea va battre Aston Villa ce soir. »,
    « 0 victoire en 5 matchs : Villa arrive à bout de souffle. »
  * Un chiffre précis vaut mieux qu'un adjectif (« 5 matchs sans perdre » plutôt que « en forme »).
  * Pas de mot creux en ouverture : interdit de commencer par « Salut », « Aujourd'hui »,
    « Dans cette vidéo », « Est-ce que », « Vous pensez que ».
  * hook.big reprend le chiffre ou le mot-choc de cette phrase ; hook.sub nomme les deux équipes.
  * caption_hook suit la même règle : une affirmation avec un chiffre ou un verdict, sans question
    (la question à la fin de la légende est ajoutée par le robot).
- reasons : exactement 3 raisons. l1 = titre en MAJUSCULES (20 car. max, souvent un chiffre),
  l2 = détail en minuscules (34 car. max). voice = la raison dite à l'oral (10 à 16 mots),
  sans « Un : » au début (le robot l'ajoute).
- danger : ce qui peut faire mentir le verdict. 1 ou 2 cartes. big = un chiffre court (« 0 », « 4/5 »,
  « 291 »), animate=true si big est un nombre simple à faire défiler (alors count = ce nombre,
  prefix/suffix = ce qui l'entoure, ex. count 4 suffix « /5 »), sinon animate=false et count=0.
  l1 MAJUSCULES (18 car. max), l2 minuscules (34 car. max), color = « rouge » ou « or ».
  voice = la phrase du danger (12 à 20 mots), commence par « Le danger ? ».
- verdict : 2 ou 3 lignes en MAJUSCULES. Ligne 1 et 2 : 14 caractères max chacune (ex.
  « ARSENAL », « GAGNE »). Ligne 3 facultative, nuance en 22 car. max. style : « blanc », « or » ou
  « nuance » (pour la ligne 3). voice = « Mon verdict ? » suivi du verdict (8 à 14 mots).
- cta_voice : appel à l'action oral, par ex. « Ton score en commentaire, et toutes mes analyses,
  c'est dans le lien en bio. »
- rapid : version une ligne pour le format « 5 matchs en 30 s » : verdict en MAJUSCULES
  (22 car. max, ex. « ARSENAL GAGNE »), stars = confiance de 1 à 3, stat = un chiffre clé
  (n entier, prefix, suffix, label en minuscules de 45 car. max), stat_color « vert » ou « rouge ».
- caption_hook : une phrase d'accroche pour la légende des réseaux (90 car. max, sans hashtag).
- prediction : le verdict sous forme codée, pour le bilan du lendemain (le robot vérifie s'il était juste).
  outcome = « home » (l'équipe à domicile gagne), « away » (l'équipe à l'extérieur gagne), « draw » (match
  nul), « home_or_draw » (l'équipe à domicile ne perd pas), « away_or_draw » (l'équipe à l'extérieur ne perd
  pas). Il doit dire exactement la même chose que les lignes 1 et 2 du verdict.
- facts_used : la liste des faits utilisés, recopiés tels quels avec leur source."""

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["status", "skip_reason", "hook", "reasons", "danger", "verdict", "cta_voice",
                 "rapid", "caption_hook", "prediction", "facts_used"],
    "properties": {
        "status": {"type": "string", "enum": ["ok", "skip"]},
        "skip_reason": {"type": "string"},
        "hook": {"type": "object", "additionalProperties": False,
                 "required": ["big", "sub", "pill", "voice", "pill_voice"],
                 "properties": {k: {"type": "string"} for k in ["big", "sub", "pill", "voice", "pill_voice"]}},
        "reasons": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["l1", "l2", "voice"],
            "properties": {k: {"type": "string"} for k in ["l1", "l2", "voice"]}}},
        "danger": {"type": "object", "additionalProperties": False, "required": ["voice", "cards"],
                   "properties": {"voice": {"type": "string"}, "cards": {"type": "array", "items": {
                       "type": "object", "additionalProperties": False,
                       "required": ["big", "animate", "count", "prefix", "suffix", "l1", "l2", "color"],
                       "properties": {"big": {"type": "string"}, "animate": {"type": "boolean"},
                                      "count": {"type": "integer"}, "prefix": {"type": "string"},
                                      "suffix": {"type": "string"}, "l1": {"type": "string"},
                                      "l2": {"type": "string"},
                                      "color": {"type": "string", "enum": ["rouge", "or"]}}}}}},
        "verdict": {"type": "object", "additionalProperties": False, "required": ["lines", "voice"],
                    "properties": {"voice": {"type": "string"}, "lines": {"type": "array", "items": {
                        "type": "object", "additionalProperties": False, "required": ["t", "style"],
                        "properties": {"t": {"type": "string"},
                                       "style": {"type": "string", "enum": ["blanc", "or", "nuance"]}}}}}},
        "cta_voice": {"type": "string"},
        "rapid": {"type": "object", "additionalProperties": False, "required": ["verdict", "stars", "stat"],
                  "properties": {"verdict": {"type": "string"}, "stars": {"type": "integer"},
                                 "stat": {"type": "object", "additionalProperties": False,
                                          "required": ["n", "prefix", "suffix", "label", "stat_color"],
                                          "properties": {"n": {"type": "integer"}, "prefix": {"type": "string"},
                                                         "suffix": {"type": "string"}, "label": {"type": "string"},
                                                         "stat_color": {"type": "string", "enum": ["vert", "rouge"]}}}}},
        "caption_hook": {"type": "string"},
        "prediction": {"type": "object", "additionalProperties": False, "required": ["outcome"],
                       "properties": {"outcome": {"type": "string",
                                                  "enum": ["home", "away", "draw", "home_or_draw", "away_or_draw"]}}},
        "facts_used": {"type": "array", "items": {"type": "string"}},
    },
}

LIMITS = [("hook.big", 10), ("hook.sub", 24), ("hook.pill", 34), ("verdict.line12", 14),
          ("verdict.line3", 22), ("reason.l1", 20), ("reason.l2", 34), ("danger.l1", 18),
          ("danger.l2", 34), ("rapid.verdict", 22), ("rapid.label", 45), ("caption_hook", 90)]


def validate(s: dict) -> list[str]:
    """Vérifie les longueurs et le nombre d'éléments. Renvoie la liste des problèmes."""
    if s.get("status") != "ok":
        return []
    err = []
    lim = dict(LIMITS)

    def chk(name, text, key):
        if len(text) > lim[key]:
            err.append(f"{name} trop long ({len(text)} > {lim[key]} car.) : « {text} »")

    chk("hook.big", s["hook"]["big"], "hook.big")
    chk("hook.sub", s["hook"]["sub"], "hook.sub")
    chk("hook.pill", s["hook"]["pill"], "hook.pill")
    if len(s["reasons"]) != 3:
        err.append(f"il faut exactement 3 raisons (reçu {len(s['reasons'])})")
    for i, r in enumerate(s["reasons"]):
        chk(f"reasons[{i}].l1", r["l1"], "reason.l1")
        chk(f"reasons[{i}].l2", r["l2"], "reason.l2")
    if not 1 <= len(s["danger"]["cards"]) <= 2:
        err.append("danger : 1 ou 2 cartes")
    for i, c in enumerate(s["danger"]["cards"]):
        chk(f"danger.cards[{i}].l1", c["l1"], "danger.l1")
        chk(f"danger.cards[{i}].l2", c["l2"], "danger.l2")
    lines = s["verdict"]["lines"]
    if not 2 <= len(lines) <= 3:
        err.append("verdict : 2 ou 3 lignes")
    for i, l in enumerate(lines):
        chk(f"verdict.lines[{i}]", l["t"], "verdict.line12" if i < 2 else "verdict.line3")
    chk("rapid.verdict", s["rapid"]["verdict"], "rapid.verdict")
    chk("rapid.stat.label", s["rapid"]["stat"]["label"], "rapid.label")
    chk("caption_hook", s["caption_hook"], "caption_hook")
    if not 1 <= s["rapid"]["stars"] <= 3:
        err.append("rapid.stars entre 1 et 3")
    return err


def _client():
    import anthropic  # importé ici pour que le mode test marche sans le paquet
    if not config.ANTHROPIC_API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY manquant.")
    return anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)


def _text(resp) -> str:
    return "\n".join(b.text for b in resp.content if b.type == "text").strip()


def _use_openrouter() -> bool:
    return not config.ANTHROPIC_API_KEY and bool(config.OPENROUTER_API_KEY)


def _openrouter(messages: list, max_tokens: int, schema: dict | None = None, web: bool = False) -> tuple[str, str]:
    """Appel à Claude via OpenRouter (API compatible OpenAI). Renvoie (texte, raison d'arrêt)."""
    import requests
    body = {"model": config.OPENROUTER_MODEL, "max_tokens": max_tokens, "messages": messages}
    if schema is not None:
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "script", "strict": True, "schema": schema}}
    if web:
        body["plugins"] = [{"id": "web", "max_results": 5}]
    r = requests.post("https://openrouter.ai/api/v1/chat/completions", json=body, timeout=180,
                      headers={"Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
                               "X-Title": "flair-robot"})
    if r.status_code == 402:
        raise RuntimeError("OpenRouter 402 : plus de crédit OpenRouter, recharge sur openrouter.ai "
                           "pour que les textes s'écrivent de nouveau.")
    if r.status_code >= 400:
        raise RuntimeError(f"OpenRouter {r.status_code} : {r.text[:300]}")
    data = r.json()
    if data.get("error"):
        raise RuntimeError(f"OpenRouter : {data['error']}")
    ch = data["choices"][0]
    return (ch["message"].get("content") or "").strip(), ch.get("finish_reason") or ""


def _json_from(text: str) -> dict:
    """Le JSON de la réponse, même s'il est entouré de texte ou de balises ```."""
    try:
        return json.loads(text)
    except ValueError:
        a, b = text.find("{"), text.rfind("}")
        if a < 0 or b <= a:
            raise
        return json.loads(text[a:b + 1])


def research(m: dict, local_date: str) -> str:
    """Recherche web (sites fiables seulement) : absents, suspensions, contexte du jour."""
    if _use_openrouter():
        return _research_or(m, local_date)
    client = _client()
    q = (f"Match du {local_date} : {m['home']['name']} contre {m['away']['name']} "
         f"({config.COMPETITIONS.get(m['competition'], (m['competition'],))[0]}).\n"
         "Cherche sur des sites fiables : 1) les joueurs absents ou incertains de chaque équipe "
         "(blessures, suspensions) ; 2) le dernier résultat de chaque équipe ; 3) l'entraîneur de chaque "
         "équipe ; 4) un fait marquant récent (série, record). Réponds en puces courtes en français, "
         "chaque puce suivie de [domaine source, date de l'article]. Si deux sources se contredisent, "
         "écris « CONTRADICTION : » et les deux versions. N'invente rien. Ne parle pas de paris.")
    messages = [{"role": "user", "content": q}]
    tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": 4,
              "allowed_domains": config.TRUSTED_DOMAINS}]
    for _ in range(4):
        resp = client.messages.create(model=config.CLAUDE_MODEL, max_tokens=4000,
                                      tools=tools, messages=messages,
                                      output_config={"effort": "medium"})
        if resp.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": resp.content})
            continue
        return _text(resp)
    return _text(resp)


def write_match(m: dict, notes: str, when_label: str) -> dict:
    """Écrit le script complet d'un match (format Match + ligne Rapid)."""
    if _use_openrouter():
        return _write_match_or(m, notes, when_label)
    client = _client()
    dossier = json.dumps({k: m[k] for k in ("home", "away", "competition", "facts")},
                         ensure_ascii=False, indent=1)
    base = (f"{STYLE}\n\n{MATCH_FORMAT}\n\nMATCH : {m['home']['short']} – {m['away']['short']}, "
            f"{when_label}.\n\nDOSSIER DE DONNÉES (source football-data.org) :\n{dossier}\n\n"
            f"NOTES DE RECHERCHE (sites fiables) :\n{notes or '(aucune)'}\n\n"
            "Écris le script en JSON selon le schéma.")
    messages = [{"role": "user", "content": base}]
    script = {}
    for attempt in range(2):
        resp = client.messages.create(
            model=config.CLAUDE_MODEL, max_tokens=6000, messages=messages,
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}})
        if resp.stop_reason == "refusal":
            return {"status": "skip", "skip_reason": "refus du modèle"}
        script = json.loads(_text(resp))
        problems = validate(script)
        if not problems:
            return script
        messages += [{"role": "assistant", "content": _text(resp)},
                     {"role": "user", "content": "Corrige ces problèmes et renvoie tout le JSON :\n- "
                      + "\n- ".join(problems)}]
    script["_problems"] = validate(script)
    return script


def _research_or(m: dict, local_date: str) -> str:
    q = (f"Match du {local_date} : {m['home']['name']} contre {m['away']['name']} "
         f"({config.COMPETITIONS.get(m['competition'], (m['competition'],))[0]}).\n"
         "Cherche sur des sites fiables (" + ", ".join(config.TRUSTED_DOMAINS) + ") : 1) les joueurs absents "
         "ou incertains de chaque équipe (blessures, suspensions) ; 2) le dernier résultat de chaque équipe ; "
         "3) l'entraîneur de chaque équipe ; 4) un fait marquant récent (série, record). Réponds en puces "
         "courtes en français, chaque puce suivie de [domaine source, date de l'article]. N'utilise que des "
         "sources de cette liste. Si deux sources se contredisent, écris « CONTRADICTION : » et les deux "
         "versions. N'invente rien. Ne parle pas de paris.")
    text, _ = _openrouter([{"role": "user", "content": q}], 4000, web=True)
    return text


def _write_match_or(m: dict, notes: str, when_label: str) -> dict:
    dossier = json.dumps({k: m[k] for k in ("home", "away", "competition", "facts")},
                         ensure_ascii=False, indent=1)
    base = (f"{STYLE}\n\n{MATCH_FORMAT}\n\nMATCH : {m['home']['short']} – {m['away']['short']}, "
            f"{when_label}.\n\nDOSSIER DE DONNÉES (source football-data.org) :\n{dossier}\n\n"
            f"NOTES DE RECHERCHE (sites fiables) :\n{notes or '(aucune)'}\n\n"
            "Écris le script en JSON selon ce schéma, sans aucun texte autour :\n"
            + json.dumps(SCHEMA, ensure_ascii=False))
    messages = [{"role": "user", "content": base}]
    script = {}
    for attempt in range(2):
        text, reason = _openrouter(messages, 6000, schema=SCHEMA)
        if not text:
            return {"status": "skip", "skip_reason": f"réponse vide du modèle ({reason})"}
        script = _json_from(text)
        problems = validate(script)
        if not problems:
            return script
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": "Corrige ces problèmes et renvoie tout le JSON :\n- "
                      + "\n- ".join(problems)}]
    script["_problems"] = validate(script)
    return script


# ---------------------------------------------------------------------------
# Mode test sans API Claude : script minimal construit à partir des données seules.
# Sert à vérifier que toute la chaîne tourne. Ne pas publier ces scripts tels quels.
# ---------------------------------------------------------------------------
def template_match(m: dict) -> dict:
    h, a = m["home"], m["away"]
    fav, other = (h, a) if (h.get("position") or 99) <= (a.get("position") or 99) else (a, h)
    fn, on = fav["short"].upper(), other["short"].upper()
    fpos, opos = fav.get("position"), other.get("position")
    big = "LEADER" if fpos == 1 else f"{fpos}E" if fpos else "LE CHOC"
    rang = lambda p: "1er" if p == 1 else f"{p}e"
    form_f, form_o = fav.get("form", ""), other.get("form", "")
    wins_f = form_f.count("V")
    losses_o = form_o.count("D")
    return {
        "status": "ok", "skip_reason": "",
        "hook": {"big": big[:10], "sub": f"{fn} REÇOIT {on}"[:24] if fav is h else f"{fn} À {h['short'].upper()}"[:24],
                 "pill": f"3 RAISONS : {fn} GAGNE"[:34],
                 "voice": f"{fav['short']} va battre {other['short']}, et les chiffres le prouvent.",
                 "pill_voice": f"3 raisons pour lesquelles {fav['short']} va gagner."},
        "reasons": [
            {"l1": f"{fpos}E AU CLASSEMENT"[:20], "l2": f"{fav.get('points', '?')} points"[:34],
             "voice": f"{fav['short']} est {rang(fpos)} avec {fav.get('points', '?')} points."},
            {"l1": f"{wins_f} VICTOIRES"[:20], "l2": "sur ses 5 derniers matchs",
             "voice": f"{wins_f} victoires sur ses 5 derniers matchs."},
            {"l1": f"{losses_o} DÉFAITES"[:20], "l2": f"pour {other['short']} en 5 matchs"[:34],
             "voice": f"{other['short']} a perdu {losses_o} de ses 5 derniers matchs."},
        ],
        "danger": {"voice": f"Le danger ? {other['short']} n'a rien à perdre.",
                   "cards": [{"big": f"{opos}E" if opos else "?", "animate": False, "count": 0, "prefix": "",
                              "suffix": "", "l1": on[:18], "l2": "n'a rien à perdre", "color": "rouge"}]},
        "verdict": {"lines": [{"t": fn[:14], "style": "blanc"}, {"t": "GAGNE", "style": "or"}],
                    "voice": f"Mon verdict ? {fav['short']} gagne."},
        "cta_voice": "Ton score en commentaire, et toutes mes analyses, c'est dans le lien en bio.",
        "rapid": {"verdict": f"{fn} GAGNE"[:22], "stars": 2,
                  "stat": {"n": wins_f, "prefix": "", "suffix": "/5", "label": f"victoires récentes pour {fav['short']}"[:45],
                           "stat_color": "vert"}},
        "caption_hook": f"{fav['short']} va battre {other['short']} : 3 chiffres qui le prouvent.",
        "prediction": {"outcome": "home" if fav is h else "away"},
        "facts_used": [f["fact"] for f in m.get("facts", [])],
        "_mode": "test-sans-claude",
    }
