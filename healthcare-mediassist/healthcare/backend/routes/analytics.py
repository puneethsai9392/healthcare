"""
Analytics API routes for the Healthcare NLP Assistant.

Exposes endpoints backing the analytics dashboard: overall summary,
intent distribution, and top extracted entities.
"""

import logging

from flask import Blueprint, jsonify, request

from services.analytics_store import store

logger = logging.getLogger(__name__)

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")

VALID_RANGES = {"today", "week", "month", "all"}


def _get_range() -> str:
    time_range = request.args.get("range", "week")
    return time_range if time_range in VALID_RANGES else "week"


@analytics_bp.route("/summary", methods=["GET"])
def summary():
    """Return the full analytics summary used by the dashboard."""
    time_range = _get_range()
    return jsonify(store.get_summary(time_range)), 200


@analytics_bp.route("/intents", methods=["GET"])
def intents():
    """Return intent distribution counts only."""
    time_range = _get_range()
    return jsonify({"intent_distribution": store.get_intent_distribution(time_range)}), 200


@analytics_bp.route("/entities", methods=["GET"])
def entities():
    """Return top extracted entities only."""
    time_range = _get_range()
    return jsonify({"top_entities": store.get_top_entities(time_range)}), 200
