"""Unit tests for BarBar ASR & Armenian NLP pipeline.

Verifies:
- FR-028, FR-029: Contextual Armenianization (LLM-first + DB dictionary fallback)
- FR-030: Special terms stay unmodified
- FR-033, FR-034: Armenian punctuation and sentence capitalization
- AC-004: WER / CER quantitative calculation
"""

import json
import os
import sys
import unittest
from unittest.mock import patch

# Ensure python_backend is in sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from engine.seamless_m4t import SeamlessM4TSpeechEngine, DEFAULT_SEAMLESS_MODEL_ID
from nlp.armenianizer import ContextualArmenianizer
from nlp.llm_postprocessor import LLMPostProcessor
from nlp.punctuation import ArmenianPunctuationEngine
from evaluation.metrics import evaluate_transcription


def _load_migration_dictionary():
    migration_path = os.path.abspath(
        os.path.join(backend_dir, "..", "src", "lib", "db", "migrations", "001_expanded_dictionary.json")
    )
    with open(migration_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    glossary = {
        item["foreignStem"].lower(): {
            "lemma": item["armenianLemma"],
            "category": item.get("category", "general"),
            "confidence": item.get("confidence", 0.95),
        }
        for item in data["glossary"]
    }
    special = {item["term"].lower() for item in data["specialTerms"]}
    return glossary, special


class TestBarBarPipeline(unittest.TestCase):
    def setUp(self):
        glossary, special = _load_migration_dictionary()
        self.armenianizer = ContextualArmenianizer(glossary=glossary, special_terms=special)
        self.punctuation = ArmenianPunctuationEngine()

    def test_armenianization_latin_and_transliterated(self):
        text = "վաղը պետք է գնամ meeting-ի, հետո ուղարկեմ report-ը և ստուգեմ սերվերը"
        result = self.armenianizer.process_text(text)
        disp = result["display_text"]
        self.assertIn("հանդիպման", disp)
        self.assertIn("հաշվետվությունը", disp)
        self.assertIn("սպասարկիչը", disp)

    def test_special_terms_unmodified(self):
        text = "Ես օգտագործում եմ Google, Python և Docker համակարգերը"
        result = self.armenianizer.process_text(text)
        disp = result["display_text"]
        self.assertIn("Google", disp)
        self.assertIn("Python", disp)
        self.assertIn("Docker", disp)

    def test_llm_armenianization_and_fallback(self):
        llm = LLMPostProcessor(api_key="test-key")
        mock_json = json.dumps({
            "text": "Վաղը պետք է գնամ հանդիպման, հետո ուղարկեմ հաշվետվությունը։",
            "replacements": [
                {"original": "meeting-ի", "replaced": "հանդիպման", "lemma": "հանդիպում"},
                {"original": "report-ը", "replaced": "հաշվետվությունը", "lemma": "հաշվետվություն"},
            ],
        }, ensure_ascii=False)

        with patch.object(llm, "_call_gemini", return_value=mock_json):
            res = llm.process_text_with_armenianization("վաղը պետք է գնամ meeting-ի, հետո ուղարկեմ report-ը")
            self.assertIsNotNone(res)
            final_text, spans = res
            self.assertIn("հանդիպման", final_text)
            self.assertEqual(len(spans), 2)

        # Fallback when LLM fails -> returns None
        with patch.object(llm, "_call_gemini", side_effect=RuntimeError("API down")):
            res_fail = llm.process_text_with_armenianization("վաղը գնամ meeting-ի")
            self.assertIsNone(res_fail)

    def test_armenian_punctuation(self):
        text = "բարև ձեզ. ինչպե՞ս եք."
        formatted = self.punctuation.format_text(text, ends_sentence=True)
        self.assertTrue(formatted.startswith("Բարև"))
        self.assertTrue(formatted.endswith("։"))

    def test_wer_cer_metrics(self):
        ref = "բարև ձեզ հարգելի գործընկերներ"
        hyp = "բարև ձեզ հարգելի ընկերներ"
        res = evaluate_transcription(ref, hyp)
        self.assertGreater(res["wer"], 0.0)
        self.assertLess(res["wer"], 1.0)
        self.assertIn("cer", res)

    def test_seamless_m4t_engine_default_model(self):
        engine = SeamlessM4TSpeechEngine()
        self.assertEqual(engine.model_id, DEFAULT_SEAMLESS_MODEL_ID)
        self.assertEqual(DEFAULT_SEAMLESS_MODEL_ID, "facebook/seamless-m4t-v2-large")


if __name__ == "__main__":
    unittest.main()
