from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from re_agent.services import ResearchRequest, ResearchService

router = APIRouter(prefix="/research", tags=["research"])


class SingleSymbolResearchRequest(BaseModel):
    """单股票研究请求。"""

    symbol: str = Field(min_length=1, description="股票代码，例如 600519 或 600519.SH")
    market: str = Field(default="CN", description="市场代码，当前支持 CN")
    objective: str | None = Field(default=None, description="本次研究目标")


@lru_cache(maxsize=1)
def get_research_service() -> ResearchService:
    """返回默认研究服务实例。"""
    return ResearchService.create_default()


@router.post("/single-symbol")
def generate_single_symbol_research(
    request: SingleSymbolResearchRequest,
    service: ResearchService = Depends(get_research_service),
) -> dict:
    """生成单股票研究结果。"""
    try:
        result = service.generate_single_symbol_report(
            ResearchRequest(
                symbol=request.symbol,
                market=request.market,
                objective=request.objective,
            )
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return result.to_dict()
