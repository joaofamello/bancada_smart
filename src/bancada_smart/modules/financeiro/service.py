from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_DOWN
from typing import Optional
from sqlalchemy.orm import Session, joinedload

from bancada_smart.database.models import ContaPagar, ContaReceber, MovimentacaoFinanceira
from bancada_smart.modules.financeiro.schemas import DespesaAvulsaCreate


def _dividir_parcelas(valor_total: Decimal, num_parcelas: int) -> list[Decimal]:
    """Divide o valor total em parcelas exatas, jogando diferença de centavos na 1ª."""
    base = (valor_total / Decimal(num_parcelas)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    parcelas = [base for _ in range(num_parcelas)]
    diferenca = valor_total - sum(parcelas)
    parcelas[0] += diferenca
    return parcelas


def gerar_contas_pagar(
    db: Session,
    *,
    descricao: str,
    valor_total: Decimal,
    usuario_id: int,
    num_parcelas: int = 1,
    primeiro_vencimento: Optional[date] = None,
    compra_id: Optional[int] = None,
    fornecedor_id: Optional[int] = None,
    quitar_a_vista: bool = False,
) -> list[ContaPagar]:
    venc_base = primeiro_vencimento or date.today()
    valores = _dividir_parcelas(valor_total, num_parcelas)
    titulos = []

    for idx, val in enumerate(valores, start=1):
        venc = venc_base + timedelta(days=30 * (idx - 1))
        cp = ContaPagar(
            compra_id=compra_id,
            fornecedor_id=fornecedor_id,
            descricao=f"{descricao} ({idx}/{num_parcelas})" if num_parcelas > 1 else descricao,
            numero_parcela=idx,
            total_parcelas=num_parcelas,
            valor=val,
            vencimento=venc,
            status="aberta",
            criado_por=usuario_id,
        )
        db.add(cp)
        db.flush()

        if quitar_a_vista and num_parcelas == 1:
            baixar_conta_pagar(db, conta_pagar_id=cp.id, usuario_id=usuario_id)

        titulos.append(cp)

    return titulos


def baixar_conta_pagar(
    db: Session,
    *,
    conta_pagar_id: int,
    usuario_id: int,
    valor_pago: Optional[Decimal] = None,
) -> ContaPagar:
    cp = db.query(ContaPagar).filter(ContaPagar.id == conta_pagar_id).with_for_update().first()
    if not cp:
        raise ValueError("Conta a pagar não encontrada.")
    if cp.status != "aberta":
        raise ValueError(f"Esta conta não está aberta (status atual: {cp.status}).")

    valor_efetivo = valor_pago if valor_pago is not None else cp.valor
    if valor_efetivo <= 0:
        raise ValueError("O valor pago deve ser maior que zero.")

    agora = datetime.now(timezone.utc)
    cp.status = "paga"
    cp.pago_em = agora
    cp.valor_pago = valor_efetivo

    mov = MovimentacaoFinanceira(
        tipo="despesa",
        valor=valor_efetivo,
        data_movimentacao=agora,
        conta_pagar_id=cp.id,
        descricao=cp.descricao,
        usuario_id=usuario_id,
    )
    db.add(mov)
    db.flush()
    return cp


def gerar_contas_receber(
    db: Session,
    *,
    cliente_id: int,
    valor_total: Decimal,
    usuario_id: int,
    venda_id: Optional[int] = None,
    os_id: Optional[int] = None,
    num_parcelas: int = 1,
    primeiro_vencimento: Optional[date] = None,
    receber_a_vista: bool = False,
) -> list[ContaReceber]:
    if (venda_id is None and os_id is None) or (venda_id is not None and os_id is not None):
        raise ValueError("Conta a receber deve estar vinculada exclusivamente a uma Venda ou a uma OS.")

    venc_base = primeiro_vencimento or date.today()
    valores = _dividir_parcelas(valor_total, num_parcelas)
    titulos = []

    for idx, val in enumerate(valores, start=1):
        venc = venc_base + timedelta(days=30 * (idx - 1))
        cr = ContaReceber(
            venda_id=venda_id,
            os_id=os_id,
            cliente_id=cliente_id,
            numero_parcela=idx,
            total_parcelas=num_parcelas,
            valor=val,
            vencimento=venc,
            status="aberta",
            criado_por=usuario_id,
        )
        db.add(cr)
        db.flush()

        if receber_a_vista and num_parcelas == 1:
            baixar_conta_receber(db, conta_receber_id=cr.id, usuario_id=usuario_id)

        titulos.append(cr)

    return titulos


def baixar_conta_receber(
    db: Session,
    *,
    conta_receber_id: int,
    usuario_id: int,
    valor_recebido: Optional[Decimal] = None,
) -> ContaReceber:
    cr = db.query(ContaReceber).filter(ContaReceber.id == conta_receber_id).with_for_update().first()
    if not cr:
        raise ValueError("Conta a receber não encontrada.")
    if cr.status != "aberta":
        raise ValueError(f"Esta conta não está aberta (status atual: {cr.status}).")

    valor_efetivo = valor_recebido if valor_recebido is not None else cr.valor
    if valor_efetivo <= 0:
        raise ValueError("O valor recebido deve ser maior que zero.")

    agora = datetime.now(timezone.utc)
    cr.status = "recebida"
    cr.recebido_em = agora
    cr.valor_recebido = valor_efetivo

    origem_txt = f"Venda #{cr.venda_id}" if cr.venda_id else f"OS #{cr.os_id}"
    mov = MovimentacaoFinanceira(
        tipo="receita",
        valor=valor_efetivo,
        data_movimentacao=agora,
        conta_receber_id=cr.id,
        descricao=f"Recebimento {origem_txt} ({cr.numero_parcela}/{cr.total_parcelas})",
        usuario_id=usuario_id,
    )
    db.add(mov)
    db.flush()
    return cr


def lancar_despesa_avulsa(
    db: Session, dados: DespesaAvulsaCreate, usuario_id: int
) -> list[ContaPagar]:
    return gerar_contas_pagar(
        db,
        descricao=dados.descricao,
        valor_total=dados.valor,
        usuario_id=usuario_id,
        num_parcelas=1,
        primeiro_vencimento=dados.vencimento,
        fornecedor_id=dados.fornecedor_id,
        quitar_a_vista=dados.pago_agora,
    )


def listar_contas_pagar(db: Session, status: Optional[str] = None) -> list[ContaPagar]:
    q = db.query(ContaPagar).options(joinedload(ContaPagar.fornecedor))
    if status:
        q = q.filter(ContaPagar.status == status)
    return q.order_by(ContaPagar.vencimento.asc()).all()


def listar_contas_receber(db: Session, status: Optional[str] = None) -> list[ContaReceber]:
    q = db.query(ContaReceber).options(joinedload(ContaReceber.cliente))
    if status:
        q = q.filter(ContaReceber.status == status)
    return q.order_by(ContaReceber.vencimento.asc()).all()


def listar_livro_caixa(db: Session, limite: int = 100) -> list[MovimentacaoFinanceira]:
    return (
        db.query(MovimentacaoFinanceira)
        .options(joinedload(MovimentacaoFinanceira.usuario))
        .order_by(MovimentacaoFinanceira.data_movimentacao.desc())
        .limit(limite)
        .all()
    )