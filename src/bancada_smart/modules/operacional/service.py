from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional, cast
from sqlalchemy.orm import Session, joinedload

from bancada_smart.database.models import (
    AparelhoCliente, HistoricoStatusOs, ItemOsPeca,
    ModeloCelular, OrdemServico, Peca, Produto, ServicoOs
)
from bancada_smart.modules.estoque import service as estoque_service
from bancada_smart.modules.financeiro import service as financeiro_service
from bancada_smart.modules.operacional import schemas


def _recalcular_totais_os(os_obj: OrdemServico) -> None:
    total_pecas = sum(
        (Decimal(it.quantidade) * it.preco_unitario for it in os_obj.pecas),
        Decimal("0.00"),
    )
    total_servicos = sum(
        (srv.valor for srv in os_obj.servicos),
        Decimal("0.00"),
    )
    subtotal = total_pecas + total_servicos
    desconto_valor = cast(Decimal, os_obj.desconto_valor)
    if desconto_valor > subtotal:
        raise ValueError("O desconto não pode ser maior que a soma de peças e serviços.")

    setattr(os_obj, "valor_pecas", total_pecas)
    setattr(os_obj, "valor_servicos", total_servicos)
    setattr(os_obj, "valor_total", subtotal - os_obj.desconto_valor)


def _registrar_historico(
    db: Session,
    os_id: int,
    status_anterior: Optional[str],
    status_novo: str,
    usuario_id: int,
    observacao: Optional[str] = None,
) -> None:
    db.add(
        HistoricoStatusOs(
            os_id=os_id,
            status_anterior=status_anterior,
            status_novo=status_novo,
            alterado_por=usuario_id,
            observacao=observacao,
        )
    )


def cadastrar_aparelho_cliente(
    db: Session, dados: schemas.AparelhoClienteCreate, usuario_id: int
) -> AparelhoCliente:
    ap = AparelhoCliente(
        cliente_id=dados.cliente_id,
        modelo_celular_id=dados.modelo_celular_id,
        imei=dados.imei,
        cor=dados.cor.strip() if dados.cor else None,
        observacoes=dados.observacoes.strip() if dados.observacoes else None,
        criado_por=usuario_id,
    )
    db.add(ap)
    db.flush()
    return ap


def listar_aparelhos_por_cliente(db: Session, cliente_id: int) -> list[AparelhoCliente]:
    return (
        db.query(AparelhoCliente)
        .options(joinedload(AparelhoCliente.modelo_celular).joinedload(ModeloCelular.marca))
        .filter(AparelhoCliente.cliente_id == cliente_id, AparelhoCliente.ativo.is_(True))
        .order_by(AparelhoCliente.id.desc())
        .all()
    )


def abrir_os(db: Session, dados: schemas.OrdemServicoCreate, usuario_id: int) -> OrdemServico:
    aparelho = db.query(AparelhoCliente).filter(AparelhoCliente.id == dados.aparelho_cliente_id).first()
    if aparelho is None or aparelho.cliente_id != dados.cliente_id:
        raise ValueError("O aparelho selecionado não pertence a este cliente.")

    if dados.os_origem_id:
        os_orig = db.query(OrdemServico).filter(OrdemServico.id == dados.os_origem_id).first()
        if not os_orig:
            raise ValueError("OS de origem para garantia não encontrada.")

    os_obj = OrdemServico(
        cliente_id=dados.cliente_id,
        aparelho_cliente_id=dados.aparelho_cliente_id,
        tecnico_id=dados.tecnico_id,
        tipo_defeito_id=dados.tipo_defeito_id,
        os_origem_id=dados.os_origem_id,
        defeito_relatado=dados.defeito_relatado,
        status="aberta",
        garantia_dias=dados.garantia_dias,
        cobrar=dados.cobrar,
        criado_por=usuario_id,
    )
    db.add(os_obj)
    db.flush()

    _registrar_historico(db, os_obj.id, None, "aberta", usuario_id, "Abertura da Ordem de Serviço")
    db.flush()
    return os_obj


def atualizar_diagnostico_e_status(
    db: Session,
    *,
    os_id: int,
    novo_status: str,
    usuario_id: int,
    diagnostico: Optional[str] = None,
    tecnico_id: Optional[int] = None,
    tipo_defeito_id: Optional[int] = None,
    observacao: Optional[str] = None,
) -> OrdemServico:
    if novo_status in ("entregue", "cancelada"):
        raise ValueError("Use as funções específicas de entrega ou cancelamento para este status.")

    os_obj = db.query(OrdemServico).filter(OrdemServico.id == os_id).with_for_update().first()
    if not os_obj:
        raise ValueError("Ordem de Serviço não encontrada.")
    if os_obj.status in ("entregue", "cancelada"):
        raise ValueError(f"Não é possível alterar uma OS já {os_obj.status}.")

    status_ant = os_obj.status
    agora = datetime.now(timezone.utc)

    if diagnostico is not None:
        os_obj.diagnostico = diagnostico.strip() or None
    if tecnico_id is not None:
        os_obj.tecnico_id = tecnico_id
    if tipo_defeito_id is not None:
        os_obj.tipo_defeito_id = tipo_defeito_id

    if novo_status != status_ant:
        os_obj.status = novo_status
        if novo_status == "em_reparo" and not os_obj.data_aprovacao:
            os_obj.data_aprovacao = agora
        if novo_status == "concluida" and not os_obj.data_conclusao:
            os_obj.data_conclusao = agora

        _registrar_historico(db, os_obj.id, status_ant, novo_status, usuario_id, observacao)

    db.flush()
    return os_obj


def adicionar_peca_os(
    db: Session, dados: schemas.ItemOsPecaCreate, usuario_id: int
) -> ItemOsPeca:
    """Adiciona peça na OS, baixa estoque automaticamente e recalcula totais."""
    os_obj = db.query(OrdemServico).filter(OrdemServico.id == dados.os_id).with_for_update().first()
    if not os_obj:
        raise ValueError("Ordem de Serviço não encontrada.")
    if os_obj.status in ("entregue", "cancelada"):
        raise ValueError(f"OS está {os_obj.status}; não permite inclusão de peças.")

    produto = db.query(Produto).filter(Produto.id == dados.peca_id).first()
    peca = db.query(Peca).filter(Peca.produto_id == dados.peca_id).first()
    if not produto or not peca or produto.tipo != "peca":
        raise ValueError("O item selecionado não é uma peça válida.")

    # Integração com Estoque: baixa disponibilidade imediatamente
    estoque_service.registrar_saida(
        db,
        produto_id=produto.id,
        quantidade=dados.quantidade,
        origem="os",
        usuario_id=usuario_id,
        os_id=os_obj.id,
        observacao=f"Aplicada na OS #{os_obj.id}",
    )

    item = ItemOsPeca(
        os_id=os_obj.id,
        peca_id=produto.id,
        quantidade=dados.quantidade,
        preco_unitario=dados.preco_unitario,
        custo_unitario=produto.custo_medio,
    )
    db.add(item)
    db.flush()

    db.refresh(os_obj)
    _recalcular_totais_os(os_obj)
    db.flush()
    return item


def adicionar_servico_os(db: Session, dados: schemas.ServicoOsCreate) -> ServicoOs:
    os_obj = db.query(OrdemServico).filter(OrdemServico.id == dados.os_id).with_for_update().first()
    if not os_obj:
        raise ValueError("Ordem de Serviço não encontrada.")
    if os_obj.status in ("entregue", "cancelada"):
        raise ValueError(f"OS está {os_obj.status}; não permite inclusão de serviços.")

    srv = ServicoOs(
        os_id=os_obj.id,
        servico_id=dados.servico_id,
        valor=dados.valor,
    )
    db.add(srv)
    db.flush()

    db.refresh(os_obj)
    _recalcular_totais_os(os_obj)
    db.flush()
    return srv


def entregar_e_faturar_os(
    db: Session, dados: schemas.EntregarOsInput, usuario_id: int
) -> OrdemServico:
    """
    Finaliza a entrega do aparelho ao cliente:
    1. Define data_entrega e data limite de garantia (garantia_ate)
    2. Aplica desconto e valida forma de pagamento
    3. Gera Contas a Receber no Financeiro (se cobrar=True e valor_total > 0)
    """
    os_obj = db.query(OrdemServico).filter(OrdemServico.id == dados.os_id).with_for_update().first()
    if not os_obj:
        raise ValueError("Ordem de Serviço não encontrada.")
    if os_obj.status in ("entregue", "cancelada"):
        raise ValueError(f"Esta OS já está {os_obj.status}.")

    status_ant = os_obj.status
    agora = datetime.now(timezone.utc)

    os_obj.desconto_valor = dados.desconto_valor
    _recalcular_totais_os(os_obj)

    if os_obj.cobrar and os_obj.valor_total > 0 and not dados.forma_pagamento:
        raise ValueError("Selecione a forma de pagamento para faturar a OS.")

    if not os_obj.data_conclusao:
        os_obj.data_conclusao = agora

    os_obj.status = "entregue"
    os_obj.data_entrega = agora
    garantia_ate = date.today() + timedelta(days=os_obj.garantia_dias)
    os_obj.garantia_ate = garantia_ate
    os_obj.forma_pagamento = dados.forma_pagamento
    os_obj.num_parcelas = dados.num_parcelas

    _registrar_historico(
        db,
        os_obj.id,
        status_ant,
        "entregue",
        usuario_id,
        dados.observacao or f"Aparelho entregue. Garantia até {garantia_ate.strftime('%d/%m/%Y')}",
    )

    # Integração com Financeiro
    if os_obj.cobrar and os_obj.valor_total > 0:
        financeiro_service.gerar_contas_receber(
            db,
            cliente_id=os_obj.cliente_id,
            valor_total=os_obj.valor_total,
            usuario_id=usuario_id,
            os_id=os_obj.id,
            num_parcelas=dados.num_parcelas,
            primeiro_vencimento=dados.primeiro_vencimento,
            receber_a_vista=(dados.forma_pagamento == "dinheiro_pix"),
        )

    db.flush()
    return os_obj


def remover_servico_os(db: Session, os_id: int, servico_os_id: int) -> OrdemServico:
    """Remove um serviço da OS aberta/em execução e recalcula os totais."""
    os_obj = db.query(OrdemServico).filter(OrdemServico.id == os_id).with_for_update().first()
    if not os_obj:
        raise ValueError("Ordem de Serviço não encontrada.")
    if os_obj.status in ("entregue", "cancelada"):
        raise ValueError(f"OS está {os_obj.status}; não permite remoção de serviços.")

    srv = (
        db.query(ServicoOs)
        .filter(ServicoOs.id == servico_os_id, ServicoOs.os_id == os_obj.id)
        .first()
    )
    if not srv:
        raise ValueError("Serviço não encontrado nesta Ordem de Serviço.")

    db.delete(srv)
    db.flush()

    db.refresh(os_obj)
    _recalcular_totais_os(os_obj)
    db.flush()
    return os_obj


def remover_peca_os(db: Session, os_id: int, item_os_id: int, usuario_id: int) -> OrdemServico:
    """Remove uma peça da OS, estorna a quantidade ao estoque e recalcula os totais."""
    os_obj = db.query(OrdemServico).filter(OrdemServico.id == os_id).with_for_update().first()
    if not os_obj:
        raise ValueError("Ordem de Serviço não encontrada.")
    if os_obj.status in ("entregue", "cancelada"):
        raise ValueError(f"OS está {os_obj.status}; não permite remoção de peças.")

    item = (
        db.query(ItemOsPeca)
        .filter(ItemOsPeca.id == item_os_id, ItemOsPeca.os_id == os_obj.id)
        .first()
    )
    if not item:
        raise ValueError("Peça não encontrada nesta Ordem de Serviço.")

    estoque_service.registrar_entrada(
        db,
        produto_id=item.peca_id,
        quantidade=item.quantidade,
        origem="estorno",
        usuario_id=usuario_id,
        custo_unitario=item.custo_unitario,
        observacao=f"Estorno por remoção de peça da OS #{os_obj.id}",
    )

    db.delete(item)
    db.flush()

    db.refresh(os_obj)
    _recalcular_totais_os(os_obj)
    db.flush()
    return os_obj

def cancelar_os(
    db: Session, os_id: int, motivo: str, usuario_id: int
) -> OrdemServico:
    """Cancela a OS sem apagar registro e estorna peças já baixadas ao estoque."""
    if not motivo or len(motivo.strip()) < 5:
        raise ValueError("Informe o motivo do cancelamento (mín. 5 caracteres).")

    os_obj = db.query(OrdemServico).filter(OrdemServico.id == os_id).with_for_update().first()
    if not os_obj:
        raise ValueError("Ordem de Serviço não encontrada.")
    if os_obj.status in ("entregue", "cancelada"):
        raise ValueError(f"Não é possível cancelar uma OS com status '{os_obj.status}'.")

    # Estorna peças já baixadas
    for item in os_obj.pecas:
        estoque_service.registrar_entrada(
            db,
            produto_id=item.peca_id,
            quantidade=item.quantidade,
            origem="estorno",
            usuario_id=usuario_id,
            custo_unitario=item.custo_unitario,
            observacao=f"Estorno por cancelamento da OS #{os_obj.id}",
        )

    status_ant = os_obj.status
    os_obj.status = "cancelada"
    os_obj.cancelada_em = datetime.now(timezone.utc)
    os_obj.cancelada_por = usuario_id
    os_obj.motivo_cancelamento = motivo.strip()

    _registrar_historico(db, os_obj.id, status_ant, "cancelada", usuario_id, f"Cancelada: {motivo.strip()}")
    db.flush()
    return os_obj


def listar_os(db: Session, apenas_abertas: bool = False) -> list[OrdemServico]:
    q = db.query(OrdemServico).options(
        joinedload(OrdemServico.cliente),
        joinedload(OrdemServico.aparelho_cliente)
        .joinedload(AparelhoCliente.modelo_celular)
        .joinedload(ModeloCelular.marca),
        joinedload(OrdemServico.tecnico),
        joinedload(OrdemServico.tipo_defeito),
        joinedload(OrdemServico.pecas).joinedload(ItemOsPeca.peca).joinedload(Peca.produto),
        joinedload(OrdemServico.servicos).joinedload(ServicoOs.servico),
        joinedload(OrdemServico.historico_status).joinedload(HistoricoStatusOs.usuario),
    )
    if apenas_abertas:
        q = q.filter(OrdemServico.status.notin_(["entregue", "cancelada"]))
    return q.order_by(OrdemServico.data_abertura.desc()).all()

