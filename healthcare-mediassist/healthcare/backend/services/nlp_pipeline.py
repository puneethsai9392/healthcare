"""
NLP Pipeline orchestrator for the Healthcare NLP Assistant.

Combines intent classification, NER extraction, and response generation
into a single end-to-end processing pipeline with timing and error
handling.
"""

import logging
import time

from models.intent_classifier import IntentClassifier
from models.ner_extractor import NERExtractor
from models.response_generator import ResponseGenerator
from utils.helpers import sanitize_input, calculate_confidence_label

logger = logging.getLogger(__name__)


class NLPPipeline:
    """End-to-end NLP processing pipeline for healthcare queries.

    Orchestrates the three core NLP components and provides convenience
    methods for chat processing and medical record analysis.
    """

    def __init__(self):
        """Initialise all NLP sub-components.

        Logs timing information so operators can track startup cost.
        """
        logger.info("Initialising NLP Pipeline …")
        start = time.time()

        self.intent_classifier = IntentClassifier()
        self.ner_extractor = NERExtractor()
        self.response_generator = ResponseGenerator()

        elapsed = round(time.time() - start, 2)
        logger.info("NLP Pipeline ready in %.2f s.", elapsed)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def process(self, text: str) -> dict:
        """Run the full NLP pipeline on a user query.

        Steps:
            1. Sanitize input
            2. Classify intent
            3. Extract named entities
            4. Generate response

        Args:
            text: Raw user input string.

        Returns:
            Comprehensive result dict with keys:
                ``intent``, ``confidence``, ``confidence_label``,
                ``entities``, ``response``, ``suggestions``,
                ``disclaimer``, ``emergency``, ``processing_time_ms``,
                ``all_intent_scores``, ``method``.
        """
        pipeline_start = time.time()

        try:
            clean_text = sanitize_input(text)
        except ValueError as exc:
            return self._error_result(str(exc), time.time() - pipeline_start)

        try:
            # --- Step 1: Intent classification ---
            intent_result = self.intent_classifier.classify(clean_text)

            # --- Step 2: Entity extraction ---
            entities = self.ner_extractor.extract_entities(clean_text)

            # --- Step 3: Response generation ---
            response_result = self.response_generator.generate(
                intent=intent_result["intent"],
                entities=entities,
                confidence=intent_result["confidence"],
                original_query=clean_text,
            )

            elapsed_ms = round((time.time() - pipeline_start) * 1000, 2)

            return {
                "intent": intent_result["intent"],
                "confidence": intent_result["confidence"],
                "confidence_label": calculate_confidence_label(
                    intent_result["confidence"]
                ),
                "entities": entities,
                "response": response_result["response"],
                "suggestions": response_result["suggestions"],
                "disclaimer": response_result["disclaimer"],
                "emergency": response_result["emergency"],
                "processing_time_ms": elapsed_ms,
                "all_intent_scores": intent_result.get("all_scores", {}),
                "method": intent_result.get("method", "unknown"),
            }

        except Exception as exc:
            logger.exception("Pipeline processing error")
            return self._error_result(str(exc), time.time() - pipeline_start)

    def analyze_record(self, text: str, record_type: str = "clinical_note") -> dict:
        """Analyse a medical record with heavier NER extraction.

        Args:
            text: Medical record text.
            record_type: One of ``'clinical_note'``, ``'lab_report'``,
                ``'prescription'``.

        Returns:
            Dict with ``entities``, ``summary``, ``record_type``,
            ``word_count``, ``processing_time_ms``.
        """
        pipeline_start = time.time()

        try:
            clean_text = sanitize_input(text)
        except ValueError as exc:
            return {
                "error": str(exc),
                "entities": [],
                "summary": "",
                "record_type": record_type,
                "processing_time_ms": round(
                    (time.time() - pipeline_start) * 1000, 2
                ),
            }

        try:
            entities = self.ner_extractor.extract_entities(clean_text)

            # Build a simple extractive summary
            summary_parts: list[str] = []
            entity_groups: dict[str, list[str]] = {}
            for ent in entities:
                entity_groups.setdefault(ent["label"], []).append(ent["text"])

            if entity_groups.get("SYMPTOM"):
                summary_parts.append(
                    f"Symptoms identified: {', '.join(set(entity_groups['SYMPTOM']))}"
                )
            if entity_groups.get("MEDICATION"):
                summary_parts.append(
                    f"Medications mentioned: {', '.join(set(entity_groups['MEDICATION']))}"
                )
            if entity_groups.get("DIAGNOSIS"):
                summary_parts.append(
                    f"Diagnoses found: {', '.join(set(entity_groups['DIAGNOSIS']))}"
                )
            if entity_groups.get("BODY_PART"):
                summary_parts.append(
                    f"Body parts referenced: {', '.join(set(entity_groups['BODY_PART']))}"
                )
            if entity_groups.get("DOSAGE"):
                summary_parts.append(
                    f"Dosage information: {', '.join(set(entity_groups['DOSAGE']))}"
                )

            summary = ". ".join(summary_parts) if summary_parts else (
                "No significant medical entities were identified in this record."
            )

            elapsed_ms = round((time.time() - pipeline_start) * 1000, 2)

            return {
                "entities": entities,
                "summary": summary,
                "record_type": record_type,
                "word_count": len(clean_text.split()),
                "entity_count": len(entities),
                "entity_breakdown": {
                    label: len(items)
                    for label, items in entity_groups.items()
                },
                "processing_time_ms": elapsed_ms,
            }

        except Exception as exc:
            logger.exception("Record analysis error")
            return {
                "error": str(exc),
                "entities": [],
                "summary": "",
                "record_type": record_type,
                "processing_time_ms": round(
                    (time.time() - pipeline_start) * 1000, 2
                ),
            }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _error_result(message: str, elapsed: float) -> dict:
        """Build a standardised error result dict."""
        return {
            "intent": "general_health",
            "confidence": 0.0,
            "confidence_label": "low",
            "entities": [],
            "response": (
                "I'm sorry, I encountered an issue processing your request. "
                "Please try rephrasing your question."
            ),
            "suggestions": [
                "Try rephrasing your question",
                "Provide more details about your concern",
                "Ask about a specific health topic",
            ],
            "disclaimer": (
                "This information is for educational purposes only and is not "
                "a substitute for professional medical advice."
            ),
            "emergency": False,
            "processing_time_ms": round(elapsed * 1000, 2),
            "all_intent_scores": {},
            "method": "error",
            "error": message,
        }
