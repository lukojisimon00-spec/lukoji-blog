"""Find question -> answer exchanges and select the three most compelling ones.

Hard rules enforced in code (whatever the LLM says):
  * a Short starts at the beginning of a journalist question block;
  * it ends at the end of a complete sentence of the answer;
  * text is taken verbatim from the transcript, nothing is generated;
  * the three extracts do not overlap and respect the duration limits.
"""
from __future__ import annotations

import logging
import re
import unicodedata

from . import config, llm
from .utils import fmt_ts

log = logging.getLogger("studio.selection")


# --------------------------------------------------------------------------- candidates
def build_candidates(sentences: list[dict], journalist) -> list[dict]:
    cands = []
    n = len(sentences)
    i = 0
    while i < n:
        s = sentences[i]
        if s["spk"] != journalist or not s["is_question"]:
            i += 1
            continue
        # extend the question block forward over consecutive journalist sentences
        q_end = i
        while q_end + 1 < n and sentences[q_end + 1]["spk"] == journalist:
            q_end += 1
        # and backward over the lead-in of the same journalist turn (max 3 sentences / 20 s)
        q_start = i
        while (q_start - 1 >= 0 and sentences[q_start - 1]["spk"] == journalist and i - q_start < 3
               and s["e"] - sentences[q_start - 1]["s"] < 20):
            q_start -= 1
        # the block must actually end with (or contain) a question
        if not any(sentences[k]["is_question"] for k in range(q_start, q_end + 1)):
            i = q_end + 1
            continue
        # answer: following sentences until the next real journalist question
        a_start = q_end + 1
        if a_start >= n:
            break
        a_end = a_start
        k = a_start
        while k < n:
            sk = sentences[k]
            if sk["spk"] == journalist:
                if sk["is_question"] or (sk["e"] - sk["s"]) > 2.5:
                    break
            else:
                a_end = k
            k += 1
        if sentences[a_start]["spk"] == journalist:
            i = q_end + 1
            continue
        q_dur = sentences[q_end]["e"] - sentences[q_start]["s"]
        a_dur = sentences[a_end]["e"] - sentences[a_start]["s"]
        if a_dur >= 6 and q_dur <= 30:
            cands.append({"q_start": q_start, "q_end": q_end, "a_start": a_start, "a_end": a_end})
        i = q_end + 1
    for c in cands:
        c["end_sentence"] = default_end(sentences, c)
        c["start"] = sentences[c["q_start"]]["s"]
        c["end"] = sentences[c["end_sentence"]]["e"]
    cands = [c for c in cands if c["end"] - c["start"] >= config.MIN_SHORT_SEC * 0.75]
    for idx, c in enumerate(cands):
        c["id"] = idx
    return cands


def valid_ends(sentences, c) -> list[int]:
    """Sentence ids where the answer may end (complete sentence, within duration limits)."""
    out = []
    for k in range(c["a_start"], c["a_end"] + 1):
        sk = sentences[k]
        dur = sk["e"] - sentences[c["q_start"]]["s"]
        if dur > config.MAX_SHORT_SEC:
            break
        if re.search(r"[.!?…]$", sk["text"].strip()) or k == c["a_end"]:
            out.append(k)
    return out


def default_end(sentences, c) -> int:
    ends = valid_ends(sentences, c)
    if not ends:  # very long first answer sentence: keep it whole even if long
        return c["a_start"]
    full = ends[-1]
    if full == c["a_end"]:
        return full
    # answer longer than allowed: closest complete sentence to the target duration
    t0 = sentences[c["q_start"]]["s"]
    return min(ends, key=lambda k: abs(sentences[k]["e"] - t0 - config.TARGET_SHORT_SEC))


# --------------------------------------------------------------------------- heuristic scoring
def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(ch for ch in t if unicodedata.category(ch) != "Mn")


LEX = {
    "curiosite": ["secret", "personne ne", "jamais dit", "verite", "surprenant", "incroyable", "pourquoi", "comment",
                  "en realite", "ce que", "le vrai", "nobody", "secret", "truth", "surprising", "actually", "why",
                  "how", "the real"],
    "revelation": ["j'ai decouvert", "j'ai compris", "je me suis rendu compte", "a ce moment", "ce jour-la", "un jour",
                   "quand j'etais", "je n'ai jamais", "i realized", "one day", "when i was", "i never", "histoire",
                   "story"],
    "opinion": ["je pense", "je crois", "pour moi", "honnetement", "franchement", "je suis convaincu", "le probleme",
                "c'est faux", "il faut arreter", "i think", "i believe", "honestly", "the problem", "i'm convinced",
                "wrong"],
    "conseil": ["il faut", "je conseille", "je recommande", "mon conseil", "la cle", "le secret", "premiere chose",
                "astuce", "erreur", "evitez", "you should", "my advice", "the key", "mistake", "avoid", "never"],
    "emotion": ["peur", "pleure", "triste", "fier", "heureux", "colere", "honte", "echec", "reve", "souffert", "dur",
                "difficile", "passion", "amour", "fear", "cried", "proud", "angry", "failure", "dream", "hard",
                "love"],
    "chiffres": [],
}
NUM_RE = re.compile(r"\d|millions?|milliards?|cent|mille|dollars?|euros?|francs?|%|pour ?cent|percent")


def heuristic_scores(text_q: str, text_a: str, dur: float) -> dict:
    a = _norm(text_a)
    q = _norm(text_q)
    words = max(1, len(a.split()))
    sc = {}
    for k, lex in LEX.items():
        hits = sum(a.count(x) for x in lex)
        sc[k] = min(1.0, hits / (2.0 + words / 120))
    sc["chiffres"] = min(1.0, len(NUM_RE.findall(a)) / 3)
    qw = len(q.split())
    sc["question"] = 1.0 if 5 <= qw <= 30 else 0.5
    if re.search(r"\b(pourquoi|comment|qu'est-ce|quel|quelle|why|how|what)\b", q):
        sc["question"] = min(1.0, sc["question"] + 0.2)
    sc["duree"] = max(0.0, 1 - abs(dur - config.TARGET_SHORT_SEC) / config.TARGET_SHORT_SEC)
    weights = {"curiosite": 1.2, "revelation": 1.3, "opinion": 1.0, "conseil": 1.1, "emotion": 1.0,
               "chiffres": 0.8, "question": 0.6, "duree": 0.7}
    sc["total"] = round(sum(sc[k] * w for k, w in weights.items()) / sum(weights.values()), 4)
    return {k: round(v, 3) for k, v in sc.items()}


def _tokens(t: str) -> set:
    return {w for w in re.findall(r"[a-z]{5,}", _norm(t))}


def describe(sentences, c, end: int | None = None) -> dict:
    end = c["end_sentence"] if end is None else end
    q = " ".join(sentences[k]["text"] for k in range(c["q_start"], c["q_end"] + 1))
    a = " ".join(sentences[k]["text"] for k in range(c["a_start"], end + 1))
    return {"question": q, "answer": a, "start": sentences[c["q_start"]]["s"], "end": sentences[end]["e"]}


def select_heuristic(sentences, cands) -> list[dict]:
    scored = []
    for c in cands:
        d = describe(sentences, c)
        c["scores"] = heuristic_scores(d["question"], d["answer"], d["end"] - d["start"])
        scored.append(c)
    scored.sort(key=lambda c: -c["scores"]["total"])
    chosen = []
    for c in scored:
        if any(_overlap(c, o) for o in chosen):
            continue
        # diversity: penalise topics sharing too much vocabulary with an already chosen one
        tok = _tokens(describe(sentences, c)["answer"])
        if any(len(tok & _tokens(describe(sentences, o)["answer"])) / max(1, len(tok)) > 0.45 for o in chosen):
            continue
        chosen.append(c)
        if len(chosen) == config.NUM_SHORTS:
            break
    topics = []
    for c in chosen:
        d = describe(sentences, c)
        best = sorted(((k, v) for k, v in c["scores"].items() if k not in ("total", "duree", "question")),
                      key=lambda kv: -kv[1])[:2]
        ans_sents = [sentences[k]["text"] for k in range(c["a_start"], c["end_sentence"] + 1)]
        topics.append({
            "candidate_id": c["id"], "s0": c["q_start"], "s1": c["end_sentence"],
            "title": _short_title(d["question"]),
            "alt_titles": [],
            "question": d["question"],
            "summary": "Extrait (mode sans IA, résumé non généré) : « " + " ".join(ans_sents[:2])[:300] + " »",
            "reason": "Score heuristique {:.2f} — points forts : {}.".format(
                c["scores"]["total"], ", ".join(f"{k} ({v:.2f})" for k, v in best)),
            "scores": c["scores"], "method": "heuristique",
        })
    return topics


def _short_title(q: str) -> str:
    q = q.strip()
    parts = re.split(r"(?<=[.!?])\s+", q)
    qs = [p for p in parts if p.endswith("?")]
    t = (qs[-1] if qs else parts[-1]).strip()
    return t if len(t) <= 80 else t[:77].rsplit(" ", 1)[0] + "…"


def _overlap(a, b) -> bool:
    return not (a["end"] <= b["start"] or b["end"] <= a["start"])


# --------------------------------------------------------------------------- LLM selection
LLM_SYSTEM = """Tu es rédacteur en chef et monteur de YouTube Shorts. On te donne la transcription horodatée \
complète d'un podcast/interview, découpée en phrases numérotées (S<id>), avec le rôle de chaque locuteur, et une \
liste de CANDIDATS (échanges question du journaliste -> réponse de l'invité) déjà détectés.

Ta mission : choisir exactement 3 candidats qui feront les Shorts les plus captivants, en jugeant TOUTE la \
conversation : curiosité suscitée, valeur de l'information, révélations ou histoires, opinions fortes, conseils \
pratiques, émotions, potentiel de discussion et de partage. Ne choisis jamais un passage parce qu'il est court ou \
facile. Les 3 sujets doivent être différents.

Règles strictes :
- Chaque Short commence au début de la question du journaliste (start_sentence = q_start du candidat).
- end_sentence doit être une des fins autorisées listées pour ce candidat ; choisis la fin qui garde la réponse \
complète, compréhensible seule et fidèle à son sens (ne coupe pas avant la chute ou la conclusion).
- Tu ne réécris ni n'inventes aucune parole. Titres et résumés sont éditoriaux : ils doivent être fidèles aux \
propos, sans sensationnalisme trompeur ni citation inventée.
- Tiens compte des instructions particulières de l'utilisateur si elles existent.
Réponds en français."""

LLM_SCHEMA = {
    "type": "object",
    "properties": {
        "selections": {
            "type": "array", "minItems": 3, "maxItems": 6,
            "description": "Les 3 meilleurs en premier, puis jusqu'à 3 alternatives classées.",
            "items": {
                "type": "object",
                "properties": {
                    "candidate_id": {"type": "integer"},
                    "end_sentence": {"type": "integer"},
                    "title": {"type": "string", "description": "Titre provisoire accrocheur et fidèle, max 70 caractères"},
                    "alt_titles": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
                    "summary": {"type": "string", "description": "Résumé fidèle de la réponse, 1 à 3 phrases"},
                    "reason": {"type": "string", "description": "Pourquoi ce passage est captivant"},
                    "hook_words": {"type": "string", "description": "2 à 5 mots-clés EXACTS tirés de la réponse, à mettre en valeur"},
                    "scores": {
                        "type": "object",
                        "properties": {k: {"type": "number"} for k in
                                       ["curiosite", "information", "revelation", "opinion", "conseil", "emotion",
                                        "partage"]},
                    },
                },
                "required": ["candidate_id", "end_sentence", "title", "summary", "reason"],
            },
        }
    },
    "required": ["selections"],
}


def select_llm(sentences, cands, roles, instructions: str = "") -> list[dict]:
    J = roles.get("journalist")
    lines = []
    for s in sentences:
        who = "JOURNALISTE" if s["spk"] == J else f"INVITÉ{'' if s['spk'] is None else '-' + str(s['spk'])}"
        lines.append(f"S{s['id']} [{fmt_ts(s['s'])}] {who}: {s['text']}")
    cand_lines = []
    for c in cands:
        ends = valid_ends(sentences, c)
        cand_lines.append(
            f"C{c['id']}: q_start=S{c['q_start']} question=S{c['q_start']}-S{c['q_end']} "
            f"réponse=S{c['a_start']}-S{c['a_end']} fins_autorisées={['S%d' % e for e in ends]} "
            f"(début {fmt_ts(sentences[c['q_start']]['s'])})")
    user = ("TRANSCRIPTION:\n" + "\n".join(lines) + "\n\nCANDIDATS:\n" + "\n".join(cand_lines) +
            (f"\n\nINSTRUCTIONS DE L'UTILISATEUR:\n{instructions}" if instructions else "") +
            f"\n\nContraintes de durée : {config.MIN_SHORT_SEC:.0f}–{config.MAX_SHORT_SEC:.0f} s, idéal ~{config.TARGET_SHORT_SEC:.0f} s.")
    out = llm.call_tool(LLM_SYSTEM, user, "submit_selection", LLM_SCHEMA)
    by_id = {c["id"]: c for c in cands}
    topics, used = [], []
    for sel in out.get("selections", []):
        c = by_id.get(int(sel.get("candidate_id", -1)))
        if not c:
            log.warning("LLM proposed unknown candidate %s", sel.get("candidate_id"))
            continue
        ends = valid_ends(sentences, c) or [c["end_sentence"]]
        end = int(sel.get("end_sentence", -1))
        if end not in ends:
            log.warning("LLM end S%s invalid for C%s, snapped", end, c["id"])
            end = min(ends, key=lambda k: abs(k - end))
        d = describe(sentences, c, end)
        probe = {"start": d["start"], "end": d["end"]}
        if any(_overlap(probe, u) for u in used):
            continue
        used.append(probe)
        topics.append({
            "candidate_id": c["id"], "s0": c["q_start"], "s1": end,
            "title": sel["title"].strip(), "alt_titles": sel.get("alt_titles", []),
            "question": d["question"], "summary": sel["summary"].strip(), "reason": sel["reason"].strip(),
            "hook_words": sel.get("hook_words", ""), "scores": sel.get("scores", {}), "method": "llm",
        })
    return topics


def select_topics(sentences, roles, instructions: str = "") -> dict:
    cands = build_candidates(sentences, roles.get("journalist"))
    if not cands:
        raise RuntimeError("Aucun échange question→réponse détecté. Vérifiez la séparation des locuteurs "
                           "ou que la vidéo contient bien des questions d'un journaliste.")
    topics, method_note = [], ""
    if llm.available():
        try:
            topics = select_llm(sentences, cands, roles, instructions)
            method_note = "Sélection éditoriale par Claude (IDs validés par le code)."
        except Exception as e:
            log.exception("LLM selection failed, falling back to heuristic")
            method_note = f"Échec de l'appel LLM ({e}); repli heuristique."
    else:
        method_note = "Pas de clé ANTHROPIC_API_KEY : sélection heuristique (mots-clés), moins fine qu'une lecture éditoriale."
    if len(topics) < config.NUM_SHORTS:
        heur = select_heuristic(sentences, cands)
        for t in heur:
            if len(topics) >= config.NUM_SHORTS:
                break
            span = {"start": sentences[t["s0"]]["s"], "end": sentences[t["s1"]]["e"]}
            if all(_overlap(span, {"start": sentences[o["s0"]]["s"], "end": sentences[o["s1"]]["e"]}) is False
                   for o in topics):
                topics.append(t)
    selected, alternates = topics[: config.NUM_SHORTS], topics[config.NUM_SHORTS:]
    for t in selected + alternates:
        t["start"] = sentences[t["s0"]]["s"]
        t["end"] = sentences[t["s1"]]["e"]
        t["duration"] = round(t["end"] - t["start"], 2)
    for c in cands:
        if "scores" not in c:
            d = describe(sentences, c)
            c["scores"] = heuristic_scores(d["question"], d["answer"], d["end"] - d["start"])
        c["question"] = describe(sentences, c)["question"]
        c["valid_ends"] = valid_ends(sentences, c) or [c["end_sentence"]]
    return {"topics": selected, "alternates": alternates, "candidates": cands, "note": method_note}
