"""
Medical Knowledge Base for the Healthcare NLP Assistant.

Provides lookup and reasoning capabilities over the medical entity
dictionary, including symptom / medication / diagnosis information
retrieval and basic drug-interaction warnings.
"""

import json
import logging
import os

logger = logging.getLogger(__name__)


class MedicalKnowledgeBase:
    """Queryable knowledge base backed by ``medical_entities.json``.

    Supports entity information retrieval, related-condition suggestion,
    and basic drug-interaction warnings.
    """

    def __init__(self):
        """Load the medical entities dictionary."""
        from config import Config

        entities_path = os.path.join(Config.DATA_DIR, "medical_entities.json")
        try:
            with open(entities_path, "r", encoding="utf-8") as fh:
                self._data = json.load(fh)
        except FileNotFoundError:
            logger.warning("medical_entities.json not found at %s", entities_path)
            self._data = {}

        self.symptoms: dict = self._data.get("symptoms", {})
        self.medications: dict = self._data.get("medications", {})
        self.diagnoses: dict = self._data.get("diagnoses", {})
        self.body_parts: list = self._data.get("body_parts", [])

        # Build a reverse index: symptom → list of diagnoses
        self._symptom_to_diagnoses: dict[str, list[str]] = {}
        for diag_name, diag_info in self.diagnoses.items():
            for symptom in diag_info.get("related_symptoms", []):
                self._symptom_to_diagnoses.setdefault(symptom.lower(), []).append(
                    diag_name
                )

        # Simple interaction matrix (drug class pairs known to interact)
        self._interaction_warnings: list[dict] = [
            {
                "classes": {"NSAID", "Anticoagulant"},
                "warning": "Taking NSAIDs with anticoagulants increases the risk of bleeding. Consult your doctor.",
            },
            {
                "classes": {"NSAID", "Antiplatelet"},
                "warning": "Combining NSAIDs with antiplatelet agents may increase bleeding risk.",
            },
            {
                "classes": {"ACE Inhibitor", "ARB"},
                "warning": "Using ACE inhibitors with ARBs together can increase the risk of kidney problems and high potassium levels.",
            },
            {
                "classes": {"SSRI", "SNRI"},
                "warning": "Taking SSRIs and SNRIs together can increase the risk of serotonin syndrome.",
            },
            {
                "classes": {"Benzodiazepine", "Opioid Analgesic"},
                "warning": "Combining benzodiazepines with opioids significantly increases the risk of respiratory depression and death.",
            },
            {
                "classes": {"Thiazide Diuretic", "ACE Inhibitor"},
                "warning": "This combination can cause excessive blood pressure lowering. Monitor blood pressure closely.",
            },
            {
                "classes": {"Statin", "Anticoagulant"},
                "warning": "Some statins may increase anticoagulant effects. INR monitoring may be required.",
            },
            {
                "classes": {"SSRI", "Benzodiazepine"},
                "warning": "Combining SSRIs with benzodiazepines may increase sedation. Use caution.",
            },
            {
                "classes": {"Beta Blocker", "Calcium Channel Blocker"},
                "warning": "This combination may cause excessive heart rate slowing and low blood pressure.",
            },
            {
                "classes": {"Corticosteroid", "NSAID"},
                "warning": "Combining corticosteroids with NSAIDs increases the risk of gastrointestinal bleeding.",
            },
        ]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_symptom_info(self, symptom: str) -> dict | None:
        """Return information about a symptom.

        Args:
            symptom: Symptom name (case-insensitive).

        Returns:
            Dict with ``name``, ``description``, ``severity``,
            ``common_causes`` — or ``None`` if not found.
        """
        key = symptom.strip().lower()
        info = self.symptoms.get(key)
        if info is None:
            return None
        return {
            "name": key,
            "description": info.get("description", ""),
            "severity": info.get("severity", "unknown"),
            "common_causes": info.get("common_causes", []),
        }

    def get_medication_info(self, medication: str) -> dict | None:
        """Return information about a medication.

        Args:
            medication: Medication name (case-insensitive).

        Returns:
            Dict with ``name``, ``drug_class``, ``common_uses``,
            ``common_side_effects`` — or ``None`` if not found.
        """
        key = medication.strip().lower()
        info = self.medications.get(key)
        if info is None:
            return None
        return {
            "name": key,
            "drug_class": info.get("drug_class", ""),
            "common_uses": info.get("common_uses", []),
            "common_side_effects": info.get("common_side_effects", []),
        }

    def get_diagnosis_info(self, diagnosis: str) -> dict | None:
        """Return information about a diagnosis.

        Args:
            diagnosis: Diagnosis name (case-insensitive).

        Returns:
            Dict with ``name``, ``description``, ``related_symptoms``
            — or ``None`` if not found.
        """
        key = diagnosis.strip().lower()
        info = self.diagnoses.get(key)
        if info is None:
            return None
        return {
            "name": key,
            "description": info.get("description", ""),
            "related_symptoms": info.get("related_symptoms", []),
        }

    def find_related_conditions(self, symptoms_list: list[str]) -> list[dict]:
        """Suggest possible conditions based on a list of symptoms.

        Uses the reverse index built at init time to find diagnoses
        whose ``related_symptoms`` overlap with the provided list and
        ranks them by the number of matching symptoms.

        Args:
            symptoms_list: List of symptom strings.

        Returns:
            Sorted list of dicts with ``condition``, ``matching_symptoms``,
            ``match_count``, ``total_symptoms``, ``match_ratio``.
        """
        if not symptoms_list:
            return []

        normalised = [s.strip().lower() for s in symptoms_list]
        condition_matches: dict[str, list[str]] = {}

        for symptom in normalised:
            for diag in self._symptom_to_diagnoses.get(symptom, []):
                condition_matches.setdefault(diag, []).append(symptom)

        results: list[dict] = []
        for condition, matched in condition_matches.items():
            diag_info = self.diagnoses.get(condition, {})
            total = len(diag_info.get("related_symptoms", []))
            results.append(
                {
                    "condition": condition,
                    "matching_symptoms": list(set(matched)),
                    "match_count": len(set(matched)),
                    "total_symptoms": total,
                    "match_ratio": round(len(set(matched)) / max(total, 1), 2),
                }
            )

        results.sort(key=lambda r: (-r["match_count"], -r["match_ratio"]))
        return results

    def get_drug_interactions(self, medications_list: list[str]) -> list[dict]:
        """Return basic drug-interaction warnings for a list of medications.

        Looks up the drug class of each medication and checks all pairs
        against the known interaction matrix.

        Args:
            medications_list: List of medication names.

        Returns:
            List of dicts with ``drugs``, ``classes``, ``warning``.
        """
        if not medications_list or len(medications_list) < 2:
            return []

        # Resolve drug classes
        med_classes: list[tuple[str, str]] = []
        for med_name in medications_list:
            key = med_name.strip().lower()
            info = self.medications.get(key)
            if info:
                drug_class = info.get("drug_class", "")
                # Some classes have dual labels like "NSAID/Antiplatelet";
                # split and check both.
                for cls in drug_class.split("/"):
                    cls = cls.strip()
                    if cls:
                        med_classes.append((key, cls))

        warnings: list[dict] = []
        seen: set[str] = set()

        for i in range(len(med_classes)):
            for j in range(i + 1, len(med_classes)):
                name_a, class_a = med_classes[i]
                name_b, class_b = med_classes[j]
                if name_a == name_b:
                    continue
                pair_key = tuple(sorted([name_a, name_b]))
                if str(pair_key) in seen:
                    continue
                for rule in self._interaction_warnings:
                    if {class_a, class_b} & rule["classes"] == rule["classes"]:
                        seen.add(str(pair_key))
                        warnings.append(
                            {
                                "drugs": sorted([name_a, name_b]),
                                "classes": sorted(list(rule["classes"])),
                                "warning": rule["warning"],
                            }
                        )
                        break

        return warnings
