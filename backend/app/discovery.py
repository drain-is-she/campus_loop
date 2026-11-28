"""Local, privacy-preserving campus search helpers."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

STOP_WORDS = {"a", "an", "the", "for", "to", "my", "i", "me", "find", "show", "need", "please", "some", "on", "near"}
GROUPS = {
    "servo": {"servo", "servomotor", "sg90", "mg996r", "pwm"},
    "arduino": {"arduino", "microcontroller", "uno"},
    "calculator": {"calculator", "calculators", "calc", "casio"},
    "earbuds": {"earbuds", "earphones", "headphones", "buds"},
    "charger": {"charger", "adapter", "adaptor", "powerbank"},
    "textbook": {"textbook", "book", "books"},
    "laptop": {"laptop", "notebook"},
    "coat": {"coat", "labcoat", "apron"},
    "automata": {"automata", "dfa", "nfa", "finite", "fsm"},
}
RELATED = {
    "servo": ["Arduino Uno", "ESP32", "motor driver", "jumper wires", "PWM controller", "breadboard", "stepper motor"],
    "arduino": ["servo motor", "breadboard", "jumper wires", "ESP32", "sensors"],
    "calculator": ["Casio calculator", "exam essentials", "stationery"],
    "automata": ["DFA minimization", "regular expressions", "pumping lemma", "Turing machines"],
    "charger": ["USB-C adapter", "power bank", "HDMI adapter"],
    "coat": ["lab manual", "safety goggles", "laboratory equipment"],
}

def terms(value: str) -> list[str]:
    return [term for term in re.findall(r"[a-z0-9]+", value.lower()) if term not in STOP_WORDS]


def canonical(term: str) -> str:
    for key, variants in GROUPS.items():
        if term in variants or max(SequenceMatcher(None, term, v).ratio() for v in variants) >= .84:
            return key
    return term


def relevance(query: str, content: str) -> float:
    requested = [canonical(term) for term in terms(query)]
    if not requested:
        return 0
    haystack = [canonical(term) for term in terms(content)]
    if not haystack:
        return 0
    scores = []
    for term in requested:
        best = max(
            (1.0 if term == candidate else SequenceMatcher(None, term, candidate).ratio() * .75)
            for candidate in haystack
        )
        scores.append(best if best >= .60 else 0)
    coverage = sum(scores) / len(requested)
    phrase = .20 if query.lower().strip() in content.lower() else 0
    return round(min(1, coverage + phrase), 3)


def classify_intent(query: str) -> str:
    found = set(terms(query))
    if found & {"lost", "misplaced", "missing"}:
        return "lost"
    if found & {"found", "discovered"}:
        return "found"
    if found & {"paper", "pyq", "exam", "question", "semester", "lecture", "study", "course", "dfa", "automata"}:
        return "academics"
    if found & {"borrow", "lend", "rent", "request"}:
        return "borrow"
    return "general"


def related_terms(query: str) -> list[str]:
    keys = {canonical(term) for term in terms(query)}
    suggestions = [item for key in keys for item in RELATED.get(key, [])]
    return list(dict.fromkeys(suggestions))[:8]
