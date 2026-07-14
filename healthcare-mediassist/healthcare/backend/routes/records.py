"""
Medical Records API routes for the Healthcare NLP Assistant.

Exposes an endpoint for running heavier NER extraction and summarisation
over pasted clinical notes, lab reports, or prescriptions.
"""

import logging

from flask import Blueprint, current_app, jsonify, request

logger = logging.getLogger(__name__)

records_bp = Blueprint("records", __name__, url_prefix="/api/records")

VALID_RECORD_TYPES = {"clinical_note", "lab_report", "prescription"}


@records_bp.route("/analyze", methods=["POST"])
def analyze():
    """Analyze a pasted medical record and extract entities.

    Request body:
        { "text": "...", "record_type": "clinical_note" }

    Response:
        {
          "entities": [...],
          "summary": str,
          "record_type": str,
          "word_count": int,
          "entity_count": int,
          "entity_breakdown": {...},
          "processing_time_ms": float
        }
    """
    payload = request.get_json(silent=True) or {}
    text = payload.get("text", "")
    record_type = payload.get("record_type", payload.get("type", "clinical_note"))

    if record_type not in VALID_RECORD_TYPES:
        record_type = "clinical_note"

    if not text or not isinstance(text, str) or not text.strip():
        return jsonify({"error": "Field 'text' is required and must be non-empty."}), 400

    pipeline = current_app.config["NLP_PIPELINE"]
    result = pipeline.analyze_record(text, record_type=record_type)

    if "error" in result:
        return jsonify(result), 422

    response_payload = {
        "entities": [
            {
                "text": ent["text"],
                "type": ent["label"],
                "start": ent["start"],
                "end": ent["end"],
                "confidence": ent.get("confidence", 0.0),
            }
            for ent in result.get("entities", [])
        ],
        "summary": result["summary"],
        "record_type": result["record_type"],
        "word_count": result["word_count"],
        "entity_count": result["entity_count"],
        "entity_breakdown": result["entity_breakdown"],
        "processing_time_ms": result["processing_time_ms"],
    }

    return jsonify(response_payload), 200
