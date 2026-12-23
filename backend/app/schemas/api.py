from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    question: str = Field(..., max_length=4000)
    conversation_id: str | None = None

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Question must not be empty.")
        return v


class SourceRef(BaseModel):
    document_id: str
    filename: str
    page: int | None = None
    section: str | None = None
    snippet: str
    score: float


class ChatResponse(BaseModel):
    conversation_id: str
    message_id: int
    answer: str
    category: str  # answered | not_covered | out_of_scope | no_documents
    sources: list[SourceRef]
    top_score: float | None = None


class DocumentOut(BaseModel):
    id: str
    filename: str
    status: str
    error: str | None = None
    page_count: int = 0
    chunk_count: int = 0
    file_size: int = 0
    created_at: str
    updated_at: str


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    category: str | None = None
    sources: list[SourceRef] = []
    created_at: str


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    token: str
    username: str
    expires_in_seconds: int
