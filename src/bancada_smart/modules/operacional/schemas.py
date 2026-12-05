import re
from datetime import date
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class AparelhoClienteCreate(BaseModel):
    cliente_id: int = Field(..., gt=0)
    modelo_celular_id: int = Field(..., gt=0)
    imei: Optional[str] = Field(None, max_length=15)
    cor: Optional[str] = Field(None, max_length=40)
    observacoes: Optional[str] = None

    @field_validator("imei")
    @classmethod
    def validar_imei_opcional(cls, v: Optional[str]) -> Optional[str]:
        if not v or not v.strip():
            return None
        limpo = v.strip()
        if not re.fullmatch(r"[0-9]{15}", limpo):
            raise ValueError("Se informado, o IMEI deve conter exatamente 15 dígitos numéricos.")
        return limpo


class OrdemServicoCreate(BaseModel):
    cliente_id: int = Field(..., gt=0)
    aparelho_cliente_id: int = Field(..., gt=0)
    tecnico_id: Optional[int] = None
    tipo_defeito_id: Optional[int] = None
    os_origem_id: Optional[int] = None
    defeito_relatado: str = Field(..., min_length=5)
    garantia_dias: int = Field(default=90, ge=0)
    cobrar: bool = True

    @field_validator("defeito_relatado")
    @classmethod
    def limpar_defeito(cls, v: str) -> str:
        return v.strip()


class ItemOsPecaCreate(BaseModel):
    os_id: int = Field(..., gt=0)
    peca_id: int = Field(..., gt=0)
    quantidade: int = Field(..., gt=0)
    preco_unitario: Decimal = Field(..., ge=0)


class ServicoOsCreate(BaseModel):
    os_id: int = Field(..., gt=0)
    servico_id: int = Field(..., gt=0)
    valor: Decimal = Field(..., ge=0)


class EntregarOsInput(BaseModel):
    os_id: int = Field(..., gt=0)
    desconto_valor: Decimal = Field(default=Decimal("0.00"), ge=0)
    forma_pagamento: Optional[Literal["dinheiro_pix", "cartao"]] = None
    num_parcelas: int = Field(default=1, ge=1)
    primeiro_vencimento: date = Field(default_factory=date.today)
    observacao: Optional[str] = None

    @model_validator(mode="after")
    def validar_parcelamento(self) -> "EntregarOsInput":
        if self.forma_pagamento == "dinheiro_pix" and self.num_parcelas != 1:
            raise ValueError("Pagamento em Dinheiro/PIX deve ser em 1 parcela.")
        return self