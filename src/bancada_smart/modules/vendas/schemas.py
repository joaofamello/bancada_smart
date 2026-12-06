import re
from datetime import date
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class ItemVendaCreate(BaseModel):
    produto_id: int = Field(..., gt=0)
    aparelho_unidade_id: Optional[int] = None
    quantidade: int = Field(..., gt=0)
    preco_unitario: Decimal = Field(..., ge=0)

    @model_validator(mode="after")
    def validar_unidade_aparelho(self) -> "ItemVendaCreate":
        if self.aparelho_unidade_id is not None and self.quantidade != 1:
            raise ValueError("Unidade física de aparelho (IMEI) deve ter quantidade igual a 1.")
        return self


class TrocaAparelhoCreate(BaseModel):
    produto_id: int = Field(..., gt=0)  # Catálogo aparelho_modelo correspondente ao usado
    imei: str = Field(..., min_length=15, max_length=15)
    numero_serie: Optional[str] = Field(None, max_length=50)
    valor_avaliado: Decimal = Field(..., gt=0)
    preco_revenda_sugerido: Optional[Decimal] = Field(None, ge=0)
    estado_aparelho: Optional[str] = None

    @field_validator("imei")
    @classmethod
    def validar_imei(cls, v: str) -> str:
        limpo = v.strip()
        if not re.fullmatch(r"[0-9]{15}", limpo):
            raise ValueError("O IMEI do aparelho da troca deve conter 15 dígitos numéricos.")
        return limpo


class VendaCreate(BaseModel):
    cliente_id: int = Field(..., gt=0)
    desconto_valor: Decimal = Field(default=Decimal("0.00"), ge=0)
    forma_pagamento: Optional[Literal["dinheiro_pix", "cartao"]] = None
    num_parcelas: int = Field(default=1, ge=1)
    primeiro_vencimento: date = Field(default_factory=date.today)
    observacao: Optional[str] = None
    itens: list[ItemVendaCreate] = Field(..., min_length=1)
    troca: Optional[TrocaAparelhoCreate] = None

    @model_validator(mode="after")
    def validar_pagamento(self) -> "VendaCreate":
        if self.forma_pagamento == "dinheiro_pix" and self.num_parcelas != 1:
            raise ValueError("Pagamento em Dinheiro/PIX deve ter 1 parcela.")
        return self