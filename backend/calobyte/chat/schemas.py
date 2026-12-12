from uuid import UUID

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    # Id of the previous Gemini interaction; None starts a new conversation.
    interaction_id: str | None = Field(default=None, max_length=200)


class RecipeOut(BaseModel):
    # A recipe from the `recipes` table; id links to /recipes/{id}, macros are per serving.
    id: UUID
    meal: str
    title: str
    original_title: str
    category: str | None
    url: str | None
    ready_in_minutes: int | None
    servings: int | None
    calories: int | None
    protein_g: int | None
    carbs_g: int | None
    fat_g: int | None


class ChatResponse(BaseModel):
    message: str
    recipes: list[RecipeOut]
    interaction_id: str
