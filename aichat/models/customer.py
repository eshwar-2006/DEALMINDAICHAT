from pydantic import BaseModel, EmailStr, Field

class Customer(BaseModel):
    id: int | None = None
    company_name: str = Field(min_length=1)
    contact_person: str = ""
    email: str = ""
    industry: str = ""
    company_size: str = ""
    deal_value: float = 0
    deal_stage: str = "Prospect"
    priority: str = "Medium"
    rep: str = ""
    last_interaction: str = ""
    next_followup: str = ""
    preferences: str = ""
    known_objections: str = ""
    competitors: str = ""
    notes: str = ""
