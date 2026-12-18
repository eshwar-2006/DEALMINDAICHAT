"""Customer-scoped Hindsight memory operations."""

import hashlib
import re
from typing import Any

import aiohttp
from hindsight_client import Hindsight
from hindsight_client_api.exceptions import ApiException

from src.config import Settings, get_settings, validate_hindsight_settings

VERIFIED_EVIDENCE_TAG = "evidence:verified"
VERIFIED_PROVENANCE = frozenset({"user_confirmed", "verified_crm"})


class MemoryConfigurationError(RuntimeError):
    """Raised when Hindsight settings are missing or invalid."""


class MemoryServiceError(RuntimeError):
    """Raised when Hindsight cannot complete an operation."""


def create_hindsight_client(settings: Settings | None = None) -> Hindsight:
    settings = settings or get_settings()
    try:
        base_url, api_key, _ = validate_hindsight_settings(settings)
    except ValueError as exc:
        raise MemoryConfigurationError(str(exc)) from exc

    return Hindsight(base_url=base_url, api_key=api_key, timeout=30.0)


def get_bank_id(settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    try:
        _, _, bank_id = validate_hindsight_settings(settings)
    except ValueError as exc:
        raise MemoryConfigurationError(str(exc)) from exc
    return bank_id


def customer_memory_tag(customer: dict[str, Any]) -> str:
    customer_id = str(customer.get("customer_id", "")).strip()
    if not customer_id:
        raise ValueError("Customer record is missing its stable customer_id.")
    tag_id = re.sub(r"[^a-zA-Z0-9_-]+", "-", customer_id).strip("-")
    if not tag_id:
        raise ValueError("Customer record has an invalid customer_id.")
    return f"customer:{tag_id}"


def is_verified_customer_memory(memory: Any, customer: dict[str, Any]) -> bool:
    """Accept only explicitly sourced evidence carrying both required tags."""
    metadata = getattr(memory, "metadata", None)
    if not isinstance(metadata, dict):
        return False

    tags = set(getattr(memory, "tags", None) or [])
    required_tags = {customer_memory_tag(customer), VERIFIED_EVIDENCE_TAG}
    return (
        metadata.get("customer_id") == str(customer.get("customer_id", ""))
        and metadata.get("provenance") in VERIFIED_PROVENANCE
        and metadata.get("evidence_status") == "verified"
        and required_tags.issubset(tags)
    )


def filter_verified_customer_memories(
    memories: list[Any], customer: dict[str, Any]
) -> list[Any]:
    return [
        memory
        for memory in memories
        if is_verified_customer_memory(memory, customer)
    ]


def build_memory_document_id(
    customer: dict[str, Any], interaction_type: str, content: str
) -> str:
    """Use a stable ID so retrying the same interaction replaces, not duplicates."""
    customer_id = str(customer.get("customer_id", "")).strip()
    if not customer_id:
        raise ValueError("Customer record is missing its stable customer_id.")
    normalized = " ".join(content.split())
    digest = hashlib.sha256(
        f"{customer_id}\0{interaction_type.strip()}\0{normalized}".encode("utf-8")
    ).hexdigest()
    return f"dealmind-{customer_id}-{digest}"


def retain_customer_memory(
    client: Hindsight,
    bank_id: str,
    customer: dict[str, Any],
    interaction_type: str,
    content: str,
    *,
    provenance: str,
) -> str:
    normalized = content.strip()
    if not normalized:
        raise ValueError("Memory content must not be empty.")
    if provenance not in VERIFIED_PROVENANCE:
        raise ValueError(
            "Only user-confirmed information or verified CRM records can be "
            "retained as customer evidence."
        )
    if interaction_type == "assistant_exchange":
        raise ValueError("AI-generated assistant exchanges are not customer evidence.")

    document_id = build_memory_document_id(customer, interaction_type, normalized)
    customer_name = customer.get("contact_name", "Unknown customer")
    company = customer.get("company", "Unknown company")
    provenance_label = provenance.replace("_", " ")
    try:
        response = client.retain(
            bank_id=bank_id,
            content=(
                f"Customer: {customer_name} at {company}\n"
                f"Evidence source: {provenance_label}\n"
                f"Record type: {interaction_type}\n"
                f"Verified customer evidence:\n{normalized}"
            ),
            context=f"Sales interaction with {company}",
            document_id=document_id,
            update_mode="replace",
            metadata={
                "customer_id": str(customer["customer_id"]),
                "customer_name": str(customer_name),
                "company": str(company),
                "interaction_type": interaction_type,
                "provenance": provenance,
                "evidence_status": "verified",
            },
            tags=[customer_memory_tag(customer), VERIFIED_EVIDENCE_TAG],
        )
    except (ApiException, aiohttp.ClientError, TimeoutError) as exc:
        raise MemoryServiceError(
            "Hindsight could not save this interaction. Check the connection, "
            "API key, bank access, and try again."
        ) from exc

    if not response.success:
        raise MemoryServiceError("Hindsight did not confirm that the memory was saved.")
    return document_id


def recall_customer_memories(
    client: Hindsight,
    bank_id: str,
    customer: dict[str, Any],
    query: str,
) -> list[Any]:
    normalized_query = query.strip()
    if not normalized_query:
        raise ValueError("Enter a memory search query.")

    customer_name = customer.get("contact_name", "Unknown customer")
    company = customer.get("company", "Unknown company")
    try:
        response = client.recall(
            bank_id=bank_id,
            query=f"Customer {customer_name} at {company}: {normalized_query}",
            budget="mid",
            max_tokens=1800,
            types=["world", "experience"],
            tags=[customer_memory_tag(customer), VERIFIED_EVIDENCE_TAG],
            tags_match="all_strict",
        )
    except (ApiException, aiohttp.ClientError, TimeoutError) as exc:
        raise MemoryServiceError(
            "Hindsight could not retrieve memories. Check the connection, "
            "API key, and bank access, then try again."
        ) from exc
    return filter_verified_customer_memories(list(response.results), customer)


def reflect_on_customer(
    client: Hindsight,
    bank_id: str,
    customer: dict[str, Any],
    question: str,
) -> Any:
    normalized_question = question.strip()
    if not normalized_question:
        raise ValueError("Enter a question for Hindsight reflect.")

    customer_name = customer.get("contact_name", "Unknown customer")
    company = customer.get("company", "Unknown company")
    try:
        return client.reflect(
            bank_id=bank_id,
            query=(
                f"Based only on verified customer evidence about "
                f"{customer_name} at {company}, "
                f"answer this sales question: {normalized_question}. "
                "Distinguish a proposed date from a confirmed meeting or deadline. "
                "If the evidence does not explicitly confirm a meeting or pricing "
                "deadline, say it is not recorded. Do not invent previous interactions."
            ),
            budget="mid",
            tags=[customer_memory_tag(customer), VERIFIED_EVIDENCE_TAG],
            tags_match="all_strict",
            fact_types=["world", "experience"],
            include_facts=True,
        )
    except (ApiException, aiohttp.ClientError, TimeoutError) as exc:
        raise MemoryServiceError(
            "Hindsight reflect could not complete. Check the connection, "
            "API key, and bank access, then try again."
        ) from exc
