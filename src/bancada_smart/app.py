import sys
from pathlib import Path

# Garante que a pasta `src/` esteja no sys.path (funciona local e no Streamlit Cloud)
SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import streamlit as st
from bancada_smart.database.db import get_db
from bancada_smart.modules.auth import service as auth_service
from bancada_smart.modules.auth.permissions import eh_admin, exigir_admin

st.set_page_config(page_title="Bancada Smart", page_icon="🛠️", layout="wide")

APP_DIR = Path(__file__).resolve().parent

LOGO_PATH = APP_DIR / "assets" / "logo.png"


if not st.user.is_logged_in:
    if LOGO_PATH.exists():
        _, col_logo, _ = st.columns(spec=[1, 2, 1])
        with col_logo:
            st.image(str(LOGO_PATH), width=920)

    _, col_centro, _ = st.columns([1, 2, 1])
    with col_centro:
        st.subheader("Gestão Integrada para Assistências Técnicas de Smartphones")
        st.info("Autentique-se com sua conta Google para acessar o sistema.")
        if st.button("Entrar com Google", type="primary", use_container_width=True):
            st.login("google")
    st.stop()

if "usuario_id" not in st.session_state:
    email = st.user.email
    if not isinstance(email, str):
        st.error("Não foi possível obter um e-mail válido da conta Google.")
        st.stop()

    try:
        with get_db() as db:
            nome_google = st.user.get("name")
            google_sub = st.user.get("sub")
            foto_url = st.user.get("picture")
            nome = nome_google if isinstance(nome_google, str) and nome_google else email.split("@")[0]
            usuario = auth_service.autenticar_ou_registrar_google(
                db,
                email=email,
                nome=nome,
                google_sub=google_sub if isinstance(google_sub, str) else None,
                foto_url=foto_url if isinstance(foto_url, str) else None,
            )
            st.session_state["usuario_id"] = usuario.id
            st.session_state["usuario_nome"] = usuario.nome
            st.session_state["usuario_email"] = usuario.email
            st.session_state["usuario_perfil"] = usuario.perfil
            st.session_state["usuario_foto"] = usuario.foto_url
    except PermissionError as e:
        st.error(str(e))
        if st.button("Sair da conta Google"):
            st.logout()
        st.stop()

with st.sidebar:
    if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), use_container_width=True)
    if st.session_state.get("usuario_foto"):
        st.image(st.session_state["usuario_foto"], width=48)
    st.markdown(f"**{st.session_state['usuario_nome']}**")
    st.caption(f"{st.session_state['usuario_email']} • {st.session_state['usuario_perfil']}")
    if st.button("Sair", use_container_width=True):
        st.session_state.clear()
        st.logout()
        st.stop()
    st.divider()

paginas_operacao = [
    st.Page("modules/operacional/view.py", title="Ordens de Serviço", icon="🛠️", url_path="ordens-servico", default=True),
    st.Page("modules/vendas/view.py", title="Vendas (Balcão)", icon="🛒", url_path="vendas"),
    st.Page("modules/estoque/view.py", title="Estoque", icon="📦", url_path="estoque"),
    st.Page("modules/cadastro/view.py", title="Cadastros", icon="📋", url_path="cadastros"),
]

paginas_gestao = [
    st.Page("modules/compras/view.py", title="Compras", icon="🚚", url_path="compras"),
    st.Page("modules/financeiro/view.py", title="Financeiro", icon="💰", url_path="financeiro"),
    st.Page("modules/auth/view.py", title="Usuários & Acesso", icon="🔐", url_path="usuarios"),
]

if eh_admin():
    navegacao = {
        "Operação": paginas_operacao,
        "Gestão & Administração": paginas_gestao,
    }
else:
    navegacao = {
        "Operação": paginas_operacao,
    }

pg = st.navigation(navegacao)
pg.run()