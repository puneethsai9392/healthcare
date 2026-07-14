"""
Services package for the Healthcare NLP Assistant.

Exports the core service classes:
- NLPPipeline: End-to-end NLP processing orchestrator
- MedicalKnowledgeBase: Medical entity lookup and reasoning
"""

from services.nlp_pipeline import NLPPipeline
from services.medical_knowledge import MedicalKnowledgeBase

__all__ = ["NLPPipeline", "MedicalKnowledgeBase"]
