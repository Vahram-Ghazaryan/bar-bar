"""LLM Post-Processor for Armenian Punctuation & Final Sentence Review.

Uses Google Gemini (default) to:
1. Apply accurate Armenian punctuation (։, ՝, ՛, ՜, ՞, «», commas, capitalization).
2. Perform a final sentence-level review to fix minor ASR artifacts while
   preserving the original meaning and strictly keeping Armenian script.
"""

import os
import json
import logging
from typing import List, Optional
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

    def _build_prompt(self, apply_punctuation: bool) -> str:
        punct_instruction = (
            "Տեղադրիր ճիշտ հայերեն կետադրական նշանները (վերջակետ ՝ «։», բութ «՝», "
            "հարցական «՞», բացականչական «՜», շեշտ «՛», ստորակետ «,», չակերտներ ««»») "
            "և ուղղիր նախադասության սկզբի մեծատառերը։"
            if apply_punctuation
            else "Մի ավելացրու կամ մի փոխիր կետադրական նշանները։"
        )
        return (
            "Դու հայերեն խոսքի սղագրման (ASR) վերջնական խմբագիր ես։\n"
            "Քո խնդիրն է՝\n"
            f"1. {punct_instruction}\n"
            "2. Կատարել նախադասության վերջնական ստուգում (review)՝ ուղղելով միայն ակնհայտ "
            "ձայնային ճանաչման վրիպակները, բառերի միացումները կամ ուղղագրական սխալները՝ "
            "առանց փոխելու իմաստը կամ ավելացնելու նոր բովանդակություն։\n"
            "3. Պահպանիր տեքստը խիստ հայատառ (բացառությամբ միջազգային բրենդների կամ հատուկ անունների, եթե դրանք արդեն կան)։\n"
            "4. Վերադարձրու ՄԻԱՅՆ խմբագրված տեքստը՝ առանց մեկնաբանությունների, բացատրությունների կամ markdown նշագրման։"
        )

    def _call_gemini(self, prompt_text: str) -> Optional[str]:
        if not self.api_key:
            return None

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt_text}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
            },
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

    def review_text(self, text: str, apply_punctuation: bool = True) -> str:
        """Runs LLM punctuation & final sentence review on a single text segment."""
        if not text or not text.strip():
            return text
        if not self.is_configured():
            logger.debug("LLM post-processor skipped: API key is not configured.")
            return text

        system_prompt = self._build_prompt(apply_punctuation)
        full_prompt = f"{system_prompt}\n\nՄուտքային տեքստ՝\n{text.strip()}"

        try:
            reviewed = self._call_gemini(full_prompt)
            if reviewed:
                # Strip accidental surrounding quotes or code fences
                if reviewed.startswith("```") and reviewed.endswith("```"):
                    reviewed = reviewed.strip("`").strip()
                return reviewed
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

        system_prompt = self._build_prompt(apply_punctuation)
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

            cleaned = raw_output.strip()
            if cleaned.startswith("```"):
                lines = cleaned.splitlines()
                if len(lines) >= 3:
                    cleaned = "\n".join(lines[1:-1]).strip()

            parsed = json.loads(cleaned)
            if isinstance(parsed, list) and len(parsed) == len(texts):
                return [
                    str(item).strip() if str(item).strip() else orig
                    for item, orig in zip(parsed, texts)
                ]
            logger.warning("LLM batch output length/type mismatch; falling back to per-segment text.")
        except Exception as exc:
            logger.warning(f"LLM review_segments failed (falling back to original): {exc}")

        return texts
