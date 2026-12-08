from datetime import date
from decimal import Decimal
from typing import Literal, cast
import streamlit as st
from pydantic import ValidationError
from bancada_smart.database.db import get_db
from bancada_smart.modules.cadastro.service import listar_fornecedores, listar_produtos
from bancada_smart.modules.compras import schemas, service
from bancada_smart.modules.auth.permissions import exigir_admin

st.header("📦 Compras & Entrada de Mercadorias")
exigir_admin("Você não tem permissão para acessar esse módulo.")
usuario_id = st.session_state["usuario_id"]

if "carrinho_compra" not in st.session_state:
    st.session_state["carrinho_compra"] = []

aba_nova, aba_historico = st.tabs(["➕ Registrar Nova Compra", "📜 Histórico de Compras"])

with aba_nova:
    with get_db() as db:
        fornecedores = listar_fornecedores(db)
        produtos = listar_produtos(db)

    if not fornecedores or not produtos:
        st.warning("Cadastre pelo menos 1 Fornecedor e 1 Produto no módulo 'Cadastros' antes de lançar compras.")
        st.stop()

    prod_por_label = {f"{p.id} - {p.nome} [{p.tipo.upper()}]": p for p in produtos}

    st.subheader("1. Adicionar Itens da Nota")
    prod_label = st.selectbox("Produto *", list(prod_por_label.keys()), key="compra_prod_sel")
    prod_obj = prod_por_label[prod_label]

    c1, c2 = st.columns(2)
    qtd = c1.number_input("Quantidade *", min_value=1, value=1, step=1, key="compra_qtd")
    custo_un = c2.number_input(
        "Custo Unitário (R$) *",
        min_value=0.0,
        value=float(prod_obj.custo_medio),
        step=5.0,
        format="%.2f",
        key="compra_custo",
    )

    unidades_input = []
    if prod_obj.tipo == "aparelho":
        st.info("Informe o IMEI (15 dígitos) e condição de cada aparelho comprado:")
        for i in range(int(qtd)):
            u1, u2, u3, u4 = st.columns([2, 1.5, 1, 1.2])
            imei_val = u1.text_input(f"IMEI #{i+1} *", max_chars=15, key=f"imei_{prod_obj.id}_{i}")
            serie_val = u2.text_input(f"Nº Série #{i+1}", key=f"serie_{prod_obj.id}_{i}")
            cond_val = u3.selectbox(f"Condição #{i+1}", ["novo", "usado"], key=f"cond_{prod_obj.id}_{i}")
            pv_val = u4.number_input(
                f"Venda #{i+1} (R$)",
                min_value=0.0,
                value=float(prod_obj.preco_venda),
                step=50.0,
                format="%.2f",
                key=f"pv_{prod_obj.id}_{i}",
            )
            unidades_input.append({
                "imei": imei_val,
                "numero_serie": serie_val or None,
                "condicao": cond_val,
                "preco_venda": Decimal(str(pv_val)),
            })

    if st.button("Adicionar Item à Compra"):
        try:
            unidades_validas = [
                schemas.AparelhoUnidadeEntrada(**u) for u in unidades_input
            ]
            item_validado = schemas.ItemCompraCreate(
                produto_id=prod_obj.id,
                quantidade=int(qtd),
                custo_unitario=Decimal(str(custo_un)),
                unidades_aparelho=unidades_validas,
            )
            st.session_state["carrinho_compra"].append({
                "nome": prod_obj.nome,
                "tipo": prod_obj.tipo,
                "schema": item_validado,
            })
            st.success(f"'{prod_obj.nome}' adicionado à lista!")
            st.rerun()
        except ValidationError as e:
            st.error(f"Dados inválidos: {e}")

    # Exibe carrinho atual
    if st.session_state["carrinho_compra"]:
        st.divider()
        st.subheader("2. Itens na Compra e Pagamento")

        linhas_carrinho = []
        total_compra = Decimal("0.00")
        for idx, entry in enumerate(st.session_state["carrinho_compra"]):
            it: schemas.ItemCompraCreate = entry["schema"]
            subtotal = Decimal(it.quantidade) * it.custo_unitario
            total_compra += subtotal
            imeis_str = ", ".join(u.imei for u in it.unidades_aparelho) if it.unidades_aparelho else "-"
            linhas_carrinho.append({
                "#": idx + 1,
                "Produto": entry["nome"],
                "Qtd": it.quantidade,
                "Custo Unit. (R$)": float(it.custo_unitario),
                "Subtotal (R$)": float(subtotal),
                "IMEIs": imeis_str,
            })

        st.dataframe(linhas_carrinho, use_container_width=True, hide_index=True)
        st.metric("Valor Total da Compra", f"R$ {total_compra:,.2f}")

        if st.button("Limpar Lista de Itens"):
            st.session_state["carrinho_compra"] = []
            st.rerun()

        with st.form("form_finalizar_compra"):
            forn_map = {f"{f.id} - {f.razao_social}": f.id for f in fornecedores}
            f1, f2 = st.columns([2, 1])
            forn_sel = f1.selectbox("Fornecedor *", list(forn_map.keys()))
            num_doc = f2.text_input("Nº Nota / Documento")

            p1, p2, p3 = st.columns(3)
            cond_pag = cast(
                Literal["a_vista", "a_prazo"],
                p1.selectbox(
                    "Condição de Pagamento *",
                    options=["a_vista", "a_prazo"],
                    format_func=lambda x: "À Vista (Quita no Caixa)" if x == "a_vista" else "A Prazo (Contas a Pagar)",
                ),
            )
            num_parc = p2.number_input("Nº Parcelas", min_value=1, max_value=24, value=1, step=1)
            prim_venc = p3.date_input("1º Vencimento", value=date.today())
            obs = st.text_input("Observação (opcional)")

            if st.form_submit_button("✅ Finalizar Compra (Atualizar Estoque + Financeiro)", type="primary"):
                try:
                    dados_compra = schemas.CompraCreate(
                        fornecedor_id=forn_map[forn_sel],
                        numero_documento=num_doc or None,
                        condicao_pagamento=cond_pag,
                        num_parcelas=int(num_parc),
                        primeiro_vencimento=prim_venc,
                        observacao=obs or None,
                        itens=[e["schema"] for e in st.session_state["carrinho_compra"]],
                    )
                    with get_db() as db:
                        compra_salva = service.registrar_compra(db, dados_compra, usuario_id)
                    st.session_state["carrinho_compra"] = []
                    st.success(f"Compra #{compra_salva.id} registrada! Estoque e Financeiro atualizados.")
                    st.rerun()
                except (ValidationError, ValueError) as e:
                    st.error(f"Erro ao finalizar compra: {e}")

with aba_historico:
    with get_db() as db:
        compras = service.listar_compras(db)

    if compras:
        for c in compras:
            with st.expander(
                f"Compra #{c.id} | {c.fornecedor.razao_social} | "
                f"R$ {c.valor_total:,.2f} | {c.data_compra.strftime('%d/%m/%Y %H:%M')} ({c.status.upper()})"
            ):
                st.write(
                    f"**Documento:** {c.numero_documento or '-'} | "
                    f"**Pagamento:** {c.condicao_pagamento} ({c.num_parcelas}x) | "
                    f"**Lançado por:** {c.usuario.nome}"
                )
                st.dataframe(
                    [
                        {
                            "Produto": it.produto.nome,
                            "Quantidade": it.quantidade,
                            "Custo Unit. (R$)": float(it.custo_unitario),
                            "Subtotal (R$)": float(Decimal(it.quantidade) * it.custo_unitario),
                        }
                        for it in c.itens
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
    else:
        st.info("Nenhuma compra registrada ainda.")