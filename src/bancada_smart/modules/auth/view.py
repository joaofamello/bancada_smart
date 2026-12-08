from typing import Literal, cast

import streamlit as st
from pydantic import ValidationError

from bancada_smart.database.db import get_db
from bancada_smart.modules.auth import schemas, service
from bancada_smart.modules.auth.permissions import exigir_admin

st.header("🔐 Controle de Acesso e Usuários")
exigir_admin("Você não tem permissão para acessar esse módulo.")

usuario_id = st.session_state["usuario_id"]
perfil_logado = st.session_state["usuario_perfil"]

st.info(
    f"Logado como **{st.session_state['usuario_nome']}** "
    f"({st.session_state['usuario_email']}) — Perfil: **{perfil_logado.upper()}**"
)

if perfil_logado != "admin":
    st.warning("Apenas usuários com perfil ADMIN podem cadastrar ou alterar permissões.")
    st.stop()

with st.expander("➕ Pré-cadastrar Usuário (Operador / Admin)", expanded=False):
    with st.form("form_novo_usuario", clear_on_submit=True):
        col1, col2, col3 = st.columns([2, 2, 1])
        nome = col1.text_input("Nome *")
        email = col2.text_input("E-mail Google *")
        perfil = col3.selectbox("Perfil", options=["operador", "admin"])
        submitted = st.form_submit_button("Salvar Usuário", type="primary")

        if submitted:
            try:
                dados = schemas.UsuarioCreate(
                    nome=nome,
                    email=email,
                    perfil=cast(Literal["admin", "operador"], perfil),
                )
                with get_db() as db:
                    service.pre_cadastrar_usuario(db, dados, usuario_id)
                st.success("Usuário pré-cadastrado! Ele já pode entrar com o Google.")
                st.rerun()
            except (ValidationError, ValueError) as e:
                st.error(f"Erro: {e}")

st.subheader("Usuários Cadastrados")
with get_db() as db:
    usuarios = service.listar_usuarios(db)

for u in usuarios:
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([3, 1.5, 1, 1.2])
        c1.markdown(f"**{u.nome}**\n\n`{u.email}`")
        novo_perfil = c2.selectbox(
            "Perfil",
            options=["operador", "admin"],
            index=0 if u.perfil == "operador" else 1,
            key=f"perfil_{u.id}",
            label_visibility="collapsed",
        )
        novo_ativo = c3.checkbox(
            "Ativo",
            value=u.ativo,
            key=f"ativo_{u.id}",
        )
        if c4.button("Salvar", key=f"btn_user_{u.id}", use_container_width=True):
            try:
                dados_upd = schemas.UsuarioUpdatePerfil(
                    perfil=cast(Literal["admin", "operador"], novo_perfil),
                    ativo=novo_ativo,
                )
                with get_db() as db:
                    service.atualizar_acesso_usuario(db, u.id, dados_upd, usuario_id)
                st.success(f"Acesso de {u.nome} atualizado.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))