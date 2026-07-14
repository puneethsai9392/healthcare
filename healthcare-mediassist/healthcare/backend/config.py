"""
Configuration module for the Healthcare NLP Assistant backend.

Contains all application-level settings including server configuration,
model parameters, and operational thresholds.
"""

import os


class Config:
    """Application configuration class.

    Centralizes all configuration values used across the backend.
    Values can be overridden via environment variables where applicable.
    """

    # --- Server Settings ---
    DEBUG = os.environ.get("FLASK_DEBUG", "True").lower() in ("true", "1", "yes")
    PORT = int(os.environ.get("FLASK_PORT", 5000))
    HOST = os.environ.get("FLASK_HOST", "0.0.0.0")

    # --- NLP Model Settings ---
    MODEL_NAME = os.environ.get("MODEL_NAME", "facebook/bart-large-mnli")
    SPACY_MODEL = os.environ.get("SPACY_MODEL", "en_core_web_sm")

    # --- Application Limits ---
    MAX_CHAT_HISTORY = int(os.environ.get("MAX_CHAT_HISTORY", 100))
    MAX_INPUT_LENGTH = int(os.environ.get("MAX_INPUT_LENGTH", 5000))

    # --- Confidence Thresholds ---
    CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", 0.3))
    HIGH_CONFIDENCE = 0.75
    MEDIUM_CONFIDENCE = 0.50

    # --- Paths ---
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = os.path.join(BASE_DIR, "data")
    FRONTEND_DIR = os.path.join(BASE_DIR, "..", "frontend")

    # --- CORS ---
    CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*")
