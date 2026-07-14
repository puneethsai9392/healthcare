"""
In-memory analytics and chat-history store for the Healthcare NLP Assistant.

This is a lightweight, process-local store (no external database) that
tracks chat interactions so the dashboard and chat-history endpoints have
real data to serve. Since it lives in memory, data resets whenever the
Flask process restarts.
"""

import threading
from collections import Counter
from datetime import datetime, timedelta


class AnalyticsStore:
    """Thread-safe in-memory store for chat history and analytics."""

    def __init__(self, max_history: int = 100):
        self._lock = threading.Lock()
        self._max_history = max_history
        self._chat_history: list[dict] = []   # full chat turns (for /chat/history)
        self._records: list[dict] = []        # one record per processed query (for analytics)

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def add_chat_turn(self, message: str, result: dict) -> None:
        """Record a chat turn (user message + pipeline result).

        Args:
            message: The user's original message.
            result: The dict returned by ``NLPPipeline.process``.
        """
        with self._lock:
            timestamp = datetime.utcnow()

            entry = {
                "message": message,
                "response": result.get("response", ""),
                "intent": result.get("intent", "general_health"),
                "confidence": result.get("confidence", 0.0),
                "entities": result.get("entities", []),
                "emergency": result.get("emergency", False),
                "timestamp": timestamp.isoformat() + "Z",
            }

            self._chat_history.append(entry)
            if len(self._chat_history) > self._max_history:
                self._chat_history.pop(0)

            self._records.append({
                "intent": entry["intent"],
                "confidence": entry["confidence"],
                "entity_count": len(entry["entities"]),
                "entities": entry["entities"],
                "timestamp": timestamp,
                "message": message,
            })

    def clear_history(self) -> None:
        """Clear chat history (does not clear cumulative analytics)."""
        with self._lock:
            self._chat_history = []

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_history(self) -> list[dict]:
        with self._lock:
            return list(self._chat_history)

    def _filter_by_range(self, time_range: str) -> list[dict]:
        now = datetime.utcnow()
        if time_range == "today":
            cutoff = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_range == "week":
            cutoff = now - timedelta(days=7)
        elif time_range == "month":
            cutoff = now - timedelta(days=30)
        else:  # "all"
            cutoff = None

        with self._lock:
            if cutoff is None:
                return list(self._records)
            return [r for r in self._records if r["timestamp"] >= cutoff]

    def get_summary(self, time_range: str = "week") -> dict:
        """Return aggregate analytics for the dashboard summary cards."""
        records = self._filter_by_range(time_range)

        total_queries = len(records)
        avg_confidence = (
            round(sum(r["confidence"] for r in records) / total_queries, 4)
            if total_queries else 0.0
        )
        total_entities = sum(r["entity_count"] for r in records)
        active_categories = len({r["intent"] for r in records})

        return {
            "total_queries": total_queries,
            "avg_confidence": avg_confidence,
            "total_entities": total_entities,
            "active_categories": active_categories,
            "intent_distribution": self._intent_distribution(records),
            "top_entities": self._top_entities(records),
            "recent_activity": self._recent_activity(records),
        }

    def get_intent_distribution(self, time_range: str = "week") -> dict:
        return self._intent_distribution(self._filter_by_range(time_range))

    def get_top_entities(self, time_range: str = "week") -> list[dict]:
        return self._top_entities(self._filter_by_range(time_range))

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _intent_distribution(records: list[dict]) -> dict:
        counter = Counter(r["intent"] for r in records)
        return dict(counter)

    @staticmethod
    def _top_entities(records: list[dict]) -> list[dict]:
        counter: Counter = Counter()
        type_map: dict[str, str] = {}

        for r in records:
            for ent in r["entities"]:
                key = ent.get("text", "").lower()
                if not key:
                    continue
                counter[key] += 1
                type_map[key] = ent.get("label", "UNKNOWN")

        top = counter.most_common(10)
        return [
            {"value": text, "count": count, "type": type_map.get(text, "unknown")}
            for text, count in top
        ]

    @staticmethod
    def _recent_activity(records: list[dict], limit: int = 15) -> list[dict]:
        recent = records[-limit:][::-1]
        return [
            {
                "message": r["message"],
                "intent": r["intent"],
                "timestamp": r["timestamp"].isoformat() + "Z",
            }
            for r in recent
        ]


# Process-wide singleton used by all route blueprints
store = AnalyticsStore()
