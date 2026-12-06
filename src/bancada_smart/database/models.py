from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Date, DateTime,
    ForeignKey, ForeignKeyConstraint, Identity, Integer,
    Numeric, String, Text, UniqueConstraint, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..database.db import Base

class Usuario(Base):
    __tablename__ = "usuario"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    google_sub: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    perfil: Mapped[str] = mapped_column(String(20), nullable=False, default="operador")
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    foto_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    ultimo_login_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("perfil IN ('admin', 'operador')", name="ck_usuario_perfil"),
        CheckConstraint("email = lower(email)", name="ck_usuario_email_minusculo"),
    )


class Cliente(Base):
    __tablename__ = "cliente"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    cpf_cnpj: Mapped[Optional[str]] = mapped_column(String(18), unique=True, nullable=True)
    telefone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    endereco: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)


class Fornecedor(Base):
    __tablename__ = "fornecedor"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    razao_social: Mapped[str] = mapped_column(String(150), nullable=False)
    cnpj: Mapped[Optional[str]] = mapped_column(String(18), unique=True, nullable=True)
    telefone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    endereco: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)


class Marca(Base):
    __tablename__ = "marca"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)

    modelos: Mapped[list["ModeloCelular"]] = relationship(back_populates="marca")


class ModeloCelular(Base):
    __tablename__ = "modelo_celular"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    marca_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("marca.id"), nullable=False)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)

    marca: Mapped["Marca"] = relationship(back_populates="modelos")

    __table_args__ = (
        UniqueConstraint("marca_id", "nome", name="uq_modelo_marca_nome"),
    )


class Categoria(Base):
    __tablename__ = "categoria"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)


class Servico(Base):
    __tablename__ = "servico"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    nome: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    preco_padrao: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("preco_padrao >= 0", name="ck_servico_preco_padrao"),
    )


class TipoDefeito(Base):
    __tablename__ = "tipo_defeito"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    nome: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)


class Produto(Base):
    __tablename__ = "produto"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    tipo: Mapped[str] = mapped_column(String(10), nullable=False)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    sku: Mapped[Optional[str]] = mapped_column(String(50), unique=True, nullable=True)
    categoria_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("categoria.id"), nullable=True)
    preco_venda: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    custo_medio: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    estoque_atual: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estoque_minimo: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)

    categoria: Mapped[Optional["Categoria"]] = relationship()
    aparelho_modelo: Mapped[Optional["AparelhoModelo"]] = relationship(back_populates="produto", uselist=False)
    acessorio: Mapped[Optional["Acessorio"]] = relationship(back_populates="produto", uselist=False)
    peca: Mapped[Optional["Peca"]] = relationship(back_populates="produto", uselist=False)

    __table_args__ = (
        CheckConstraint("tipo IN ('aparelho', 'acessorio', 'peca')", name="ck_produto_tipo"),
        CheckConstraint("preco_venda >= 0", name="ck_produto_preco_venda"),
        CheckConstraint("custo_medio >= 0", name="ck_produto_custo_medio"),
        CheckConstraint("estoque_atual >= 0", name="ck_produto_estoque_atual"),
        CheckConstraint("estoque_minimo >= 0", name="ck_produto_estoque_minimo"),
        UniqueConstraint("id", "tipo", name="uq_produto_id_tipo"),
    )


class AparelhoModelo(Base):
    __tablename__ = "aparelho_modelo"

    produto_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tipo: Mapped[str] = mapped_column(String(10), nullable=False, default="aparelho")
    modelo_celular_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("modelo_celular.id"), nullable=False)
    armazenamento_gb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ram_gb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cor: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)

    produto: Mapped["Produto"] = relationship(back_populates="aparelho_modelo")
    modelo_celular: Mapped["ModeloCelular"] = relationship()

    __table_args__ = (
        CheckConstraint("tipo = 'aparelho'", name="ck_aparelho_modelo_tipo"),
        CheckConstraint("armazenamento_gb > 0", name="ck_aparelho_armazenamento"),
        CheckConstraint("ram_gb > 0", name="ck_aparelho_ram"),
        ForeignKeyConstraint(["produto_id", "tipo"], ["produto.id", "produto.tipo"], name="fk_aparelho_modelo_produto"),
    )


class Acessorio(Base):
    __tablename__ = "acessorio"

    produto_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tipo: Mapped[str] = mapped_column(String(10), nullable=False, default="acessorio")
    cor: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    descricao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    produto: Mapped["Produto"] = relationship(back_populates="acessorio")

    __table_args__ = (
        CheckConstraint("tipo = 'acessorio'", name="ck_acessorio_tipo"),
        ForeignKeyConstraint(["produto_id", "tipo"], ["produto.id", "produto.tipo"], name="fk_acessorio_produto"),
    )


class Peca(Base):
    __tablename__ = "peca"

    produto_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tipo: Mapped[str] = mapped_column(String(10), nullable=False, default="peca")
    componente: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    descricao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    produto: Mapped["Produto"] = relationship(back_populates="peca")
    modelos_compativeis: Mapped[list["ModeloCelular"]] = relationship(secondary="peca_compatibilidade")

    __table_args__ = (
        CheckConstraint("tipo = 'peca'", name="ck_peca_tipo"),
        ForeignKeyConstraint(["produto_id", "tipo"], ["produto.id", "produto.tipo"], name="fk_peca_produto"),
    )


class PecaCompatibilidade(Base):
    __tablename__ = "peca_compatibilidade"

    peca_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("peca.produto_id"), primary_key=True)
    modelo_celular_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("modelo_celular.id"), primary_key=True)


class Compra(Base):
    __tablename__ = "compra"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    fornecedor_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("fornecedor.id"), nullable=False)
    data_compra: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    numero_documento: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    condicao_pagamento: Mapped[str] = mapped_column(String(10), nullable=False)
    num_parcelas: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="registrada")
    observacao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancelada_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelada_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    motivo_cancelamento: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    fornecedor: Mapped["Fornecedor"] = relationship()
    itens: Mapped[list["ItemCompra"]] = relationship(back_populates="compra")
    usuario: Mapped["Usuario"] = relationship(foreign_keys=[criado_por])


class ItemCompra(Base):
    __tablename__ = "item_compra"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    compra_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("compra.id"), nullable=False)
    produto_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("produto.id"), nullable=False)
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    compra: Mapped["Compra"] = relationship(back_populates="itens")
    produto: Mapped["Produto"] = relationship()


class AparelhoUnidade(Base):
    __tablename__ = "aparelho_unidade"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    produto_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("aparelho_modelo.produto_id"), nullable=False)
    imei: Mapped[str] = mapped_column(String(15), nullable=False, unique=True)
    numero_serie: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    condicao: Mapped[str] = mapped_column(String(10), nullable=False)
    origem: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="em_estoque")
    custo: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    preco_venda: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    item_compra_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("item_compra.id"), nullable=True)
    entrada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    aparelho_modelo: Mapped["AparelhoModelo"] = relationship()


class AparelhoCliente(Base):
    __tablename__ = "aparelho_cliente"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    cliente_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cliente.id"), nullable=False)
    modelo_celular_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("modelo_celular.id"), nullable=False)
    imei: Mapped[Optional[str]] = mapped_column(String(15), nullable=True)
    cor: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    observacoes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)

    cliente: Mapped["Cliente"] = relationship()
    modelo_celular: Mapped["ModeloCelular"] = relationship()


class Venda(Base):
    __tablename__ = "venda"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    cliente_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cliente.id"), nullable=False)
    vendedor_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)
    data_venda: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="concluida")
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    desconto_valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    valor_troca: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    forma_pagamento: Mapped[Optional[str]] = mapped_column(String(15), nullable=True)
    num_parcelas: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    desconto_autorizado_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    observacao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancelada_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelada_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    motivo_cancelamento: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    cliente: Mapped["Cliente"] = relationship()
    vendedor: Mapped["Usuario"] = relationship(foreign_keys=[vendedor_id])
    itens: Mapped[list["ItemVenda"]] = relationship(back_populates="venda")
    trocas: Mapped[list["TrocaAparelho"]] = relationship(back_populates="venda")

class ItemVenda(Base):
    __tablename__ = "item_venda"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    venda_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("venda.id"), nullable=False)
    produto_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("produto.id"), nullable=False)
    aparelho_unidade_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("aparelho_unidade.id"), nullable=True)
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))

    venda: Mapped["Venda"] = relationship(back_populates="itens")
    produto: Mapped["Produto"] = relationship()
    aparelho_unidade: Mapped[Optional["AparelhoUnidade"]] = relationship()


class TrocaAparelho(Base):
    __tablename__ = "troca_aparelho"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    venda_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("venda.id"), nullable=False)
    aparelho_unidade_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("aparelho_unidade.id"), unique=True, nullable=False)
    valor_avaliado: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    estado_aparelho: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    avaliador_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)
    autorizado_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    venda: Mapped["Venda"] = relationship(back_populates="trocas")
    aparelho_unidade: Mapped["AparelhoUnidade"] = relationship()

class OrdemServico(Base):
    __tablename__ = "ordem_servico"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    cliente_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cliente.id"), nullable=False)
    aparelho_cliente_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("aparelho_cliente.id"), nullable=False)
    tecnico_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    tipo_defeito_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("tipo_defeito.id"), nullable=True)
    os_origem_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("ordem_servico.id"), nullable=True)
    defeito_relatado: Mapped[str] = mapped_column(Text, nullable=False)
    diagnostico: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="aberta")
    data_abertura: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    data_aprovacao: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    data_conclusao: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    data_entrega: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    garantia_dias: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    garantia_ate: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    cobrar: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    valor_pecas: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    valor_servicos: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    desconto_valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    valor_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    forma_pagamento: Mapped[Optional[str]] = mapped_column(String(15), nullable=True)
    num_parcelas: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    desconto_autorizado_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    cancelada_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelada_por: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    motivo_cancelamento: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    cliente: Mapped["Cliente"] = relationship()
    aparelho_cliente: Mapped["AparelhoCliente"] = relationship()
    tecnico: Mapped[Optional["Usuario"]] = relationship(foreign_keys=[tecnico_id])
    tipo_defeito: Mapped[Optional["TipoDefeito"]] = relationship()
    pecas: Mapped[list["ItemOsPeca"]] = relationship(back_populates="os")
    servicos: Mapped[list["ServicoOs"]] = relationship(back_populates="os")
    historico_status: Mapped[list["HistoricoStatusOs"]] = relationship(
        back_populates="os", order_by="HistoricoStatusOs.alterado_em"
    )


class ItemOsPeca(Base):
    __tablename__ = "item_os_peca"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    os_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("ordem_servico.id"), nullable=False)
    peca_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("peca.produto_id"), nullable=False)
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    custo_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))

    os: Mapped["OrdemServico"] = relationship(back_populates="pecas")
    peca: Mapped["Peca"] = relationship()


class ServicoOs(Base):
    __tablename__ = "servico_os"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    os_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("ordem_servico.id"), nullable=False)
    servico_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("servico.id"), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    os: Mapped["OrdemServico"] = relationship(back_populates="servicos")
    servico: Mapped["Servico"] = relationship()


class HistoricoStatusOs(Base):
    __tablename__ = "historico_status_os"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    os_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("ordem_servico.id"), nullable=False)
    status_anterior: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    status_novo: Mapped[str] = mapped_column(String(20), nullable=False)
    alterado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    alterado_por: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)
    observacao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    os: Mapped["OrdemServico"] = relationship(back_populates="historico_status")
    usuario: Mapped["Usuario"] = relationship()


class MovimentacaoEstoque(Base):
    __tablename__ = "movimentacao_estoque"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    produto_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("produto.id"), nullable=False)
    aparelho_unidade_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("aparelho_unidade.id"), nullable=True)
    tipo: Mapped[str] = mapped_column(String(7), nullable=False)
    origem: Mapped[str] = mapped_column(String(10), nullable=False)
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    custo_unitario: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    saldo_apos: Mapped[int] = mapped_column(Integer, nullable=False)
    compra_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("compra.id"), nullable=True)
    venda_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("venda.id"), nullable=True)
    os_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("ordem_servico.id"), nullable=True)
    estorno_de_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("movimentacao_estoque.id"), nullable=True)
    observacao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    data_movimentacao: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    produto: Mapped["Produto"] = relationship()
    aparelho_unidade: Mapped[Optional["AparelhoUnidade"]] = relationship()
    usuario: Mapped["Usuario"] = relationship()



class ContaPagar(Base):
    __tablename__ = "conta_pagar"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    compra_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("compra.id"), nullable=True)
    fornecedor_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("fornecedor.id"), nullable=True)
    descricao: Mapped[str] = mapped_column(String(200), nullable=False)
    numero_parcela: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    total_parcelas: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    vencimento: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="aberta")
    pago_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    valor_pago: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    fornecedor: Mapped[Optional["Fornecedor"]] = relationship()


class ContaReceber(Base):
    __tablename__ = "conta_receber"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    venda_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("venda.id"), nullable=True)
    os_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("ordem_servico.id"), nullable=True)
    cliente_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("cliente.id"), nullable=False)
    numero_parcela: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    total_parcelas: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    vencimento: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="aberta")
    recebido_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    valor_recebido: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    cliente: Mapped["Cliente"] = relationship()


class MovimentacaoFinanceira(Base):
    __tablename__ = "movimentacao_financeira"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    tipo: Mapped[str] = mapped_column(String(8), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    data_movimentacao: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    conta_receber_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("conta_receber.id"), nullable=True)
    conta_pagar_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("conta_pagar.id"), nullable=True)
    estorno_de_id: Mapped[Optional[int]] = mapped_column(BigInteger, ForeignKey("movimentacao_financeira.id"), nullable=True)
    descricao: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    usuario: Mapped["Usuario"] = relationship()