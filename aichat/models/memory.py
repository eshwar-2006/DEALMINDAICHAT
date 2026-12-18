from pydantic import BaseModel

class Memory(BaseModel):
    id: int | None = None
    customer_id: int | None = None
    text: str
    category: str = "General"
    source: str = "Hindsight"
    created_at: str = ""
