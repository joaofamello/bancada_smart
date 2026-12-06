from decimal import Decimal
from sqlalchemy.orm import Session, joinedload

from bancada_smart.database.models import (
    AparelhoUnidade, Compra, ItemCompra, Produto
)
from bancada_smart.modules.compras.schemas import CompraCreate
from bancada_smart.modules.estoque import service as estoque_service
from bancada_smart.modules.financeiro import service as financeiro_service


def registrar_compra(db: Session, dados: CompraCreate, usuario_id: int) -> Compra:
    """
    Registra a compra de forma atômica:
    1. Valida produtos e IMEIs (se aparelho)
    2. Persiste Compra e ItemCompra
    3. Atualiza Estoque (e cria AparelhoUnidade se aparelho)
    4. Gera Contas a Pagar no Financeiro
    """
    valor_total = sum(
        (Decimal(item.quantidade) * item.custo_unitario for item in dados.itens),
        Decimal("0.00"),
    )

    compra = Compra(
        fornecedor_id=dados.fornecedor_id,
        numero_documento=dados.numero_documento.strip() if dados.numero_documento else None,
        condicao_pagamento=dados.condicao_pagamento,
        num_parcelas=dados.num_parcelas,
        valor_total=valor_total,
        status="registrada",
        observacao=dados.observacao.strip() if dados.observacao else None,
        criado_por=usuario_id,
    )
    db.add(compra)
    db.flush()

    imeis_no_lote: set[str] = set()

    for item_in in dados.itens:
        produto = db.query(Produto).filter(Produto.id == item_in.produto_id).first()
        if not produto or not produto.ativo:
            raise ValueError(f"Produto ID {item_in.produto_id} inválido ou inativo.")

        item_db = ItemCompra(
            compra_id=compra.id,
            produto_id=produto.id,
            quantidade=item_in.quantidade,
            custo_unitario=item_in.custo_unitario,
        )
        db.add(item_db)
        db.flush()

        # Integração com Estoque: tratamento específico por tipo de produto
        if produto.tipo == "aparelho":
            if len(item_in.unidades_aparelho) != item_in.quantidade:
                raise ValueError(
                    f"O aparelho '{produto.nome}' exige {item_in.quantidade} IMEI(s) informado(s)."
                )

            for un in item_in.unidades_aparelho:
                if un.imei in imeis_no_lote:
                    raise ValueError(f"IMEI {un.imei} duplicado nesta mesma compra.")
                if db.query(AparelhoUnidade).filter(AparelhoUnidade.imei == un.imei).first():
                    raise ValueError(f"O IMEI {un.imei} já está cadastrado no sistema.")
                imeis_no_lote.add(un.imei)

                aparelho_un = AparelhoUnidade(
                    produto_id=produto.id,
                    imei=un.imei,
                    numero_serie=un.numero_serie.strip() if un.numero_serie else None,
                    condicao=un.condicao,
                    origem="compra",
                    status="em_estoque",
                    custo=item_in.custo_unitario,
                    preco_venda=un.preco_venda if un.preco_venda is not None else produto.preco_venda,
                    item_compra_id=item_db.id,
                    criado_por=usuario_id,
                )
                db.add(aparelho_un)
                db.flush()

                estoque_service.registrar_entrada(
                    db,
                    produto_id=produto.id,
                    quantidade=1,
                    origem="compra",
                    usuario_id=usuario_id,
                    custo_unitario=item_in.custo_unitario,
                    aparelho_unidade_id=aparelho_un.id,
                    compra_id=compra.id,
                    observacao=f"Compra #{compra.id} | IMEI {un.imei}",
                )
        else:
            estoque_service.registrar_entrada(
                db,
                produto_id=produto.id,
                quantidade=item_in.quantidade,
                origem="compra",
                usuario_id=usuario_id,
                custo_unitario=item_in.custo_unitario,
                compra_id=compra.id,
                observacao=f"Compra #{compra.id}",
            )

    # Integração com Financeiro: gera Contas a Pagar
    if valor_total > 0:
        doc_txt = f" (NF {compra.numero_documento})" if compra.numero_documento else ""
        financeiro_service.gerar_contas_pagar(
            db,
            descricao=f"Compra #{compra.id}{doc_txt}",
            valor_total=valor_total,
            usuario_id=usuario_id,
            num_parcelas=dados.num_parcelas,
            primeiro_vencimento=dados.primeiro_vencimento,
            compra_id=compra.id,
            fornecedor_id=dados.fornecedor_id,
            quitar_a_vista=(dados.condicao_pagamento == "a_vista"),
        )

    db.flush()
    return compra


def listar_compras(db: Session, limite: int = 50) -> list[Compra]:
    return (
        db.query(Compra)
        .options(
            joinedload(Compra.fornecedor),
            joinedload(Compra.usuario),
            joinedload(Compra.itens).joinedload(ItemCompra.produto),
        )
        .order_by(Compra.data_compra.desc())
        .limit(limite)
        .all()
    )