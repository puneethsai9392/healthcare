"""
Named Entity Recognition (NER) Extractor for the Healthcare NLP Assistant.

Combines spaCy NER with custom dictionary/pattern matching against
``medical_entities.json`` to identify symptoms, medications, diagnoses,
body parts, and dosage information in free-text medical queries.
"""

import json
import logging
import os
import re

logger = logging.getLogger(__name__)


class NERExtractor:
    """Medical NER extractor using spaCy + dictionary/regex matching.

    Entities are returned with a unified schema regardless of which
    detection method found them, and overlapping spans are deduplicated.
    """

    def __init__(self, spacy_model: str | None = None):
        """Initialise the extractor.

        Args:
            spacy_model: Name of the spaCy model to load. Defaults to the
                value configured in ``config.py``.
        """
        from config import Config

        self.spacy_model_name = spacy_model or Config.SPACY_MODEL
        self.nlp = None

        # --- Load spaCy model ---
        try:
            import spacy

            self.nlp = spacy.load(self.spacy_model_name)
            logger.info("spaCy model '%s' loaded.", self.spacy_model_name)
        except Exception as exc:
            logger.warning(
                "Could not load spaCy model '%s': %s. "
                "Continuing with dictionary-only matching.",
                self.spacy_model_name,
                exc,
            )

        # --- Load medical entities dictionary ---
        entities_path = os.path.join(Config.DATA_DIR, "medical_entities.json")
        try:
            with open(entities_path, "r", encoding="utf-8") as fh:
                self.medical_entities = json.load(fh)
        except FileNotFoundError:
            logger.warning("medical_entities.json not found at %s", entities_path)
            self.medical_entities = {}

        # Pre-compile dosage regex patterns
        self._dosage_patterns: list[re.Pattern] = []
        for entry in self.medical_entities.get("dosage_patterns", []):
            try:
                self._dosage_patterns.append(re.compile(entry["pattern"], re.IGNORECASE))
            except re.error as err:
                logger.warning("Invalid dosage regex '%s': %s", entry.get("pattern"), err)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def extract_entities(self, text: str) -> list[dict]:
        """Extract medical entities from *text*.

        Combines spaCy NER output with custom dictionary / regex matching
        and returns a deduplicated list of entity dicts.

        Args:
            text: Free-text medical input.

        Returns:
            List of dicts, each containing:
                ``text`` (str), ``label`` (str), ``start`` (int),
                ``end`` (int), ``confidence`` (float).
        """
        if not text or not isinstance(text, str):
            return []

        entities: list[dict] = []

        # 1. spaCy NER
        entities.extend(self._spacy_extract(text))

        # 2. Custom dictionary matching
        entities.extend(self._match_medical_terms(text))

        # 3. Dosage extraction
        entities.extend(self._extract_dosages(text))

        # 4. Deduplicate overlapping entities
        entities = self._deduplicate(entities)

        return entities

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _spacy_extract(self, text: str) -> list[dict]:
        """Run spaCy NER and map labels to our medical entity schema."""
        if self.nlp is None:
            return []

        results: list[dict] = []
        try:
            doc = self.nlp(text)
            # Map spaCy labels to our domain labels where sensible
            label_map = {
                "PERSON": None,       # skip person names
                "ORG": None,
                "GPE": None,
                "DATE": "DATE",
                "TIME": "TIME",
                "QUANTITY": "DOSAGE",
                "CARDINAL": "DOSAGE",
            }
            for ent in doc.ents:
                mapped = label_map.get(ent.label_)
                if mapped is None:
                    continue
                results.append(
                    {
                        "text": ent.text,
                        "label": mapped,
                        "start": ent.start_char,
                        "end": ent.end_char,
                        "confidence": 0.70,
                        "source": "spacy",
                    }
                )
        except Exception as exc:
            logger.error("spaCy extraction failed: %s", exc)
        return results

    def _match_medical_terms(self, text: str) -> list[dict]:
        """Match tokens against the medical entity dictionaries.

        Performs case-insensitive substring matching for symptoms,
        medications, diagnoses, and body parts defined in
        ``medical_entities.json``.
        """
        results: list[dict] = []
        text_lower = text.lower()

        category_label_map = {
            "symptoms": "SYMPTOM",
            "medications": "MEDICATION",
            "diagnoses": "DIAGNOSIS",
        }

        for category, label in category_label_map.items():
            terms = self.medical_entities.get(category, {})
            if isinstance(terms, dict):
                term_list = list(terms.keys())
            else:
                term_list = list(terms)

            for term in term_list:
                term_lower = term.lower()
                start = 0
                while True:
                    idx = text_lower.find(term_lower, start)
                    if idx == -1:
                        break
                    # Ensure we match on word boundaries (roughly)
                    before_ok = idx == 0 or not text_lower[idx - 1].isalnum()
                    after_pos = idx + len(term_lower)
                    after_ok = after_pos >= len(text_lower) or not text_lower[after_pos].isalnum()
                    if before_ok and after_ok:
                        results.append(
                            {
                                "text": text[idx: idx + len(term_lower)],
                                "label": label,
                                "start": idx,
                                "end": idx + len(term_lower),
                                "confidence": 0.90,
                                "source": "dictionary",
                            }
                        )
                    start = idx + 1

        # Body parts (stored as a list)
        body_parts = self.medical_entities.get("body_parts", [])
        for part in body_parts:
            part_lower = part.lower()
            start = 0
            while True:
                idx = text_lower.find(part_lower, start)
                if idx == -1:
                    break
                before_ok = idx == 0 or not text_lower[idx - 1].isalnum()
                after_pos = idx + len(part_lower)
                after_ok = after_pos >= len(text_lower) or not text_lower[after_pos].isalnum()
                if before_ok and after_ok:
                    results.append(
                        {
                            "text": text[idx: idx + len(part_lower)],
                            "label": "BODY_PART",
                            "start": idx,
                            "end": idx + len(part_lower),
                            "confidence": 0.85,
                            "source": "dictionary",
                        }
                    )
                start = idx + 1

        return results

    def _extract_dosages(self, text: str) -> list[dict]:
        """Use compiled regex patterns to extract dosage information.

        Args:
            text: Input text.

        Returns:
            List of entity dicts with label ``'DOSAGE'``.
        """
        results: list[dict] = []
        for pattern in self._dosage_patterns:
            for match in pattern.finditer(text):
                results.append(
                    {
                        "text": match.group(),
                        "label": "DOSAGE",
                        "start": match.start(),
                        "end": match.end(),
                        "confidence": 0.85,
                        "source": "regex",
                    }
                )
        return results

    @staticmethod
    def _deduplicate(entities: list[dict]) -> list[dict]:
        """Remove overlapping entities, keeping the one with higher confidence.

        When two entities overlap in character span, the entity with the
        higher confidence score is retained. On ties the longer span wins.
        """
        if not entities:
            return []

        # Sort by start position, then by descending span length
        entities.sort(key=lambda e: (e["start"], -(e["end"] - e["start"])))

        deduped: list[dict] = []
        for ent in entities:
            if not deduped:
                deduped.append(ent)
                continue
            last = deduped[-1]
            # Check overlap
            if ent["start"] < last["end"]:
                # Overlapping — keep whichever has higher confidence
                if ent["confidence"] > last["confidence"]:
                    deduped[-1] = ent
                elif ent["confidence"] == last["confidence"]:
                    # On tie, prefer longer span
                    if (ent["end"] - ent["start"]) > (last["end"] - last["start"]):
                        deduped[-1] = ent
            else:
                deduped.append(ent)

        # Remove internal 'source' key from final output
        for ent in deduped:
            ent.pop("source", None)
        return deduped
