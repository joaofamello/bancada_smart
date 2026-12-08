from datetime import date
from decimal import Decimal
import streamlit as st
from pydantic import ValidationError
from bancada_smart.database.db import get_db
from bancada_smart.modules.cadastro.service import listar_fornecedores
from bancada_smart.modules.financeiro import schemas, service
from bancada_smart.modules.auth.permissions import exigir_admin


st.header("💰 Gestão Financeira & Fluxo de Caixa")
exigir_admin("Você não tem permissão para acessar esse módulo.")
usuario_id = st.session_state["usuario_id"]

with get_db() as db:
    caixa = service.listar_livro_caixa(db, limite=500)
    pagar_abertas = service.listar_contas_pagar(db, status="aberta")
    receber_abertas = service.listar_contas_receber(db, status="aberta")

total_receitas = sum(m.valor for m in caixa if m.tipo == "receita")
total_despesas = sum(m.valor for m in caixa if m.tipo == "despesa")
saldo_caixa = total_receitas - total_despesas
total_a_receber = sum(c.valor for c in receber_abertas)
total_a_pagar = sum(c.valor for c in pagar_abertas)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Saldo em Caixa", f"R$ {saldo_caixa:,.2f}")
k2.metric("A Receber (Aberto)", f"R$ {total_a_receber:,.2f}")
k3.metric("A Pagar (Aberto)", f"R$ {total_a_pagar:,.2f}")
k4.metric("Projeção Líquida", f"R$ {(saldo_caixa + total_a_receber - total_a_pagar):,.2f}")

aba_caixa, aba_receber, aba_pagar = st.tabs([
    "📒 Livro Caixa (Fluxo)",
    "📥 Contas a Receber",
    "📤 Contas a Pagar",
])

with aba_caixa:
    if caixa:
        st.dataframe(
            [
                {
                    "Data/Hora": m.data_movimentacao.strftime("%d/%m/%Y %H:%M"),
                    "Tipo": "🟢 Receita" if m.tipo == "receita" else "🔴 Despesa",
                    "Descrição": m.descricao or "-",
                    "Valor (R$)": float(m.valor),
                    "Responsável": m.usuario.nome,
                }
                for m in caixa
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Nenhuma movimentação financeira registrada ainda.")

with aba_receber:
    filtro_cr = st.selectbox("Status", ["aberta", "recebida", "cancelada", "todas"], key="f_cr")
    with get_db() as db:
        lista_cr = service.listar_contas_receber(db, status=None if filtro_cr == "todas" else filtro_cr)

    if lista_cr:
        st.dataframe(
            [
                {
                    "ID": c.id,
                    "Origem": f"Venda #{c.venda_id}" if c.venda_id else f"OS #{c.os_id}",
                    "Cliente": c.cliente.nome,
                    "Parcela": f"{c.numero_parcela}/{c.total_parcelas}",
                    "Valor (R$)": float(c.valor),
                    "Vencimento": c.vencimento.strftime("%d/%m/%Y"),
                    "Status": c.status.upper(),
                }
                for c in lista_cr
            ],
            use_container_width=True,
            hide_index=True,
        )

        abertas_cr = [c for c in lista_cr if c.status == "aberta"]
        if abertas_cr:
            with st.expander("✅ Baixar / Confirmar Recebimento"):
                opcoes_cr = {
                    f"ID {c.id} | {c.cliente.nome} ({c.numero_parcela}/{c.total_parcelas}) - R$ {c.valor:.2f}": c.id
                    for c in abertas_cr
                }
                sel_cr = st.selectbox("Título a Receber", list(opcoes_cr.keys()))
                if st.button("Confirmar Recebimento", type="primary"):
                    try:
                        with get_db() as db:
                            service.baixar_conta_receber(
                                db, conta_receber_id=opcoes_cr[sel_cr], usuario_id=usuario_id
                            )
                        st.success("Recebimento registrado no Livro Caixa!")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
    else:
        st.info("Nenhuma conta a receber encontrada.")

with aba_pagar:
    with st.expander("➕ Lançar Despesa Avulsa (Aluguel, Energia, Internet...)", expanded=False):
        with get_db() as db:
            forns = listar_fornecedores(db)
            forn_map = {"(Nenhum / Avulsa)": None} | {f.razao_social: f.id for f in forns}

        with st.form("form_despesa_avulsa", clear_on_submit=True):
            c1, c2 = st.columns([2, 1])
            desc = c1.text_input("Descrição da Despesa *")
            forn_sel = c2.selectbox("Fornecedor (opcional)", list(forn_map.keys()))
            c3, c4, c5 = st.columns(3)
            val = c3.number_input("Valor (R$) *", min_value=0.01, step=10.0, format="%.2f")
            venc = c4.date_input("Vencimento *", value=date.today())
            pago_ja = c5.checkbox("Já está pago?")

            if st.form_submit_button("Salvar Despesa", type="primary"):
                try:
                    dados = schemas.DespesaAvulsaCreate(
                        descricao=desc,
                        fornecedor_id=forn_map[forn_sel],
                        valor=Decimal(str(val)),
                        vencimento=venc,
                        pago_agora=pago_ja,
                    )
                    with get_db() as db:
                        service.lancar_despesa_avulsa(db, dados, usuario_id)
                    st.success("Despesa lançada com sucesso!")
                    st.rerun()
                except (ValidationError, ValueError) as e:
                    st.error(f"Erro: {e}")

    filtro_cp = st.selectbox("Status", ["aberta", "paga", "cancelada", "todas"], key="f_cp")
    with get_db() as db:
        lista_cp = service.listar_contas_pagar(db, status=None if filtro_cp == "todas" else filtro_cp)

    if lista_cp:
        st.dataframe(
            [
                {
                    "ID": c.id,
                    "Descrição": c.descricao,
                    "Fornecedor": c.fornecedor.razao_social if c.fornecedor else "-",
                    "Parcela": f"{c.numero_parcela}/{c.total_parcelas}",
                    "Valor (R$)": float(c.valor),
                    "Vencimento": c.vencimento.strftime("%d/%m/%Y"),
                    "Status": c.status.upper(),
                }
                for c in lista_cp
            ],
            use_container_width=True,
            hide_index=True,
        )

        abertas_cp = [c for c in lista_cp if c.status == "aberta"]
        if abertas_cp:
            with st.expander("💸 Baixar / Pagar Conta"):
                opcoes_cp = {
                    f"ID {c.id} | {c.descricao} - R$ {c.valor:.2f}": c.id
                    for c in abertas_cp
                }
                sel_cp = st.selectbox("Título a Pagar", list(opcoes_cp.keys()))
                if st.button("Confirmar Pagamento", type="primary"):
                    try:
                        with get_db() as db:
                            service.baixar_conta_pagar(
                                db, conta_pagar_id=opcoes_cp[sel_cp], usuario_id=usuario_id
                            )
                        st.success("Pagamento registrado no Livro Caixa!")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
    else:
        st.info("Nenhuma conta a pagar encontrada.")