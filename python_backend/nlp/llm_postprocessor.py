"""LLM Post-Processor for Contextual Armenianization, Punctuation & Final Review.

Uses Google Gemini (default) to:
1. Translate foreign and transliterated loanwords into natural, grammatically
   inflected Standard Eastern Armenian while preserving special/brand terms.
2. Apply accurate Armenian punctuation (։, ՝, ՛, ՜, ՞, «», commas, capitalization).
3. Perform a final sentence-level review to fix minor ASR artifacts.
"""

import os
import json
import uuid
import logging
from typing import Any, Dict, Iterable, List, Optional, Tuple
import requests

logger = logging.getLogger("barbar.llm")


class LLMPostProcessor:
    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
    ):
        self.provider = (provider or os.environ.get("LLM_PROVIDER") or "gemini").strip().lower()
        self.model = (model or os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash").strip()
        self.api_key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
        try:
            self.timeout_seconds = float(
                timeout_seconds
                if timeout_seconds is not None
                else os.environ.get("LLM_TIMEOUT_SECONDS", "15")
            )
        except ValueError:
            self.timeout_seconds = 15.0

    def is_configured(self) -> bool:
        if self.provider == "gemini":
            return bool(self.api_key)
        return False

    def _build_prompt(
        self,
        apply_punctuation: bool,
        apply_armenianization: bool = False,
        special_terms: Optional[Iterable[str]] = None,
        glossary: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> str:
        tasks: List[str] = []
        idx = 1

        if apply_armenianization:
            special_list = sorted({t.strip() for t in (special_terms or []) if t and t.strip()})
            special_note = (
                f" ՉԹԱՐԳՄԱՆԵԼ և անփոփոխ թողնել հետևյալ հատուկ տերմիններն ու բրենդները՝ {', '.join(special_list)}։"
                if special_list
                else ""
            )
            glossary_hints = ""
            if glossary:
                sample_pairs = [
                    f"{k}→{v['lemma']}"
                    for k, v in list(glossary.items())[:40]
                    if isinstance(v, dict) and v.get("lemma")
                ]
                if sample_pairs:
                    glossary_hints = (
                        f" Նախընտրելի թարգմանություններ (երբ տեղին է)՝ {', '.join(sample_pairs)}։"
                    )
            tasks.append(
                f"{idx}. Հայերենացում․ գտիր օտար փոխառությունները (թե՛ լատինատառ, օր․՝ meeting-ի, report-ը, "
                "թե՛ հայատառ տառադարձված, օր․՝ միթինգի, ռեպորտը, սերվեր, դեդլայն, բրաուզեր, ֆիդբեք) և "
                "փոխարինիր դրանք բնական, գրական արևելահայերեն համարժեքներով՝ պահպանելով ճիշտ հոլովն ու վերջավորությունը "
                "(օր․՝ meeting-ի → հանդիպման, սերվերը → սպասարկիչը)։"
                f"{special_note}{glossary_hints}"
            )
            idx += 1

        if apply_punctuation:
            tasks.append(
                f"{idx}. Կետադրություն․ տեղադրիր ճիշտ հայերեն կետադրական նշանները (վերջակետ «։», բութ «՝», "
                "հարցական «՞», բացականչական «՜», շեշտ «՛», ստորակետ «,», չակերտներ ««»») "
                "և ուղղիր նախադասության սկզբի մեծատառերը։"
            )
        else:
            tasks.append(f"{idx}. Մի ավելացրու և մի փոխիր կետադրական նշանները։")
        idx += 1

        tasks.append(
            f"{idx}. Վերջնական ստուգում․ ուղղիր միայն ակնհայտ ձայնային ճանաչման (ASR) վրիպակները կամ "
            "ուղղագրական սխալները՝ առանց փոխելու իմաստը կամ ավելացնելու նոր բովանդակություն։"
        )

        return (
            "Դու հայերեն խոսքի սղագրման (ASR) և հայերենացման փորձագետ խմբագիր ես։\n"
            "Քո խնդիրներն են՝\n"
            + "\n".join(tasks)
        )

    def _call_gemini(self, prompt_text: str, response_mime_type: Optional[str] = None) -> Optional[str]:
        if not self.api_key:
            return None

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        generation_config: Dict[str, Any] = {"temperature": 0.1}
        if response_mime_type:
            generation_config["responseMimeType"] = response_mime_type

        payload = {
            "contents": [{"parts": [{"text": prompt_text}]}],
            "generationConfig": generation_config,
        }
        response = requests.post(url, json=payload, timeout=self.timeout_seconds)
        response.raise_for_status()
        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            return None
        parts = (candidates[0].get("content") or {}).get("parts") or []
        if not parts:
            return None
        return (parts[0].get("text") or "").strip()

    @staticmethod
    def _strip_code_fences(text: str) -> str:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if len(lines) >= 3:
                cleaned = "\n".join(lines[1:-1]).strip()
        return cleaned

    @staticmethod
    def _build_span_records(
        raw_replacements: Any, final_text: str
    ) -> List[Dict[str, Any]]:
        if not isinstance(raw_replacements, list):
            return []
        spans: List[Dict[str, Any]] = []
        search_from = 0
        for item in raw_replacements:
            if not isinstance(item, dict):
                continue
            orig = str(item.get("original") or "").strip()
            repl = str(item.get("replaced") or "").strip()
            lemma = str(item.get("lemma") or repl).strip()
            if not orig or not repl or orig == repl:
                continue
            pos = final_text.find(repl, search_from)
            if pos == -1:
                pos = final_text.find(repl)
            if pos != -1:
                search_from = pos + len(repl)
            spans.append({
                "spanId": f"span-{uuid.uuid4().hex[:8]}",
                "originalToken": orig,
                "replacedWith": repl,
                "lemma": lemma,
                "stem": orig,
                "suffix": "",
                "startIndex": max(pos, 0),
                "endIndex": max(pos, 0) + len(repl),
                "confidence": 0.95,
                "category": "llm",
                "state": "applied",
            })
        return spans

    def process_text_with_armenianization(
        self,
        text: str,
        apply_punctuation: bool = True,
        special_terms: Optional[Iterable[str]] = None,
        glossary: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
        """Runs LLM Armenianization + punctuation on a single segment.
        Returns (final_text, replacements) on success, or None if unavailable/failed
        so caller can fall back to the DB dictionary.
        """
        if not text or not text.strip():
            return text, []
        if not self.is_configured():
            return None

        system_prompt = self._build_prompt(
            apply_punctuation=apply_punctuation,
            apply_armenianization=True,
            special_terms=special_terms,
            glossary=glossary,
        )
        prompt = (
            f"{system_prompt}\n\n"
            "Վերադարձրու ՄԻԱՅՆ JSON օբյեկտ հետևյալ ձևաչափով՝\n"
            '{"text": "խմբագրված հայերեն տեքստը", "replacements": [{"original": "բնօրինակ բառը", "replaced": "հայերեն տարբերակը", "lemma": "ուղիղ ձևը"}]}\n\n'
            f"Մուտքային տեքստ՝\n{text.strip()}"
        )

        try:
            raw_output = self._call_gemini(prompt, response_mime_type="application/json")
            if not raw_output:
                return None
            parsed = json.loads(self._strip_code_fences(raw_output))
            if isinstance(parsed, dict) and isinstance(parsed.get("text"), str) and parsed["text"].strip():
                final_text = parsed["text"].strip()
                spans = self._build_span_records(parsed.get("replacements"), final_text)
                return final_text, spans
        except Exception as exc:
            logger.warning(f"LLM process_text_with_armenianization failed (falling back to dictionary): {exc}")

        return None

    def process_segments_with_armenianization(
        self,
        texts: List[str],
        apply_punctuation: bool = True,
        special_terms: Optional[Iterable[str]] = None,
        glossary: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Optional[List[Tuple[str, List[Dict[str, Any]]]]]:
        """Batch-processes segments with LLM Armenianization + punctuation.
        Returns list of (final_text, replacements) or None if failed/unconfigured.
        """
        if not texts:
            return []
        if len(texts) == 1:
            single = self.process_text_with_armenianization(
                texts[0],
                apply_punctuation=apply_punctuation,
                special_terms=special_terms,
                glossary=glossary,
            )
            return [single] if single is not None else None
        if not self.is_configured():
            return None

        system_prompt = self._build_prompt(
            apply_punctuation=apply_punctuation,
            apply_armenianization=True,
            special_terms=special_terms,
            glossary=glossary,
        )
        prompt = (
            f"{system_prompt}\n\n"
            "Քեզ տրվում է սղագրված նախադասությունների JSON զանգված։ "
            "Վերադարձրու ՄԻԱՅՆ նույն երկարությամբ JSON զանգված, որտեղ ամեն էլեմենտ ունի՝\n"
            '{"text": "խմբագրված հայերեն տեքստը", "replacements": [{"original": "բնօրինակ բառը", "replaced": "հայերեն տարբերակը", "lemma": "ուղիղ ձևը"}]}\n\n'
            f"{json.dumps(texts, ensure_ascii=False)}"
        )

        try:
            raw_output = self._call_gemini(prompt, response_mime_type="application/json")
            if not raw_output:
                return None
            parsed = json.loads(self._strip_code_fences(raw_output))
            if isinstance(parsed, list) and len(parsed) == len(texts):
                results: List[Tuple[str, List[Dict[str, Any]]]] = []
                for item, orig in zip(parsed, texts):
                    if isinstance(item, dict) and isinstance(item.get("text"), str) and item["text"].strip():
                        final_text = item["text"].strip()
                        spans = self._build_span_records(item.get("replacements"), final_text)
                        results.append((final_text, spans))
                    else:
                        return None
                return results
            logger.warning("LLM Armenianization batch output mismatch; falling back to dictionary.")
        except Exception as exc:
            logger.warning(f"LLM process_segments_with_armenianization failed (falling back to dictionary): {exc}")

        return None

    def review_text(self, text: str, apply_punctuation: bool = True) -> str:
        """Runs LLM punctuation & final sentence review on a single text segment."""
        if not text or not text.strip():
            return text
        if not self.is_configured():
            logger.debug("LLM post-processor skipped: API key is not configured.")
            return text

        system_prompt = self._build_prompt(apply_punctuation=apply_punctuation, apply_armenianization=False)
        full_prompt = (
            f"{system_prompt}\n"
            "Վերադարձրու ՄԻԱՅՆ խմբագրված տեքստը՝ առանց մեկնաբանությունների կամ markdown նշագրման։\n\n"
            f"Մուտքային տեքստ՝\n{text.strip()}"
        )

        try:
            reviewed = self._call_gemini(full_prompt)
            if reviewed:
                return self._strip_code_fences(reviewed)
        except Exception as exc:
            logger.warning(f"LLM review_text failed (falling back to original): {exc}")

        return text

    def review_segments(self, texts: List[str], apply_punctuation: bool = True) -> List[str]:
        """Reviews a list of segment texts in a single batched Gemini call."""
        if not texts:
            return texts
        if len(texts) == 1:
            return [self.review_text(texts[0], apply_punctuation=apply_punctuation)]
        if not self.is_configured():
            logger.debug("LLM post-processor skipped: API key is not configured.")
            return texts

        system_prompt = self._build_prompt(apply_punctuation=apply_punctuation, apply_armenianization=False)
        batch_prompt = (
            f"{system_prompt}\n\n"
            "Քեզ տրվում է սղագրված նախադասությունների JSON զանգված։ "
            "Վերադարձրու ՄԻԱՅՆ նույն երկարությամբ JSON զանգված՝ խմբագրված տարբերակներով։\n\n"
            f"{json.dumps(texts, ensure_ascii=False)}"
        )

        try:
            raw_output = self._call_gemini(batch_prompt)
            if not raw_output:
                return texts

            parsed = json.loads(self._strip_code_fences(raw_output))
            if isinstance(parsed, list) and len(parsed) == len(texts):
                return [
                    str(item).strip() if str(item).strip() else orig
                    for item, orig in zip(parsed, texts)
                ]
            logger.warning("LLM batch output length/type mismatch; falling back to per-segment text.")
        except Exception as exc:
            logger.warning(f"LLM review_segments failed (falling back to original): {exc}")

        return texts
