from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Column, DateTime, Date,
    ForeignKey, ForeignKeyConstraint, Identity, Integer,
    Numeric, String, Text, UniqueConstraint, func
)
from sqlalchemy.orm import relationship
from bancada_smart.database.db import Base

class Usuario(Base):
    __tablename__ = "usuario"

    id = Column(BigInteger, Identity(), primary_key=True)
    email = Column(String(255), nullable=False, unique=True)
    google_sub = Column(String(64), unique=True, nullable=True)
    nome = Column(String(150), nullable=False)
    perfil = Column(String(20), nullable=False, default="operador")
    ativo = Column(Boolean, nullable=False, default=True)
    foto_url = Column(Text, nullable=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    ultimo_login_em = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("perfil IN ('admin', 'operador')", name="ck_usuario_perfil"),
        CheckConstraint("email = lower(email)", name="ck_usuario_email_minusculo"),
    )

class Cliente(Base):
    __tablename__ = "cliente"

    id = Column(BigInteger, Identity(), primary_key=True)
    nome = Column(String(150), nullable=False)
    cpf_cnpj = Column(String(18), unique=True, nullable=True)
    telefone = Column(String(20), nullable=True)
    email = Column(String(255), nullable=True)
    endereco = Column(Text, nullable=True)
    ativo = Column(Boolean, nullable=False, default=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)


class Fornecedor(Base):
    __tablename__ = "fornecedor"

    id = Column(BigInteger, Identity(), primary_key=True)
    razao_social = Column(String(150), nullable=False)
    cnpj = Column(String(18), unique=True, nullable=True)
    telefone = Column(String(20), nullable=True)
    email = Column(String(255), nullable=True)
    endereco = Column(Text, nullable=True)
    ativo = Column(Boolean, nullable=False, default=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)


class Marca(Base):
    __tablename__ = "marca"

    id = Column(BigInteger, Identity(), primary_key=True)
    nome = Column(String(80), nullable=False, unique=True)

    modelos = relationship("ModeloCelular", back_populates="marca")


class ModeloCelular(Base):
    __tablename__ = "modelo_celular"

    id = Column(BigInteger, Identity(), primary_key=True)
    marca_id = Column(BigInteger, ForeignKey("marca.id"), nullable=False)
    nome = Column(String(100), nullable=False)

    marca = relationship("Marca", back_populates="modelos")

    __table_args__ = (
        UniqueConstraint("marca_id", "nome", name="uq_modelo_marca_nome"),
    )

class Categoria(Base):
    __tablename__ = "categoria"

    id = Column(BigInteger, Identity(), primary_key=True)
    nome = Column(String(80), nullable=False, unique=True)

class Servico(Base):
    __tablename__ = "servico"

    id = Column(BigInteger, Identity(), primary_key=True)
    nome = Column(String(100), nullable=False, unique=True)
    preco_padrao = Column(Numeric(12, 2), nullable=False, default=0)
    ativo = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("preco_padrao >= 0", name="ck_servico_preco_padrao"),
    )

class TipoDefeito(Base):
    __tablename__ = "tipo_defeito"

    id = Column(BigInteger, Identity(), primary_key=True)
    nome = Column(String(100), nullable=False, unique=True)

class Produto(Base):
    __tablename__ = "produto"

    id = Column(BigInteger, Identity(), primary_key=True)
    tipo = Column(String(10), nullable=False)
    nome = Column(String(150), nullable=False)
    sku = Column(String(50), unique=True, nullable=True)
    categoria_id = Column(BigInteger, ForeignKey("categoria.id"), nullable=True)
    preco_venda = Column(Numeric(12, 2), nullable=False, default=0)
    custo_medio = Column(Numeric(12, 2), nullable=False, default=0)
    estoque_atual = Column(Integer, nullable=False, default=0)
    estoque_minimo = Column(Integer, nullable=False, default=0)
    ativo = Column(Boolean, nullable=False, default=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)

    categoria = relationship("Categoria")
    aparelho_modelo = relationship("AparelhoModelo", back_populates="produto", uselist=False)
    acessorio = relationship("Acessorio", back_populates="produto", uselist=False)
    peca = relationship("Peca", back_populates="produto", uselist=False)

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

    produto_id = Column(BigInteger, primary_key=True)
    tipo = Column(String(10), nullable=False, default="aparelho")
    modelo_celular_id = Column(BigInteger, ForeignKey("modelo_celular.id"), nullable=False)
    armazenamento_gb = Column(Integer, nullable=True)
    ram_gb = Column(Integer, nullable=True)
    cor = Column(String(40), nullable=True)

    produto = relationship("Produto", back_populates="aparelho_modelo")
    modelo_celular = relationship("ModeloCelular")

    __table_args__ = (
        CheckConstraint("tipo = 'aparelho'", name="ck_aparelho_modelo_tipo"),
        CheckConstraint("armazenamento_gb > 0", name="ck_aparelho_armazenamento"),
        CheckConstraint("ram_gb > 0", name="ck_aparelho_ram"),
        ForeignKeyConstraint(
            ["produto_id", "tipo"],
            ["produto.id", "produto.tipo"],
            name="fk_aparelho_modelo_produto",
        ),
    )

class Acessorio(Base):
    __tablename__ = "acessorio"

    produto_id = Column(BigInteger, primary_key=True)
    tipo = Column(String(10), nullable=False, default="acessorio")
    cor = Column(String(40), nullable=True)
    descricao = Column(Text, nullable=True)

    produto = relationship("Produto", back_populates="acessorio")

    __table_args__ = (
        CheckConstraint("tipo = 'acessorio'", name="ck_acessorio_tipo"),
        ForeignKeyConstraint(
            ["produto_id", "tipo"],
            ["produto.id", "produto.tipo"],
            name="fk_acessorio_produto",
        ),
    )

class Peca(Base):
    __tablename__ = "peca"

    produto_id = Column(BigInteger, primary_key=True)
    tipo = Column(String(10), nullable=False, default="peca")
    componente = Column(String(60), nullable=True)
    descricao = Column(Text, nullable=True)

    produto = relationship("Produto", back_populates="peca")
    modelos_compativeis = relationship(
        "ModeloCelular",
        secondary="peca_compatibilidade",
    )

    __table_args__ = (
        CheckConstraint("tipo = 'peca'", name="ck_peca_tipo"),
        ForeignKeyConstraint(
            ["produto_id", "tipo"],
            ["produto.id", "produto.tipo"],
            name="fk_peca_produto",
        ),
    )

class PecaCompatibilidade(Base):
    __tablename__ = "peca_compatibilidade"

    peca_id = Column(BigInteger, ForeignKey("peca.produto_id"), primary_key=True)
    modelo_celular_id = Column(BigInteger, ForeignKey("modelo_celular.id"), primary_key=True)

class Compra(Base):
    __tablename__ = "compra"

    id = Column(BigInteger, Identity(), primary_key=True)
    fornecedor_id = Column(BigInteger, ForeignKey("fornecedor.id"), nullable=False)
    data_compra = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    numero_documento = Column(String(50), nullable=True)
    condicao_pagamento = Column(String(10), nullable=False)
    num_parcelas = Column(Integer, nullable=False, default=1)
    valor_total = Column(Numeric(12, 2), nullable=False, default=0)
    status = Column(String(12), nullable=False, default="registrada")
    observacao = Column(Text, nullable=True)
    cancelada_em = Column(DateTime(timezone=True), nullable=True)
    cancelada_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    motivo_cancelamento = Column(Text, nullable=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    fornecedor = relationship("Fornecedor")
    itens = relationship("ItemCompra", back_populates="compra")
    usuario = relationship("Usuario", foreign_keys=[criado_por])

    __table_args__ = (
        CheckConstraint("condicao_pagamento IN ('a_vista', 'a_prazo')", name="ck_compra_cond_pagto"),
        CheckConstraint("num_parcelas >= 1", name="ck_compra_parcelas"),
        CheckConstraint("condicao_pagamento <> 'a_vista' OR num_parcelas = 1", name="ck_compra_avista_parcela_unica"),
    )


class ItemCompra(Base):
    __tablename__ = "item_compra"

    id = Column(BigInteger, Identity(), primary_key=True)
    compra_id = Column(BigInteger, ForeignKey("compra.id"), nullable=False)
    produto_id = Column(BigInteger, ForeignKey("produto.id"), nullable=False)
    quantidade = Column(Integer, nullable=False)
    custo_unitario = Column(Numeric(12, 2), nullable=False)

    compra = relationship("Compra", back_populates="itens")
    produto = relationship("Produto")

class AparelhoUnidade(Base):
    __tablename__ = "aparelho_unidade"

    id = Column(BigInteger, Identity(), primary_key=True)
    produto_id = Column(BigInteger, ForeignKey("aparelho_modelo.produto_id"), nullable=False)
    imei = Column(String(15), nullable=False, unique=True)
    numero_serie = Column(String(50), nullable=True)
    condicao = Column(String(10), nullable=False)
    origem = Column(String(10), nullable=False)
    status = Column(String(15), nullable=False, default="em_estoque")
    custo = Column(Numeric(12, 2), nullable=False, default=0)
    preco_venda = Column(Numeric(12, 2), nullable=True)
    item_compra_id = Column(BigInteger, ForeignKey("item_compra.id"), nullable=True)
    entrada_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    aparelho_modelo = relationship("AparelhoModelo")

    __table_args__ = (
        CheckConstraint("imei ~ '^[0-9]{15}$'", name="ck_aparelho_unidade_imei"),
        CheckConstraint("condicao IN ('novo', 'usado')", name="ck_aparelho_unidade_condicao"),
        CheckConstraint("origem IN ('compra', 'troca')", name="ck_aparelho_unidade_origem"),
        CheckConstraint(
            "status IN ('em_estoque', 'reservado', 'vendido', 'em_assistencia', 'baixado')",
            name="ck_aparelho_unidade_status",
        ),
    )


class AparelhoCliente(Base):
    __tablename__ = "aparelho_cliente"

    id = Column(BigInteger, Identity(), primary_key=True)
    cliente_id = Column(BigInteger, ForeignKey("cliente.id"), nullable=False)
    modelo_celular_id = Column(BigInteger, ForeignKey("modelo_celular.id"), nullable=False)
    imei = Column(String(15), nullable=True)
    cor = Column(String(40), nullable=True)
    observacoes = Column(Text, nullable=True)
    ativo = Column(Boolean, nullable=False, default=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)

    cliente = relationship("Cliente")
    modelo_celular = relationship("ModeloCelular")

    __table_args__ = (
        CheckConstraint("imei ~ '^[0-9]{15}$'", name="ck_aparelho_cliente_imei"),
    )


class OrdemServico(Base):
    __tablename__ = "ordem_servico"

    id = Column(BigInteger, Identity(), primary_key=True)
    cliente_id = Column(BigInteger, ForeignKey("cliente.id"), nullable=False)
    aparelho_cliente_id = Column(BigInteger, ForeignKey("aparelho_cliente.id"), nullable=False)
    tecnico_id = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    tipo_defeito_id = Column(BigInteger, ForeignKey("tipo_defeito.id"), nullable=True)
    os_origem_id = Column(BigInteger, ForeignKey("ordem_servico.id"), nullable=True)
    defeito_relatado = Column(Text, nullable=False)
    diagnostico = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="aberta")
    data_abertura = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    data_aprovacao = Column(DateTime(timezone=True), nullable=True)
    data_conclusao = Column(DateTime(timezone=True), nullable=True)
    data_entrega = Column(DateTime(timezone=True), nullable=True)
    garantia_dias = Column(Integer, nullable=False, default=90)
    garantia_ate = Column(Date, nullable=True)
    cobrar = Column(Boolean, nullable=False, default=True)
    valor_pecas = Column(Numeric(12, 2), nullable=False, default=0)
    valor_servicos = Column(Numeric(12, 2), nullable=False, default=0)
    desconto_valor = Column(Numeric(12, 2), nullable=False, default=0)
    valor_total = Column(Numeric(12, 2), nullable=False, default=0)
    forma_pagamento = Column(String(15), nullable=True)
    num_parcelas = Column(Integer, nullable=False, default=1)
    desconto_autorizado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    cancelada_em = Column(DateTime(timezone=True), nullable=True)
    cancelada_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    motivo_cancelamento = Column(Text, nullable=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    cliente = relationship("Cliente")
    aparelho_cliente = relationship("AparelhoCliente")
    tecnico = relationship("Usuario", foreign_keys=[tecnico_id])
    tipo_defeito = relationship("TipoDefeito")
    pecas = relationship("ItemOsPeca", back_populates="os")
    servicos = relationship("ServicoOs", back_populates="os")
    historico_status = relationship("HistoricoStatusOs", back_populates="os", order_by="HistoricoStatusOs.alterado_em")

    __table_args__ = (
        CheckConstraint(
            "status IN ('aberta', 'em_diagnostico', 'aguardando_aprovacao', 'em_reparo', 'concluida', 'entregue', 'cancelada')",
            name="ck_os_status",
        ),
        CheckConstraint("valor_total = valor_pecas + valor_servicos - desconto_valor", name="ck_os_total"),
        CheckConstraint("forma_pagamento IS DISTINCT FROM 'dinheiro_pix' OR num_parcelas = 1", name="ck_os_avista_parcela_unica"),
    )


class ItemOsPeca(Base):
    __tablename__ = "item_os_peca"

    id = Column(BigInteger, Identity(), primary_key=True)
    os_id = Column(BigInteger, ForeignKey("ordem_servico.id"), nullable=False)
    peca_id = Column(BigInteger, ForeignKey("peca.produto_id"), nullable=False)
    quantidade = Column(Integer, nullable=False)
    preco_unitario = Column(Numeric(12, 2), nullable=False)
    custo_unitario = Column(Numeric(12, 2), nullable=False, default=0)

    os = relationship("OrdemServico", back_populates="pecas")
    peca = relationship("Peca")


class ServicoOs(Base):
    __tablename__ = "servico_os"

    id = Column(BigInteger, Identity(), primary_key=True)
    os_id = Column(BigInteger, ForeignKey("ordem_servico.id"), nullable=False)
    servico_id = Column(BigInteger, ForeignKey("servico.id"), nullable=False)
    valor = Column(Numeric(12, 2), nullable=False)

    os = relationship("OrdemServico", back_populates="servicos")
    servico = relationship("Servico")


class HistoricoStatusOs(Base):
    __tablename__ = "historico_status_os"

    id = Column(BigInteger, Identity(), primary_key=True)
    os_id = Column(BigInteger, ForeignKey("ordem_servico.id"), nullable=False)
    status_anterior = Column(String(20), nullable=True)
    status_novo = Column(String(20), nullable=False)
    alterado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    alterado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)
    observacao = Column(Text, nullable=True)

    os = relationship("OrdemServico", back_populates="historico_status")
    usuario = relationship("Usuario")


class Venda(Base):
    __tablename__ = "venda"

    id = Column(BigInteger, Identity(), primary_key=True)
    cliente_id = Column(BigInteger, ForeignKey("cliente.id"), nullable=False)
    vendedor_id = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)
    data_venda = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    status = Column(String(12), nullable=False, default="concluida")
    subtotal = Column(Numeric(12, 2), nullable=False, default=0)
    desconto_valor = Column(Numeric(12, 2), nullable=False, default=0)
    valor_troca = Column(Numeric(12, 2), nullable=False, default=0)
    valor_total = Column(Numeric(12, 2), nullable=False, default=0)
    forma_pagamento = Column(String(15), nullable=True)
    num_parcelas = Column(Integer, nullable=False, default=1)
    desconto_autorizado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    observacao = Column(Text, nullable=True)
    cancelada_em = Column(DateTime(timezone=True), nullable=True)
    cancelada_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    motivo_cancelamento = Column(Text, nullable=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)


class OrdemServico(Base):
    __tablename__ = "ordem_servico"

    id = Column(BigInteger, Identity(), primary_key=True)
    cliente_id = Column(BigInteger, ForeignKey("cliente.id"), nullable=False)
    aparelho_cliente_id = Column(BigInteger, ForeignKey("aparelho_cliente.id"), nullable=False)
    tecnico_id = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    tipo_defeito_id = Column(BigInteger, ForeignKey("tipo_defeito.id"), nullable=True)
    os_origem_id = Column(BigInteger, ForeignKey("ordem_servico.id"), nullable=True)
    defeito_relatado = Column(Text, nullable=False)
    diagnostico = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="aberta")
    data_abertura = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    data_aprovacao = Column(DateTime(timezone=True), nullable=True)
    data_conclusao = Column(DateTime(timezone=True), nullable=True)
    data_entrega = Column(DateTime(timezone=True), nullable=True)
    garantia_dias = Column(Integer, nullable=False, default=90)
    garantia_ate = Column(Date, nullable=True)
    cobrar = Column(Boolean, nullable=False, default=True)
    valor_pecas = Column(Numeric(12, 2), nullable=False, default=0)
    valor_servicos = Column(Numeric(12, 2), nullable=False, default=0)
    desconto_valor = Column(Numeric(12, 2), nullable=False, default=0)
    valor_total = Column(Numeric(12, 2), nullable=False, default=0)
    forma_pagamento = Column(String(15), nullable=True)
    num_parcelas = Column(Integer, nullable=False, default=1)
    desconto_autorizado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    cancelada_em = Column(DateTime(timezone=True), nullable=True)
    cancelada_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=True)
    motivo_cancelamento = Column(Text, nullable=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)


class MovimentacaoEstoque(Base):
    __tablename__ = "movimentacao_estoque"

    id = Column(BigInteger, Identity(), primary_key=True)
    produto_id = Column(BigInteger, ForeignKey("produto.id"), nullable=False)
    aparelho_unidade_id = Column(BigInteger, ForeignKey("aparelho_unidade.id"), nullable=True)
    tipo = Column(String(7), nullable=False)
    origem = Column(String(10), nullable=False)
    quantidade = Column(Integer, nullable=False)
    custo_unitario = Column(Numeric(12, 2), nullable=True)
    saldo_apos = Column(Integer, nullable=False)
    compra_id = Column(BigInteger, ForeignKey("compra.id"), nullable=True)
    venda_id = Column(BigInteger, ForeignKey("venda.id"), nullable=True)
    os_id = Column(BigInteger, ForeignKey("ordem_servico.id"), nullable=True)
    estorno_de_id = Column(BigInteger, ForeignKey("movimentacao_estoque.id"), nullable=True)
    observacao = Column(Text, nullable=True)
    data_movimentacao = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    usuario_id = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    produto = relationship("Produto")
    aparelho_unidade = relationship("AparelhoUnidade")
    usuario = relationship("Usuario")

    __table_args__ = (
        CheckConstraint("tipo IN ('entrada', 'saida')", name="ck_mov_est_tipo"),
        CheckConstraint(
            "origem IN ('compra', 'venda', 'os', 'troca', 'ajuste', 'estorno')",
            name="ck_mov_est_origem",
        ),
        CheckConstraint("quantidade > 0", name="ck_mov_est_qtd"),
        CheckConstraint("saldo_apos >= 0", name="ck_mov_est_saldo"),
    )


class ContaPagar(Base):
    __tablename__ = "conta_pagar"

    id = Column(BigInteger, Identity(), primary_key=True)
    compra_id = Column(BigInteger, ForeignKey("compra.id"), nullable=True)
    fornecedor_id = Column(BigInteger, ForeignKey("fornecedor.id"), nullable=True)
    descricao = Column(String(200), nullable=False)
    numero_parcela = Column(Integer, nullable=False, default=1)
    total_parcelas = Column(Integer, nullable=False, default=1)
    valor = Column(Numeric(12, 2), nullable=False)
    vencimento = Column(Date, nullable=False)
    status = Column(String(10), nullable=False, default="aberta")
    pago_em = Column(DateTime(timezone=True), nullable=True)
    valor_pago = Column(Numeric(12, 2), nullable=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    fornecedor = relationship("Fornecedor")


class ContaReceber(Base):
    __tablename__ = "conta_receber"

    id = Column(BigInteger, Identity(), primary_key=True)
    venda_id = Column(BigInteger, ForeignKey("venda.id"), nullable=True)
    os_id = Column(BigInteger, ForeignKey("ordem_servico.id"), nullable=True)
    cliente_id = Column(BigInteger, ForeignKey("cliente.id"), nullable=False)
    numero_parcela = Column(Integer, nullable=False, default=1)
    total_parcelas = Column(Integer, nullable=False, default=1)
    valor = Column(Numeric(12, 2), nullable=False)
    vencimento = Column(Date, nullable=False)
    status = Column(String(10), nullable=False, default="aberta")
    recebido_em = Column(DateTime(timezone=True), nullable=True)
    valor_recebido = Column(Numeric(12, 2), nullable=True)
    criado_em = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    criado_por = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    cliente = relationship("Cliente")


class MovimentacaoFinanceira(Base):
    __tablename__ = "movimentacao_financeira"

    id = Column(BigInteger, Identity(), primary_key=True)
    tipo = Column(String(8), nullable=False)
    valor = Column(Numeric(12, 2), nullable=False)
    data_movimentacao = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    conta_receber_id = Column(BigInteger, ForeignKey("conta_receber.id"), nullable=True)
    conta_pagar_id = Column(BigInteger, ForeignKey("conta_pagar.id"), nullable=True)
    estorno_de_id = Column(BigInteger, ForeignKey("movimentacao_financeira.id"), nullable=True)
    descricao = Column(String(200), nullable=True)
    usuario_id = Column(BigInteger, ForeignKey("usuario.id"), nullable=False)

    usuario = relationship("Usuario")