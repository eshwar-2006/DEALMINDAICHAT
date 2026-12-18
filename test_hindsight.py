"""Live Hindsight API smoke test using an isolated, unverified test tag."""

import uuid

import aiohttp
from hindsight_client_api.exceptions import ApiException

from src.config import get_settings
from src.memory import (
    create_hindsight_client,
    customer_memory_tag,
    get_bank_id,
)


def main() -> None:
    settings = get_settings()
    customer = {
        "customer_id": f"integration-test-{uuid.uuid4().hex}",
        "contact_name": "Synthetic integration test",
        "company": "DealMind test fixture",
    }
    marker = f"synthetic test marker {uuid.uuid4().hex}"
    tag = customer_memory_tag(customer)
    test_tag = "evidence:test"
    client = create_hindsight_client(settings)

    try:
        retained = client.retain(
            bank_id=get_bank_id(settings),
            content=marker,
            context="Isolated integration-test fixture; not customer evidence.",
            metadata={
                "customer_id": customer["customer_id"],
                "provenance": "integration_test",
                "evidence_status": "unverified",
            },
            tags=[tag, test_tag],
        )
        if not retained.success:
            raise RuntimeError("Hindsight did not confirm the test record.")
        response = client.recall(
            bank_id=get_bank_id(settings),
            query=marker,
            tags=[tag, test_tag],
            tags_match="all_strict",
        )
    except (ApiException, aiohttp.ClientError, TimeoutError) as exc:
        print(f"Hindsight smoke test failed ({type(exc).__name__}).")
        raise SystemExit(1) from None
    finally:
        client.close()

    if not any(marker in result.text for result in response.results):
        raise SystemExit("Hindsight did not return the isolated test marker.")
    print("Hindsight storage and retrieval succeeded for an isolated test record.")


if __name__ == "__main__":
    main()
