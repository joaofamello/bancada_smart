import streamlit as st

def eh_admin() -> bool:
    return st.session_state.get("usuario_perfil") == "admin"

def exigir_admin(mensagem: str = "Acesso restrito a administradores.") -> None:
    if not eh_admin():
        st.error(mensagem)
        st.stop()