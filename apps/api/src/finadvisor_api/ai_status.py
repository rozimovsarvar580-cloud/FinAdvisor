from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from finadvisor_api.ai_client import get_ai_provider_status
from finadvisor_api.auth import get_current_user
from finadvisor_api.models import User

router = APIRouter(prefix="/ai", tags=["ai"])


class AIStatusResponse(BaseModel):
    connected: bool
    provider: str
    model: str


@router.get("/status", response_model=AIStatusResponse)
def get_ai_status(
    _user: Annotated[User, Depends(get_current_user)],
) -> AIStatusResponse:
    provider_status = get_ai_provider_status()
    return AIStatusResponse(
        connected=provider_status.connected,
        provider=provider_status.provider,
        model=provider_status.model,
    )
