"""Semantic visual cues: what to show, when, synchronised with the words that trigger it.

Every cue is anchored to the exact word(s) of the transcript that express the idea, so the
animation appears at the moment it is said. Values shown on screen (amounts, years, places)
are copied from the transcript, never invented.

Rule-based detectors (FR + EN) always run; if Claude is available it additionally proposes
concept illustrations, which are validated against the words before use.
"""
from __future__ import annotations

import logging
import re
import unicodedata

from . import llm

log = logging.getLogger("studio.cues")


def _n(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip(" ,.;:!?«»\"'()…")


# ------------------------------------------------------------------ gazetteer (name -> ISO2)
COUNTRIES = {
    "rdc": "cd", "congo": "cd", "republique democratique du congo": "cd", "kinshasa": "cd", "lubumbashi": "cd",
    "goma": "cd", "kisangani": "cd", "matadi": "cd", "brazzaville": "cg", "france": "fr", "paris": "fr",
    "belgique": "be", "belgium": "be", "bruxelles": "be", "brussels": "be", "senegal": "sn", "dakar": "sn",
    "cote d'ivoire": "ci", "abidjan": "ci", "cameroun": "cm", "cameroon": "cm", "douala": "cm", "nigeria": "ng",
    "lagos": "ng", "ghana": "gh", "accra": "gh", "kenya": "ke", "nairobi": "ke", "afrique du sud": "za",
    "south africa": "za", "johannesburg": "za", "maroc": "ma", "morocco": "ma", "casablanca": "ma", "algerie": "dz",
    "tunisie": "tn", "egypte": "eg", "egypt": "eg", "ethiopie": "et", "rwanda": "rw", "kigali": "rw",
    "burundi": "bi", "ouganda": "ug", "uganda": "ug", "tanzanie": "tz", "tanzania": "tz", "angola": "ao",
    "zambie": "zm", "zambia": "zm", "gabon": "ga", "mali": "ml", "benin": "bj", "togo": "tg", "guinee": "gn",
    "madagascar": "mg", "chine": "cn", "china": "cn", "japon": "jp", "japan": "jp", "inde": "in", "india": "in",
    "dubai": "ae", "emirats": "ae", "qatar": "qa", "arabie saoudite": "sa", "turquie": "tr", "turkey": "tr",
    "etats-unis": "us", "etats unis": "us", "usa": "us", "amerique": "us", "united states": "us", "america": "us",
    "new york": "us", "canada": "ca", "montreal": "ca", "quebec": "ca", "toronto": "ca", "bresil": "br",
    "brazil": "br", "mexique": "mx", "mexico": "mx", "allemagne": "de", "germany": "de", "berlin": "de",
    "royaume-uni": "gb", "angleterre": "gb", "england": "gb", "uk": "gb", "londres": "gb", "london": "gb",
    "espagne": "es", "spain": "es", "italie": "it", "italy": "it", "suisse": "ch", "switzerland": "ch",
    "geneve": "ch", "portugal": "pt", "pays-bas": "nl", "netherlands": "nl", "russie": "ru", "russia": "ru",
    "ukraine": "ua", "israel": "il", "liban": "lb", "haiti": "ht", "australie": "au", "australia": "au",
    "coree": "kr", "korea": "kr", "singapour": "sg", "singapore": "sg", "luxembourg": "lu", "suede": "se",
}
COUNTRY_NAMES_FR = {
    "cd": "RD Congo", "cg": "Congo", "fr": "France", "be": "Belgique", "sn": "Sénégal", "ci": "Côte d'Ivoire",
    "cm": "Cameroun", "ng": "Nigeria", "gh": "Ghana", "ke": "Kenya", "za": "Afrique du Sud", "ma": "Maroc",
    "dz": "Algérie", "tn": "Tunisie", "eg": "Égypte", "et": "Éthiopie", "rw": "Rwanda", "bi": "Burundi",
    "ug": "Ouganda", "tz": "Tanzanie", "ao": "Angola", "zm": "Zambie", "ga": "Gabon", "ml": "Mali", "bj": "Bénin",
    "tg": "Togo", "gn": "Guinée", "mg": "Madagascar", "cn": "Chine", "jp": "Japon", "in": "Inde",
    "ae": "Émirats arabes unis", "qa": "Qatar", "sa": "Arabie saoudite", "tr": "Turquie", "us": "États-Unis",
    "ca": "Canada", "br": "Brésil", "mx": "Mexique", "de": "Allemagne", "gb": "Royaume-Uni", "es": "Espagne",
    "it": "Italie", "ch": "Suisse", "pt": "Portugal", "nl": "Pays-Bas", "ru": "Russie", "ua": "Ukraine",
    "il": "Israël", "lb": "Liban", "ht": "Haïti", "au": "Australie", "kr": "Corée du Sud", "sg": "Singapour",
    "lu": "Luxembourg", "se": "Suède",
}

CURRENCY = {"dollar": "$", "dollars": "$", "$": "$", "usd": "$", "euro": "€", "euros": "€", "€": "€",
            "franc": "FC", "francs": "FC", "fc": "FC", "cfa": "FCFA", "livres": "£", "pounds": "£", "£": "£"}
MULT = {"mille": 1e3, "k": 1e3, "thousand": 1e3, "million": 1e6, "millions": 1e6, "milliard": 1e9,
        "milliards": 1e9, "billion": 1e9, "billions": 1e9}
UNITS = {"ans": "ans", "annees": "années", "mois": "mois", "jours": "jours", "personnes": "personnes",
         "clients": "clients", "employes": "employés", "salaries": "salariés", "abonnes": "abonnés",
         "followers": "abonnés", "pays": "pays", "boutiques": "boutiques", "magasins": "magasins",
         "years": "ans", "people": "personnes", "customers": "clients", "employees": "employés", "km": "km",
         "kilos": "kg", "tonnes": "tonnes", "heures": "heures", "hours": "heures", "fois": "fois"}

CONCEPTS = [  # (icon, regex on normalised word, label colour role)
    ("warning", r"^(probleme|problemes|difficile|difficultes?|crise|echec|echoue|dettes?|faillite|danger|risque|"
                r"problem|crisis|failure|failed|debt|risk|obstacle)s?$", "bad"),
    ("chart_up", r"^(croissance|augmente|augmenter|double|triple|grandi|explose|progresse|hausse|growth|grow|"
                 r"grew|doubled|increase)$", "good"),
    ("chart_down", r"^(baisse|chute|perdu|perte|pertes|recule|diminue|decline|dropped|lost|loss)$", "bad"),
    ("building", r"^(entreprise|societe|startup|business|usine|boutique|magasin|company|factory|shop)s?$", "neutral"),
    ("people", r"^(equipe|employes|salaries|clients|communaute|team|employees|customers|community)$", "neutral"),
    ("phone", r"^(telephone|smartphone|application|appli|internet|digital|numerique|app|online)$", "neutral"),
    ("graduation", r"^(ecole|universite|diplome|etudes|etudiant|formation|school|university|degree)s?$", "neutral"),
    ("idea", r"^(idee|idees|solution|innovation|astuce|conseil|secret|idea|tip|advice)s?$", "good"),
    ("clock", r"^(temps|patience|retard|attendre|heures|time|waiting|deadline)$", "neutral"),
    ("heart", r"^(passion|amour|famille|coeur|reve|love|family|dream)s?$", "good"),
    ("rocket", r"^(lance|lancer|demarre|demarrer|lancement|launch|launched|started)$", "good"),
    ("money", r"^(argent|financement|investissement|investisseurs?|capital|salaire|benefice|profit|money|"
              r"funding|investment|investors?)s?$", "good"),
]


def _num(tok: str):
    t = tok.replace(" ", "").replace(" ", "")
    t = t.strip(" ,;:!?«»\"()")
    if t.endswith("."):
        t = t[:-1]
    m = re.fullmatch(r"([$€£])?(\d{1,3}(?:[ .,]\d{3})+|\d+(?:[.,]\d+)?)([kK]|%|[$€£])?", t)
    if not m:
        return None
    raw = m.group(2)
    if re.fullmatch(r"\d{1,3}([ .,]\d{3})+", raw):
        val = float(re.sub(r"[ .,]", "", raw))
    else:
        val = float(raw.replace(",", "."))
    return val, m.group(1), m.group(3)


def rule_cues(words: list[dict]) -> list[dict]:
    cues = []
    n = len(words)
    i = 0
    while i < n:
        w = words[i]
        nw = _n(w["w"])
        parsed = _num(w["w"])
        if parsed:
            val, pre, suf = parsed
            j = i
            # "500 000" split across tokens
            while j + 1 < n and re.fullmatch(r"\d{3}", _n(words[j + 1]["w"])) and val < 1000 and val == int(val):
                val = val * 1000 + float(_n(words[j + 1]["w"]))
                j += 1
            nxt = [_n(words[k]["w"]) for k in range(j + 1, min(n, j + 4))]
            mult, unit, cur = 1, None, None
            k = 0
            if nxt and nxt[0] in MULT:
                mult = MULT[nxt[0]]
                k = 1
            if len(nxt) > k and nxt[k] in ("de", "d", "of") and len(nxt) > k + 1:
                k += 1
            if suf == "%" or (len(nxt) > k and nxt[k] in ("%", "pour", "percent", "pourcent")):
                cues.append(_cue("percent", i, j + (1 if suf != "%" else 0), value=val, label=f"{_fmt(val)} %",
                                 prio=0.8))
                i = j + 1
                continue
            if pre in ("$", "€", "£") or suf in ("$", "€", "£"):
                cur = pre or suf
            elif len(nxt) > k and nxt[k] in CURRENCY:
                cur = CURRENCY[nxt[k]]
                k += 1
            elif len(nxt) > k and nxt[k] in UNITS:
                unit = UNITS[nxt[k]]
                k += 1
            total = val * mult
            end_i = min(n - 1, j + k)
            if cur:
                cues.append(_cue("money", i, end_i, value=total, currency=cur, label=_money(total, cur), prio=1.0))
            elif 1900 <= val <= 2099 and mult == 1 and not unit and val == int(val):
                cues.append(_cue("year", i, j, value=int(val), label=str(int(val)), prio=0.85))
            elif unit and total >= 2:
                cues.append(_cue("number", i, end_i, value=total, unit=unit, label=f"{_fmt(total)} {unit}", prio=0.7))
            elif mult > 1:
                cues.append(_cue("number", i, end_i, value=total, unit="", label=_fmt(total), prio=0.65))
            i = end_i + 1
            continue
        # countries / cities (1-4 word names)
        hit = None
        for L in (4, 3, 2, 1):
            if i + L <= n:
                phrase = _n(" ".join(x["w"] for x in words[i:i + L]))
                phrase = phrase.replace("’", "'")
                if phrase in COUNTRIES:
                    hit = (L, COUNTRIES[phrase], " ".join(x["w"] for x in words[i:i + L]).strip(" ,.;:!?"))
                    break
        if hit:
            L, iso, said = hit
            cues.append(_cue("place", i, i + L - 1, iso=iso, label=said[:1].upper() + said[1:],
                             country=COUNTRY_NAMES_FR.get(iso, said), prio=0.9))
            i += L
            continue
        for icon, rx, tone in CONCEPTS:
            if re.match(rx, nw):
                cues.append(_cue("concept", i, i, icon=icon, tone=tone, label=w["w"].strip(" ,.;:!?«»\"").upper(),
                                 prio=0.45 if icon not in ("warning", "chart_up", "chart_down") else 0.55))
                break
        i += 1
    return cues


def _cue(kind, w0, w1, prio=0.5, **kw):
    return {"type": kind, "w0": w0, "w1": w1, "prio": prio, **kw}


def _fmt(v: float) -> str:
    if v >= 1e9:
        return f"{v / 1e9:g} Md"
    if v >= 1e6:
        return f"{v / 1e6:g} M"
    if v == int(v):
        return f"{int(v):,}".replace(",", " ")
    return f"{v:g}".replace(".", ",")


def _money(v: float, cur: str) -> str:
    s = _fmt(v)
    return f"{cur}{s}" if cur in ("$", "£") else f"{s} {cur}"


# ------------------------------------------------------------------ LLM concept cues (optional)
LLM_CUE_SYSTEM = """Tu es motion designer. On te donne les mots numérotés (W<id>) d'un extrait de podcast. \
Propose des illustrations qui racontent visuellement ce que dit la personne, ancrées sur le mot exact où l'idée \
est exprimée. Une illustration doit avoir une fonction narrative (jamais décorative). Utilise uniquement les icônes \
disponibles. Le label doit être composé de mots présents dans l'extrait (1 à 4 mots), sans rien inventer. \
Au maximum une illustration toutes les 4 secondes."""
ICONS = ["warning", "chart_up", "chart_down", "building", "people", "phone", "graduation", "idea", "clock", "heart",
         "rocket", "money", "check", "cross", "person", "globe"]
LLM_CUE_SCHEMA = {"type": "object", "properties": {"cues": {"type": "array", "items": {"type": "object", "properties": {
    "w0": {"type": "integer"}, "w1": {"type": "integer"}, "icon": {"type": "string", "enum": ICONS},
    "label": {"type": "string"}, "tone": {"type": "string", "enum": ["good", "bad", "neutral"]},
    "why": {"type": "string"}}, "required": ["w0", "w1", "icon", "label"]}}}, "required": ["cues"]}


def llm_cues(words: list[dict], instructions: str = "") -> list[dict]:
    text = " ".join(f"W{k}:{w['w']}" for k, w in enumerate(words))
    out = llm.call_tool(LLM_CUE_SYSTEM, text + (f"\n\nInstructions: {instructions}" if instructions else ""),
                        "submit_cues", LLM_CUE_SCHEMA, 3000)
    vocab = {_n(w["w"]) for w in words}
    cues = []
    for c in out.get("cues", []):
        w0, w1 = int(c["w0"]), int(c["w1"])
        if not (0 <= w0 <= w1 < len(words)):
            continue
        lab = [_n(x) for x in c["label"].split()]
        if not lab or any(x and x not in vocab for x in lab):  # label must be made of spoken words
            continue
        cues.append(_cue("concept", w0, w1, icon=c["icon"], tone=c.get("tone", "neutral"),
                         label=c["label"].upper(), prio=0.6, why=c.get("why", "")))
    return cues


# ------------------------------------------------------------------ scheduling
def schedule(cues: list[dict], words: list[dict], clip_start: float, density: str = "medium",
             first_free: float = 2.5) -> list[dict]:
    """Pick non-overlapping cues by priority, time them on the words (clip-relative seconds)."""
    gap = {"low": 7.0, "medium": 4.5, "high": 3.0}.get(density, 4.5)
    for c in cues:
        c["t0"] = max(0.0, words[c["w0"]]["s"] - clip_start - 0.08)
        hold = {"money": 3.0, "number": 2.6, "percent": 2.8, "year": 2.8, "place": 3.2}.get(c["type"], 2.2)
        c["t1"] = max(words[c["w1"]]["e"] - clip_start + 0.6, c["t0"] + hold)
    chosen, seen = [], set()
    for c in sorted(cues, key=lambda c: (-c["prio"], c["t0"])):
        key = (c["type"], c.get("iso") or c.get("icon") or c.get("label"))
        if key in seen:  # same country / same concept twice in one short: show it once
            continue
        if c["t0"] < first_free:  # the opening is reserved for the hook/question card
            continue
        if any(not (c["t1"] + gap * 0.4 <= o["t0"] or o["t1"] + gap * 0.4 <= c["t0"]) for o in chosen):
            continue
        if any(abs(c["t0"] - o["t0"]) < gap for o in chosen):
            continue
        chosen.append(c)
        seen.add(key)
    return sorted(chosen, key=lambda c: c["t0"])


def plan_cues(words: list[dict], clip_start: float, density: str, instructions: str = "") -> list[dict]:
    cues = rule_cues(words)
    if llm.available():
        try:
            cues += llm_cues(words, instructions)
        except Exception as e:
            log.warning("LLM cue planning failed: %s", e)
    return schedule(cues, words, clip_start, density)


def anchor_extra(extra: list[dict], words: list[dict]) -> list[dict]:
    """Directed cues: {"said": "<exact spoken phrase>", "icon"|"type", "label", "tone", "occurrence"}.
    Anchored on the phrase in the transcript; refused if the phrase or the label words are not spoken."""
    norm = [_n(w["w"]) for w in words]
    vocab = set(norm)
    out = []
    for e in extra:
        ph = [_n(x) for x in str(e.get("said", "")).split() if _n(x)]
        if not ph:
            continue
        hits = [k for k in range(len(norm) - len(ph) + 1) if norm[k:k + len(ph)] == ph]
        occ = int(e.get("occurrence", 1)) - 1
        if not hits or occ >= len(hits):
            log.warning("directed cue phrase not found: %s", e.get("said"))
            continue
        w0 = hits[occ]
        w1 = w0 + len(ph) - 1
        label = str(e.get("label") or " ".join(words[i]["w"] for i in range(w0, w1 + 1))).strip(" ,.;:!?")
        if any(_n(x) and _n(x) not in vocab for x in label.split()):
            log.warning("directed cue label uses unspoken words, refused: %s", label)
            continue
        kind = e.get("type", "concept")
        cue = _cue(kind, w0, w1, prio=float(e.get("prio", 0.95)), icon=e.get("icon", "idea"),
                   tone=e.get("tone", "neutral"), label=label.upper(), why=e.get("why", "dirigée"))
        if kind != "concept":  # numbers/places must come from the rule parser for exact values
            parsed = [c for c in rule_cues(words[w0:w1 + 1])]
            if not parsed:
                continue
            cue = {**parsed[0], "w0": parsed[0]["w0"] + w0, "w1": parsed[0]["w1"] + w0, "prio": cue["prio"]}
        out.append(cue)
    return out
