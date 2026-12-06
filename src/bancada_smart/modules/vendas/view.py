from datetime import date
from decimal import Decimal
from typing import Literal, cast
import streamlit as st
from pydantic import ValidationError
from bancada_smart.database.db import get_db
from bancada_smart.modules.cadastro.service import listar_clientes, listar_produtos
from bancada_smart.modules.estoque.service import listar_aparelhos_unidade
from bancada_smart.modules.vendas import schemas, service

st.header("🛒 Vendas & PDV (Balcão)")
usuario_id = st.session_state["usuario_id"]

if "carrinho_venda" not in st.session_state:
    st.session_state["carrinho_venda"] = []

aba_pdv, aba_historico = st.tabs(["💳 Nova Venda (PDV)", "📜 Histórico & Comprovantes"])

with aba_pdv:
    with get_db() as db:
        clientes = listar_clientes(db)
        produtos = listar_produtos(db)
        unidades_disponiveis = listar_aparelhos_unidade(db, status="em_estoque")

    if not clientes or not produtos:
        st.warning("Cadastre Clientes e Produtos antes de registrar vendas.")
        st.stop()

    prod_map = {
        f"{p.id} - {p.nome} [{p.tipo.upper()}] (Saldo: {p.estoque_atual})": p
        for p in produtos
    }

    st.subheader("1. Adicionar Produtos ao Carrinho")
    prod_sel = st.selectbox("Produto *", list(prod_map.keys()), key="venda_prod_sel")
    prod_obj = prod_map[prod_sel]

    unidade_id_sel = None
    preco_sugerido = float(prod_obj.preco_venda)
    imei_label = "-"

    if prod_obj.tipo == "aparelho":
        unidades_do_modelo = [u for u in unidades_disponiveis if u.produto_id == prod_obj.id]
        if not unidades_do_modelo:
            st.error("Não há unidades físicas (IMEI) em estoque para este modelo de aparelho.")
        else:
            un_map = {
                f"IMEI: {u.imei} ({u.condicao.upper()} | R$ {(u.preco_venda or prod_obj.preco_venda):.2f})": u
                for u in unidades_do_modelo
            }
            un_sel = st.selectbox("Unidade Física (IMEI) *", list(un_map.keys()))
            un_obj = un_map[un_sel]
            unidade_id_sel = un_obj.id
            imei_label = un_obj.imei
            preco_sugerido = float(un_obj.preco_venda if un_obj.preco_venda is not None else prod_obj.preco_venda)

        c1, c2 = st.columns(2)
        qtd_v = c1.number_input("Quantidade", value=1, disabled=True)
        preco_v = c2.number_input("Preço Unitário (R$) *", min_value=0.0, value=preco_sugerido, step=10.0, format="%.2f")
    else:
        c1, c2 = st.columns(2)
        qtd_v = c1.number_input("Quantidade *", min_value=1, value=1, step=1)
        preco_v = c2.number_input("Preço Unitário (R$) *", min_value=0.0, value=preco_sugerido, step=5.0, format="%.2f")

    if st.button("➕ Adicionar ao Carrinho"):
        try:
            item_valido = schemas.ItemVendaCreate(
                produto_id=prod_obj.id,
                aparelho_unidade_id=unidade_id_sel,
                quantidade=int(qtd_v),
                preco_unitario=Decimal(str(preco_v)),
            )
            st.session_state["carrinho_venda"].append({
                "nome": prod_obj.nome,
                "imei": imei_label,
                "schema": item_valido,
            })
            st.success(f"'{prod_obj.nome}' adicionado ao carrinho!")
            st.rerun()
        except (ValidationError, ValueError) as e:
            st.error(f"Erro: {e}")

    if st.session_state["carrinho_venda"]:
        st.divider()
        st.subheader("2. Resumo do Carrinho, Troca e Fechamento")

        linhas = []
        subtotal_venda = Decimal("0.00")
        for idx, entry in enumerate(st.session_state["carrinho_venda"]):
            it: schemas.ItemVendaCreate = entry["schema"]
            sub = Decimal(it.quantidade) * it.preco_unitario
            subtotal_venda += sub
            linhas.append({
                "#": idx + 1,
                "Produto": entry["nome"],
                "IMEI": entry["imei"],
                "Qtd": it.quantidade,
                "Unit. (R$)": float(it.preco_unitario),
                "Subtotal (R$)": float(sub),
            })

        st.dataframe(linhas, use_container_width=True, hide_index=True)

        if st.button("🗑️ Limpar Carrinho"):
            st.session_state["carrinho_venda"] = []
            st.rerun()

        # Troca de aparelho usado (opcional)
        incluir_troca = st.checkbox("🔄 Cliente entregou aparelho usado como parte do pagamento (Troca)?")
        dados_troca_dict = None
        if incluir_troca:
            aparelhos_cat = [p for p in produtos if p.tipo == "aparelho"]
            if not aparelhos_cat:
                st.warning("Cadastre o modelo de aparelho no catálogo para receber troca.")
            else:
                with st.container(border=True):
                    st.markdown("**Dados do Aparelho Recebido na Troca**")
                    ap_cat_map = {f"{p.id} - {p.nome}": p.id for p in aparelhos_cat}
                    t1, t2, t3 = st.columns([2, 1.5, 1.5])
                    mod_troca_sel = t1.selectbox("Modelo Equivalente *", list(ap_cat_map.keys()))
                    imei_troca = t2.text_input("IMEI do Usado (15 dígitos) *", max_chars=15)
                    serie_troca = t3.text_input("Nº Série (opcional)")

                    t4, t5, t6 = st.columns([1.2, 1.2, 2])
                    val_aval = t4.number_input("Valor Avaliado (Abate) (R$) *", min_value=0.0, step=50.0, format="%.2f")
                    val_revenda = t5.number_input("Preço Sugerido Revenda (R$)", min_value=0.0, step=50.0, format="%.2f")
                    estado_troca = t6.text_input("Estado Físico / Observações")

                    dados_troca_dict = {
                        "produto_id": ap_cat_map[mod_troca_sel],
                        "imei": imei_troca,
                        "numero_serie": serie_troca or None,
                        "valor_avaliado": Decimal(str(val_aval)),
                        "preco_revenda_sugerido": Decimal(str(val_revenda)) if val_revenda > 0 else None,
                        "estado_aparelho": estado_troca or None,
                    }

        with st.form("form_fechar_venda"):
            cli_map = {f"{c.id} - {c.nome} ({c.cpf_cnpj or 's/ doc'})": c.id for c in clientes}
            v1, v2 = st.columns([2, 1])
            cli_sel = v1.selectbox("Cliente *", list(cli_map.keys()))
            desc_val = v2.number_input("Desconto (R$)", min_value=0.0, value=0.0, step=5.0, format="%.2f")

            p1, p2, p3 = st.columns(3)
            forma_pg = cast(
                Literal["dinheiro_pix", "cartao"],
                p1.selectbox(
                    "Forma de Pagamento",
                    options=["dinheiro_pix", "cartao"],
                    format_func=lambda x: "Dinheiro / PIX (À Vista)" if x == "dinheiro_pix" else "Cartão",
                ),
            )
            n_parc = p2.number_input("Nº Parcelas", min_value=1, max_value=18, value=1, step=1)
            venc_1 = p3.date_input("1º Vencimento", value=date.today())
            obs_v = st.text_input("Observação (opcional)")

            troca_prev = dados_troca_dict["valor_avaliado"] if dados_troca_dict else Decimal("0.00")
            total_liquido_prev = max(Decimal("0.00"), subtotal_venda - Decimal(str(desc_val)) - troca_prev)
            st.metric("Total Líquido a Pagar", f"R$ {total_liquido_prev:,.2f}")

            if st.form_submit_button("✅ Finalizar Venda (Baixar Estoque + Gerar Financeiro)", type="primary"):
                try:
                    troca_obj = schemas.TrocaAparelhoCreate(**dados_troca_dict) if dados_troca_dict else None
                    dados_venda = schemas.VendaCreate(
                        cliente_id=cli_map[cli_sel],
                        desconto_valor=Decimal(str(desc_val)),
                        forma_pagamento=forma_pg,
                        num_parcelas=int(n_parc),
                        primeiro_vencimento=venc_1,
                        observacao=obs_v or None,
                        itens=[e["schema"] for e in st.session_state["carrinho_venda"]],
                        troca=troca_obj,
                    )
                    with get_db() as db:
                        venda_salva = service.registrar_venda(db, dados_venda, usuario_id)
                    st.session_state["carrinho_venda"] = []
                    st.success(f"Venda #{venda_salva.id} concluída! Estoque e Financeiro atualizados.")
                    st.rerun()
                except (ValidationError, ValueError) as e:
                    st.error(f"Erro ao finalizar venda: {e}")

with aba_historico:
    with get_db() as db:
        vendas = service.listar_vendas(db)

    if vendas:
        for v in vendas:
            with st.expander(
                f"Venda #{v.id} | {v.cliente.nome} | Total: R$ {v.valor_total:,.2f} "
                f"| {v.data_venda.strftime('%d/%m/%Y %H:%M')} ({v.status.upper()})"
            ):
                st.write(
                    f"**Vendedor:** {v.vendedor.nome} | "
                    f"**Subtotal:** R$ {v.subtotal:,.2f} | "
                    f"**Desconto:** R$ {v.desconto_valor:,.2f} | "
                    f"**Troca:** R$ {v.valor_troca:,.2f} | "
                    f"**Pagamento:** {v.forma_pagamento or 'Quitado c/ Troca'} ({v.num_parcelas}x)"
                )
                st.dataframe(
                    [
                        {
                            "Produto": it.produto.nome,
                            "IMEI": it.aparelho_unidade.imei if it.aparelho_unidade else "-",
                            "Qtd": it.quantidade,
                            "Unit. (R$)": float(it.preco_unitario),
                            "Subtotal (R$)": float(Decimal(it.quantidade) * it.preco_unitario),
                        }
                        for it in v.itens
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
                if v.trocas:
                    for t in v.trocas:
                        st.info(
                            f"🔄 Aparelho recebido na troca: IMEI `{t.aparelho_unidade.imei}` "
                            f"avaliado em R$ {t.valor_avaliado:,.2f}"
                        )
    else:
        st.info("Nenhuma venda registrada ainda.")