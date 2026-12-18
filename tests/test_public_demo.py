from __future__ import annotations

import ast
import os
import tempfile
import unittest
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from src.customer import SAMPLE_CUSTOMERS


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PUBLIC_APP = PROJECT_ROOT / "app.py"
PRIVATE_APP = PROJECT_ROOT / "private_app.py"


class PublicDemoTests(unittest.TestCase):
    def _guard_private_services(self, stack: ExitStack) -> dict[str, object]:
        targets = (
            "src.storage._connect",
            "src.storage.initialize_store",
            "src.storage.list_interactions",
            "src.storage.list_ai_suggestions",
            "src.storage.record_interaction",
            "src.storage.record_ai_suggestion",
            "src.storage.update_memory_status",
            "src.memory.create_hindsight_client",
            "src.memory.retain_customer_memory",
            "src.memory.recall_customer_memories",
            "src.memory.reflect_on_customer",
            "src.ai_agent.get_agent_response",
            "src.ai_agent.Groq",
            "src.config.get_settings",
            "hindsight_client.Hindsight",
        )
        return {
            target: stack.enter_context(patch(target))
            for target in targets
        }

    def test_public_actions_do_not_call_private_services_or_create_database(self) -> None:
        from streamlit.testing.v1 import AppTest

        original_customers = deepcopy(SAMPLE_CUSTOMERS)
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "must-not-exist.sqlite3"
            environment = {
                "DEALMIND_DB_PATH": str(database),
                "DEALMIND_ALLOW_PRIVATE_LOCAL_MODE": "1",
                "GROQ_API_KEY": "",
                "HINDSIGHT_API_KEY": "",
            }
            with patch.dict(os.environ, environment), ExitStack() as stack:
                guarded_services = self._guard_private_services(stack)
                app = AppTest.from_file(str(PUBLIC_APP), default_timeout=20).run()
                self.assertFalse(app.exception)

                pages = (
                    "Customer intelligence",
                    "AI sales assistant",
                    "Smart follow-ups",
                    "Meeting preparation",
                    "Deal risk analysis",
                    "Persistent memory",
                    "Settings",
                    "Executive dashboard",
                )
                page_selector = app.selectbox(key="workspace_page")
                for page in pages:
                    page_selector.select(page).run()
                    self.assertFalse(app.exception)
                    page_selector = app.selectbox(key="workspace_page")

                app.selectbox(key="workspace_page").select(
                    "Persistent memory"
                ).run()
                customer_id = SAMPLE_CUSTOMERS["Alex Morgan — TechNova"]["customer_id"]
                app.button(key=f"public_demo_learn_{customer_id}").click().run()
                app.button(key=f"public_demo_recall_button_{customer_id}").click().run()
                app.selectbox(key="workspace_page").select(
                    "AI sales assistant"
                ).run()
                app.chat_input(key=f"public_demo_chat_input_{customer_id}").set_value(
                    "How should I prepare?"
                ).run()
                self.assertTrue(
                    any(
                        "session-only demo memory says" in element.value.lower()
                        for element in app.markdown
                    )
                )
                self.assertTrue(
                    any("SIMULATED RESPONSE" in element.value for element in app.caption)
                )
                app.selectbox(key="workspace_page").select(
                    "Customer intelligence"
                ).run()
                self.assertEqual(len(app.text_area), 0)
                self.assertFalse(
                    any(
                        any(term in button.label.lower() for term in ("save", "edit", "create"))
                        for button in app.button
                    )
                )

                self.assertFalse(database.exists())
                self.assertEqual(SAMPLE_CUSTOMERS, original_customers)
                for service in guarded_services.values():
                    service.assert_not_called()

    def test_simulated_memory_is_explicit_and_isolated_between_sessions(self) -> None:
        from streamlit.testing.v1 import AppTest

        first_session = AppTest.from_file(str(PUBLIC_APP), default_timeout=20).run()
        customer_id = SAMPLE_CUSTOMERS["Alex Morgan — TechNova"]["customer_id"]
        first_session.selectbox(key="workspace_page").select(
            "Persistent memory"
        ).run()
        first_session.button(key=f"public_demo_learn_{customer_id}").click().run()
        first_session.button(key=f"public_demo_recall_button_{customer_id}").click().run()

        self.assertFalse(first_session.exception)
        self.assertTrue(
            any(
                "SIMULATED RECALL" in element.value
                and "NOT HINDSIGHT" in element.value
                for element in first_session.success
            )
        )
        self.assertTrue(
            any("implementation time" in element.value.lower() for element in first_session.markdown)
        )

        second_session = AppTest.from_file(str(PUBLIC_APP), default_timeout=20).run()
        second_session.selectbox(key="workspace_page").select(
            "Persistent memory"
        ).run()
        self.assertFalse(second_session.exception)
        self.assertFalse(
            any("SIMULATED RECALL" in element.value for element in second_session.success)
        )
        self.assertTrue(
            any(
                "no recorded priority" in element.value.lower()
                for element in second_session.info
            )
        )

    def test_public_entrypoint_does_not_import_private_integrations(self) -> None:
        source = PUBLIC_APP.read_text(encoding="utf-8")
        tree = ast.parse(source)
        forbidden_prefixes = (
            "sqlite3",
            "src.storage",
            "src.memory",
            "src.ai_agent",
            "src.config",
            "groq",
            "hindsight_client",
        )
        imported_modules = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.append(node.module)

        forbidden_imports = [
            module
            for module in imported_modules
            if any(
                module == prefix or module.startswith(prefix + ".")
                for prefix in forbidden_prefixes
            )
        ]
        self.assertEqual(forbidden_imports, [])
        self.assertNotIn("DEALMIND_ALLOW_PRIVATE_LOCAL_MODE", source)
        query_parameter_access = any(
            isinstance(node, ast.Attribute)
            and node.attr in {"query_params", "experimental_get_query_params"}
            for node in ast.walk(tree)
        )
        self.assertFalse(query_parameter_access)

    def test_private_entrypoint_fails_closed_without_operator_override(self) -> None:
        from streamlit.testing.v1 import AppTest

        with patch.dict(
            os.environ,
            {"DEALMIND_ALLOW_PRIVATE_LOCAL_MODE": ""},
            clear=False,
        ):
            app = AppTest.from_file(str(PRIVATE_APP), default_timeout=20).run()

        self.assertFalse(app.exception)
        self.assertTrue(
            any("controlled local environment" in error.value.lower() for error in app.error)
        )


if __name__ == "__main__":
    unittest.main()
