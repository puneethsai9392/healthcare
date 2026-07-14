"""
Models package for the Healthcare NLP Assistant.

Exports the three core NLP components:
- IntentClassifier: Zero-shot intent classification
- NERExtractor: Named entity recognition for medical text
- ResponseGenerator: Template-based response generation
"""

from models.intent_classifier import IntentClassifier
from models.ner_extractor import NERExtractor
from models.response_generator import ResponseGenerator

__all__ = ["IntentClassifier", "NERExtractor", "ResponseGenerator"]
