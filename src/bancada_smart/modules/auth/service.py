from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session

from bancada_smart.database.models import Usuario
from bancada_smart.modules.auth.schemas import UsuarioCreate, UsuarioUpdatePerfil

def autenticar_ou_registrar_google(
    db: Session,
    email: str,
    nome: str,
    google_sub: Optional[str] = None,
    foto_url: Optional[str] = None
) -> Usuario:

    """Sincroniza os dados do 'st.user' (Google OAuth nativo) com a tabela 'usuarios'"""
    email_norm = email.strip().lower()
    usuario = db.query(Usuario).filter(Usuario.email == email_norm).first()
    agora = datetime.now(timezone.utc)

    if usuario:
        if not usuario.ativo:
            raise PermissionError("Seu acesso está inativo. Contate o administrador.")
        if google_sub and not usuario.google_sub:
            usuario.google_sub = google_sub
        if foto_url:
            usuario.foto_url = foto_url
        usuario.ultimo_login_em = agora
        db.flush()
        return usuario

    total_usuarios = db.query(Usuario).count()
    perfil_inicial = "admin" if total_usuarios == 0 else "operador"

    novo_usuario = Usuario(
        email=email_norm,
        google_sub=google_sub,
        nome=nome.strip(),
        perfil=perfil_inicial,
        ativo=True,
        foto_url=foto_url,
        ultimo_login_em=agora,
    )
    db.add(novo_usuario)
    db.flush()
    return novo_usuario

def listar_usuarios(db: Session) -> list[Usuario]:
    return db.query(Usuario).order_by(Usuario.nome.asc()).all()

def pre_cadastrar_usuario(db: Session, dados: UsuarioCreate, admin_id: int) -> Usuario:
    existente = db.query(Usuario).filter(Usuario.email == dados.email).first()
    if existente:
        raise ValueError("Já existe um usuário cadastrado com este e-mail.")

    usuario = Usuario(
        email=dados.email,
        nome=dados.nome,
        perfil=dados.perfil,
        ativo=True,
        criado_em=datetime.now(timezone.utc),
        criado_por=admin_id
    )

    db.add(usuario)
    db.flush()
    return usuario

def atualizar_acesso_usuario(
        db: Session,
        usuario_alvo_id: int,
        dados: UsuarioUpdatePerfil,
        admin_id: int
) -> Usuario:
    if usuario_alvo_id == admin_id and not dados.ativo:
        raise ValueError("Você não pode desativar seu próprio acesso.")

    usuario = db.query(Usuario).filter(Usuario.id == usuario_alvo_id).first()
    if not usuario:
        raise ValueError("Usuário não encontrado.")

    usuario.perfil = dados.perfil
    usuario.ativo = dados.ativo
    db.flush()
    return usuario