from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


class AjusteEstoqueCreate(BaseModel):
    produto_id: int = Field(..., gt=0)
    tipo: Literal["entrada", "saida"]
    quantidade: int = Field(..., gt=0)
    custo_unitario: Optional[Decimal] = Field(None, ge=0)
    observacao: str = Field(..., min_length=5, max_length=300)

    @field_validator("observacao")
    @classmethod
    def limpar_obs(cls, v: str) -> str:
        return v.strip()