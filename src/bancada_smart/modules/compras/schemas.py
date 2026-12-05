import re
from datetime import date
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class AparelhoUnidadeEntrada(BaseModel):
    imei: str = Field(..., min_length=15, max_length=15)
    numero_serie: Optional[str] = Field(None, max_length=50)
    condicao: Literal["novo", "usado"] = "novo"
    preco_venda: Optional[Decimal] = Field(None, ge=0)

    @field_validator("imei")
    @classmethod
    def validar_imei(cls, v: str) -> str:
        limpo = v.strip()
        if not re.fullmatch(r"[0-9]{15}", limpo):
            raise ValueError(f"IMEI '{v}' inválido: deve conter exatamente 15 dígitos numéricos.")
        return limpo


class ItemCompraCreate(BaseModel):
    produto_id: int = Field(..., gt=0)
    quantidade: int = Field(..., gt=0)
    custo_unitario: Decimal = Field(..., ge=0)
    unidades_aparelho: list[AparelhoUnidadeEntrada] = Field(default_factory=list)


class CompraCreate(BaseModel):
    fornecedor_id: int = Field(..., gt=0)
    numero_documento: Optional[str] = Field(None, max_length=50)
    condicao_pagamento: Literal["a_vista", "a_prazo"]
    num_parcelas: int = Field(default=1, ge=1)
    primeiro_vencimento: date = Field(default_factory=date.today)
    observacao: Optional[str] = None
    itens: list[ItemCompraCreate] = Field(..., min_length=1)

    @model_validator(mode="after")
    def validar_condicao_pagamento(self) -> "CompraCreate":
        if self.condicao_pagamento == "a_vista" and self.num_parcelas != 1:
            raise ValueError("Compras à vista devem ter exatamente 1 parcela.")
        return self