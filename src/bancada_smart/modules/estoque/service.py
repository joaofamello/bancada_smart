from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from sqlalchemy.orm import Session, joinedload

from bancada_smart.database.models import (
    AparelhoModelo, AparelhoUnidade, ModeloCelular,
    MovimentacaoEstoque, Produto
)
from bancada_smart.modules.estoque.schemas import AjusteEstoqueCreate


def registrar_entrada(
    db: Session,
    *,
    produto_id: int,
    quantidade: int,
    origem: str,
    usuario_id: int,
    custo_unitario: Optional[Decimal] = None,
    aparelho_unidade_id: Optional[int] = None,
    compra_id: Optional[int] = None,
    venda_id: Optional[int] = None,
    observacao: Optional[str] = None,
) -> MovimentacaoEstoque:
    """Registra entrada de estoque, recalcula custo médio e grava histórico append-only."""
    if quantidade <= 0:
        raise ValueError("A quantidade de entrada deve ser maior que zero.")

    produto = db.query(Produto).filter(Produto.id == produto_id).with_for_update().first()
    if not produto:
        raise ValueError("Produto não encontrado.")

    saldo_anterior = produto.estoque_atual
    novo_saldo = saldo_anterior + quantidade

    # Atualiza custo médio ponderado se houver custo informado
    if custo_unitario is not None and custo_unitario >= 0:
        valor_anterior = Decimal(saldo_anterior) * produto.custo_medio
        valor_entrada = Decimal(quantidade) * custo_unitario
        novo_custo_medio = (valor_anterior + valor_entrada) / Decimal(novo_saldo)
        produto.custo_medio = novo_custo_medio.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    produto.estoque_atual = novo_saldo

    mov = MovimentacaoEstoque(
        produto_id=produto.id,
        aparelho_unidade_id=aparelho_unidade_id,
        tipo="entrada",
        origem=origem,
        quantidade=quantidade,
        custo_unitario=custo_unitario,
        saldo_apos=novo_saldo,
        compra_id=compra_id,
        venda_id=venda_id,
        observacao=observacao,
        usuario_id=usuario_id,
    )
    db.add(mov)
    db.flush()
    return mov


def registrar_saida(
    db: Session,
    *,
    produto_id: int,
    quantidade: int,
    origem: str,
    usuario_id: int,
    aparelho_unidade_id: Optional[int] = None,
    venda_id: Optional[int] = None,
    os_id: Optional[int] = None,
    observacao: Optional[str] = None,
) -> MovimentacaoEstoque:
    """Valida disponibilidade, abate saldo e grava histórico append-only."""
    if quantidade <= 0:
        raise ValueError("A quantidade de saída deve ser maior que zero.")

    produto = db.query(Produto).filter(Produto.id == produto_id).with_for_update().first()
    if not produto:
        raise ValueError("Produto não encontrado.")

    if produto.estoque_atual < quantidade:
        raise ValueError(
            f"Estoque insuficiente para '{produto.nome}'. "
            f"Disponível: {produto.estoque_atual}, solicitado: {quantidade}."
        )

    novo_saldo = produto.estoque_atual - quantidade
    produto.estoque_atual = novo_saldo

    mov = MovimentacaoEstoque(
        produto_id=produto.id,
        aparelho_unidade_id=aparelho_unidade_id,
        tipo="saida",
        origem=origem,
        quantidade=quantidade,
        custo_unitario=produto.custo_medio,
        saldo_apos=novo_saldo,
        venda_id=venda_id,
        os_id=os_id,
        observacao=observacao,
        usuario_id=usuario_id,
    )
    db.add(mov)
    db.flush()
    return mov


def registrar_ajuste_manual(
    db: Session, dados: AjusteEstoqueCreate, usuario_id: int
) -> MovimentacaoEstoque:
    produto = db.query(Produto).filter(Produto.id == dados.produto_id).first()
    if not produto:
        raise ValueError("Produto não encontrado.")
    if produto.tipo == "aparelho":
        raise ValueError("Aparelhos com IMEI não devem ser ajustados por quantidade genérica.")

    if dados.tipo == "entrada":
        return registrar_entrada(
            db,
            produto_id=dados.produto_id,
            quantidade=dados.quantidade,
            origem="ajuste",
            usuario_id=usuario_id,
            custo_unitario=dados.custo_unitario,
            observacao=dados.observacao,
        )
    return registrar_saida(
        db,
        produto_id=dados.produto_id,
        quantidade=dados.quantidade,
        origem="ajuste",
        usuario_id=usuario_id,
        observacao=dados.observacao,
    )


def listar_posicao_estoque(db: Session) -> list[Produto]:
    return (
        db.query(Produto)
        .filter(Produto.ativo.is_(True))
        .order_by(Produto.nome.asc())
        .all()
    )


def listar_aparelhos_unidade(db: Session, status: Optional[str] = None) -> list[AparelhoUnidade]:
    q = db.query(AparelhoUnidade).options(
        joinedload(AparelhoUnidade.aparelho_modelo)
        .joinedload(AparelhoModelo.modelo_celular)
        .joinedload(ModeloCelular.marca)
    )
    if status:
        q = q.filter(AparelhoUnidade.status == status)
    return q.order_by(AparelhoUnidade.entrada_em.desc()).all()


def listar_kardex(db: Session, produto_id: Optional[int] = None, limite: int = 100) -> list[MovimentacaoEstoque]:
    q = db.query(MovimentacaoEstoque).options(
        joinedload(MovimentacaoEstoque.produto),
        joinedload(MovimentacaoEstoque.usuario),
        joinedload(MovimentacaoEstoque.aparelho_unidade),
    )
    if produto_id:
        q = q.filter(MovimentacaoEstoque.produto_id == produto_id)
    return q.order_by(MovimentacaoEstoque.data_movimentacao.desc()).limit(limite).all()