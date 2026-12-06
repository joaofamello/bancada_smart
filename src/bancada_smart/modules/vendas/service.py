from decimal import Decimal
from sqlalchemy.orm import Session, joinedload

from ...database.models import (
    AparelhoModelo, AparelhoUnidade, ItemVenda,
    ModeloCelular, Produto, TrocaAparelho, Venda
)
from ..estoque import service as estoque_service
from ..financeiro import service as financeiro_service
from ..vendas import schemas


def registrar_venda(db: Session, dados: schemas.VendaCreate, usuario_id: int) -> Venda:
    """
    Executa a venda completa em transação atômica:
    1. Calcula subtotal, abatimento de troca e total líquido
    2. Persiste Venda e ItemVenda
    3. Baixa unidades IMEI (status='vendido') e produtos no Estoque
    4. Se houver aparelho recebido na troca, cadastra AparelhoUnidade (usado) e dá entrada no Estoque
    5. Gera Contas a Receber no Financeiro (se valor_total > 0)
    """
    subtotal = sum(
        (Decimal(it.quantidade) * it.preco_unitario for it in dados.itens),
        Decimal("0.00"),
    )
    valor_troca = dados.troca.valor_avaliado if dados.troca else Decimal("0.00")

    if dados.desconto_valor + valor_troca > subtotal:
        raise ValueError("A soma do desconto e da troca não pode ultrapassar o subtotal da venda.")

    valor_total = subtotal - dados.desconto_valor - valor_troca

    if valor_total > 0 and dados.forma_pagamento is None:
        raise ValueError("Informe a forma de pagamento para o saldo restante da venda.")

    venda = Venda(
        cliente_id=dados.cliente_id,
        vendedor_id=usuario_id,
        status="concluida",
        subtotal=subtotal,
        desconto_valor=dados.desconto_valor,
        valor_troca=valor_troca,
        valor_total=valor_total,
        forma_pagamento=dados.forma_pagamento if valor_total > 0 else None,
        num_parcelas=dados.num_parcelas if valor_total > 0 else 1,
        observacao=dados.observacao.strip() if dados.observacao else None,
        criado_por=usuario_id,
    )
    db.add(venda)
    db.flush()

    unidades_no_carrinho: set[int] = set()

    for item_in in dados.itens:
        produto = db.query(Produto).filter(Produto.id == item_in.produto_id).first()
        if not produto or not produto.ativo:
            raise ValueError(f"Produto ID {item_in.produto_id} inválido ou inativo.")

        custo_snapshot = produto.custo_medio

        if produto.tipo == "aparelho":
            if item_in.aparelho_unidade_id is None:
                raise ValueError(f"Selecione a unidade física (IMEI) para o aparelho '{produto.nome}'.")
            if item_in.aparelho_unidade_id in unidades_no_carrinho:
                raise ValueError("A mesma unidade física (IMEI) foi adicionada duas vezes na venda.")
            unidades_no_carrinho.add(item_in.aparelho_unidade_id)

            unidade = (
                db.query(AparelhoUnidade)
                .filter(AparelhoUnidade.id == item_in.aparelho_unidade_id)
                .with_for_update()
                .first()
            )
            if not unidade or unidade.produto_id != produto.id:
                raise ValueError("Unidade de aparelho não corresponde ao produto selecionado.")
            if unidade.status != "em_estoque":
                raise ValueError(f"O aparelho IMEI {unidade.imei} não está disponível (status: {unidade.status}).")

            unidade.status = "vendido"
            custo_snapshot = unidade.custo

            estoque_service.registrar_saida(
                db,
                produto_id=produto.id,
                quantidade=1,
                origem="venda",
                usuario_id=usuario_id,
                aparelho_unidade_id=unidade.id,
                venda_id=venda.id,
                observacao=f"Venda #{venda.id} | IMEI {unidade.imei}",
            )
        else:
            if item_in.aparelho_unidade_id is not None:
                raise ValueError("Apenas produtos do tipo aparelho possuem unidade com IMEI.")
            estoque_service.registrar_saida(
                db,
                produto_id=produto.id,
                quantidade=item_in.quantidade,
                origem="venda",
                usuario_id=usuario_id,
                venda_id=venda.id,
                observacao=f"Venda #{venda.id}",
            )

        db.add(
            ItemVenda(
                venda_id=venda.id,
                produto_id=produto.id,
                aparelho_unidade_id=item_in.aparelho_unidade_id,
                quantidade=item_in.quantidade,
                preco_unitario=item_in.preco_unitario,
                custo_unitario=custo_snapshot,
            )
        )

    # Entrada do aparelho usado recebido na troca (se houver)
    if dados.troca is not None:
        prod_troca = db.query(Produto).filter(Produto.id == dados.troca.produto_id).first()
        if not prod_troca or prod_troca.tipo != "aparelho":
            raise ValueError("O produto selecionado para a troca deve ser um modelo de aparelho.")
        if db.query(AparelhoUnidade).filter(AparelhoUnidade.imei == dados.troca.imei).first():
            raise ValueError(f"O IMEI {dados.troca.imei} da troca já está cadastrado no sistema.")

        nova_unidade_troca = AparelhoUnidade(
            produto_id=prod_troca.id,
            imei=dados.troca.imei,
            numero_serie=dados.troca.numero_serie.strip() if dados.troca.numero_serie else None,
            condicao="usado",
            origem="troca",
            status="em_estoque",
            custo=dados.troca.valor_avaliado,
            preco_venda=dados.troca.preco_revenda_sugerido or prod_troca.preco_venda,
            criado_por=usuario_id,
        )
        db.add(nova_unidade_troca)
        db.flush()

        db.add(
            TrocaAparelho(
                venda_id=venda.id,
                aparelho_unidade_id=nova_unidade_troca.id,
                valor_avaliado=dados.troca.valor_avaliado,
                estado_aparelho=dados.troca.estado_aparelho.strip() if dados.troca.estado_aparelho else None,
                avaliador_id=usuario_id,
            )
        )

        estoque_service.registrar_entrada(
            db,
            produto_id=prod_troca.id,
            quantidade=1,
            origem="troca",
            usuario_id=usuario_id,
            custo_unitario=dados.troca.valor_avaliado,
            aparelho_unidade_id=nova_unidade_troca.id,
            venda_id=venda.id,
            observacao=f"Entrada por troca na Venda #{venda.id} | IMEI {dados.troca.imei}",
        )

    # Integração com Financeiro
    if valor_total > 0:
        financeiro_service.gerar_contas_receber(
            db,
            cliente_id=dados.cliente_id,
            valor_total=valor_total,
            usuario_id=usuario_id,
            venda_id=venda.id,
            num_parcelas=dados.num_parcelas,
            primeiro_vencimento=dados.primeiro_vencimento,
            receber_a_vista=(dados.forma_pagamento == "dinheiro_pix"),
        )

    db.flush()
    return venda


def listar_vendas(db: Session, limite: int = 50) -> list[Venda]:
    return (
        db.query(Venda)
        .options(
            joinedload(Venda.cliente),
            joinedload(Venda.vendedor),
            joinedload(Venda.itens).joinedload(ItemVenda.produto),
            joinedload(Venda.itens).joinedload(ItemVenda.aparelho_unidade),
            joinedload(Venda.trocas).joinedload(TrocaAparelho.aparelho_unidade),
        )
        .order_by(Venda.data_venda.desc())
        .limit(limite)
        .all()
    )