from pydantic import BaseModel, Field


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=6, max_length=100)


class BudgetIn(BaseModel):
    category: str
    monthly_limit: float = Field(gt=0)

class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=300)