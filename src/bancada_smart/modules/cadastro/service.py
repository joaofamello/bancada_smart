from sqlalchemy.orm import Session, joinedload
from bancada_smart.database.models import (
    Acessorio, AparelhoModelo, Categoria, Cliente, Fornecedor,
    Marca, ModeloCelular, Peca, PecaCompatibilidade, Produto,
    Servico, TipoDefeito
)
from bancada_smart.modules.cadastro import schemas


# CLIENTES
def criar_cliente(db: Session, dados: schemas.ClienteCreate, usuario_id: int) -> Cliente:
    if dados.cpf_cnpj:
        if db.query(Cliente).filter(Cliente.cpf_cnpj == dados.cpf_cnpj).first():
            raise ValueError("Já existe um cliente cadastrado com este CPF/CNPJ.")
    cliente = Cliente(**dados.model_dump(), criado_por=usuario_id)
    db.add(cliente)
    db.flush()
    return cliente


def listar_clientes(db: Session, apenas_ativos: bool = True) -> list[Cliente]:
    q = db.query(Cliente)
    if apenas_ativos:
        q = q.filter(Cliente.ativo.is_(True))
    return q.order_by(Cliente.nome.asc()).all()


def alternar_status_cliente(db: Session, cliente_id: int, ativo: bool) -> None:
    cliente = db.query(Cliente).filter(Cliente.id == cliente_id).first()
    if not cliente:
        raise ValueError("Cliente não encontrado.")
    cliente.ativo = ativo
    db.flush()


# FORNECEDORES
def criar_fornecedor(db: Session, dados: schemas.FornecedorCreate, usuario_id: int) -> Fornecedor:
    if dados.cnpj:
        if db.query(Fornecedor).filter(Fornecedor.cnpj == dados.cnpj).first():
            raise ValueError("Já existe um fornecedor cadastrado com este CNPJ.")
    fornecedor = Fornecedor(**dados.model_dump(), criado_por=usuario_id)
    db.add(fornecedor)
    db.flush()
    return fornecedor


def listar_fornecedores(db: Session, apenas_ativos: bool = True) -> list[Fornecedor]:
    q = db.query(Fornecedor)
    if apenas_ativos:
        q = q.filter(Fornecedor.ativo.is_(True))
    return q.order_by(Fornecedor.razao_social.asc()).all()


def alternar_status_fornecedor(db: Session, fornecedor_id: int, ativo: bool) -> None:
    fornecedor = db.query(Fornecedor).filter(Fornecedor.id == fornecedor_id).first()
    if not fornecedor:
        raise ValueError("Fornecedor não encontrado.")
    fornecedor.ativo = ativo
    db.flush()


# CATÁLOGOS AUXILIARES (MARCA, MODELO, CATEGORIA, SERVIÇO, DEFEITO)
def criar_marca(db: Session, dados: schemas.MarcaCreate) -> Marca:
    if db.query(Marca).filter(Marca.nome.ilike(dados.nome)).first():
        raise ValueError("Marca já cadastrada.")
    marca = Marca(nome=dados.nome)
    db.add(marca)
    db.flush()
    return marca


def listar_marcas(db: Session) -> list[Marca]:
    return db.query(Marca).order_by(Marca.nome.asc()).all()


def criar_modelo_celular(db: Session, dados: schemas.ModeloCelularCreate) -> ModeloCelular:
    existe = (
        db.query(ModeloCelular)
        .filter(
            ModeloCelular.marca_id == dados.marca_id,
            ModeloCelular.nome.ilike(dados.nome),
        )
        .first()
    )
    if existe:
        raise ValueError("Este modelo já está cadastrado para esta marca.")
    modelo = ModeloCelular(marca_id=dados.marca_id, nome=dados.nome)
    db.add(modelo)
    db.flush()
    return modelo


def listar_modelos_celular(db: Session) -> list[ModeloCelular]:
    return (
        db.query(ModeloCelular)
        .options(joinedload(ModeloCelular.marca))
        .order_by(ModeloCelular.nome.asc())
        .all()
    )


def criar_categoria(db: Session, dados: schemas.CategoriaCreate) -> Categoria:
    if db.query(Categoria).filter(Categoria.nome.ilike(dados.nome)).first():
        raise ValueError("Categoria já cadastrada.")
    cat = Categoria(nome=dados.nome)
    db.add(cat)
    db.flush()
    return cat


def listar_categorias(db: Session) -> list[Categoria]:
    return db.query(Categoria).order_by(Categoria.nome.asc()).all()


def criar_servico(db: Session, dados: schemas.ServicoCreate) -> Servico:
    if db.query(Servico).filter(Servico.nome.ilike(dados.nome)).first():
        raise ValueError("Serviço já cadastrado.")
    srv = Servico(nome=dados.nome, preco_padrao=dados.preco_padrao, ativo=True)
    db.add(srv)
    db.flush()
    return srv


def listar_servicos(db: Session, apenas_ativos: bool = True) -> list[Servico]:
    q = db.query(Servico)
    if apenas_ativos:
        q = q.filter(Servico.ativo.is_(True))
    return q.order_by(Servico.nome.asc()).all()


def criar_tipo_defeito(db: Session, dados: schemas.TipoDefeitoCreate) -> TipoDefeito:
    if db.query(TipoDefeito).filter(TipoDefeito.nome.ilike(dados.nome)).first():
        raise ValueError("Tipo de defeito já cadastrado.")
    defeito = TipoDefeito(nome=dados.nome)
    db.add(defeito)
    db.flush()
    return defeito


def listar_tipos_defeito(db: Session) -> list[TipoDefeito]:
    return db.query(TipoDefeito).order_by(TipoDefeito.nome.asc()).all()


# PRODUTOS (SUPERTIPO + TABELAS-FILHAS)
def criar_produto(db: Session, dados: schemas.ProdutoBaseCreate, usuario_id: int) -> Produto:
    if dados.sku:
        if db.query(Produto).filter(Produto.sku == dados.sku).first():
            raise ValueError("Já existe um produto cadastrado com este SKU.")

    if dados.tipo == "aparelho" and not dados.modelo_celular_id:
        raise ValueError("Selecione o modelo do celular para cadastrar um aparelho.")

    # 1. Insere no supertipo (estoque_atual e custo_medio iniciam em 0; entrada só via Compras/Troca)
    produto = Produto(
        tipo=dados.tipo,
        nome=dados.nome,
        sku=dados.sku,
        categoria_id=dados.categoria_id,
        preco_venda=dados.preco_venda,
        custo_medio=0,
        estoque_atual=0,
        estoque_minimo=dados.estoque_minimo,
        ativo=True,
        criado_por=usuario_id,
    )
    db.add(produto)
    db.flush()

    # 2. Insere na sub-tabela específica garantindo FK composta (id, tipo)
    if dados.tipo == "aparelho":
        filha = AparelhoModelo(
            produto_id=produto.id,
            tipo="aparelho",
            modelo_celular_id=dados.modelo_celular_id,
            armazenamento_gb=dados.armazenamento_gb,
            ram_gb=dados.ram_gb,
            cor=dados.cor,
        )
        db.add(filha)

    elif dados.tipo == "acessorio":
        filha = Acessorio(
            produto_id=produto.id,
            tipo="acessorio",
            cor=dados.cor,
            descricao=dados.descricao,
        )
        db.add(filha)

    elif dados.tipo == "peca":
        filha = Peca(
            produto_id=produto.id,
            tipo="peca",
            componente=dados.componente,
            descricao=dados.descricao,
        )
        db.add(filha)
        db.flush()

        for mod_id in set(dados.modelos_compativeis_ids):
            db.add(PecaCompatibilidade(peca_id=produto.id, modelo_celular_id=mod_id))

    db.flush()
    return produto


def listar_produtos(db: Session, tipo: str | None = None, apenas_ativos: bool = True) -> list[Produto]:
    q = db.query(Produto).options(
        joinedload(Produto.categoria),
        joinedload(Produto.aparelho_modelo).joinedload(AparelhoModelo.modelo_celular).joinedload(ModeloCelular.marca),
        joinedload(Produto.acessorio),
        joinedload(Produto.peca).joinedload(Peca.modelos_compativeis),
    )
    if apenas_ativos:
        q = q.filter(Produto.ativo.is_(True))
    if tipo:
        q = q.filter(Produto.tipo == tipo)
    return q.order_by(Produto.nome.asc()).all()