import streamlit as st
from .database.db import get_db
from .modules.auth import service as auth_service

st.set_page_config(page_title="Bancada Smart", page_icon="🛠️", layout="wide")

if not st.user.is_logged_in:
    st.title("🛠️ Bancada Smart ERP")
    st.subheader("Gestão Integrada para Assistências Técnicas de Smartphones")
    st.info("Autentique-se com sua conta Google para acessar o sistema.")
    if st.button("Entrar com Google", type="primary"):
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
        if st.session_state.get("usuario_foto"):
            st.image(st.session_state["usuario_foto"], width=48)
        st.markdown(f"**{st.session_state['usuario_nome']}**")
        st.caption(f"{st.session_state['usuario_email']} • {st.session_state['usuario_perfil']}")
        if st.button("Sair", use_container_width=True):
            st.session_state.clear()
            st.logout()
        st.divider()

    pg = st.navigation({
    "Operação": [
        st.Page("modules/operacional/view.py", title="Ordens de Serviço", icon="🛠️"),
        st.Page("modules/vendas/view.py", title="Vendas (Balcão)", icon="🛒"),
        st.Page("modules/compras/view.py", title="Compras & Entradas", icon="📦"),
    ],
    "Gestão & Base": [
        st.Page("modules/cadastro/view.py", title="Cadastros", icon="📋"),
        st.Page("modules/estoque/view.py", title="Estoque", icon="🏭"),
        st.Page("modules/financeiro/view.py", title="Financeiro", icon="💰"),
    ],
    "Administração": [
        st.Page("modules/auth/view.py", title="Usuários & Acesso", icon="🔐"),
    ],
})
pg.run()