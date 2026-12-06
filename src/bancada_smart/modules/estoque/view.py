from decimal import Decimal
from typing import Literal, cast
import streamlit as st
from pydantic import ValidationError
from bancada_smart.database.db import get_db
from bancada_smart.modules.estoque import schemas, service

st.header("🏭 Controle de Estoque & Movimentações")
usuario_id = st.session_state["usuario_id"]

aba_posicao, aba_imei, aba_kardex, aba_ajuste = st.tabs([
    "📊 Posição Atual & Alertas",
    "📱 Unidades por IMEI",
    "📜 Kardex (Histórico)",
    "⚖️ Ajuste de Inventário",
])

with aba_posicao:
    with get_db() as db:
        produtos = service.listar_posicao_estoque(db)

    if produtos:
        abaixo_minimo = [p for p in produtos if p.estoque_atual <= p.estoque_minimo]
        valor_total_estoque = sum(Decimal(p.estoque_atual) * p.custo_medio for p in produtos)

        c1, c2, c3 = st.columns(3)
        c1.metric("Itens Ativos no Catálogo", len(produtos))
        c2.metric("Itens em Estoque Crítico", len(abaixo_minimo))
        c3.metric("Valor em Estoque (Custo)", f"R$ {valor_total_estoque:,.2f}")

        if abaixo_minimo:
            st.warning(
                "Atenção — Itens no limite ou abaixo do estoque mínimo: "
                + ", ".join(f"{p.nome} ({p.estoque_atual}/{p.estoque_minimo})" for p in abaixo_minimo)
            )

        st.dataframe(
            [
                {
                    "ID": p.id,
                    "Tipo": p.tipo.capitalize(),
                    "Produto": p.nome,
                    "SKU": p.sku or "-",
                    "Saldo Atual": p.estoque_atual,
                    "Mínimo": p.estoque_minimo,
                    "Status": "⚠️ Crítico" if p.estoque_atual <= p.estoque_minimo else "✅ OK",
                    "Custo Médio (R$)": float(p.custo_medio),
                    "Preço Venda (R$)": float(p.preco_venda),
                }
                for p in produtos
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Nenhum produto cadastrado.")

with aba_imei:
    filtro_status = st.selectbox(
        "Filtrar Status do Aparelho",
        options=["todos", "em_estoque", "reservado", "vendido", "em_assistencia", "baixado"],
    )
    with get_db() as db:
        unidades = service.listar_aparelhos_unidade(
            db, status=None if filtro_status == "todos" else filtro_status
        )
    if unidades:
        st.dataframe(
            [
                {
                    "ID": u.id,
                    "Modelo": f"{u.aparelho_modelo.modelo_celular.marca.nome} {u.aparelho_modelo.modelo_celular.nome}",
                    "IMEI": u.imei,
                    "Condição": u.condicao.capitalize(),
                    "Origem": u.origem.capitalize(),
                    "Status": u.status,
                    "Custo (R$)": float(u.custo),
                    "Venda (R$)": float(u.preco_venda) if u.preco_venda else "-",
                    "Entrada": u.entrada_em.strftime("%d/%m/%Y %H:%M"),
                }
                for u in unidades
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Nenhuma unidade física de aparelho registrada.")

with aba_kardex:
    with get_db() as db:
        produtos_filtro = service.listar_posicao_estoque(db)
        prod_opcoes = {"Todos os Produtos": None} | {
            f"{p.id} - {p.nome}": p.id for p in produtos_filtro
        }
        sel_prod = st.selectbox("Filtrar por Produto", list(prod_opcoes.keys()))
        movs = service.listar_kardex(db, produto_id=prod_opcoes[sel_prod])

    if movs:
        st.dataframe(
            [
                {
                    "Data/Hora": m.data_movimentacao.strftime("%d/%m/%Y %H:%M"),
                    "Produto": m.produto.nome,
                    "IMEI": m.aparelho_unidade.imei if m.aparelho_unidade else "-",
                    "Tipo": "⬆️ Entrada" if m.tipo == "entrada" else "⬇️ Saída",
                    "Origem": m.origem.upper(),
                    "Qtd": m.quantidade,
                    "Saldo Após": m.saldo_apos,
                    "Usuário": m.usuario.nome,
                    "Obs.": m.observacao or "-",
                }
                for m in movs
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Nenhuma movimentação registrada ainda.")

with aba_ajuste:
    st.caption("Use apenas para inventário físico ou perda/avaria de peças e acessórios.")
    with get_db() as db:
        prods_ajustaveis = [
            p for p in service.listar_posicao_estoque(db) if p.tipo != "aparelho"
        ]
    if not prods_ajustaveis:
        st.info("Cadastre peças ou acessórios antes de realizar ajustes.")
    else:
        with st.form("form_ajuste_estoque", clear_on_submit=True):
            mapa_p = {f"{p.id} - {p.nome} (Atual: {p.estoque_atual})": p.id for p in prods_ajustaveis}
            p_sel = st.selectbox("Produto *", list(mapa_p.keys()))
            c1, c2, c3 = st.columns(3)
            tipo_aj = c1.selectbox("Tipo *", ["entrada", "saida"], format_func=lambda x: "Entrada (+)" if x == "entrada" else "Saída (-)")
            qtd_aj = c2.number_input("Quantidade *", min_value=1, step=1)
            custo_aj = c3.number_input("Custo Unitário (se entrada)", min_value=0.0, step=1.0, format="%.2f")
            obs_aj = st.text_input("Motivo / Justificativa * (mín. 5 caracteres)")

            if st.form_submit_button("Registrar Ajuste", type="primary"):
                try:
                    dados = schemas.AjusteEstoqueCreate(
                        produto_id=mapa_p[p_sel],
                        tipo=cast(Literal["entrada", "saida"], tipo_aj),
                        quantidade=int(qtd_aj),
                        custo_unitario=Decimal(str(custo_aj)) if tipo_aj == "entrada" and custo_aj > 0 else None,
                        observacao=obs_aj,
                    )
                    with get_db() as db:
                        service.registrar_ajuste_manual(db, dados, usuario_id)
                    st.success("Ajuste registrado no Kardex com sucesso!")
                    st.rerun()
                except (ValidationError, ValueError) as e:
                    st.error(f"Erro: {e}")