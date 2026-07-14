"""
Chat API routes for the Healthcare NLP Assistant.

Exposes endpoints for sending chat messages through the NLP pipeline and
for retrieving / clearing chat history.
"""

import logging

from flask import Blueprint, current_app, jsonify, request

from services.analytics_store import store

logger = logging.getLogger(__name__)

chat_bp = Blueprint("chat", __name__, url_prefix="/api/chat")


@chat_bp.route("", methods=["POST"])
def chat():
    """Process a user chat message through the NLP pipeline.

    Request body:
        { "message": "I have a headache and fever" }

    Response:
        {
          "intent": {"name": str, "confidence": float, "all_scores": {...}},
          "entities": [...],
          "response": {"text": str, "suggestions": [...], "disclaimer": str, "emergency": bool},
          "is_emergency": bool,
          "processing_time_ms": float
        }
    """
    payload = request.get_json(silent=True) or {}
    message = payload.get("message", "")

    if not message or not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Field 'message' is required and must be non-empty."}), 400

    pipeline = current_app.config["NLP_PIPELINE"]
    result = pipeline.process(message)

    # Persist for history/analytics
    store.add_chat_turn(message, result)

    response_payload = {
        "intent": {
            "name": result["intent"],
            "confidence": result["confidence"],
            "confidence_label": result["confidence_label"],
            "all_scores": result.get("all_intent_scores", {}),
        },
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
        "response": result["response"],
        "suggestions": result["suggestions"],
        "follow_up_suggestions": result["suggestions"],
        "disclaimer": result["disclaimer"],
        "is_emergency": result["emergency"],
        "processing_time_ms": result["processing_time_ms"],
    }

    return jsonify(response_payload), 200


@chat_bp.route("/history", methods=["GET"])
def get_history():
    """Return the current in-memory chat history."""
    return jsonify({"history": store.get_history()}), 200


@chat_bp.route("/history", methods=["DELETE"])
def clear_history():
    """Clear the in-memory chat history."""
    store.clear_history()
    return jsonify({"message": "Chat history cleared."}), 200
