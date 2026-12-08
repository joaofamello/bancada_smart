from datetime import date
from decimal import Decimal
from typing import Any, Type, TypeVar

from sqlalchemy.orm import Session

from bancada_smart.database import models
from bancada_smart.database.db import get_db
from bancada_smart.modules.estoque import service as estoque_service
from bancada_smart.modules.operacional import schemas as op_schemas
from bancada_smart.modules.operacional import service as op_service

T = TypeVar("T")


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
            for nome_f, tel_f, doc_f in fornecedores:
                _get_or_create(
                    db,
                    models.Fornecedor,
                    {"razao_social": nome_f},
                    {"telefone": tel_f, "cnpj": doc_f, "ativo": True, "criado_por": admin.id},
                )

        # 5. Clientes (6 registros)
        dados_clientes = [
            ("Mariana Silva", "87991234501", "11122233344"),
            ("Rafael Oliveira", "87991234502", "22233344455"),
            ("Beatriz Santos", "87991234503", "33344455566"),
            ("Lucas Ferreira", "87991234504", "44455566677"),
            ("Camila Costa", "87991234505", "55566677788"),
            ("Pedro Henrique", "87991234506", "66677788899"),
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

        # 6. Catálogo: Peças (5) e Produtos de Loja (3)
        catalogo_pecas = [
            ("Tela OLED iPhone 13", Decimal("420.00"), Decimal("240.00"), 6),
            ("Tela Incell iPhone 11", Decimal("220.00"), Decimal("110.00"), 8),
            ("Bateria Original Galaxy A54", Decimal("160.00"), Decimal("75.00"), 10),
            ("Conector de Carga Moto G84", Decimal("90.00"), Decimal("28.00"), 10),
            ("Tela AMOLED Redmi Note 13", Decimal("310.00"), Decimal("165.00"), 5),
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
            ("Película 3D Privacidade", Decimal("35.00"), Decimal("8.00"), 10),
            ("Cabo USB-C Turbo 60W", Decimal("45.00"), Decimal("14.00"), 10),
            ("Capa Silicone Anti-Impacto", Decimal("40.00"), Decimal("10.00"), 10),
        ]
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
                        imei=f"35693803564380{idx}",
                        cor=cores[idx],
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

    print("Banco povoado com sucesso!")


if __name__ == "__main__":
    popular_banco()