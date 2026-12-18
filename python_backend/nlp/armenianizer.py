"""Contextual Armenianization Subsystem for BarBar.

Implements FR-028 - FR-032:
- Detects foreign/transliterated loanwords from the DB-backed dictionary (fallback)
- Protects brand names, proper names, and user-defined special terms
- Applies contextual glossary lookup with morphological inflection
- Produces ArmenianizationSpan metadata records supporting one-click revert
"""

import re
import uuid
from typing import List, Dict, Any, Optional, Set
from .morphology import split_stem_suffix, iter_stem_suffix_candidates, inflect_armenian_lemma


class ContextualArmenianizer:
    def __init__(
        self,
        glossary: Optional[Dict[str, Dict[str, Any]]] = None,
        special_terms: Optional[Set[str]] = None,
        protected_terms: Optional[Set[str]] = None,
        enabled: bool = True,
    ):
        raw_glossary = glossary or {}
        self.glossary: Dict[str, Dict[str, Any]] = {
            k.lower().strip(): v for k, v in raw_glossary.items() if k and k.strip()
        }
        raw_special = special_terms if special_terms is not None else protected_terms
        self.special_terms: Set[str] = {
            t.lower().strip() for t in (raw_special or set()) if t and t.strip()
        }
        self.protected_terms = self.special_terms
        self.enabled = enabled

    def add_glossary_term(
        self,
        foreign_stem: str,
        armenian_lemma: str,
        category: str = "custom",
        confidence: float = 0.95,
    ):
        self.glossary[foreign_stem.lower().strip()] = {
            "lemma": armenian_lemma.strip(),
            "category": category,
            "confidence": confidence,
        }

    def add_special_term(self, term: str):
        self.special_terms.add(term.lower().strip())

    def add_protected_term(self, term: str):
        self.add_special_term(term)

    def remove_special_term(self, term: str):
        self.special_terms.discard(term.lower().strip())

    def remove_protected_term(self, term: str):
        self.remove_special_term(term)

    def is_special(self, token: str) -> bool:
        clean = re.sub(r"[^\w\.-]", "", token).lower()
        stem, _, _ = split_stem_suffix(clean)
        return stem.lower() in self.special_terms or clean in self.special_terms

    def is_protected(self, token: str) -> bool:
        return self.is_special(token)

    def process_text(self, text: str) -> Dict[str, Any]:
        """Processes raw text and applies dictionary-based contextual Armenianization.
        Returns:
            {
                "raw_text": str,
                "display_text": str,
                "replacements": List[Dict[str, Any]]
            }
        """
        if not self.enabled or not text.strip():
            return {
                "raw_text": text,
                "display_text": text,
                "replacements": [],
            }

        tokens_matches = list(re.finditer(r"(\S+)", text))
        replacements = []
        result_chars = list(text)
        offset_shift = 0

        for match in tokens_matches:
            original_token = match.group(0)
            raw_start = match.start()
            raw_end = match.end()

            punct_match = re.search(r"([,\.։\?!;]+)$", original_token)
            trailing_punct = ""
            core_token = original_token
            if punct_match:
                trailing_punct = punct_match.group(1)
                core_token = original_token[:punct_match.start()]

            if not core_token or self.is_protected(core_token):
                continue

            lower_core = re.sub(r"[^\w\.-]", "", core_token).lower()
            entry = None
            stem = core_token
            matched_suffix = ""

            if lower_core in self.glossary:
                entry = self.glossary[lower_core]
            else:
                for cand_stem, cand_suffix, _ in iter_stem_suffix_candidates(core_token):
                    lookup_key = re.sub(r"[^\w\.-]", "", cand_stem).lower()
                    if lookup_key in self.glossary:
                        entry = self.glossary[lookup_key]
                        stem = cand_stem
                        matched_suffix = cand_suffix
                        break

            if entry:
                lemma = entry["lemma"]
                confidence = entry.get("confidence", 0.9)
                replacement = inflect_armenian_lemma(lemma, matched_suffix)
                final_replacement = replacement + trailing_punct

                span_id = f"span-{uuid.uuid4().hex[:8]}"
                replacements.append({
                    "spanId": span_id,
                    "originalToken": original_token,
                    "replacedWith": final_replacement,
                    "lemma": lemma,
                    "stem": stem,
                    "suffix": matched_suffix,
                    "startIndex": raw_start + offset_shift,
                    "endIndex": raw_start + offset_shift + len(final_replacement),
                    "confidence": confidence,
                    "category": entry.get("category", "general"),
                    "state": "applied",
                })

                curr_start = raw_start + offset_shift
                curr_end = raw_end + offset_shift
                result_chars[curr_start:curr_end] = list(final_replacement)
                offset_shift += len(final_replacement) - len(original_token)

        display_text = "".join(result_chars)

        return {
            "raw_text": text,
            "display_text": display_text,
            "replacements": replacements,
        }
