from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Type, TypeVar

from sqlalchemy.orm import Session

from bancada_smart.database import models
from bancada_smart.database.db import get_db
from bancada_smart.modules.estoque import service as estoque_service
from bancada_smart.modules.compras import schemas as compras_schemas
from bancada_smart.modules.compras import service as compras_service
from bancada_smart.modules.operacional import schemas as op_schemas
from bancada_smart.modules.operacional import service as op_service
from bancada_smart.modules.vendas import schemas as vendas_schemas
from bancada_smart.modules.vendas import service as vendas_service

T = TypeVar("T")


def _ajustar_data_os(db: Session, os_obj: models.OrdemServico, inicio: datetime) -> None:
    os_obj.data_abertura = inicio
    os_obj.criado_em = inicio
    historico = sorted(os_obj.historico_status, key=lambda item: item.alterado_em)
    for indice, evento in enumerate(historico):
        evento.alterado_em = inicio + timedelta(days=indice)

    if os_obj.status in ("em_reparo", "concluida", "entregue"):
        os_obj.data_aprovacao = inicio + timedelta(days=2)
    if os_obj.status in ("concluida", "entregue"):
        os_obj.data_conclusao = inicio + timedelta(days=3)
    if os_obj.status == "entregue":
        os_obj.data_entrega = inicio + timedelta(days=4)
        os_obj.garantia_ate = inicio.date() + timedelta(days=4 + os_obj.garantia_dias)
    if os_obj.status == "cancelada":
        os_obj.cancelada_em = inicio + timedelta(days=max(len(historico) - 1, 0))

    contas = db.query(models.ContaReceber).filter_by(os_id=os_obj.id).all()
    for conta in contas:
        conta.criado_em = inicio
        if conta.recebido_em:
            conta.recebido_em = inicio + timedelta(days=4)
        movimentacoes = db.query(models.MovimentacaoFinanceira).filter_by(
            conta_receber_id=conta.id
        ).all()
        for movimentacao in movimentacoes:
            movimentacao.data_movimentacao = conta.recebido_em or inicio

    movimentacoes_estoque = db.query(models.MovimentacaoEstoque).filter_by(
        os_id=os_obj.id
    ).all()
    for movimentacao in movimentacoes_estoque:
        movimentacao.data_movimentacao = inicio + timedelta(days=2)


def _ajustar_data_venda(db: Session, venda: models.Venda, data_venda: datetime) -> None:
    venda.data_venda = data_venda
    venda.criado_em = data_venda
    contas = db.query(models.ContaReceber).filter_by(venda_id=venda.id).all()
    for conta in contas:
        conta.criado_em = data_venda
        if conta.recebido_em:
            conta.recebido_em = data_venda
        movimentacoes = db.query(models.MovimentacaoFinanceira).filter_by(
            conta_receber_id=conta.id
        ).all()
        for movimentacao in movimentacoes:
            movimentacao.data_movimentacao = conta.recebido_em or data_venda

    movimentacoes_estoque = db.query(models.MovimentacaoEstoque).filter_by(
        venda_id=venda.id
    ).all()
    for movimentacao in movimentacoes_estoque:
        movimentacao.data_movimentacao = data_venda


def _ajustar_data_compra(db: Session, compra: models.Compra, data_compra: datetime) -> None:
    compra.data_compra = data_compra
    compra.criado_em = data_compra
    contas = db.query(models.ContaPagar).filter_by(compra_id=compra.id).all()
    for conta in contas:
        conta.criado_em = data_compra
        if conta.pago_em:
            conta.pago_em = data_compra
        movimentacoes = db.query(models.MovimentacaoFinanceira).filter_by(
            conta_pagar_id=conta.id
        ).all()
        for movimentacao in movimentacoes:
            movimentacao.data_movimentacao = conta.pago_em or data_compra

    movimentacoes_estoque = db.query(models.MovimentacaoEstoque).filter_by(
        compra_id=compra.id
    ).all()
    for movimentacao in movimentacoes_estoque:
        movimentacao.data_movimentacao = data_compra


def _filtrar_campos(model: Type[T], dados: dict[str, Any]) -> dict[str, Any]:
    """Mantém apenas colunas existentes no modelo SQLAlchemy."""
    return {k: v for k, v in dados.items() if hasattr(model, k)}


def _get_or_create(
    db: Session, model: Type[T], filtro: dict[str, Any], extras: dict[str, Any] | None = None
) -> T:
    instancia = db.query(model).filter_by(**filtro).first()
    if instancia:
        return instancia
    payload = _filtrar_campos(model, filtro | (extras or {}))
    instancia = model(**payload)
    db.add(instancia)
    db.flush()
    return instancia


def popular_banco() -> None:
    with get_db() as db:
        # 1. Usuários (2 registros)
        admin = _get_or_create(
            db,
            models.Usuario,
            {"email": "joaofrancisco.amello@gmail.com"},
            {"nome": "João Francisco", "perfil": "admin", "ativo": True},
        )
        tecnico = _get_or_create(
            db,
            models.Usuario,
            {"email": "tecnico.bancada@gmail.com"},
            {"nome": "Carlos Técnico", "perfil": "operador", "ativo": True},
        )

        # 2. Marcas e Modelos de Celular (4 marcas / 6 modelos)
        marcas_modelos = {
            "Apple": ["iPhone 11", "iPhone 13"],
            "Samsung": ["Galaxy A54", "Galaxy S23"],
            "Motorola": ["Moto G84"],
            "Xiaomi": ["Redmi Note 13"],
        }
        modelos_db: list[models.ModeloCelular] = []
        for nome_marca, lista_modelos in marcas_modelos.items():
            marca = _get_or_create(
                db, models.Marca, {"nome": nome_marca}, {"criado_por": admin.id}
            )
            for nome_mod in lista_modelos:
                mod = _get_or_create(
                    db,
                    models.ModeloCelular,
                    {"nome": nome_mod, "marca_id": marca.id},
                    {"criado_por": admin.id},
                )
                modelos_db.append(mod)

        # 3. Tipos de Defeito (5 registros)
        nomes_defeitos = [
            "Tela / Display Quebrado",
            "Bateria Viciada / Estufada",
            "Conector de Carga",
            "Oxidação / Contato com Líquido",
            "Falha de Software / Sistema",
        ]
        defeitos_db = [
            _get_or_create(db, models.TipoDefeito, {"nome": d}, {"criado_por": admin.id})
            for d in nomes_defeitos
        ]

        # 4. Fornecedores (3 registros)
        if hasattr(models, "Fornecedor"):
            fornecedores = [
                ("Distribuidora Agreste Peças", "87999110001", "11222333000181"),
                ("TechParts Brasil Atacado", "11988776655", "22333444000192"),
                ("Acessórios Express Nordeste", "81997654321", "33444555000103"),
            ]
            fornecedores_db = [
                _get_or_create(
                    db,
                    models.Fornecedor,
                    {"razao_social": nome_f},
                    {"telefone": tel_f, "cnpj": doc_f, "ativo": True, "criado_por": admin.id},
                )
                for nome_f, tel_f, doc_f in fornecedores
            ]
        else:
            fornecedores_db = []

        # 5. Clientes
        dados_clientes = [
            ("Mariana Silva", "87991234501", "11122233344"),
            ("Rafael Oliveira", "87991234502", "22233344455"),
            ("Beatriz Santos", "87991234503", "33344455566"),
            ("Lucas Ferreira", "87991234504", "44455566677"),
            ("Camila Costa", "87991234505", "55566677788"),
            ("Pedro Henrique", "87991234506", "66677788899"),
            ("Ana Beatriz Lima", "87991234507", "77788899900"),
            ("Gabriel Souza", "87991234508", "88899900011"),
            ("Isabela Rocha", "87991234509", "99900011122"),
            ("Felipe Almeida", "87991234510", "00011122233"),
            ("Larissa Martins", "87991234511", "10111222334"),
            ("Bruno Carvalho", "87991234512", "12131422335"),
            ("Júlia Ribeiro", "87991234513", "13141522336"),
            ("Mateus Gomes", "87991234514", "14151622337"),
            ("Sofia Barbosa", "87991234515", "15161722338"),
            ("André Mendes", "87991234516", "16171822339"),
            ("Letícia Nunes", "87991234517", "17181922340"),
            ("Thiago Moreira", "87991234518", "18192022341"),
        ]
        clientes_db = [
            _get_or_create(
                db,
                models.Cliente,
                {"nome": nome_c},
                {"telefone": tel_c, "cpf_cnpj": cpf_c, "ativo": True, "criado_por": admin.id},
            )
            for nome_c, tel_c, cpf_c in dados_clientes
        ]

        # 6. Catálogo de peças e acessórios para diferentes aparelhos
        catalogo_pecas = [
            ("Tela OLED iPhone 13", Decimal("420.00"), Decimal("240.00"), 20),
            ("Tela Incell iPhone 11", Decimal("220.00"), Decimal("110.00"), 20),
            ("Bateria Original Galaxy A54", Decimal("160.00"), Decimal("75.00"), 25),
            ("Conector de Carga Moto G84", Decimal("90.00"), Decimal("28.00"), 25),
            ("Tela AMOLED Redmi Note 13", Decimal("310.00"), Decimal("165.00"), 20),
            ("Bateria iPhone 11", Decimal("135.00"), Decimal("62.00"), 20),
            ("Conector USB-C Galaxy S23", Decimal("125.00"), Decimal("48.00"), 20),
        ]
        pecas_prod_db: list[models.Produto] = []
        for nome_p, preco_v, custo_m, qtd_ini in catalogo_pecas:
            prod = db.query(models.Produto).filter_by(nome=nome_p).first()
            if not prod:
                prod = models.Produto(
                    **_filtrar_campos(
                        models.Produto,
                        {
                            "nome": nome_p,
                            "tipo": "peca",
                            "preco_venda": preco_v,
                            "custo_medio": custo_m,
                            "estoque_atual": 0,
                            "estoque_minimo": 2,
                            "ativo": True,
                            "criado_por": admin.id,
                        },
                    )
                )
                db.add(prod)
                db.flush()
                db.add(
                    models.Peca(
                        **_filtrar_campos(
                            models.Peca,
                            {
                                "produto_id": prod.id,
                                "modelo_celular_id": modelos_db[0].id,
                                "criado_por": admin.id,
                            },
                        )
                    )
                )
                db.flush()
                estoque_service.registrar_entrada(
                    db,
                    produto_id=prod.id,
                    quantidade=qtd_ini,
                    origem="compra",
                    usuario_id=admin.id,
                    custo_unitario=custo_m,
                    observacao="Carga inicial de estoque (seed)",
                )
            pecas_prod_db.append(prod)

        catalogo_loja = [
            ("Película 3D Privacidade", Decimal("35.00"), Decimal("8.00"), 30),
            ("Cabo USB-C Turbo 60W", Decimal("45.00"), Decimal("14.00"), 30),
            ("Capa Silicone Anti-Impacto", Decimal("40.00"), Decimal("10.00"), 30),
            ("Carregador USB-C 25W", Decimal("89.00"), Decimal("42.00"), 20),
            ("Fone Bluetooth Compacto", Decimal("119.00"), Decimal("58.00"), 15),
            ("Suporte Veicular Magnético", Decimal("55.00"), Decimal("22.00"), 20),
        ]
        loja_produtos_db: list[models.Produto] = []
        for nome_l, preco_v, custo_m, qtd_ini in catalogo_loja:
            prod = db.query(models.Produto).filter_by(nome=nome_l).first()
            if not prod:
                prod = models.Produto(
                    **_filtrar_campos(
                        models.Produto,
                        {
                            "nome": nome_l,
                            "tipo": "acessorio",
                            "preco_venda": preco_v,
                            "custo_medio": custo_m,
                            "estoque_atual": 0,
                            "estoque_minimo": 3,
                            "ativo": True,
                            "criado_por": admin.id,
                        },
                    )
                )
                db.add(prod)
                db.flush()
                estoque_service.registrar_entrada(
                    db,
                    produto_id=prod.id,
                    quantidade=qtd_ini,
                    origem="compra",
                    usuario_id=admin.id,
                    custo_unitario=custo_m,
                    observacao="Carga inicial de loja (seed)",
                )
            loja_produtos_db.append(prod)

        # 7. Serviços de Bancada (5 registros)
        dados_servicos = [
            ("Troca de Tela / Frontal", Decimal("120.00")),
            ("Substituição de Bateria", Decimal("80.00")),
            ("Troca de Conector de Carga", Decimal("90.00")),
            ("Banho Químico / Desoxidação", Decimal("150.00")),
            ("Reinstalação de Software / Backup", Decimal("70.00")),
        ]
        servicos_db = [
            _get_or_create(
                db,
                models.Servico,
                {"nome": nome_s},
                {"preco_padrao": preco_s, "ativo": True, "criado_por": admin.id},
            )
            for nome_s, preco_s in dados_servicos
        ]

        # 8. Aparelhos e Ordens de Serviço (6 OS em etapas variadas — só roda se não houver OS)
        if db.query(models.OrdemServico).count() == 0:
            aparelhos_db = []
            cores = ["Preto", "Branco", "Azul", "Grafite", "Verde", "Prata"]
            for idx, cli in enumerate(clientes_db):
                ap = op_service.cadastrar_aparelho_cliente(
                    db,
                    op_schemas.AparelhoClienteCreate(
                        cliente_id=cli.id,
                        modelo_celular_id=modelos_db[idx % len(modelos_db)].id,
                        imei=f"3569380356{idx:05d}",
                        cor=cores[idx % len(cores)],
                        observacoes="Aparelho recebido sem película",
                    ),
                    admin.id,
                )
                aparelhos_db.append(ap)

            # OS #1: Aberta
            op_service.abrir_os(
                db,
                op_schemas.OrdemServicoCreate(
                    cliente_id=clientes_db[0].id,
                    aparelho_cliente_id=aparelhos_db[0].id,
                    tecnico_id=tecnico.id,
                    tipo_defeito_id=defeitos_db[0].id,
                    defeito_relatado="Tela trincada após queda, touch falhando na parte inferior.",
                    garantia_dias=90,
                    cobrar=True,
                ),
                admin.id,
            )

            # OS #2: Em Diagnóstico
            os2 = op_service.abrir_os(
                db,
                op_schemas.OrdemServicoCreate(
                    cliente_id=clientes_db[1].id,
                    aparelho_cliente_id=aparelhos_db[1].id,
                    tecnico_id=tecnico.id,
                    tipo_defeito_id=defeitos_db[3].id,
                    defeito_relatado="Caiu na água e não liga.",
                    garantia_dias=90,
                    cobrar=True,
                ),
                admin.id,
            )
            op_service.atualizar_diagnostico_e_status(
                db,
                os_id=os2.id,
                novo_status="em_diagnostico",
                usuario_id=tecnico.id,
                diagnostico="Placa apresenta sinais leves de oxidação próximo ao conector FPC.",
            )

            # OS #3: Em Reparo (com peça baixada e serviço lançado)
            os3 = op_service.abrir_os(
                db,
                op_schemas.OrdemServicoCreate(
                    cliente_id=clientes_db[2].id,
                    aparelho_cliente_id=aparelhos_db[2].id,
                    tecnico_id=tecnico.id,
                    tipo_defeito_id=defeitos_db[1].id,
                    defeito_relatado="Desligando com 30% de carga.",
                    garantia_dias=90,
                    cobrar=True,
                ),
                admin.id,
            )
            op_service.atualizar_diagnostico_e_status(
                db,
                os_id=os3.id,
                novo_status="em_reparo",
                usuario_id=tecnico.id,
                diagnostico="Bateria com saúde degradada; substituição aprovada.",
            )
            op_service.adicionar_peca_os(
                db,
                op_schemas.ItemOsPecaCreate(
                    os_id=os3.id,
                    peca_id=pecas_prod_db[2].id,
                    quantidade=1,
                    preco_unitario=pecas_prod_db[2].preco_venda,
                ),
                tecnico.id,
            )
            op_service.adicionar_servico_os(
                db,
                op_schemas.ServicoOsCreate(
                    os_id=os3.id,
                    servico_id=servicos_db[1].id,
                    valor=servicos_db[1].preco_padrao,
                ),
            )

            # OS #4: Concluída (pronta para retirada)
            os4 = op_service.abrir_os(
                db,
                op_schemas.OrdemServicoCreate(
                    cliente_id=clientes_db[3].id,
                    aparelho_cliente_id=aparelhos_db[3].id,
                    tecnico_id=tecnico.id,
                    tipo_defeito_id=defeitos_db[2].id,
                    defeito_relatado="Não carrega, cabo fica folgado.",
                    garantia_dias=90,
                    cobrar=True,
                ),
                admin.id,
            )
            op_service.adicionar_peca_os(
                db,
                op_schemas.ItemOsPecaCreate(
                    os_id=os4.id,
                    peca_id=pecas_prod_db[3].id,
                    quantidade=1,
                    preco_unitario=pecas_prod_db[3].preco_venda,
                ),
                tecnico.id,
            )
            op_service.adicionar_servico_os(
                db,
                op_schemas.ServicoOsCreate(
                    os_id=os4.id,
                    servico_id=servicos_db[2].id,
                    valor=servicos_db[2].preco_padrao,
                ),
            )
            op_service.atualizar_diagnostico_e_status(
                db,
                os_id=os4.id,
                novo_status="concluida",
                usuario_id=tecnico.id,
                diagnostico="Conector substituído e carregamento testado.",
            )

            # OS #5: Entregue e Faturada (gera garantia e lançamento financeiro)
            os5 = op_service.abrir_os(
                db,
                op_schemas.OrdemServicoCreate(
                    cliente_id=clientes_db[4].id,
                    aparelho_cliente_id=aparelhos_db[4].id,
                    tecnico_id=tecnico.id,
                    tipo_defeito_id=defeitos_db[0].id,
                    defeito_relatado="Display apagado após impacto.",
                    garantia_dias=90,
                    cobrar=True,
                ),
                admin.id,
            )
            op_service.adicionar_peca_os(
                db,
                op_schemas.ItemOsPecaCreate(
                    os_id=os5.id,
                    peca_id=pecas_prod_db[4].id,
                    quantidade=1,
                    preco_unitario=pecas_prod_db[4].preco_venda,
                ),
                tecnico.id,
            )
            op_service.adicionar_servico_os(
                db,
                op_schemas.ServicoOsCreate(
                    os_id=os5.id,
                    servico_id=servicos_db[0].id,
                    valor=servicos_db[0].preco_padrao,
                ),
            )
            op_service.entregar_e_faturar_os(
                db,
                op_schemas.EntregarOsInput(
                    os_id=os5.id,
                    desconto_valor=Decimal("20.00"),
                    forma_pagamento="dinheiro_pix",
                    num_parcelas=1,
                    primeiro_vencimento=date.today(),
                    observacao="Pago via PIX na retirada.",
                ),
                admin.id,
            )

            # OS #6: Cancelada (para testar histórico e estorno)
            os6 = op_service.abrir_os(
                db,
                op_schemas.OrdemServicoCreate(
                    cliente_id=clientes_db[5].id,
                    aparelho_cliente_id=aparelhos_db[5].id,
                    tecnico_id=tecnico.id,
                    tipo_defeito_id=defeitos_db[4].id,
                    defeito_relatado="Aparelho reiniciando em loop.",
                    garantia_dias=90,
                    cobrar=True,
                ),
                admin.id,
            )
            op_service.cancelar_os(
                db,
                os_id=os6.id,
                motivo="Cliente desistiu do orçamento antes do reparo.",
                usuario_id=admin.id,
            )

        # 9. Histórico de uso distribuído pelos últimos 90 dias
        agora = datetime.now(timezone.utc)
        if not db.query(models.OrdemServico).filter(
            models.OrdemServico.defeito_relatado.like("[SEED-3M]%")
        ).first():
            cores = ["Preto", "Branco", "Azul", "Grafite", "Verde", "Prata"]
            textos_defeito = [
                "Tela trincada após queda, com falha intermitente no touch.",
                "Bateria descarrega rapidamente e aparelho desliga sozinho.",
                "Conector frouxo; aparelho carrega apenas em determinada posição.",
                "Aparelho molhou e apresenta sinais de oxidação.",
                "Sistema travando durante a inicialização.",
                "Câmera traseira não focaliza após impacto.",
            ]

            for indice in range(18):
                cliente = clientes_db[indice % len(clientes_db)]
                imei = f"3571111111{indice:05d}"
                aparelho = _get_or_create(
                    db,
                    models.AparelhoCliente,
                    {"cliente_id": cliente.id, "imei": imei},
                    {
                        "modelo_celular_id": modelos_db[indice % len(modelos_db)].id,
                        "cor": cores[indice % len(cores)],
                        "observacoes": "Aparelho recebido para atendimento de demonstração.",
                        "ativo": True,
                        "criado_por": admin.id,
                    },
                )
                tipo_caso = indice % 6
                os_obj = op_service.abrir_os(
                    db,
                    op_schemas.OrdemServicoCreate(
                        cliente_id=cliente.id,
                        aparelho_cliente_id=aparelho.id,
                        tecnico_id=tecnico.id,
                        tipo_defeito_id=defeitos_db[indice % len(defeitos_db)].id,
                        defeito_relatado=f"[SEED-3M] {textos_defeito[indice % len(textos_defeito)]}",
                        garantia_dias=90,
                        cobrar=True,
                    ),
                    admin.id,
                )

                if tipo_caso >= 1:
                    op_service.atualizar_diagnostico_e_status(
                        db,
                        os_id=os_obj.id,
                        novo_status="em_diagnostico",
                        usuario_id=tecnico.id,
                        diagnostico="Testes realizados; falha compatível com o relato do cliente.",
                    )
                if tipo_caso in (2, 3, 4):
                    op_service.atualizar_diagnostico_e_status(
                        db,
                        os_id=os_obj.id,
                        novo_status="em_reparo",
                        usuario_id=tecnico.id,
                        diagnostico="Orçamento aprovado; reparo iniciado.",
                    )
                    peca = pecas_prod_db[indice % len(pecas_prod_db)]
                    op_service.adicionar_peca_os(
                        db,
                        op_schemas.ItemOsPecaCreate(
                            os_id=os_obj.id,
                            peca_id=peca.id,
                            quantidade=1,
                            preco_unitario=peca.preco_venda,
                        ),
                        tecnico.id,
                    )
                    servico = servicos_db[indice % len(servicos_db)]
                    op_service.adicionar_servico_os(
                        db,
                        op_schemas.ServicoOsCreate(
                            os_id=os_obj.id,
                            servico_id=servico.id,
                            valor=servico.preco_padrao,
                        ),
                    )
                if tipo_caso in (3, 4):
                    op_service.atualizar_diagnostico_e_status(
                        db,
                        os_id=os_obj.id,
                        novo_status="concluida",
                        usuario_id=tecnico.id,
                        diagnostico="Reparo concluído e aparelho aprovado nos testes.",
                    )
                if tipo_caso == 4:
                    op_service.entregar_e_faturar_os(
                        db,
                        op_schemas.EntregarOsInput(
                            os_id=os_obj.id,
                            forma_pagamento="dinheiro_pix",
                            primeiro_vencimento=(agora - timedelta(days=88 - indice * 5)).date(),
                            observacao="Atendimento de demonstração concluído.",
                        ),
                        admin.id,
                    )
                elif tipo_caso == 5:
                    op_service.cancelar_os(
                        db,
                        os_id=os_obj.id,
                        motivo="Cliente optou por não prosseguir após o diagnóstico.",
                        usuario_id=admin.id,
                    )

                inicio = agora - timedelta(days=88 - indice * 5)
                _ajustar_data_os(db, os_obj, inicio)

        if not db.query(models.Compra).filter(
            models.Compra.numero_documento.like("SEED-3M-COMPRA-%")
        ).first() and fornecedores_db:
            for indice in range(4):
                data_compra = agora - timedelta(days=84 - indice * 24)
                compra = compras_service.registrar_compra(
                    db,
                    compras_schemas.CompraCreate(
                        fornecedor_id=fornecedores_db[indice % len(fornecedores_db)].id,
                        numero_documento=f"SEED-3M-COMPRA-{indice + 1:02d}",
                        condicao_pagamento="a_vista" if indice % 2 == 0 else "a_prazo",
                        num_parcelas=1 if indice % 2 == 0 else 2,
                        primeiro_vencimento=data_compra.date(),
                        observacao="Reposição periódica de estoque para dados de demonstração.",
                        itens=[
                            compras_schemas.ItemCompraCreate(
                                produto_id=pecas_prod_db[indice % len(pecas_prod_db)].id,
                                quantidade=3 + indice,
                                custo_unitario=pecas_prod_db[indice % len(pecas_prod_db)].custo_medio,
                            ),
                            compras_schemas.ItemCompraCreate(
                                produto_id=loja_produtos_db[indice % len(loja_produtos_db)].id,
                                quantidade=4 + indice,
                                custo_unitario=loja_produtos_db[indice % len(loja_produtos_db)].custo_medio,
                            ),
                        ],
                    ),
                    admin.id,
                )
                _ajustar_data_compra(db, compra, data_compra)

        if not db.query(models.Venda).filter(
            models.Venda.observacao.like("Seed 3 meses:%")
        ).first():
            for indice in range(12):
                data_venda = agora - timedelta(days=88 - indice * 7)
                produto = loja_produtos_db[indice % len(loja_produtos_db)]
                pagamento = "dinheiro_pix" if indice % 2 == 0 else "cartao"
                venda = vendas_service.registrar_venda(
                    db,
                    vendas_schemas.VendaCreate(
                        cliente_id=clientes_db[indice % len(clientes_db)].id,
                        forma_pagamento=pagamento,
                        num_parcelas=1 if pagamento == "dinheiro_pix" else 2,
                        primeiro_vencimento=data_venda.date(),
                        observacao=f"Seed 3 meses: venda de demonstração {indice + 1:02d}",
                        itens=[
                            vendas_schemas.ItemVendaCreate(
                                produto_id=produto.id,
                                quantidade=1 + (indice % 2),
                                preco_unitario=produto.preco_venda,
                            )
                        ],
                    ),
                    tecnico.id,
                )
                _ajustar_data_venda(db, venda, data_venda)

    print("Banco povoado com sucesso!")


if __name__ == "__main__":
    popular_banco()