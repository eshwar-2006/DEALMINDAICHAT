from pydantic import BaseModel, Field

class Interaction(BaseModel):
    id: int | None = None
    customer_id: int
    summary: str = Field(min_length=1)
    interaction_type: str = "Conversation"
    sentiment: str = "Neutral"
    occurred_at: str = ""
