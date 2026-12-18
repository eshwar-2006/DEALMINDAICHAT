import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from src.memory import VERIFIED_EVIDENCE_TAG
from tests.test_live_integrations import (
    _delete_verified_synthetic_document,
    _retain_after_registering_cleanup,
)


class HindsightCleanupTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.bank_id = "test-bank"
        self.document_id = "dealmind-synthetic-document"
        self.customer = {
            "customer_id": "integration-synthetic-customer",
            "contact_name": "Synthetic Contact",
            "company": "Synthetic Company",
        }
        self.customer_tag = "customer:integration-synthetic-customer"
        self.fact = "Synthetic verified test fact."
        self.expected_source = (
            "Customer: Synthetic Contact at Synthetic Company\n"
            "Evidence source: user confirmed\n"
            "Record type: integration_test\n"
            "Verified customer evidence:\nSynthetic verified test fact."
        )

    def _client(self, document=None):
        source_document = document or SimpleNamespace(
            id=self.document_id,
            original_text=self.expected_source,
            document_metadata={
                "customer_id": self.customer["customer_id"],
                "provenance": "user_confirmed",
                "evidence_status": "verified",
            },
            tags=[self.customer_tag, VERIFIED_EVIDENCE_TAG],
        )
        client = Mock()
        client.documents.get_document = AsyncMock(return_value=source_document)
        client.documents.delete_document = AsyncMock(
            return_value=SimpleNamespace(success=True, document_id=self.document_id)
        )
        client.alist_memories = AsyncMock(
            return_value=SimpleNamespace(total=0)
        )
        return client

    async def test_delete_uses_exact_verified_synthetic_document(self) -> None:
        client = self._client()

        deletion, remaining = await _delete_verified_synthetic_document(
            client,
            self.bank_id,
            self.document_id,
            self.customer,
            self.fact,
            self.customer_tag,
        )

        self.assertTrue(deletion.success)
        self.assertEqual(remaining.total, 0)
        client.documents.delete_document.assert_awaited_once_with(
            bank_id=self.bank_id,
            document_id=self.document_id,
        )

    async def test_verification_mismatch_never_deletes_document(self) -> None:
        invalid_documents = (
            SimpleNamespace(
                id="different-document",
                original_text=self.expected_source,
                document_metadata={
                    "customer_id": self.customer["customer_id"],
                    "provenance": "user_confirmed",
                    "evidence_status": "verified",
                },
                tags=[self.customer_tag, VERIFIED_EVIDENCE_TAG],
            ),
            SimpleNamespace(
                id=self.document_id,
                original_text="Different source text",
                document_metadata={
                    "customer_id": self.customer["customer_id"],
                    "provenance": "user_confirmed",
                    "evidence_status": "verified",
                },
                tags=[self.customer_tag, VERIFIED_EVIDENCE_TAG],
            ),
            *(
                SimpleNamespace(
                    id=self.document_id,
                    original_text=self.expected_source,
                    document_metadata={
                        "customer_id": customer_id,
                        "provenance": provenance,
                        "evidence_status": evidence_status,
                    },
                    tags=tags,
                )
                for customer_id, provenance, evidence_status, tags in (
                    (
                        "another-customer",
                        "user_confirmed",
                        "verified",
                        [self.customer_tag, VERIFIED_EVIDENCE_TAG],
                    ),
                    (
                        self.customer["customer_id"],
                        "ai_generated",
                        "verified",
                        [self.customer_tag, VERIFIED_EVIDENCE_TAG],
                    ),
                    (
                        self.customer["customer_id"],
                        "user_confirmed",
                        "unverified",
                        [self.customer_tag, VERIFIED_EVIDENCE_TAG],
                    ),
                    (
                        self.customer["customer_id"],
                        "user_confirmed",
                        "verified",
                        [self.customer_tag],
                    ),
                )
            ),
        )

        for document in invalid_documents:
            with self.subTest(document=document):
                client = self._client(document)
                with self.assertRaises(AssertionError):
                    await _delete_verified_synthetic_document(
                        client,
                        self.bank_id,
                        self.document_id,
                        self.customer,
                        self.fact,
                        self.customer_tag,
                    )
                client.documents.delete_document.assert_not_awaited()

    def test_cleanup_is_registered_before_retain_can_fail(self) -> None:
        test_case = unittest.TestCase()
        events = []

        def cleanup() -> None:
            events.append("cleanup")

        def retain() -> str:
            events.append("retain")
            raise RuntimeError("simulated partial retain failure")

        with self.assertRaisesRegex(RuntimeError, "partial retain"):
            _retain_after_registering_cleanup(test_case, cleanup, retain)

        test_case.doCleanups()
        self.assertEqual(events, ["retain", "cleanup"])
