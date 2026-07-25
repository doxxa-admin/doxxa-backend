from typing import Any

from sqlmodel import SQLModel

class BaseResponse(SQLModel):
    data: Any
    token: str | None