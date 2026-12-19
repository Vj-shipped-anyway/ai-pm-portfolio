"""WI-SCOPE-1: deterministic policy applicability.

A governing passage states a rule for a scope: a product, a population, an event, a channel, a severity. A question
that names a different value of one of those scope dimensions is outside the rule, even when the wording is close
("part-time" against a full-time rule, "refinance" against an origination rule). Applicability metadata lives in
data/scope.json, next to the corpus, as a policy owner would maintain it. No model is involved.

Rule (strict): a passage does not apply when the question names any value of a constrained dimension that is not one
of the passage's own values. Terms are whole phrases; overlapping matches resolve to the longest term first, so
"after the initial filing" is read as continuing activity, not as the word "initial".
"""

from __future__ import annotations

import json
import re
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "scope.json"


def _norm(text: str) -> str:
    t = text.lower().replace("’", "'")
    t = re.sub(r"[-/_]", " ", t)
    t = re.sub(r"[^a-z0-9' ]+", " ", t)
    return " " + re.sub(r"\s+", " ", t).strip() + " "


class ScopeIndex:
    def __init__(self, raw: dict):
        self.version = raw.get("scope_version", "unknown")
        self.vocabulary = raw["vocabulary"]
        self.passages = raw["passages"]
        self._terms = {}
        for dim, values in self.vocabulary.items():
            pairs = [(_norm(t).strip(), v) for v, ts in values.items() for t in ts]
            # Longest first, so a longer phrase claims its words before a shorter one can.
            self._terms[dim] = sorted(set(pairs), key=lambda p: -len(p[0]))

    @classmethod
    def load(cls, path: Path | str = DEFAULT_PATH) -> "ScopeIndex":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def mentions(self, question: str, dimension: str) -> list:
        """Values of `dimension` that the question names, as (value, term) pairs, longest match first."""
        text = _norm(question)
        found = []
        for term, value in self._terms[dimension]:
            needle = " " + term + " "
            while needle in text:
                found.append((value, term))
                text = text.replace(needle, " " + "#" * len(term) + " ", 1)
        return found

    def check(self, question: str, passage_id: str) -> dict:
        """{'applies': bool, 'conflicts': [...]} for one passage. Passages without metadata apply (no claim)."""
        constraints = self.passages.get(passage_id)
        if constraints is None:
            return {"applies": True, "conflicts": [], "metadata": False}
        conflicts = []
        for c in constraints:
            for value, term in self.mentions(question, c["dimension"]):
                if value not in c["applies"]:
                    conflicts.append({"dimension": c["dimension"], "question_names": value, "term": term,
                                      "passage_applies_to": c["applies"]})
        return {"applies": not conflicts, "conflicts": conflicts, "metadata": True}
