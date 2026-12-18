import logging
from datetime import datetime, timezone
from config.database import get_db
from config.settings import settings

logger = logging.getLogger("dealmind.hindsight")

class HindsightService:
    def __init__(self):
        self.enabled = False
        self.connected = None
        self.error = None
        self.client = None
        if not settings.allow_external_api_calls:
            self.error = "External API calls are disabled. Enable them after replacing exposed credentials."
            return
        if not settings.hindsight_base_url.strip():
            self.error = "HINDSIGHT_BASE_URL is not configured."
            return
        try:
            from hindsight_client import Hindsight
            kwargs = {"base_url": settings.hindsight_base_url.strip(), "timeout": 5.0}
            if settings.hindsight_api_key:
                kwargs["api_key"] = settings.hindsight_api_key
            self.client = Hindsight(**kwargs)
            self.enabled = True
        except Exception as exc:
            self.error = "Hindsight SDK could not be initialized."
            logger.warning("Hindsight SDK initialization failed (%s)", type(exc).__name__)

    def _bank_id(self, customer_id):
        if customer_id:
            return f"{settings.hindsight_bank_id}-customer-{customer_id}"
        return settings.hindsight_bank_id

    def _ensure_customer_bank(self, customer_id):
        return self.client.create_bank(
            bank_id=self._bank_id(customer_id),
            reflect_mission="Retain accurate facts for this specific customer without mixing data from other customers.",
            retain_mission="Retain only durable customer facts, preferences, requirements, objections, and commitments.",
            disposition_skepticism=3,
            disposition_literalism=4,
            disposition_empathy=4,
        )

    def check_connection(self):
        if not self.enabled or not settings.allow_external_api_calls:
            return {
                "connected": False,
                "error": self.error or "External API calls are disabled.",
            }
        try:
            self.client.get_version()
            self.connected = True
            self.error = None
            return {"connected": True, "error": None}
        except Exception as exc:
            self.connected = False
            self.error = "Hindsight server is unavailable or rejected the configured credentials."
            logger.warning("Hindsight health check failed (%s)", type(exc).__name__)
            return {"connected": False, "error": self.error}

    def retain(self, customer_id, text, category="General", metadata=None):
        if not text or not text.strip():
            raise ValueError("Memory text must not be empty.")
        if customer_id is None:
            customer_id = 0
        with get_db() as con:
            existing = con.execute(
                "SELECT id, source FROM memories WHERE customer_id=? AND text=? AND category=?",
                (customer_id, text, category),
            ).fetchone()
        if existing and existing["source"] == "Hindsight":
            return {
                "source": "Hindsight",
                "retained": True,
                "already_retained": True,
                "text": text,
                "category": category,
                "error": None,
            }

        source = "Local fallback"
        operation_error = self.error
        if self.enabled and settings.allow_external_api_calls:
            try:
                self._ensure_customer_bank(customer_id)
                self.client.retain(
                    bank_id=self._bank_id(customer_id),
                    content=text,
                    context=f"Customer {customer_id}: {category}",
                    timestamp=datetime.now(timezone.utc),
                    document_id=f"customer-{customer_id}",
                    metadata={
                        "customer_id": str(customer_id),
                        "category": category,
                        **{str(key): str(value) for key, value in (metadata or {}).items()},
                    },
                    retain_async=False,
                )
                source = "Hindsight"
                operation_error = None
                self.connected = True
                self.error = None
            except Exception as exc:
                self.connected = False
                self.error = "Hindsight retain failed; the fact was saved only to the local fallback."
                operation_error = self.error
                logger.warning("Hindsight retain failed (%s)", type(exc).__name__)
        with get_db() as con:
            if existing:
                con.execute(
                    "UPDATE memories SET source=? WHERE id=?",
                    (source, existing["id"]),
                )
            else:
                con.execute(
                    "INSERT INTO memories(customer_id, text, category, source) VALUES (?, ?, ?, ?)",
                    (customer_id, text, category, source),
                )
            con.commit()
        return {
            "source": source,
            "retained": source == "Hindsight",
            "already_retained": False,
            "text": text,
            "category": category,
            "error": operation_error if source != "Hindsight" else None,
        }

    def recall(self, customer_id, query):
        if not query or not query.strip():
            raise ValueError("Memory query must not be empty.")
        if customer_id is None:
            customer_id = 0
        if self.enabled and settings.allow_external_api_calls:
            try:
                response = self.client.recall(
                    bank_id=self._bank_id(customer_id),
                    query=query,
                    types=["world", "experience", "observation"],
                    budget="mid",
                    max_tokens=3000,
                )
                results = getattr(response, "results", []) or []
                text_results = []
                for item in results:
                    text = getattr(item, "text", None)
                    if text:
                        text_results.append({"text": text, "category": "Hindsight", "source": "Hindsight"})
                if text_results:
                    self._log_retrieval(customer_id, query, len(text_results), "Hindsight")
                    self.connected = True
                    self.error = None
                    return text_results
                self.connected = True
                self.error = None
            except Exception as exc:
                self.connected = False
                self.error = "Hindsight recall failed; checking the local fallback."
                logger.warning("Hindsight recall failed (%s)", type(exc).__name__)
        with get_db() as con:
            if customer_id:
                rows = con.execute(
                    "SELECT text, category, source FROM memories WHERE customer_id=? "
                    "AND (lower(text) LIKE ? OR ?='') ORDER BY id DESC LIMIT 20",
                    (customer_id, f"%{query.lower()}%", query),
                ).fetchall()
            else:
                rows = con.execute(
                    "SELECT text, category, source FROM memories "
                    "WHERE lower(text) LIKE ? OR ?='' ORDER BY id DESC LIMIT 20",
                    (f"%{query.lower()}%", query),
                ).fetchall()
        fallback = [
            {"text": r["text"], "category": r["category"], "source": "Local fallback"}
            for r in rows
        ]
        self._log_retrieval(customer_id, query, len(fallback), "Local fallback")
        return fallback

    def _log_retrieval(self, customer_id, query, count, source):
        with get_db() as con:
            con.execute(
                "INSERT INTO retrieval_history(customer_id, query, result_count, source) VALUES (?, ?, ?, ?)",
                (customer_id, query, count, source),
            )
            con.commit()

    def list_memories(self, customer_id=None, category=None):
        with get_db() as con:
            sql = "SELECT * FROM memories WHERE 1=1"
            args = []
            if customer_id:
                sql += " AND customer_id=?"
                args.append(customer_id)
            if category:
                sql += " AND category=?"
                args.append(category)
            sql += " ORDER BY id DESC"
            return [dict(r) for r in con.execute(sql, args).fetchall()]

    def delete_customer_memories(self, customer_id):
        if customer_id is None:
            raise ValueError("A customer ID is required to delete customer memories.")
        with get_db() as con:
            has_hindsight_records = con.execute(
                "SELECT 1 FROM memories WHERE customer_id=? AND source='Hindsight' LIMIT 1",
                (customer_id,),
            ).fetchone()
        if has_hindsight_records:
            if not self.enabled or not settings.allow_external_api_calls:
                return {
                    "deleted": False,
                    "error": "Hindsight memory cannot be deleted until an authorized connection is available.",
                }
            try:
                self.client.delete_bank(self._bank_id(customer_id))
                self.connected = True
            except Exception as exc:
                self.connected = False
                self.error = "Hindsight memory deletion failed; local records were kept."
                logger.warning("Hindsight bank deletion failed (%s)", type(exc).__name__)
                return {"deleted": False, "error": self.error}
        with get_db() as con:
            con.execute("DELETE FROM memories WHERE customer_id=?", (customer_id,))
            con.execute("DELETE FROM retrieval_history WHERE customer_id=?", (customer_id,))
            con.commit()
        return {"deleted": True, "error": None}

    def status(self):
        return {
            "enabled": self.enabled and settings.allow_external_api_calls,
            "connected": self.connected if settings.allow_external_api_calls else None,
            "error": self.error or (
                None if settings.allow_external_api_calls else "External API calls are disabled."
            ),
        }

