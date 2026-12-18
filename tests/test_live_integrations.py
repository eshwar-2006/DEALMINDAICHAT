"""Opt-in live provider checks; these can incur cost or retain cloud test data."""

import asyncio
import os
import unittest
import uuid
from collections.abc import Callable
from typing import Any

from src.ai_agent import get_agent_response
from src.config import get_settings
from src.memory import (
    VERIFIED_EVIDENCE_TAG,
    build_memory_document_id,
    create_hindsight_client,
    customer_memory_tag,
    get_bank_id,
    recall_customer_memories,
    retain_customer_memory,
)


def _retain_after_registering_cleanup(
    test_case: unittest.TestCase,
    cleanup: Callable[[], None],
    retain: Callable[[], str],
) -> str:
    test_case.addCleanup(cleanup)
    return retain()


async def _delete_verified_synthetic_document(
    client: Any,
    bank_id: str,
    document_id: str,
    customer: dict[str, str],
    fact: str,
    customer_tag: str,
) -> tuple[Any, Any]:
    expected_source = (
        f"Customer: {customer['contact_name']} at {customer['company']}\n"
        "Evidence source: user confirmed\n"
        "Record type: integration_test\n"
        f"Verified customer evidence:\n{fact}"
    )
    source_document = await client.documents.get_document(
        bank_id=bank_id,
        document_id=document_id,
    )
    if source_document.id != document_id:
        raise AssertionError(
            "Hindsight returned a different document ID; refusing to delete it."
        )
    if source_document.original_text != expected_source:
        raise AssertionError(
            "The exact synthetic document content did not match; "
            "refusing to delete it."
        )
    source_metadata = source_document.document_metadata or {}
    if (
        source_metadata.get("customer_id") != customer["customer_id"]
        or source_metadata.get("provenance") != "user_confirmed"
        or source_metadata.get("evidence_status") != "verified"
        or not {customer_tag, VERIFIED_EVIDENCE_TAG}.issubset(
            set(source_document.tags or [])
        )
    ):
        raise AssertionError(
            "The source metadata or tags did not match the synthetic "
            "customer; refusing to delete it."
        )

    deletion = await client.documents.delete_document(
        bank_id=bank_id,
        document_id=document_id,
    )
    remaining = await client.alist_memories(
        bank_id=bank_id,
        document_id=document_id,
        tags=[customer_tag, VERIFIED_EVIDENCE_TAG],
        tags_match="all_strict",
        limit=1,
    )
    return deletion, remaining


@unittest.skipUnless(
    os.environ.get("DEALMIND_LIVE_TESTS") == "1",
    "Set DEALMIND_LIVE_TESTS=1 to call live providers.",
)
class LiveIntegrationTests(unittest.TestCase):
    def test_hindsight_connection_retention_retrieval_and_isolation(self) -> None:
        try:
            previous_loop = asyncio.get_event_loop()
        except RuntimeError:
            previous_loop = None
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        def restore_event_loop() -> None:
            loop.close()
            asyncio.set_event_loop(previous_loop)

        self.addCleanup(restore_event_loop)

        settings = get_settings()
        bank_id = get_bank_id(settings)
        marker = uuid.uuid4().hex
        customer = {
            "customer_id": f"integration-{marker}",
            "contact_name": "Synthetic Integration Contact",
            "company": "DealMind Test Company",
        }
        unrelated_customer = {
            "customer_id": f"unrelated-{marker}",
            "contact_name": "Unrelated Synthetic Contact",
            "company": "Unrelated Test Company",
        }
        query = (
            f"The test operator confirms this synthetic customer prefers "
            f"a blue dashboard; verification marker {marker}."
        )
        fact = (
            f"The test operator confirms this synthetic customer prefers "
            f"a blue dashboard; verification marker {marker}."
        )
        document_id = build_memory_document_id(
            customer, "integration_test", fact
        )
        customer_tag = customer_memory_tag(customer)
        client = create_hindsight_client(settings)
        self.addCleanup(client.close)

        def cleanup_synthetic_document() -> None:
            cleanup, remaining = loop.run_until_complete(
                _delete_verified_synthetic_document(
                    client,
                    bank_id,
                    document_id,
                    customer,
                    fact,
                    customer_tag,
                )
            )
            self.assertTrue(
                cleanup.success,
                "Hindsight did not confirm deletion of the synthetic document.",
            )
            self.assertEqual(cleanup.document_id, document_id)
            self.assertEqual(
                remaining.total,
                0,
                "The synthetic document still has listed memory units after cleanup.",
            )

        existing = client.list_memories(
            bank_id=bank_id,
            document_id=document_id,
            tags=[customer_tag, VERIFIED_EVIDENCE_TAG],
            tags_match="all_strict",
            limit=1,
        )
        self.assertEqual(
            existing.total,
            0,
            "The unique synthetic document ID already exists; refusing to overwrite it.",
        )

        saved_document_id = _retain_after_registering_cleanup(
            self,
            cleanup_synthetic_document,
            lambda: retain_customer_memory(
                client,
                bank_id,
                customer,
                "integration_test",
                fact,
                provenance="user_confirmed",
            ),
        )
        self.assertEqual(saved_document_id, document_id)

        stored = client.list_memories(
            bank_id=bank_id,
            document_id=document_id,
            tags=[customer_tag, VERIFIED_EVIDENCE_TAG],
            tags_match="all_strict",
            limit=20,
        )
        self.assertGreater(
            stored.total, 0, "No retained memory unit was listed for the document."
        )
        stored_fact = next(
            (item for item in stored.items if item.document_id == document_id),
            None,
        )
        self.assertIsNotNone(
            stored_fact, "The retained memory unit must carry the test document ID."
        )
        stored_metadata = getattr(stored_fact, "metadata", None) or {}
        self.assertEqual(stored_metadata.get("customer_id"), customer["customer_id"])
        self.assertEqual(stored_metadata.get("provenance"), "user_confirmed")
        self.assertEqual(stored_metadata.get("evidence_status"), "verified")
        self.assertIn(customer_tag, set(stored_fact.tags or []))
        self.assertIn(VERIFIED_EVIDENCE_TAG, set(stored_fact.tags or []))

        matching = recall_customer_memories(
            client, bank_id, customer, query
        )
        unrelated = recall_customer_memories(
            client, bank_id, unrelated_customer, query
        )

        self.assertTrue(matching, "Expected to retrieve the retained test memory.")
        matching_fact = next(
            (
                result
                for result in matching
                if result.document_id == document_id
                and "blue dashboard" in result.text.casefold()
            ),
            None,
        )
        self.assertIsNotNone(
            matching_fact,
            "Customer-scoped recall did not return the retained document's fact.",
        )
        metadata = getattr(matching_fact, "metadata", None) or {}
        self.assertEqual(
            metadata.get("customer_id"),
            customer["customer_id"],
            "The recalled fact must retain its synthetic customer ID.",
        )
        self.assertEqual(
            metadata.get("provenance"),
            "user_confirmed",
            "The recalled fact must retain user-confirmed provenance.",
        )
        self.assertEqual(
            metadata.get("evidence_status"),
            "verified",
            "The recalled fact must be marked verified.",
        )
        tags = set(getattr(matching_fact, "tags", None) or [])
        self.assertIn(customer_tag, tags)
        self.assertIn(VERIFIED_EVIDENCE_TAG, tags)
        self.assertFalse(
            any(
                result.document_id == document_id
                or (getattr(result, "metadata", None) or {}).get("customer_id")
                == customer["customer_id"]
                for result in unrelated
            ),
            "A different customer scope must not return this test memory.",
        )

    def test_groq_connectivity(self) -> None:
        answer = get_agent_response(
            "Reply with a short connectivity confirmation.",
            {"company": "Integration test", "customer_id": "integration-test"},
        )
        self.assertTrue(answer.strip())


if __name__ == "__main__":
    unittest.main()
