from decimal import Decimal
from typing import Optional, Literal
from pydantic import BaseModel, Field, field_validator

def _limpar_opcional(v: Optional[str]) -> Optional[str]:
    if v and v.strip():
        return v.strip()
    return None

class ClienteCreate(BaseModel):
    nome: str = Field(..., min_length=3, max_length=150)
    cpf_cnpj: Optional[str] = Field(None, max_length=18)
    telefone: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = Field(None, max_length=255)
    endereco: Optional[str] = None

    @field_validator("nome")
    @classmethod
    def limpar_nome(cls, v: str) -> str:
        return v.strip()

    @field_validator("cpf_cnpj", "telefone", "email", "endereco")
    @classmethod
    def limpar_campos(cls, v: Optional[str]) -> Optional[str]:
        return _limpar_opcional(v)

class FornecedorCreate(BaseModel):
    razao_social: str = Field(..., min_length=3, max_length=150)
    cnpj: Optional[str] = Field(None, max_length=18)
    telefone: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = Field(None, max_length=255)
    endereco: Optional[str] = None

    @field_validator("razao_social")
    @classmethod
    def limpar_razao(cls, v: str) -> str:
        return v.strip()

    @field_validator("cnpj", "telefone", "email", "endereco")
    @classmethod
    def limpar_campos(cls, v: Optional[str]) -> Optional[str]:
        return _limpar_opcional(v)

class MarcaCreate(BaseModel):
    nome: str = Field(..., min_length=2, max_length=80)

    @field_validator("nome")
    @classmethod
    def limpar_nome(cls, v: str) -> str:
        return v.strip()


class ModeloCelularCreate(BaseModel):
    marca_id: int = Field(..., gt=0)
    nome: str = Field(..., min_length=2, max_length=100)

    @field_validator("nome")
    @classmethod
    def limpar_nome(cls, v: str) -> str:
        return v.strip()


class CategoriaCreate(BaseModel):
    nome: str = Field(..., min_length=2, max_length=80)

    @field_validator("nome")
    @classmethod
    def limpar_nome(cls, v: str) -> str:
        return v.strip()


class ServicoCreate(BaseModel):
    nome: str = Field(..., min_length=3, max_length=100)
    preco_padrao: Decimal = Field(default=Decimal("0.00"), ge=0)

    @field_validator("nome")
    @classmethod
    def limpar_nome(cls, v: str) -> str:
        return v.strip()


class TipoDefeitoCreate(BaseModel):
    nome: str = Field(..., min_length=3, max_length=100)

    @field_validator("nome")
    @classmethod
    def limpar_nome(cls, v: str) -> str:
        return v.strip()


class ProdutoBaseCreate(BaseModel):
    tipo: Literal["aparelho", "acessorio", "peca"]
    nome: str = Field(..., min_length=3, max_length=150)
    sku: Optional[str] = Field(None, max_length=50)
    categoria_id: Optional[int] = None
    preco_venda: Decimal = Field(default=Decimal("0.00"), ge=0)
    estoque_minimo: int = Field(default=0, ge=0)

    # Campos específicos: aparelho_modelo
    modelo_celular_id: Optional[int] = None
    armazenamento_gb: Optional[int] = Field(None, gt=0)
    ram_gb: Optional[int] = Field(None, gt=0)
    cor: Optional[str] = Field(None, max_length=40)

    # Campos específicos: acessorio / peca
    componente: Optional[str] = Field(None, max_length=60)
    descricao: Optional[str] = None
    modelos_compativeis_ids: list[int] = Field(default_factory=list)

    @field_validator("nome")
    @classmethod
    def limpar_nome(cls, v: str) -> str:
        return v.strip()

    @field_validator("sku", "cor", "componente", "descricao")
    @classmethod
    def limpar_opcionais(cls, v: Optional[str]) -> Optional[str]:
        return _limpar_opcional(v)