"""
Response Generator for the Healthcare NLP Assistant.

Selects and populates response templates based on the classified intent
and extracted entities, adding emergency warnings and medical disclaimers
as appropriate.
"""

import json
import logging
import os
import random

logger = logging.getLogger(__name__)


class ResponseGenerator:
    """Template-based response generator for healthcare intents.

    Loads response templates from ``responses.json`` and fills in entity
    placeholders at generation time.
    """

    def __init__(self):
        """Load response templates from the data directory."""
        from config import Config

        responses_path = os.path.join(Config.DATA_DIR, "responses.json")
        try:
            with open(responses_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
                self.responses = data.get("responses", {})
        except FileNotFoundError:
            logger.warning("responses.json not found at %s", responses_path)
            self.responses = {}

        # Also load medical entities for richer placeholder filling
        entities_path = os.path.join(Config.DATA_DIR, "medical_entities.json")
        try:
            with open(entities_path, "r", encoding="utf-8") as fh:
                self.medical_entities = json.load(fh)
        except FileNotFoundError:
            self.medical_entities = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(
        self,
        intent: str,
        entities: list[dict],
        confidence: float,
        original_query: str,
    ) -> dict:
        """Generate a response for the given intent and entities.

        Args:
            intent: Classified intent key (e.g. ``'symptom_inquiry'``).
            entities: List of extracted entity dicts.
            confidence: Classification confidence score.
            original_query: The user's original query text.

        Returns:
            Dictionary with keys:
                ``response`` (str): The generated text,
                ``suggestions`` (list[str]): Follow-up questions,
                ``disclaimer`` (str): Medical disclaimer,
                ``emergency`` (bool): Whether this is an emergency.
        """
        is_emergency = intent == "emergency_assessment"
        intent_data = self.responses.get(intent, self.responses.get("general_health", {}))

        # --- Select and fill template ---
        templates = intent_data.get("templates", [])
        if templates:
            template = random.choice(templates)
            response_text = self._fill_template(template, intent, entities)
        else:
            response_text = (
                "Thank you for your question. I'm here to help with "
                "healthcare-related inquiries. Could you provide more details?"
            )

        # --- Emergency warning ---
        if is_emergency:
            emergency_warning = intent_data.get(
                "emergency_warning",
                "⚠️ If this is a medical emergency, please call 911 immediately.",
            )
            response_text = f"{emergency_warning}\n\n{response_text}"

        # --- Low confidence addendum ---
        if confidence < 0.4:
            response_text += (
                "\n\nI'm not fully certain I understood your question correctly. "
                "Could you rephrase or provide more details?"
            )

        # --- Follow-up suggestions ---
        follow_ups = intent_data.get("follow_up_questions", [])
        suggestions = follow_ups[:3] if follow_ups else [
            "Can you tell me more about your concern?",
            "Would you like more detailed information?",
            "Is there anything else I can help with?",
        ]

        # --- Disclaimer ---
        disclaimer = intent_data.get(
            "disclaimer",
            "This information is for educational purposes only and is not a "
            "substitute for professional medical advice.",
        )

        return {
            "response": response_text,
            "suggestions": suggestions,
            "disclaimer": disclaimer,
            "emergency": is_emergency,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _fill_template(
        self, template: str, intent: str, entities: list[dict]
    ) -> str:
        """Replace placeholders in *template* with extracted entity values.

        Supported placeholders:
            {symptoms}, {medication}, {drug_class}, {common_uses},
            {side_effects}, {diagnosis}, {description},
            {related_symptoms}, {lab_test}.
        """
        # Group entities by label
        grouped: dict[str, list[str]] = {}
        for ent in entities:
            grouped.setdefault(ent["label"], []).append(ent["text"])

        symptom_texts = ", ".join(grouped.get("SYMPTOM", [])) or "the symptoms you described"
        medication_texts = ", ".join(grouped.get("MEDICATION", []))
        diagnosis_texts = ", ".join(grouped.get("DIAGNOSIS", []))

        # Look up enrichment data for the first found medication / diagnosis
        drug_class = ""
        common_uses = ""
        side_effects = ""
        description = ""
        related_symptoms = ""

        if medication_texts:
            first_med = grouped["MEDICATION"][0].lower()
            med_info = self.medical_entities.get("medications", {}).get(first_med, {})
            drug_class = med_info.get("drug_class", "its drug class")
            common_uses = ", ".join(med_info.get("common_uses", ["various conditions"]))
            side_effects = ", ".join(med_info.get("common_side_effects", ["consult your doctor"]))

        if diagnosis_texts:
            first_diag = grouped["DIAGNOSIS"][0].lower()
            diag_info = self.medical_entities.get("diagnoses", {}).get(first_diag, {})
            description = diag_info.get("description", "a medical condition")
            related_symptoms = ", ".join(
                diag_info.get("related_symptoms", ["various symptoms"])
            )

        replacements = {
            "{symptoms}": symptom_texts,
            "{medication}": medication_texts or "the medication",
            "{drug_class}": drug_class or "its drug class",
            "{common_uses}": common_uses or "various conditions",
            "{side_effects}": side_effects or "possible side effects (consult your doctor)",
            "{diagnosis}": diagnosis_texts or "the condition",
            "{description}": description or "a medical condition",
            "{related_symptoms}": related_symptoms or "various symptoms",
            "{lab_test}": diagnosis_texts or "the lab test",
        }

        result = template
        for placeholder, value in replacements.items():
            result = result.replace(placeholder, value)
        return result
