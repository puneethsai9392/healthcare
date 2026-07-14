"""
Intent Classifier for the Healthcare NLP Assistant.

Uses HuggingFace zero-shot classification (facebook/bart-large-mnli) with
a keyword-based fallback for environments without GPU or sufficient RAM.
"""

import json
import logging
import os
import re

logger = logging.getLogger(__name__)

# Human-readable candidate labels → intent keys
LABEL_TO_INTENT = {
    "symptoms and how someone feels physically": "symptom_inquiry",
    "medication, dosage, and drug information": "medication_info",
    "booking, scheduling, or canceling appointments": "appointment_booking",
    "medical diagnosis and disease information": "diagnosis_query",
    "treatment plans, procedures, and therapies": "treatment_options",
    "medical emergency or urgent situation": "emergency_assessment",
    "laboratory test results and blood work": "lab_results",
    "health insurance, billing, and costs": "insurance_billing",
    "mental health, anxiety, depression, and therapy": "mental_health",
    "general health, nutrition, exercise, and wellness": "general_health",
}

CANDIDATE_LABELS = list(LABEL_TO_INTENT.keys())

# Keywords used by the fallback classifier when the transformer model is
# unavailable. Each intent maps to a list of regex-friendly keywords.
_KEYWORD_MAP = {
    "symptom_inquiry": [
        r"symptom", r"feel(?:ing)?", r"hurt", r"pain", r"ache",
        r"sore", r"dizzy", r"nause", r"cough", r"fever",
        r"swollen", r"itch", r"rash", r"fatigue", r"tired",
    ],
    "medication_info": [
        r"medic(?:ation|ine)", r"drug", r"pill", r"tablet", r"dose",
        r"dosage", r"side effect", r"prescri", r"pharma", r"antibiotic",
    ],
    "appointment_booking": [
        r"appointment", r"book", r"schedule", r"reschedule", r"cancel",
        r"visit", r"slot", r"telehealth", r"referral",
    ],
    "diagnosis_query": [
        r"diagnos", r"condition", r"disease", r"disorder",
        r"what is .{0,20}(disease|syndrome|condition)",
        r"prognosis", r"risk factor",
    ],
    "treatment_options": [
        r"treat(?:ment)?", r"therap", r"surgery", r"procedure",
        r"option", r"cure", r"remedy", r"physical therapy",
        r"chemotherapy", r"immunotherapy",
    ],
    "emergency_assessment": [
        r"emergency", r"911", r"heart attack", r"can't breathe",
        r"seizure", r"unconscious", r"unresponsive", r"bleeding",
        r"overdos", r"collaps", r"choking", r"stroke",
        r"severe", r"dying",
    ],
    "lab_results": [
        r"lab\b", r"blood test", r"blood work", r"result",
        r"CBC", r"A1c", r"cholesterol", r"hemoglobin",
        r"TSH", r"urinalysis", r"biopsy",
    ],
    "insurance_billing": [
        r"insurance", r"billing", r"copay", r"deductible",
        r"claim", r"coverage", r"out.of.pocket", r"premium",
        r"EOB", r"pre.?auth",
    ],
    "mental_health": [
        r"anxi(?:ety|ous)", r"depress", r"stress", r"panic",
        r"therapy", r"therapist", r"psychiatr", r"mental health",
        r"PTSD", r"trauma", r"grief", r"suicid", r"self.harm",
    ],
    "general_health": [
        r"healthy", r"wellness", r"nutrition", r"diet",
        r"exercise", r"sleep", r"BMI", r"vitamin",
        r"vaccine", r"vaccination", r"preventive", r"lifestyle",
    ],
}


class IntentClassifier:
    """Zero-shot healthcare intent classifier with keyword fallback.

    Attempts to load the HuggingFace ``zero-shot-classification`` pipeline
    using the configured model name. If loading fails (e.g. insufficient
    memory or missing dependencies) a lightweight keyword/regex matcher is
    used instead.
    """

    def __init__(self, model_name: str | None = None):
        """Initialise the classifier.

        Args:
            model_name: HuggingFace model identifier. Defaults to the value
                in ``config.py``.
        """
        from config import Config

        self.model_name = model_name or Config.MODEL_NAME
        self.confidence_threshold = Config.CONFIDENCE_THRESHOLD
        self.pipeline = None
        self._use_fallback = False

        # Load intents metadata for reference
        intents_path = os.path.join(Config.DATA_DIR, "intents.json")
        try:
            with open(intents_path, "r", encoding="utf-8") as fh:
                self.intents_data = json.load(fh)
        except FileNotFoundError:
            logger.warning("intents.json not found at %s", intents_path)
            self.intents_data = {"intents": []}

        # Try loading the transformer pipeline
        try:
            from transformers import pipeline as hf_pipeline

            logger.info("Loading zero-shot classification model: %s …", self.model_name)
            self.pipeline = hf_pipeline(
                "zero-shot-classification",
                model=self.model_name,
                device=-1,  # CPU
            )
            logger.info("Model loaded successfully.")
        except Exception as exc:
            logger.warning(
                "Failed to load HuggingFace model (%s). "
                "Falling back to keyword matching. Error: %s",
                self.model_name,
                exc,
            )
            self._use_fallback = True

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def classify(self, text: str) -> dict:
        """Classify *text* into one of 10 healthcare intents.

        Args:
            text: User input string.

        Returns:
            Dictionary with keys:
                ``intent`` (str): best-match intent key,
                ``confidence`` (float): confidence score 0–1,
                ``all_scores`` (dict[str, float]): every intent → score,
                ``method`` (str): ``'model'`` or ``'keyword_fallback'``.
        """
        if not text or not isinstance(text, str) or len(text.strip()) < 2:
            return self._empty_result()

        text = text.strip()

        if self._use_fallback or self.pipeline is None:
            return self._keyword_fallback(text)

        try:
            result = self.pipeline(text, CANDIDATE_LABELS, multi_label=False)
            all_scores: dict[str, float] = {}
            for label, score in zip(result["labels"], result["scores"]):
                intent_key = LABEL_TO_INTENT.get(label, "general_health")
                all_scores[intent_key] = round(score, 4)

            best_label = result["labels"][0]
            best_score = result["scores"][0]
            best_intent = LABEL_TO_INTENT.get(best_label, "general_health")

            # If confidence is below threshold, fall back to keyword matching
            # to see if a stronger signal exists.
            if best_score < self.confidence_threshold:
                kw_result = self._keyword_fallback(text)
                if kw_result["confidence"] > best_score:
                    return kw_result

            return {
                "intent": best_intent,
                "confidence": round(best_score, 4),
                "all_scores": all_scores,
                "method": "model",
            }
        except Exception as exc:
            logger.error("Model inference failed: %s", exc)
            return self._keyword_fallback(text)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _keyword_fallback(self, text: str) -> dict:
        """Use regex/keyword matching when the transformer model is
        unavailable or confidence is too low.

        Args:
            text: User input string.

        Returns:
            Same structure as :meth:`classify`.
        """
        text_lower = text.lower()
        scores: dict[str, float] = {}

        for intent, patterns in _KEYWORD_MAP.items():
            match_count = sum(
                1 for p in patterns if re.search(p, text_lower, re.IGNORECASE)
            )
            # Normalise to 0-1 based on how many keywords matched
            scores[intent] = round(min(match_count / max(len(patterns) * 0.3, 1), 1.0), 4)

        if not scores or max(scores.values()) == 0:
            return self._empty_result()

        best_intent = max(scores, key=scores.get)  # type: ignore[arg-type]
        return {
            "intent": best_intent,
            "confidence": scores[best_intent],
            "all_scores": scores,
            "method": "keyword_fallback",
        }

    @staticmethod
    def _empty_result() -> dict:
        """Return a safe default result for empty / invalid input."""
        default_scores = {intent: 0.0 for intent in _KEYWORD_MAP}
        default_scores["general_health"] = 0.1
        return {
            "intent": "general_health",
            "confidence": 0.1,
            "all_scores": default_scores,
            "method": "default",
        }
