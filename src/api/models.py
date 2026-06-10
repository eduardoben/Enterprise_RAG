from pydantic import BaseModel, Field
from typing import List, Optional

class Message(BaseModel):
    role: str = Field(..., description="Role of the sender (e.g., user, assistant, system)")
    content: str = Field(..., description="Content of the message")

class ChatRequest(BaseModel):
    message: str = Field(..., description="The new message from the user")
    scenario: Optional[str] = Field("conversational_rag", description="The active scenario YAML configuration to load")
    session_id: Optional[str] = Field(None, description="Optional session ID for stateful chats")
    history: Optional[List[Message]] = Field(None, description="Optional history for stateless chats")
    language: Optional[str] = Field("en", description="Target UI language explicitly provided by the frontend")

class ChatResponse(BaseModel):
    session_id: str
    response: str
