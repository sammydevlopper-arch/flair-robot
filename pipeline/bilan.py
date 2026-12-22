"""Vidéo « Bilan » : le lendemain, ce qu'on avait dit, le vrai score, VALIDÉ ou RATÉ.

Pour chaque analyse « Match » publiée (vraie publication, pas un test privé), le robot :
  1. reprend le verdict de l'analyse (enregistré au moment de la publication) ;
  2. récupère le score final et les faits du match (results.py : ESPN, contrôlé par football-data.org) ;
  3. juge le verdict : validé ou raté, sans arrangement possible ;
  4. si c'est raté, donne une raison VRAIE : un fait du match (carton rouge, penalty, but tardif...)
     tiré des données, sinon une raison trouvée par la recherche web de Claude sur un site fiable,
     sinon aucune raison (juste « Raté ») ;
  5. met à jour le compteur cumulé (etat/bilan/historique.json) : chaque analyse publiée y entre,
     validée ou ratée. Aucune ne peut en être retirée par le robot.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import unicodedata
from urllib.parse import urlparse

from . import config, guard, props as P

HIST = config.ROOT / "etat" / "bilan" / "historique.json"
OUTCOMES = ("home", "away", "draw", "home_or_draw", "away_or_draw")
MOIS = P.MOIS
C_VERT, C_ROUGE, C_OR = "#22E39A", "#FF4757", "#FFC83A"
LIENS_OK = ("youtube.com", "youtu.be", "facebook.com", "fb.watch")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


# ---------------------------------------------------------------- 1. le verdict de l'analyse
def _team_words(team: dict) -> list[str]:
    t = config.TEAMS.get(team.get("short") or "") or config.TEAMS.get(team.get("name") or "")
    names = [team.get("short") or "", team.get("name") or "", (t[1] if t else "")]
    words = set()
    for n in names:
        n = _norm(n)
        if n:
            words.add(n)
            words.update(w for w in re.split(r"[^a-z0-9]+", n) if len(w) >= 4)
    return sorted(words, key=len, reverse=True)


def parse_verdict_text(text: str, home: dict, away: dict) -> str | None:
    """« ARSENAL GAGNE » -> « home ». None si le texte ne permet pas de trancher (jamais de devinette)."""
    t = " " + _norm(text) + " "
    if not t.strip():
        return None
    if re.search(r"\b(match )?nul\b|\bpartage\b", t) and not re.search(r"\bpas (de )?nul\b", t):
        return "draw"
    pos = {}
    for side, team in (("home", home), ("away", away)):
        idx = [t.find(" " + w) for w in _team_words(team) if t.find(" " + w) >= 0]
        if idx:
            pos[side] = min(idx)
    if not pos:
        return None
    side = min(pos, key=pos.get)  # l'équipe citée la première est le sujet du verdict
    if re.search(r"ne (va pas |doit pas )?perd(ra)? pas|\binvaincu|\bpas de defaite", t):
        return f"{side}_or_draw"
    if re.search(r"\bgagne|\bgagner|\bbat\b|\bbattre|\bs'impose|\bvictoire|\bvainqueur|\bremporte", t):
        return side
    return None


def prediction_from_script(m: dict, s: dict) -> dict | None:
    """Verdict structuré au moment de la publication de l'analyse."""
    lines = [l["t"] for l in (s.get("verdict") or {}).get("lines", [])]
    outcome = (s.get("prediction") or {}).get("outcome")
    if outcome not in OUTCOMES:
        outcome = parse_verdict_text(" ".join(lines[:2]), m["home"], m["away"]) \
            or parse_verdict_text((s.get("verdict") or {}).get("voice", ""), m["home"], m["away"])
    if outcome not in OUTCOMES:
        return None
    return {"outcome": outcome, "lines": lines[:3], "home": m["home"], "away": m["away"]}


def prediction_from_record(rec: dict, home: dict, away: dict) -> dict | None:
    """Pour une analyse publiée avant cette mise à jour : verdict relu dans la légende publiée
    (« Mon verdict : Sporting gagne. »)."""
    if rec.get("prediction", {}).get("outcome") in OUTCOMES:
        return rec["prediction"]
    caps = rec.get("captions") or {}
    for k in ("tiktok", "instagram", "facebook"):
        mm = re.search(r"Mon verdict\s*:\s*([^.\n]+)", caps.get(k) or "")
        if mm:
            o = parse_verdict_text(mm.group(1), home, away)
            if o:
                words = mm.group(1).strip().upper().split()
                lines = [" ".join(words[:-1]) or words[0], words[-1]] if len(words) > 1 else words
                return {"outcome": o, "lines": lines, "home": home, "away": away}
    return None


# ---------------------------------------------------------------- 2. le jugement
def result_of(score: dict) -> str:
    h, a = score["home"], score["away"]
    return "home" if h > a else "away" if a > h else "draw"


def judge(outcome: str, score: dict) -> bool:
    r = result_of(score)
    if outcome in ("home", "away", "draw"):
        return r == outcome
    return r in (outcome.split("_")[0], "draw")


def _last(name: str) -> str:
    parts = (name or "").split()
    return parts[-1] if parts else ""


def _min_fr(m: str) -> str:
    """« 45+2 » -> « 45e+2 », « 7 » -> « 7e »."""
    if not m:
        return ""
    a, _, b = m.partition("+")
    return f"{a}e+{b}" if b else f"{a}e"


def _min_num(m: str) -> int:
    return sum(int(x) for x in re.findall(r"\d+", m or "")) or 0


def _team_name(team: dict) -> str:
    t = config.TEAMS.get(team.get("short") or "") or config.TEAMS.get(team.get("name") or "")
    return t[1].title() if t else (team.get("short") or team.get("name") or "")


def _fav_side(outcome: str) -> str | None:
    return None if outcome == "draw" else outcome.split("_")[0]


def fact_reason(pred: dict, res: dict) -> dict | None:
    """Raison d'un verdict raté tirée des faits du match (donc vraie par construction)."""
    facts, outcome = res.get("facts") or [], pred["outcome"]
    fav = _fav_side(outcome)
    opp = {"home": "away", "away": "home"}.get(fav or "")
    names = {"home": _team_name(res["match"]["home"]), "away": _team_name(res["match"]["away"])}
    if fav:
        reds = [f for f in facts if f["kind"] == "rouge" and f["side"] == fav]
        if reds and _min_num(reds[0]["minute"]) <= 75:
            f = reds[0]
            who = _last(f["player"]) or names[fav]
            return {"title": "CARTON ROUGE", "text": f"{who.upper()} EXCLU À LA {_min_fr(f['minute']).upper()}",
                    "voice": f"{names[fav]} a joué à dix : carton rouge pour {who} à la {_min_fr(f['minute'])}.",
                    "source": res["source"]}
        miss = [f for f in facts if f["kind"] == "penalty_rate" and f["side"] == fav]
        if miss:
            f = miss[0]
            who = _last(f["player"]) or names[fav]
            return {"title": "PENALTY RATÉ", "text": f"{who.upper()} RATE À LA {_min_fr(f['minute']).upper()}",
                    "voice": f"Le tournant : {who} rate un penalty à la {_min_fr(f['minute'])}.",
                    "source": res["source"]}
        own = [f for f in facts if f["kind"] == "csc" and f["side"] == opp]  # but csc compté pour l'adversaire
        if own:
            f = own[0]
            who = _last(f["player"])
            return {"title": "CONTRE SON CAMP", "text": f"BUT CSC À LA {_min_fr(f['minute']).upper()}",
                    "voice": f"Un but contre son camp{(' de ' + who) if who else ''} à la {_min_fr(f['minute'])} a tout changé.",
                    "source": res["source"]}
    goals = [f for f in facts if f["kind"] in ("but", "penalty", "csc")]
    if goals and res.get("facts_complets", True):  # « dernier but » seulement si la liste des buts est complète
        last = goals[-1]
        scorer_side = last["side"] if last["kind"] != "csc" else {"home": "away", "away": "home"}.get(last["side"])
        hurts = (fav and scorer_side == opp) or (outcome == "draw")
        if hurts and _min_num(last["minute"]) >= 85 and last["kind"] != "csc":
            who = _last(last["player"]) or names.get(scorer_side or "", "")
            return {"title": "BUT TARDIF", "text": f"{who.upper()} À LA {_min_fr(last['minute']).upper()}",
                    "voice": f"Tout s'est joué à la fin : but de {who} à la {_min_fr(last['minute'])}.",
                    "source": res["source"]}
    if goals:
        pens = [f for f in goals if f["kind"] == "penalty" and f["side"] == opp] if fav else []
        if pens:
            f = pens[0]
            who = _last(f["player"]) or names[opp]
            return {"title": "SUR PENALTY", "text": f"PENALTY DE {who.upper()} ({_min_fr(f['minute']).upper()})",
                    "voice": f"{names[opp]} a frappé sur penalty, par {who} à la {_min_fr(f['minute'])}.",
                    "source": res["source"]}
    return None


def highlight(pred: dict, res: dict) -> dict | None:
    """Le fait marquant d'un verdict validé : doublé, triplé ou premier buteur de l'équipe annoncée."""
    fav = _fav_side(pred["outcome"])
    goals = [f for f in res.get("facts") or [] if f["kind"] in ("but", "penalty") and f["player"]
             and (fav is None or f["side"] == fav)]
    if not goals:
        return None
    count: dict[str, int] = {}
    for g in goals:
        count[g["player"]] = count.get(g["player"], 0) + 1
    top = max(count, key=count.get)
    if count[top] >= 2:
        word = {2: "DOUBLÉ", 3: "TRIPLÉ"}.get(count[top], f"{count[top]} BUTS")
        return {"title": "LE FAIT DU MATCH", "text": f"{word} DE {_last(top).upper()}",
                "voice": f"{word.capitalize()} de {_last(top)}."}
    if not res.get("facts_complets", True):
        return None  # sans la liste complète des buts, on ne sait pas qui a ouvert le score
    g = goals[0]
    return {"title": "LE FAIT DU MATCH", "text": f"{_last(g['player']).upper()} OUVRE LE SCORE ({_min_fr(g['minute']).upper()})",
            "voice": f"{_last(g['player'])} a ouvert le score à la {_min_fr(g['minute'])}."}


def web_reason(pred: dict, res: dict) -> dict | None:
    """Raison d'un verdict raté trouvée par la recherche web de Claude, acceptée seulement si elle
    vient d'un site de la liste config.TRUSTED_DOMAINS et ne contient aucun mot interdit."""
    if not config.LLM_OK:
        return None
    from . import writer
    m = res["match"]
    q = (f"Match terminé : {m['home']['name']} {res['score']['home']}-{res['score']['away']} {m['away']['name']} "
         f"({m['utc'][:10]}). Avant le match, le verdict était : « {' '.join(pred['lines'])} ». Il est faux.\n"
         "Cherche sur des sites fiables (" + ", ".join(config.TRUSTED_DOMAINS) + ") UN fait vérifiable du match "
         "qui explique ce résultat : expulsion, penalty, blessure en cours de match, but refusé par la VAR, "
         "erreur d'un gardien, but dans les dernières minutes. Pas d'opinion (jamais « l'arbitre a été nul »), "
         "rien sur les paris. Réponds UNIQUEMENT en JSON : {\"trouve\": true|false, \"titre\": \"2 ou 3 mots en "
         "MAJUSCULES\", \"texte\": \"le fait en MAJUSCULES, 34 caractères max\", \"phrase\": \"le fait en une "
         "phrase orale de 8 à 16 mots\", \"source\": \"domaine du site\"}. Si tu ne trouves pas de fait sûr, "
         "trouve=false.")
    try:
        if writer._use_openrouter():
            text, _ = writer._openrouter([{"role": "user", "content": q}], 1500, web=True)
        else:
            client = writer._client()
            resp = client.messages.create(model=config.CLAUDE_MODEL, max_tokens=1500, messages=[
                {"role": "user", "content": q}], tools=[{"type": "web_search_20260318", "name": "web_search",
                                                         "max_uses": 3, "allowed_domains": config.TRUSTED_DOMAINS}])
            text = writer._text(resp)
        j = writer._json_from(text)
    except Exception as e:
        print(f"[bilan] recherche de la raison impossible : {e}")
        return None
    return check_web_reason(j)


def check_web_reason(j: dict) -> dict | None:
    if not isinstance(j, dict) or not j.get("trouve"):
        return None
    src = _norm(str(j.get("source") or "")).replace("https://", "").replace("http://", "").split("/")[0]
    src = src[4:] if src.startswith("www.") else src
    if not any(src == d or src.endswith("." + d) for d in config.TRUSTED_DOMAINS):
        return None
    titre, texte, phrase = (str(j.get(k) or "").strip() for k in ("titre", "texte", "phrase"))
    if not (titre and texte and phrase) or len(texte) > 40 or len(titre) > 22 or len(phrase) > 140:
        return None
    if guard.find_banned(" ".join((titre, texte, phrase))) or re.search(r"arbitr\w*.{0,25}\b(nul|mauvais|honte|scandal\w*|vol\w*|catastroph\w*|incompetent\w*)",
                                                                  _norm(" ".join((titre, texte, phrase)))):
        return None
    return {"title": titre.upper(), "text": texte.upper(), "voice": phrase, "source": src}


# ---------------------------------------------------------------- 3. le compteur cumulé
def load_history() -> dict:
    if HIST.exists():
        try:
            return json.loads(HIST.read_text())
        except ValueError:
            pass
    return {"entrees": []}


def save_history(h: dict) -> None:
    HIST.parent.mkdir(parents=True, exist_ok=True)
    HIST.write_text(json.dumps(h, ensure_ascii=False, indent=1))


def record_verdict(h: dict, entry: dict) -> dict:
    """Ajoute un verdict jugé (une seule fois par match). Les verdicts ratés comptent autant que les autres."""
    if not any(e["match_id"] == entry["match_id"] for e in h["entrees"]):
        h["entrees"].append(entry)
        h["entrees"].sort(key=lambda e: e["date"])
    return h


def counter(h: dict) -> dict:
    es = [e for e in h["entrees"] if e.get("etat") in ("valide", "rate")]
    n = sum(e["etat"] == "valide" for e in es)
    since = min((e["date"] for e in es), default=None)
    return {"n": n, "total": len(es), "since": since}


MOIS_LONG = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
             "novembre", "décembre"]


def since_label(iso: str | None, long: bool = True) -> str:
    """« 22 décembre » (voix, légendes) ou « 22 déc. » (vidéo)."""
    if not iso:
        return ""
    d = dt.date.fromisoformat(iso)
    return f"{d.day}{'er' if d.day == 1 else ''} {(MOIS_LONG if long else MOIS)[d.month - 1]}"


# ---------------------------------------------------------------- 4. les analyses à juger
def safe_link(url: str | None) -> str | None:
    if not url or not isinstance(url, str):
        return None
    try:
        u = urlparse(url)
    except ValueError:
        return None
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not any(host == d or host.endswith("." + d) for d in LIENS_OK):
        return None
    return url


def links_of(rec: dict) -> dict:
    return {p["platform"]: safe_link(p.get("url")) for p in rec.get("posts") or []
            if p.get("state") == "PUBLISHED" and safe_link(p.get("url"))}


# Un match dure environ 1 h 55 (mi-temps et arrêts de jeu compris). Le bilan est tenté 30 min après
# cette fin estimée ; si aucune source ne donne encore le score final, nouvel essai au passage suivant.
APRES_COUP_ENVOI = dt.timedelta(hours=2, minutes=25)


def pending(records: list[dict], h: dict, now: dt.datetime, max_days: int = 4,
            min_after: dt.timedelta = APRES_COUP_ENVOI) -> list[dict]:
    """Analyses Match vraiment publiées, dont le match est sans doute fini, pas encore traitées."""
    # Déjà traité = vidéo Bilan publiée, ou match annulé. Un verdict jugé dont la vidéo n'est pas encore
    # partie (panne, mode test) est repris le lendemain, avec le même jugement.
    done = {e["match_id"] for e in h["entrees"] if e.get("video") in ("publiee", "abandon")}
    out = []
    for r in records:
        if r.get("format") != "Match" or str(r.get("key", "")).startswith("test:"):
            continue
        if not any(p.get("state") in ("PUBLISHED", "QUEUE", "INBOX") for p in r.get("posts") or []):
            continue  # l'analyse n'a été vue nulle part : rien à juger
        for mm in r.get("matches") or []:
            ko = dt.datetime.fromisoformat(mm["utc"])
            if ko.tzinfo is None:
                ko = ko.replace(tzinfo=dt.timezone.utc)
            if mm["id"] in done or now - ko < min_after or now - ko > dt.timedelta(days=max_days):
                continue
            out.append({"record": r, "match": mm})
    return out


# ---------------------------------------------------------------- 5. textes, légendes, props
def verdict_phrase(pred: dict) -> str:
    h, a = _team_name(pred["home"]), _team_name(pred["away"])
    return {"home": f"{h} gagne", "away": f"{a} gagne", "draw": "match nul",
            "home_or_draw": f"{h} ne perd pas", "away_or_draw": f"{a} ne perd pas"}[pred["outcome"]]


def voice_segments(b: dict) -> list[tuple[str, str]]:
    h, a = _team_name(b["home"]), _team_name(b["away"])
    sc = b["score"]
    segs = [("rappel", f"{b['quand_voix']}, on t'avait dit : {verdict_phrase(b['pred'])}."),
            ("score", f"Score final : {h} {sc['home']}, {a} {sc['away']}."),
            ("stamp", "Validé !" if b["ok"] else "Raté.")]
    if b.get("why"):
        segs.append(("why", b["why"]["voice"]))
    c = b["counter"]
    segs.append(("counter", f"Le Flair Foot, c'est {c['n']} sur {c['total']} depuis le {since_label(c['since'])}."))
    segs.append(("cta", "Toutes nos analyses : lien en bio."))
    return segs


def voice_text(b: dict) -> str:
    return " ".join(t for _, t in voice_segments(b))


_PONCT = re.compile(r"^[:;!?»«…]+$")


def _tokens(text: str) -> list[str]:
    """Mots du texte lu, la ponctuation isolée (« : ») collée au mot d'avant, comme dans les sous-titres."""
    out: list[str] = []
    for w in text.split():
        if _PONCT.match(w) and out:
            out[-1] += w
        else:
            out.append(w)
    return out


def merge_words(words: list) -> list:
    """Même règle pour le minutage de la voix : pas de « : » seul à l'écran."""
    out: list = []
    for w in words:
        if _PONCT.match(str(w[2])) and out:
            out[-1] = [out[-1][0], w[1], f"{out[-1][2]}{w[2]}"]
        else:
            out.append(list(w))
    return out


def scorer_lines(res: dict) -> list[dict]:
    out = []
    for f in res.get("facts") or []:
        if f["kind"] in ("but", "penalty", "csc", "rouge", "penalty_rate"):
            name = _last(f["player"]).upper() or "?"
            tag = {"penalty": " (PEN.)", "csc": " (CSC)", "penalty_rate": " (PEN. RATÉ)"}.get(f["kind"], "")
            out.append({"side": f["side"], "kind": f["kind"], "t": f"{_min_fr(f['minute']).upper()}  {name}{tag}"})
    return out[:8]


def build(rec: dict, pred: dict, res: dict, h: dict, today: dt.date) -> dict:
    """Assemble tout ce qu'il faut pour une vidéo Bilan (sans encore la juger dans l'historique)."""
    ok = judge(pred["outcome"], res["score"])
    why = None
    if not ok:
        why = fact_reason(pred, res) or web_reason(pred, res)
    else:
        why = highlight(pred, res)
    off = dt.timedelta(hours=config.TIMEZONES[0][1])
    local = (dt.datetime.fromisoformat(res["match"]["utc"]) + off).date()
    try:  # jour où l'analyse a été publiée (le matin du match, d'habitude)
        pub = (dt.datetime.fromisoformat(rec["created"]) + off).date()
    except (KeyError, TypeError, ValueError):
        pub = local
    ecart = (today - pub).days
    quand = "ce matin" if ecart <= 0 else "hier" if ecart == 1 else f"le {since_label(pub.isoformat())}"
    entry = {"match_id": res["match"]["id"], "date": local.isoformat(), "match": f"{res['match']['home']['short']} – "
             f"{res['match']['away']['short']}", "verdict": verdict_phrase(pred), "outcome": pred["outcome"],
             "score": f"{res['score']['home']}-{res['score']['away']}", "etat": "valide" if ok else "rate",
             "source": res["source"], "analyse": rec.get("id"), "raison": (why or {}).get("text") if not ok else None}
    h2 = record_verdict(json.loads(json.dumps(h)), entry)
    return {"ok": ok, "why": why, "pred": pred, "score": res["score"], "res": res, "home": res["match"]["home"],
            "away": res["match"]["away"], "quand_voix": quand.capitalize(), "quand": quand, "entry": entry,
            "jour_match": f"{local.day} {MOIS[local.month - 1]}",
            "counter": counter(h2), "history": h2, "links": links_of(rec), "record": rec}


def bilan_props(b: dict, words: list, voice_file: str) -> dict:
    segs = voice_segments(b)
    words = merge_words(words)
    idx, n = {}, 0
    for k, t in segs:
        idx[k] = n
        n += len(_tokens(t))
    if len(words) != n:
        ratio = len(words) / max(1, n)
        idx = {k: min(len(words) - 1, int(v * ratio)) for k, v in idx.items()}
    T = lambda k: round(words[min(len(words) - 1, idx[k])][0] + P.OFFSET, 2)
    b1, b2 = P.badge(b["home"]), P.badge(b["away"])
    c = b["counter"]
    m = b["res"]["match"]
    lines = []
    for i, t in enumerate(b["pred"]["lines"][:3]):
        lines.append({"t": t, "color": C_OR if i == 1 else None, "small": i == 2})
    total = round(max(words[-1][1] + P.OFFSET + 1.0, T("cta") + 2.6) + P.END, 2)
    return {
        "handle": config.HANDLE, "league": P.league_label(m), "when": f"LE BILAN • MATCH DU {b['jour_match'].upper()}",
        "voice": voice_file, "voiceOffset": P.OFFSET, "total": total, "glow": P.glow(b1, b2), "words": words,
        "badges": [b1, b2], "recall": f"{b['quand'].upper()}, ON T'AVAIT DIT", "verdictLines": lines,
        "score": b["score"], "events": scorer_lines(b["res"]), "ok": b["ok"],
        "why": {"title": b["why"]["title"], "text": b["why"]["text"]} if b.get("why") else None,
        "counter": {"n": c["n"], "total": c["total"], "since": f"DEPUIS LE {since_label(c['since'], long=False).upper()}"},
        "ctas": [{"t": "TOUTES NOS ANALYSES : LIEN EN BIO"}, {"t": "L'ANALYSE D'AVANT-MATCH EST SUR LE PROFIL", "light": True}],
        "t": {"score": T("score") - 0.1, "stamp": T("stamp") - 0.05,
              "why": (T("why") - 0.1) if b.get("why") else None, "counter": T("counter") - 0.1, "cta": T("cta")},
    }


def bilan_captions(b: dict) -> dict:
    from .captions import _tag
    h, a = b["home"]["short"], b["away"]["short"]
    sc, c = b["score"], b["counter"]
    res_line = f"{h} {sc['home']}-{sc['away']} {a}"
    verdict = verdict_phrase(b["pred"])
    mark = "VALIDÉ ✅" if b["ok"] else "RATÉ ❌"
    why = ""
    if b.get("why"):
        why = b["why"]["voice"].strip()
    compteur = f"Le Flair Foot : {c['n']} sur {c['total']} depuis le {since_label(c['since'])}."
    tags = " ".join(dict.fromkeys(["#football", "#foot", "#bilan", "#analysefoot", "#" + _tag(h), "#" + _tag(a)]))
    links = b.get("links") or {}
    yt, fb = links.get("youtube"), links.get("facebook")
    head = f"{res_line} : {mark}\nOn avait dit : {verdict}."
    body = "\n".join(x for x in (why, compteur) if x)
    return {
        "tiktok": f"{head}\n{body}\nL'analyse d'avant-match est sur le profil 👆\n{tags}",
        "youtube_title": f"{res_line} : notre verdict est {'validé ✅' if b['ok'] else 'raté ❌'} #shorts"[:100],
        "youtube_description": (f"{head}\n{body}\n\n" + (f"L'analyse d'avant-match : {yt}\n\n" if yt else
                                "L'analyse d'avant-match est sur la chaîne.\n\n")
                                + "Le Flair Foot publie le bilan de chaque analyse, validée ou ratée.\n\n"
                                + f"{tags} #shorts"),
        "instagram": f"{head}\n{body}\nL'analyse d'avant-match est sur notre profil.\n\n{tags}",
        "facebook": (f"⚽ {head}\n{body}\n" + (f"L'analyse d'avant-match : {fb or yt}\n" if (fb or yt) else
                     "L'analyse d'avant-match est sur notre page.\n") + tags),
    }
