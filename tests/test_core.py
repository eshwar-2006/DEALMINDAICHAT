import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch

from groq import GroqError
import httpx
from groq import RateLimitError

from src.ai_agent import (
    AgentConfigurationError,
    AgentRequestError,
    AgentResponseError,
    format_recorded_customer_evidence,
    get_agent_response,
    verified_customer_evidence_text,
)
from src.config import Settings, get_settings, validate_hindsight_settings
from src.customer import SAMPLE_CUSTOMERS
from src.memory import (
    MemoryConfigurationError,
    VERIFIED_EVIDENCE_TAG,
    build_memory_document_id,
    create_hindsight_client,
    customer_memory_tag,
    is_verified_customer_memory,
    recall_customer_memories,
    reflect_on_customer,
    retain_customer_memory,
)
from src.insights import analyze_deal_risks, build_meeting_brief
from src.storage import (
    count_interactions,
    initialize_store,
    list_ai_suggestions,
    list_interactions,
    record_ai_suggestion,
    record_interaction,
    update_memory_status,
)


def verified_memory(customer: dict[str, Any], text: str) -> SimpleNamespace:
    return SimpleNamespace(
        text=text,
        type="experience",
        metadata={
            "customer_id": str(customer["customer_id"]),
            "provenance": "user_confirmed",
            "evidence_status": "verified",
        },
        tags=[customer_memory_tag(customer), VERIFIED_EVIDENCE_TAG],
    )


class ConfigurationTests(unittest.TestCase):
    def test_missing_hindsight_credentials_are_reported(self) -> None:
        settings = get_settings({})
        with self.assertRaisesRegex(ValueError, "HINDSIGHT_API_KEY"):
            validate_hindsight_settings(settings)
        with self.assertRaises(MemoryConfigurationError):
            create_hindsight_client(settings)

    def test_model_and_bank_defaults_are_used(self) -> None:
        settings = get_settings({})
        self.assertEqual(settings.groq_model, "openai/gpt-oss-120b")
        self.assertEqual(settings.hindsight_bank_id, "dealmind-customers")

    def test_environment_settings_are_loaded_without_exposing_values(self) -> None:
        settings = get_settings(
            {
                "GROQ_API_KEY": "test-groq-key",
                "GROQ_MODEL": "openai/test-model",
                "HINDSIGHT_API_KEY": "test-hindsight-key",
                "HINDSIGHT_BASE_URL": "https://hindsight.example",
                "HINDSIGHT_BANK_ID": "test-bank",
            }
        )
        self.assertTrue(settings.groq_configured)
        self.assertTrue(settings.hindsight_configured)
        self.assertEqual(settings.groq_model, "openai/test-model")
        self.assertEqual(settings.hindsight_bank_id, "test-bank")

    def test_non_loopback_hindsight_http_urls_are_rejected(self) -> None:
        settings = Settings(
            groq_api_key=None,
            groq_model="openai/gpt-oss-120b",
            hindsight_api_key="test-key",
            hindsight_base_url="http://provider.example",
            hindsight_bank_id="test-bank",
        )
        self.assertFalse(settings.hindsight_configured)
        with self.assertRaisesRegex(ValueError, "must use HTTPS"):
            validate_hindsight_settings(settings)

    def test_https_and_loopback_hindsight_urls_are_allowed(self) -> None:
        for base_url in (
            "https://provider.example",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ):
            with self.subTest(base_url=base_url):
                settings = Settings(
                    groq_api_key=None,
                    groq_model="openai/gpt-oss-120b",
                    hindsight_api_key="test-key",
                    hindsight_base_url=base_url,
                    hindsight_bank_id="test-bank",
                )
                self.assertTrue(settings.hindsight_configured)
                self.assertEqual(
                    validate_hindsight_settings(settings)[0], base_url
                )

    def test_hindsight_url_rejects_embedded_credentials_and_invalid_ports(self) -> None:
        for base_url in (
            "https://user:password@provider.example",
            "https://provider.example:invalid",
            "https://[malformed",
        ):
            with self.subTest(base_url=base_url):
                settings = Settings(
                    groq_api_key=None,
                    groq_model="openai/gpt-oss-120b",
                    hindsight_api_key="test-key",
                    hindsight_base_url=base_url,
                    hindsight_bank_id="test-bank",
                )
                self.assertFalse(settings.hindsight_configured)
                with self.assertRaises(ValueError):
                    validate_hindsight_settings(settings)


class HindsightMemoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.customer = SAMPLE_CUSTOMERS["Alex Morgan — TechNova"]
        self.client = Mock()
        self.client.retain.return_value = SimpleNamespace(success=True)
        verified = verified_memory(
            self.customer, "Alex prioritizes staff-time savings."
        )
        self.client.recall.return_value = SimpleNamespace(
            results=[verified]
        )
        self.client.reflect.return_value = SimpleNamespace(
            text="The latest recorded priority is staff-time savings.",
            based_on=SimpleNamespace(
                memories=[verified]
            ),
        )

    def test_retain_is_customer_tagged_and_retry_idempotent(self) -> None:
        first_id = retain_customer_memory(
            self.client,
            "dealmind-customers",
            self.customer,
            "priority_change",
            "Alex confirmed staff-time savings is the top priority.",
            provenance="user_confirmed",
        )
        second_id = retain_customer_memory(
            self.client,
            "dealmind-customers",
            self.customer,
            "priority_change",
            "Alex confirmed staff-time savings is the top priority.",
            provenance="user_confirmed",
        )
        self.assertEqual(first_id, second_id)
        self.assertEqual(self.client.retain.call_count, 2)
        self.assertEqual(
            self.client.retain.call_args.kwargs["tags"],
            [customer_memory_tag(self.customer), VERIFIED_EVIDENCE_TAG],
        )
        self.assertEqual(
            self.client.retain.call_args.kwargs["metadata"]["provenance"],
            "user_confirmed",
        )
        self.assertEqual(
            self.client.retain.call_args.kwargs["metadata"]["evidence_status"],
            "verified",
        )
        self.assertEqual(
            self.client.retain.call_args.kwargs["document_id"],
            build_memory_document_id(
                self.customer,
                "priority_change",
                "Alex confirmed staff-time savings is the top priority.",
            ),
        )

    def test_recall_and_reflect_use_strict_customer_scope(self) -> None:
        results = recall_customer_memories(
            self.client,
            "dealmind-customers",
            self.customer,
            "current priorities",
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(
            self.client.recall.call_args.kwargs["tags"],
            [customer_memory_tag(self.customer), VERIFIED_EVIDENCE_TAG],
        )
        self.assertEqual(
            self.client.recall.call_args.kwargs["tags_match"], "all_strict"
        )
        self.assertEqual(
            self.client.recall.call_args.kwargs["types"], ["world", "experience"]
        )

        reflection = reflect_on_customer(
            self.client,
            "dealmind-customers",
            self.customer,
            "What is the current top priority?",
        )
        self.assertIn("staff-time savings", reflection.text)
        self.assertEqual(
            self.client.reflect.call_args.kwargs["tags_match"], "all_strict"
        )
        self.assertEqual(
            self.client.reflect.call_args.kwargs["fact_types"],
            ["world", "experience"],
        )
        self.assertTrue(self.client.reflect.call_args.kwargs["include_facts"])

    def test_ai_generated_or_unprovenanced_memory_is_not_customer_evidence(self) -> None:
        legacy = SimpleNamespace(
            text="The assistant suggested meeting Friday.",
            metadata={
                "customer_id": self.customer["customer_id"],
                "provenance": "ai_generated",
                "evidence_status": "unverified",
            },
            tags=[customer_memory_tag(self.customer)],
        )
        self.assertFalse(is_verified_customer_memory(legacy, self.customer))
        self.client.recall.return_value.results = [
            verified_memory(self.customer, "Alex confirmed staff-time savings."),
            legacy,
        ]
        results = recall_customer_memories(
            self.client,
            "dealmind-customers",
            self.customer,
            "meeting schedule",
        )
        self.assertEqual(len(results), 1)

    def test_customer_memory_retrieval_rejects_another_customers_record(self) -> None:
        other = SAMPLE_CUSTOMERS["Priya Shah — Northstar Retail"]
        self.client.recall.return_value.results = [
            verified_memory(self.customer, "Alex's recorded priority."),
            verified_memory(other, "Priya's recorded priority."),
        ]
        results = recall_customer_memories(
            self.client,
            "dealmind-customers",
            self.customer,
            "customer priorities",
        )
        self.assertEqual(len(results), 1)
        self.assertIn("Alex", results[0].text)

    def test_ai_suggestions_cannot_be_retained_as_verified_memory(self) -> None:
        with self.assertRaisesRegex(ValueError, "Only user-confirmed"):
            retain_customer_memory(
                self.client,
                "dealmind-customers",
                self.customer,
                "assistant_exchange",
                "Suggested meeting on Friday.",
                provenance="ai_generated",
            )
        self.client.retain.assert_not_called()

    def test_hindsight_timeout_is_reported_as_a_memory_error(self) -> None:
        from src.memory import MemoryServiceError

        self.client.recall.side_effect = TimeoutError("simulated timeout")
        with self.assertRaises(MemoryServiceError):
            recall_customer_memories(
                self.client,
                "dealmind-customers",
                self.customer,
                "current priorities",
            )

    def test_customer_tags_and_document_ids_are_isolated(self) -> None:
        other = SAMPLE_CUSTOMERS["Priya Shah — Northstar Retail"]
        self.assertNotEqual(
            customer_memory_tag(self.customer), customer_memory_tag(other)
        )
        self.assertNotEqual(
            build_memory_document_id(self.customer, "note", "same note"),
            build_memory_document_id(other, "note", "same note"),
        )


class DealRiskTests(unittest.TestCase):
    def test_analysis_exposes_budget_delay_and_stakeholder_risks(self) -> None:
        alex = SAMPLE_CUSTOMERS["Alex Morgan — TechNova"]
        titles = {risk["title"] for risk in analyze_deal_risks(alex)}
        self.assertIn("Budget concern", titles)
        self.assertIn("Decision is delayed", titles)
        self.assertIn("Decision-maker not yet involved", titles)

    def test_sales_team_commitments_are_not_customer_commitments(self) -> None:
        alex = SAMPLE_CUSTOMERS["Alex Morgan — TechNova"]
        titles = {risk["title"] for risk in analyze_deal_risks(alex)}
        brief = build_meeting_brief(alex)

        self.assertEqual(alex["customer_commitments"], [])
        self.assertIn(
            "Sales team to provide a pricing breakdown",
            alex["sales_team_commitments"],
        )
        self.assertNotIn("No recorded next-step commitment", titles)
        self.assertIn(
            "**Customer commitments (CRM record)**\n- None recorded",
            brief,
        )
        self.assertIn(
            "**Sales-team commitments (CRM record; not customer commitments)**\n"
            "- Sales team to provide a pricing breakdown",
            brief,
        )


class LocalStorageTests(unittest.TestCase):
    def test_interactions_are_deduplicated_and_sync_status_is_persisted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.sqlite3"
            first = record_interaction(
                "customer-a",
                "meeting_summary",
                "  Confirmed next steps.  ",
                path,
                source_type="user_confirmed",
            )
            duplicate = record_interaction(
                "customer-a",
                "meeting_summary",
                "Confirmed   next steps.",
                path,
                source_type="user_confirmed",
            )
            self.assertTrue(first["created"])
            self.assertFalse(duplicate["created"])
            self.assertEqual(first["id"], duplicate["id"])
            update_memory_status(first["id"], "synced", path=path)
            self.assertEqual(count_interactions("customer-a", path), 1)
            saved = list_interactions("customer-a", path=path)
            self.assertEqual(saved[0]["memory_status"], "synced")
            self.assertEqual(saved[0]["source_type"], "user_confirmed")

    def test_ai_suggestions_persist_separately_from_customer_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.sqlite3"
            saved = record_ai_suggestion(
                "customer-a",
                "What next?",
                "Suggestion: demonstrate the analytics workflow.",
                path,
            )
            self.assertEqual(saved["source_type"], "ai_generated")
            self.assertEqual(list_interactions("customer-a", path=path), [])
            reopened = list_ai_suggestions("customer-a", path=path)
            self.assertEqual(len(reopened), 1)
            self.assertEqual(reopened[0]["question"], "What next?")

    def test_legacy_exchanges_are_migrated_without_deleting_them(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.sqlite3"
            connection = sqlite3.connect(path)
            try:
                with connection:
                    connection.execute(
                        """
                        CREATE TABLE interactions (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            customer_id TEXT NOT NULL,
                            interaction_type TEXT NOT NULL,
                            content TEXT NOT NULL,
                            content_hash TEXT NOT NULL,
                            created_at TEXT NOT NULL,
                            memory_status TEXT NOT NULL DEFAULT 'pending'
                                CHECK (memory_status IN ('pending', 'synced', 'failed')),
                            memory_error TEXT,
                            UNIQUE(customer_id, content_hash)
                        )
                        """
                    )
                    connection.execute(
                        """
                        INSERT INTO interactions
                            (customer_id, interaction_type, content, content_hash,
                             created_at, memory_status)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            "customer-a",
                            "assistant_exchange",
                            "Customer question: When next?\n"
                            "DealMind recommendation (AI-generated suggestion, not a "
                            "customer fact):\nSuggest asking about next steps.",
                            "hash-a",
                            "2026-01-01T00:00:00+00:00",
                            "synced",
                        ),
                    )
            finally:
                connection.close()

            initialize_store(path)
            legacy = list_interactions("customer-a", path=path)
            suggestions = list_ai_suggestions("customer-a", path=path)
            self.assertEqual(len(legacy), 1)
            self.assertEqual(legacy[0]["source_type"], "ai_generated")
            self.assertEqual(legacy[0]["memory_status"], "synced")
            self.assertEqual(
                count_interactions(
                    "customer-a", path=path, source_type="user_confirmed"
                ),
                0,
            )
            self.assertEqual(len(suggestions), 1)
            self.assertEqual(suggestions[0]["question"], "When next?")
            self.assertIn("Suggest asking", suggestions[0]["recommendation"])


class GroqAgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.customer = SAMPLE_CUSTOMERS["Alex Morgan — TechNova"]
        self.settings = Settings(
            groq_api_key="test-key",
            groq_model="openai/gpt-oss-120b",
            hindsight_api_key=None,
            hindsight_base_url=None,
            hindsight_bank_id="dealmind-customers",
        )

    def test_contextual_answer_uses_configured_model_and_memory(self) -> None:
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="Suggestion: demonstrate staff-time savings."
                    )
                )
            ]
        )
        memory = verified_memory(
            self.customer, "Alex prioritizes staff-time savings."
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            answer = get_agent_response(
                "What should I show next?", self.customer, [memory]
            )

        self.assertIn("Suggestion", answer)
        call = fake_client.chat.completions.create.call_args.kwargs
        self.assertEqual(call["model"], "openai/gpt-oss-120b")
        prompt = call["messages"][1]["content"]
        self.assertIn("Alex prioritizes staff-time savings.", prompt)
        self.assertIn("Verified CRM record", prompt)
        self.assertNotIn("Priya Shah", prompt)

    def test_commitment_ownership_is_explicit_in_ai_context_and_evidence(self) -> None:
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=(
                            "## Recorded Customer Evidence\n"
                            "- No customer commitments are recorded.\n"
                            "## AI-Generated Recommendations\n"
                            "- Share the pricing breakdown with Alex."
                        )
                    )
                )
            ]
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            answer = get_agent_response(
                "Summarize the commitments.", self.customer
            )

        messages = fake_client.chat.completions.create.call_args.kwargs["messages"]
        self.assertIn(
            "Customer commitments (CRM record): Not recorded.",
            messages[1]["content"],
        )
        self.assertIn(
            "Sales-team commitments (CRM record; not customer commitments): "
            "Sales team to provide a pricing breakdown",
            messages[1]["content"],
        )
        self.assertIn(
            "A sales-team commitment is an obligation of the selling team",
            messages[0]["content"],
        )
        customer_with_commitment = dict(self.customer)
        customer_with_commitment["customer_commitments"] = [
            "Customer confirmed the revised license count."
        ]
        verified_evidence = verified_customer_evidence_text(
            customer_with_commitment
        )
        self.assertIn(
            "Customer confirmed the revised license count.",
            verified_evidence,
        )
        self.assertNotIn("Sales team to provide a pricing breakdown", verified_evidence)
        self.assertIn(
            "**Sales-team commitments (not customer commitments) (CRM record):** "
            "Sales team to provide a pricing breakdown",
            answer,
        )

    def test_unverified_follow_up_date_is_labeled_and_not_grounded(self) -> None:
        customer = dict(self.customer)
        customer["suggested_follow_up_date"] = "2032-01-02"
        context = verified_customer_evidence_text(customer)
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="Suggestion: consider asking Alex for a suitable date."
                    )
                )
            ]
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            get_agent_response("What next?", customer)
        prompt = fake_client.chat.completions.create.call_args.kwargs["messages"][1][
            "content"
        ]
        self.assertIn("not customer evidence", prompt)
        self.assertIn("2032-01-02", prompt)
        self.assertNotIn("2032-01-02", context)

    def test_verified_facts_survive_unsupported_meeting_date_recommendation(self) -> None:
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=(
                            "## Recorded Customer Evidence\n"
                            "- Alex requires analytics and implementation support.\n"
                            "## AI-Generated Recommendations\n"
                            "- Schedule a meeting on Friday, September 11, 2027.\n"
                            "- Demonstrate measurable staff-time savings."
                        )
                    )
                )
            ]
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            answer = get_agent_response(
                "List requirements and next steps.", self.customer
            )

        self.assertIn("## Recorded Customer Evidence", answer)
        self.assertIn("Advanced analytics dashboard", answer)
        self.assertIn("Implementation support", answer)
        self.assertIn("## AI-Generated Recommendations", answer)
        self.assertIn("Demonstrate measurable staff-time savings.", answer)
        self.assertNotIn("September 11", answer)
        self.assertIn("were omitted", answer)

    def test_verified_facts_survive_unsupported_pricing_deadline(self) -> None:
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=(
                            "## Recorded Customer Evidence\n"
                            "- Alex raised a budget objection.\n"
                            "## AI-Generated Recommendations\n"
                            "- The pricing proposal deadline is March 30, 2027.\n"
                            "- Explain the measurable value behind the price."
                        )
                    )
                )
            ]
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            answer = get_agent_response("Summarize objections.", self.customer)

        self.assertIn("Current price is above the expected budget", answer)
        self.assertIn("Explain the measurable value behind the price.", answer)
        self.assertNotIn("March 30", answer)
        self.assertIn("AI-Generated Recommendations", answer)

    def test_factual_answer_without_unsupported_claims_is_kept(self) -> None:
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=(
                            "## Recorded Customer Evidence\n"
                            "- Requirements include an analytics dashboard.\n"
                            "## AI-Generated Recommendations\n"
                            "- Demonstrate the analytics dashboard and its "
                            "staff-time savings."
                        )
                    )
                )
            ]
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            answer = get_agent_response(
                "What are the requirements?", self.customer
            )

        self.assertIn("Advanced analytics dashboard", answer)
        self.assertIn("Demonstrate the analytics dashboard", answer)
        self.assertNotIn("were omitted", answer)

    def test_meeting_proposal_without_confirmation_is_preserved_as_recommendation(
        self,
    ) -> None:
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=(
                            "## Recorded Customer Evidence\n"
                            "- No meeting is recorded.\n"
                            "## AI-Generated Recommendations\n"
                            "- Suggest asking Alex whether a short meeting would "
                            "help clarify the approval process."
                        )
                    )
                )
            ]
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            answer = get_agent_response(
                "What should I do about the meeting?", self.customer
            )

        self.assertIn(
            "Suggest asking Alex whether a short meeting would help", answer
        )
        self.assertIn("AI-Generated Recommendations", answer)
        self.assertNotIn("meeting is scheduled", answer.casefold())

    def test_unsupported_customer_commitment_is_removed_without_losing_facts(
        self,
    ) -> None:
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=(
                            "## Recorded Customer Evidence\n"
                            "- Alex has a pricing concern.\n"
                            "## AI-Generated Recommendations\n"
                            "- Alex agreed to approve the proposal.\n"
                            "- Ask Alex which approval steps remain."
                        )
                    )
                )
            ]
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            answer = get_agent_response(
                "What is the next step?", self.customer
            )

        self.assertIn("Current price is above the expected budget", answer)
        self.assertNotIn("Alex agreed to approve", answer)
        self.assertIn("Ask Alex which approval steps remain.", answer)

    def test_missing_customer_evidence_is_explicit_not_a_failed_answer(self) -> None:
        customer = {
            "customer_id": "empty-customer",
            "contact_name": "No Record",
            "company": "Unknown Co",
        }
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=(
                            "## Recorded Customer Evidence\n"
                            "- Not recorded.\n"
                            "## AI-Generated Recommendations\n"
                            "- Ask the customer to confirm their requirements."
                        )
                    )
                )
            ]
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            answer = get_agent_response("What are their requirements?", customer)

        self.assertIn("**Requirements (CRM record):** Not recorded.", answer)
        self.assertIn(
            "**Customer commitments (CRM record):** Not recorded.",
            answer,
        )
        self.assertIn(
            "Ask the customer to confirm their requirements.", answer
        )

    def test_cross_customer_memory_does_not_enter_response(self) -> None:
        other_customer = SAMPLE_CUSTOMERS["Priya Shah — Northstar Retail"]
        memories = [
            verified_memory(self.customer, "Alex confirmed analytics is important."),
            verified_memory(other_customer, "Priya requires inventory visibility."),
        ]
        rendered = format_recorded_customer_evidence(self.customer, memories)
        self.assertIn("Alex confirmed analytics is important.", rendered)
        self.assertNotIn("Priya", rendered)
        self.assertNotIn("inventory visibility", rendered)

    def test_missing_information_is_explicit_in_context_and_instructions(self) -> None:
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="Not recorded in verified customer evidence."
                    )
                )
            ]
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            answer = get_agent_response(
                "Is a meeting scheduled?", self.customer, memories=[]
            )
        messages = fake_client.chat.completions.create.call_args.kwargs["messages"]
        self.assertIn("Not recorded in verified customer evidence.", answer)
        self.assertIn(
            "No verified customer-specific Hindsight facts are recorded.",
            messages[1]["content"],
        )
        self.assertIn("Never claim a meeting is scheduled", messages[0]["content"])

    def test_missing_groq_credentials_fail_without_fallback(self) -> None:
        with patch(
            "src.ai_agent.get_settings",
            return_value=Settings(
                None,
                "openai/gpt-oss-120b",
                None,
                None,
                "dealmind-customers",
            ),
        ):
            with self.assertRaises(AgentConfigurationError):
                get_agent_response("Question", self.customer)

    def test_provider_error_is_not_returned_as_fake_success(self) -> None:
        fake_client = Mock()
        fake_client.chat.completions.create.side_effect = GroqError(
            "simulated provider failure"
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            with self.assertRaises(AgentRequestError):
                get_agent_response("Question", self.customer)

    def test_rate_limit_has_an_actionable_message(self) -> None:
        fake_client = Mock()
        response = httpx.Response(
            429,
            request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"),
        )
        fake_client.chat.completions.create.side_effect = RateLimitError(
            "rate limited", response=response, body=None
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            with self.assertRaisesRegex(AgentRequestError, "rate limit"):
                get_agent_response("Question", self.customer)

    def test_empty_provider_response_is_rejected(self) -> None:
        fake_client = Mock()
        fake_client.chat.completions.create.return_value = SimpleNamespace(
            choices=[]
        )
        with patch("src.ai_agent.get_settings", return_value=self.settings), patch(
            "src.ai_agent.Groq", return_value=fake_client
        ):
            with self.assertRaises(AgentResponseError):
                get_agent_response("Question", self.customer)


class ApplicationStartupTests(unittest.TestCase):
    def test_private_application_starts_without_provider_calls(self) -> None:
        from streamlit.testing.v1 import AppTest

        app_path = Path(__file__).resolve().parents[1] / "private_app.py"
        with tempfile.TemporaryDirectory() as directory:
            temporary_db = Path(directory) / "startup.sqlite3"
            with patch.dict(
                os.environ,
                {
                    "DEALMIND_DB_PATH": str(temporary_db),
                    "DEALMIND_ALLOW_PRIVATE_LOCAL_MODE": "1",
                },
            ):
                app = AppTest.from_file(str(app_path), default_timeout=20).run()
                self.assertFalse(temporary_db.exists())
        self.assertFalse(app.exception)
        self.assertTrue(any("Sales overview" in title.value for title in app.title))
        metric_labels = {metric.label for metric in app.metric}
        self.assertEqual(
            metric_labels,
            {"Total customers", "Active deals", "Deals at risk", "Follow-ups due"},
        )
        self.assertTrue(
            any(
                "Try the fictional memory demo" in title.value
                for title in app.subheader
            )
        )

    def test_blank_memory_queries_do_not_call_hindsight(self) -> None:
        from streamlit.testing.v1 import AppTest

        app_path = Path(__file__).resolve().parents[1] / "private_app.py"
        with tempfile.TemporaryDirectory() as directory:
            temporary_db = Path(directory) / "memory.sqlite3"
            with patch.dict(
                os.environ,
                {
                    "DEALMIND_DB_PATH": str(temporary_db),
                    "DEALMIND_ALLOW_PRIVATE_LOCAL_MODE": "1",
                },
            ), patch("src.memory.create_hindsight_client") as create_client, patch(
                "src.memory.recall_customer_memories"
            ) as recall, patch("src.memory.reflect_on_customer") as reflect:
                app = AppTest.from_file(str(app_path), default_timeout=20).run()
                app.selectbox(key="workspace_page").select("Persistent memory").run()

                app.text_input(key="memory_recall_query").set_value("")
                app.button(key="memory_recall_submit").click().run()
                self.assertTrue(
                    any(
                        "Enter a search question" in warning.value
                        for warning in app.warning
                    )
                )

                app.text_input(key="memory_reflect_query").set_value("")
                app.button(key="memory_reflect_submit").click().run()
                self.assertTrue(
                    any(
                        "Enter a question before asking Hindsight" in warning.value
                        for warning in app.warning
                    )
                )

                create_client.assert_not_called()
                recall.assert_not_called()
                reflect.assert_not_called()

    def test_unconfirmed_interaction_is_not_saved_or_sent_to_hindsight(self) -> None:
        from streamlit.testing.v1 import AppTest

        app_path = Path(__file__).resolve().parents[1] / "private_app.py"
        with tempfile.TemporaryDirectory() as directory:
            temporary_db = Path(directory) / "consent.sqlite3"
            with patch.dict(
                os.environ,
                {
                    "DEALMIND_DB_PATH": str(temporary_db),
                    "DEALMIND_ALLOW_PRIVATE_LOCAL_MODE": "1",
                },
            ), patch("src.storage.record_interaction") as record_interaction, patch(
                "src.memory.create_hindsight_client"
            ) as create_client:
                app = AppTest.from_file(str(app_path), default_timeout=20).run()
                app.selectbox(key="workspace_page").select("Customer intelligence").run()
                app.text_area(key="interaction_content").set_value(
                    "Synthetic customer note for an offline consent test."
                )
                app.button(key="save_interaction_submit").click().run()

                self.assertTrue(
                    any(
                        "Confirm that these notes are customer evidence"
                        in warning.value
                        for warning in app.warning
                    )
                )
                record_interaction.assert_not_called()
                create_client.assert_not_called()

    def test_local_storage_error_is_not_shown_with_internal_details(self) -> None:
        from streamlit.testing.v1 import AppTest

        app_path = Path(__file__).resolve().parents[1] / "private_app.py"
        with tempfile.TemporaryDirectory() as directory:
            temporary_db = Path(directory) / "storage-error.sqlite3"
            with patch.dict(
                os.environ,
                {
                    "DEALMIND_DB_PATH": str(temporary_db),
                    "DEALMIND_ALLOW_PRIVATE_LOCAL_MODE": "1",
                },
            ), patch(
                "src.storage.record_interaction",
                side_effect=sqlite3.OperationalError("private database path"),
            ):
                app = AppTest.from_file(str(app_path), default_timeout=20).run()
                app.selectbox(key="workspace_page").select("Customer intelligence").run()
                app.text_area(key="interaction_content").set_value(
                    "Synthetic customer note for a storage error test."
                )
                app.checkbox(key="interaction_evidence_confirmed").set_value(True)
                app.button(key="save_interaction_submit").click().run()

                errors = [error.value for error in app.error]
                self.assertTrue(
                    any(
                        "could not confirm the interaction's local storage" in error
                        for error in errors
                    )
                )
                self.assertFalse(any("private database path" in error for error in errors))

    def test_reflection_without_text_is_not_presented_as_success(self) -> None:
        from streamlit.testing.v1 import AppTest

        customer = SAMPLE_CUSTOMERS["Alex Morgan — TechNova"]
        reflection = SimpleNamespace(
            based_on=SimpleNamespace(
                memories=[
                    verified_memory(
                        customer, "Alex prioritized staff-time savings."
                    )
                ]
            )
        )
        app_path = Path(__file__).resolve().parents[1] / "private_app.py"
        with tempfile.TemporaryDirectory() as directory:
            temporary_db = Path(directory) / "reflection.sqlite3"
            with patch.dict(
                os.environ,
                {
                    "DEALMIND_DB_PATH": str(temporary_db),
                    "DEALMIND_ALLOW_PRIVATE_LOCAL_MODE": "1",
                },
            ), patch("src.memory.create_hindsight_client"), patch(
                "src.memory.reflect_on_customer", return_value=reflection
            ):
                app = AppTest.from_file(str(app_path), default_timeout=20).run()
                app.selectbox(key="workspace_page").select("Persistent memory").run()
                app.text_input(key="memory_reflect_query").set_value(
                    "What changed in the customer's priorities?"
                )
                app.button(key="memory_reflect_submit").click().run()

                self.assertTrue(
                    any(
                        "Hindsight returned no usable reflection text" in error.value
                        for error in app.error
                    )
                )
                self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
