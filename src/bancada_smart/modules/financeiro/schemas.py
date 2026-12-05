from datetime import date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field


class DespesaAvulsaCreate(BaseModel):
    descricao: str = Field(..., min_length=3, max_length=200)
    fornecedor_id: Optional[int] = None
    valor: Decimal = Field(..., gt=0)
    vencimento: date
    pago_agora: bool = False