from .hindsight_service import HindsightService

class MemoryManager:
    def __init__(self):
        self.hindsight = HindsightService()

    def retain_interaction(self, customer_id, summary, category="Interaction"):
        return self.hindsight.retain(customer_id, summary, category)

    def recall_context(self, customer_id, query):
        return self.hindsight.recall(customer_id, query)

    def format_context(self, memories):
        if not memories:
            return "No relevant historical memories were retrieved."
        return "\n".join(
            f"- [{m.get('category', 'General')}] "
            f"{m.get('customer_name', '') + ': ' if m.get('customer_name') else ''}"
            f"{m['text']} (Source: {m.get('source', 'Unknown')})"
            for m in memories
        )
