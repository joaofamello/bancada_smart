from datetime import date
from decimal import Decimal
from typing import Literal, cast
import streamlit as st
from pydantic import ValidationError
from bancada_smart.database.db import get_db
from bancada_smart.modules.auth.service import listar_usuarios
from bancada_smart.modules.cadastro.service import (
    listar_clientes, listar_modelos_celular, listar_produtos,
    listar_servicos, listar_tipos_defeito
)
from bancada_smart.modules.operacional import schemas, service

st.header("🛠️ Ordens de Serviço (Bancada)")
usuario_id = st.session_state["usuario_id"]

STATUS_LABELS = {
    "aberta": "🟡 Aberta",
    "em_diagnostico": "🔍 Em Diagnóstico",
    "aguardando_aprovacao": "⏳ Aguardando Aprovação",
    "em_reparo": "🔧 Em Reparo",
    "concluida": "🟢 Concluída (Pronta)",
    "entregue": "✅ Entregue",
    "cancelada": "❌ Cancelada",
}

aba_bancada, aba_abrir, aba_historico = st.tabs([
    "🔧 Bancada Ativa (Execução & Entrega)",
    "➕ Abrir Nova OS",
    "📜 Todas as OS / Histórico",
])

with aba_abrir:
    with get_db() as db:
        clientes = listar_clientes(db)
        modelos = listar_modelos_celular(db)
        usuarios = [u for u in listar_usuarios(db) if u.ativo]
        defeitos = listar_tipos_defeito(db)

    if not clientes or not modelos:
        st.warning("Cadastre Clientes e Modelos de Celular no módulo 'Cadastros' antes de abrir uma OS.")
    else:
        cli_map = {f"{c.id} - {c.nome} ({c.telefone or 's/ tel'})": c.id for c in clientes}
        cli_sel = st.selectbox("Cliente *", list(cli_map.keys()), key="os_cli_sel")
        cliente_id_sel = cli_map[cli_sel]

        with st.expander("📱 Cadastrar Novo Aparelho para este Cliente", expanded=False):
            mod_map = {f"{m.marca.nome} {m.nome}": m.id for m in modelos}
            with st.form("form_aparelho_cli", clear_on_submit=True):
                a1, a2, a3 = st.columns([2, 1.5, 1])
                mod_sel = a1.selectbox("Modelo *", list(mod_map.keys()))
                imei_cli = a2.text_input("IMEI (15 dígitos - opcional)", max_chars=15)
                cor_cli = a3.text_input("Cor")
                obs_ap = st.text_input("Observações físicas (ex: tela trincada, sem gaveta SIM)")

                if st.form_submit_button("Salvar Aparelho do Cliente"):
                    try:
                        dados_ap = schemas.AparelhoClienteCreate(
                            cliente_id=cliente_id_sel,
                            modelo_celular_id=mod_map[mod_sel],
                            imei=imei_cli or None,
                            cor=cor_cli or None,
                            observacoes=obs_ap or None,
                        )
                        with get_db() as db:
                            service.cadastrar_aparelho_cliente(db, dados_ap, usuario_id)
                        st.success("Aparelho vinculado ao cliente!")
                        st.rerun()
                    except (ValidationError, ValueError) as e:
                        st.error(f"Erro: {e}")

        with get_db() as db:
            aparelhos_cli = service.listar_aparelhos_por_cliente(db, cliente_id_sel)

        if not aparelhos_cli:
            st.info("Este cliente ainda não possui aparelho cadastrado. Use o painel acima para adicionar.")
        else:
            ap_map = {
                f"ID {a.id} - {a.modelo_celular.marca.nome} {a.modelo_celular.nome} "
                f"(IMEI: {a.imei or 'N/I'} | {a.cor or 's/ cor'})": a.id
                for a in aparelhos_cli
            }
            tec_map = {"(Não atribuído)": None} | {u.nome: u.id for u in usuarios}
            def_map = {"(Não classificado)": None} | {d.nome: d.id for d in defeitos}

            with st.form("form_abrir_os", clear_on_submit=True):
                ap_sel = st.selectbox("Aparelho do Cliente *", list(ap_map.keys()))
                c1, c2 = st.columns(2)
                tec_sel = c1.selectbox("Técnico Responsável", list(tec_map.keys()))
                def_sel = c2.selectbox("Categoria do Defeito", list(def_map.keys()))

                defeito_txt = st.text_area("Defeito Relatado pelo Cliente *")

                g1, g2, g3 = st.columns(3)
                garantia_dias = g1.number_input("Garantia (dias)", min_value=0, value=90, step=30)
                eh_garantia = g2.checkbox("Retorno de Garantia (Não cobrar)?")
                os_orig_id = g3.number_input("Nº OS Original (se garantia)", min_value=0, value=0, step=1)

                if st.form_submit_button("Abrir Ordem de Serviço", type="primary"):
                    try:
                        dados_os = schemas.OrdemServicoCreate(
                            cliente_id=cliente_id_sel,
                            aparelho_cliente_id=ap_map[ap_sel],
                            tecnico_id=tec_map[tec_sel],
                            tipo_defeito_id=def_map[def_sel],
                            os_origem_id=int(os_orig_id) if eh_garantia and os_orig_id > 0 else None,
                            defeito_relatado=defeito_txt,
                            garantia_dias=int(garantia_dias),
                            cobrar=not eh_garantia,
                        )
                        with get_db() as db:
                            nova_os = service.abrir_os(db, dados_os, usuario_id)
                        st.success(f"OS #{nova_os.id} aberta com sucesso!")
                        st.rerun()
                    except (ValidationError, ValueError) as e:
                        st.error(f"Erro: {e}")


with aba_bancada:
    with get_db() as db:
        os_abertas = service.listar_os(db, apenas_abertas=True)
        pecas_cat = listar_produtos(db, tipo="peca")
        servicos_cat = listar_servicos(db)

    if not os_abertas:
        st.info("Nenhuma Ordem de Serviço ativa na bancada no momento.")
    else:
        os_map = {
            f"OS #{o.id} | {o.cliente.nome} — "
            f"{o.aparelho_cliente.modelo_celular.marca.nome} {o.aparelho_cliente.modelo_celular.nome} "
            f"[{STATUS_LABELS.get(o.status, o.status)}]": o
            for o in os_abertas
        }
        os_sel_label = st.selectbox("Selecione a Ordem de Serviço", list(os_map.keys()))
        os_atual = os_map[os_sel_label]

        # Resumo da OS selecionada
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Status Atual", STATUS_LABELS.get(os_atual.status, os_atual.status))
        m2.metric("Peças (R$)", f"R$ {os_atual.valor_pecas:,.2f}")
        m3.metric("Serviços (R$)", f"R$ {os_atual.valor_servicos:,.2f}")
        m4.metric("Total Atual (R$)", f"R$ {os_atual.valor_total:,.2f}")

        st.write(f"**Defeito Relatado:** {os_atual.defeito_relatado}")
        if not os_atual.cobrar:
            st.warning("OS marcada como **Retorno de Garantia (Sem Cobrança)**.")

        col_esq, col_dir = st.columns(2)

        # --- Coluna Esquerda: Diagnóstico & Etapa ---
        with col_esq:
            st.subheader("1. Diagnóstico & Etapa")
            with st.form(f"form_diag_{os_atual.id}"):
                etapas_validas = [
                    "aberta", "em_diagnostico", "aguardando_aprovacao", "em_reparo", "concluida"
                ]
                idx_atual = etapas_validas.index(os_atual.status) if os_atual.status in etapas_validas else 0
                novo_st = st.selectbox(
                    "Mover para Etapa",
                    options=etapas_validas,
                    index=idx_atual,
                    format_func=lambda x: STATUS_LABELS[x],
                )
                diag_txt = st.text_area("Laudo / Diagnóstico Técnico", value=os_atual.diagnostico or "")
                obs_st = st.text_input("Observação da mudança de etapa (opcional)")

                if st.form_submit_button("Atualizar Etapa / Diagnóstico"):
                    try:
                        with get_db() as db:
                            service.atualizar_diagnostico_e_status(
                                db,
                                os_id=os_atual.id,
                                novo_status=novo_st,
                                usuario_id=usuario_id,
                                diagnostico=diag_txt,
                                observacao=obs_st or None,
                            )
                        st.success("OS atualizada!")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))

            # Timeline de Status
            with st.expander("🕒 Histórico de Etapas da OS"):
                for h in os_atual.historico_status:
                    st.caption(
                        f"**{h.alterado_em.strftime('%d/%m %H:%M')}** • "
                        f"`{h.status_anterior or 'início'}` → `{h.status_novo}` "
                        f"({h.usuario.nome}) {f'— {h.observacao}' if h.observacao else ''}"
                    )

        # --- Coluna Direita: Peças e Serviços ---
        with col_dir:
            st.subheader("2. Peças e Mão de Obra")

            if pecas_cat:
                peca_map = {
                    f"{p.id} - {p.nome} (Saldo: {p.estoque_atual} | R$ {p.preco_venda:.2f})": p
                    for p in pecas_cat
                }
                with st.form(f"form_add_peca_{os_atual.id}", clear_on_submit=True):
                    p_sel = st.selectbox("Peça do Estoque", list(peca_map.keys()))
                    p_obj = peca_map[p_sel]
                    pc1, pc2 = st.columns(2)
                    qtd_p = pc1.number_input("Qtd", min_value=1, value=1, step=1)
                    preco_p = pc2.number_input(
                        "Valor Cobrado (R$)", min_value=0.0, value=float(p_obj.preco_venda), step=5.0, format="%.2f"
                    )
                    if st.form_submit_button("Aplicar Peça (Baixa Estoque)"):
                        try:
                            dados_p = schemas.ItemOsPecaCreate(
                                os_id=os_atual.id,
                                peca_id=p_obj.id,
                                quantidade=int(qtd_p),
                                preco_unitario=Decimal(str(preco_p)),
                            )
                            with get_db() as db:
                                service.adicionar_peca_os(db, dados_p, usuario_id)
                            st.success("Peça aplicada e baixada do estoque!")
                            st.rerun()
                        except (ValidationError, ValueError) as e:
                            st.error(f"Erro: {e}")

            if servicos_cat:
                srv_map = {f"{s.nome} (Padrão: R$ {s.preco_padrao:.2f})": s for s in servicos_cat}
                with st.form(f"form_add_srv_{os_atual.id}", clear_on_submit=True):
                    s_sel = st.selectbox("Serviço / Mão de Obra", list(srv_map.keys()))
                    s_obj = srv_map[s_sel]
                    val_s = st.number_input(
                        "Valor do Serviço (R$)", min_value=0.0, value=float(s_obj.preco_padrao), step=10.0, format="%.2f"
                    )
                    if st.form_submit_button("Adicionar Serviço"):
                        try:
                            dados_s = schemas.ServicoOsCreate(
                                os_id=os_atual.id,
                                servico_id=s_obj.id,
                                valor=Decimal(str(val_s)),
                            )
                            with get_db() as db:
                                service.adicionar_servico_os(db, dados_s)
                            st.success("Serviço adicionado!")
                            st.rerun()
                        except (ValidationError, ValueError) as e:
                            st.error(f"Erro: {e}")

            # Lista de peças e serviços já lançados
            if os_atual.pecas:
                st.markdown("**Peças Aplicadas:**")
                for it in os_atual.pecas:
                    subtotal_p = Decimal(it.quantidade) * it.preco_unitario
                    p_col1, p_col2, p_col3, p_col4 = st.columns([3.5, 1, 2, 0.9])
                    p_col1.write(f"{it.peca.produto.nome} ({it.quantidade}x)")
                    p_col2.write(f"R$ {it.preco_unitario:.2f}")
                    p_col3.write(f"**R$ {subtotal_p:.2f}**")
                    if p_col4.button(
                        "🗑️",
                        key=f"del_peca_{os_atual.id}_{it.id}",
                        help="Remover peça e estornar ao estoque",
                    ):
                        try:
                            with get_db() as db:
                                service.remover_peca_os(db, os_atual.id, it.id, usuario_id)
                            st.success("Peça removida e estoque estornado!")
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))

            if os_atual.servicos:
                st.markdown("**Serviços Lançados:**")
                for s in os_atual.servicos:
                    s_col1, s_col2, s_col3 = st.columns([5, 2, 0.9])
                    s_col1.write(s.servico.nome)
                    s_col2.write(f"**R$ {s.valor:.2f}**")
                    if s_col3.button(
                        "🗑️",
                        key=f"del_srv_{os_atual.id}_{s.id}",
                        help="Remover serviço da OS",
                    ):
                        try:
                            with get_db() as db:
                                service.remover_servico_os(db, os_atual.id, s.id)
                            st.success("Serviço removido e totais atualizados!")
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))

        st.divider()

        # --- Encerramento: Entregar / Faturar ou Cancelar ---
        col_ent, col_canc = st.columns([2, 1])

        with col_ent:
            with st.expander("✅ Finalizar Entrega e Faturar OS", expanded=False):
                with st.form(f"form_entregar_{os_atual.id}"):
                    e1, e2, e3 = st.columns(3)
                    desc_val = e1.number_input("Desconto (R$)", min_value=0.0, value=0.0, step=5.0, format="%.2f")
                    forma_pg = e2.selectbox(
                        "Forma de Pagamento",
                        options=["dinheiro_pix", "cartao"],
                        format_func=lambda x: "Dinheiro / PIX (À Vista)" if x == "dinheiro_pix" else "Cartão",
                    )
                    n_parc = e3.number_input("Parcelas", min_value=1, max_value=12, value=1, step=1)
                    venc_1 = st.date_input("1º Vencimento", value=date.today())
                    obs_ent = st.text_input("Observação de entrega (opcional)")

                    if st.form_submit_button("Confirmar Entrega e Gerar Financeiro", type="primary"):
                        try:
                            dados_ent = schemas.EntregarOsInput(
                                os_id=os_atual.id,
                                desconto_valor=Decimal(str(desc_val)),
                                forma_pagamento=cast(
                                    Literal["dinheiro_pix", "cartao"] | None,
                                    forma_pg if os_atual.cobrar else None,
                                ),
                                num_parcelas=int(n_parc),
                                primeiro_vencimento=venc_1,
                                observacao=obs_ent or None,
                            )
                            with get_db() as db:
                                service.entregar_e_faturar_os(db, dados_ent, usuario_id)
                            st.success("OS entregue, garantia ativada e financeiro atualizado!")
                            st.rerun()
                        except (ValidationError, ValueError) as e:
                            st.error(f"Erro: {e}")

        with col_canc:
            with st.expander("❌ Cancelar OS (Estornar Peças)", expanded=False):
                with st.form(f"form_cancelar_{os_atual.id}"):
                    motivo_c = st.text_input("Motivo do cancelamento *")
                    if st.form_submit_button("Confirmar Cancelamento"):
                        try:
                            with get_db() as db:
                                service.cancelar_os(db, os_atual.id, motivo_c, usuario_id)
                            st.warning("OS cancelada e peças estornadas ao estoque.")
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))

with aba_historico:
    with get_db() as db:
        todas_os = service.listar_os(db, apenas_abertas=False)

    if todas_os:
        st.dataframe(
            [
                {
                    "OS #": o.id,
                    "Abertura": o.data_abertura.strftime("%d/%m/%Y %H:%M"),
                    "Cliente": o.cliente.nome,
                    "Aparelho": f"{o.aparelho_cliente.modelo_celular.marca.nome} {o.aparelho_cliente.modelo_celular.nome}",
                    "Status": STATUS_LABELS.get(o.status, o.status),
                    "Total (R$)": float(o.valor_total),
                    "Garantia Até": o.garantia_ate.strftime("%d/%m/%Y") if o.garantia_ate else "-",
                }
                for o in todas_os
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Nenhuma Ordem de Serviço registrada ainda.")