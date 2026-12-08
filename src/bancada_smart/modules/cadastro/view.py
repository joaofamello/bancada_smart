from decimal import Decimal
from typing import Literal, cast
import streamlit as st
from pydantic import ValidationError
from bancada_smart.database.db import get_db
from bancada_smart.modules.auth.permissions import eh_admin
from bancada_smart.modules.cadastro import schemas, service

st.header("📋 Cadastros Base")
usuario_id = st.session_state["usuario_id"]

is_admin = eh_admin()

if is_admin:
    aba_cli, aba_forn, aba_prod, aba_aux = st.tabs([
        "👤 Clientes",
        "🏭 Fornecedores",
        "🧩 Peças e Produtos",
        "📱 Marcas, Serviços & Defeitos",
    ])
else:
    (aba_cli,) = st.tabs(["👤 Clientes"])
    aba_forn = aba_prod = aba_aux = None


# 1. CLIENTES (Acessível para Admin e Operador)
with aba_cli:
    if is_admin:
        with st.expander("➕ Novo Cliente", expanded=False):
            with st.form("form_cliente", clear_on_submit=True):
                c1, c2 = st.columns(2)
                nome = c1.text_input("Nome Completo *")
                cpf_cnpj = c2.text_input("CPF ou CNPJ")
                telefone = c1.text_input("Telefone / WhatsApp")
                email = c2.text_input("E-mail")
                endereco = st.text_input("Endereço")
                if st.form_submit_button("Salvar Cliente", type="primary"):
                    try:
                        dados = schemas.ClienteCreate(
                            nome=nome, cpf_cnpj=cpf_cnpj, telefone=telefone,
                            email=email, endereco=endereco,
                        )
                        with get_db() as db:
                            service.criar_cliente(db, dados, usuario_id)
                        st.success("Cliente cadastrado com sucesso!")
                        st.rerun()
                    except (ValidationError, ValueError) as e:
                        st.error(f"Erro: {e}")

    mostrar_inativos_cli = st.checkbox("Mostrar clientes inativos", key="chk_cli_inat")
    with get_db() as db:
        clientes = service.listar_clientes(db, apenas_ativos=not mostrar_inativos_cli)
        if clientes:
            st.dataframe(
                [
                    {
                        "ID": c.id,
                        "Nome": c.nome,
                        "CPF/CNPJ": c.cpf_cnpj or "-",
                        "Telefone": c.telefone or "-",
                        "E-mail": c.email or "-",
                        "Ativo": "Sim" if c.ativo else "Não",
                    }
                    for c in clientes
                ],
                use_container_width=True,
                hide_index=True,
            )
            if eh_admin():
                with st.expander("Alterar status (Ativar / Inativar Cliente)"):
                    opcoes_cli = {f"{c.id} - {c.nome} ({'Ativo' if c.ativo else 'Inativo'})": c for c in clientes}
                    sel_cli = st.selectbox("Selecione o cliente", list(opcoes_cli.keys()))
                    cli_obj = opcoes_cli[sel_cli]
                    acao_label = "Inativar" if cli_obj.ativo else "Reativar"
                    if st.button(acao_label, key="btn_toggle_cli"):
                        with get_db() as db2:
                            service.alternar_status_cliente(db2, cli_obj.id, not cli_obj.ativo)
                        st.success("Status atualizado!")
                        st.rerun()
        else:
            st.info("Nenhum cliente encontrado.")

# ABAS EXCLUSIVAS DE ADMINISTRADOR
if is_admin and aba_forn is not None and aba_prod is not None and aba_aux is not None:
    # 2. FORNECEDORES
    with aba_forn:
        with st.expander("➕ Novo Fornecedor", expanded=False):
            with st.form("form_fornecedor", clear_on_submit=True):
                c1, c2 = st.columns(2)
                razao = c1.text_input("Razão Social / Nome *")
                cnpj = c2.text_input("CNPJ")
                telefone = c1.text_input("Telefone")
                email = c2.text_input("E-mail")
                endereco = st.text_input("Endereço")
                if st.form_submit_button("Salvar Fornecedor", type="primary"):
                    try:
                        dados = schemas.FornecedorCreate(
                            razao_social=razao, cnpj=cnpj, telefone=telefone,
                            email=email, endereco=endereco,
                        )
                        with get_db() as db:
                            service.criar_fornecedor(db, dados, usuario_id)
                        st.success("Fornecedor cadastrado com sucesso!")
                        st.rerun()
                    except (ValidationError, ValueError) as e:
                        st.error(f"Erro: {e}")

        with get_db() as db:
            fornecedores = service.listar_fornecedores(db)
            if fornecedores:
                st.dataframe(
                    [
                        {
                            "ID": f.id,
                            "Razão Social": f.razao_social,
                            "CNPJ": f.cnpj or "-",
                            "Telefone": f.telefone or "-",
                            "E-mail": f.email or "-",
                        }
                        for f in fornecedores
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Nenhum fornecedor cadastrado.")

    # 3. PRODUTOS (SUPERTIPO + TABELAS-FILHAS)
    with aba_prod:
        with get_db() as db:
            categorias = service.listar_categorias(db)
            modelos = service.listar_modelos_celular(db)
            cat_map = {c.nome: c.id for c in categorias}
            mod_map = {f"{m.marca.nome} {m.nome}": m.id for m in modelos}

        with st.expander("➕ Novo Produto no Catálogo", expanded=False):
            tipo_selecionado = st.selectbox(
                "Tipo de Produto *",
                options=["peca", "acessorio", "aparelho"],
                format_func=lambda x: {
                    "peca": "Peça de Reposição",
                    "acessorio": "Acessório",
                    "aparelho": "Modelo de Aparelho",
                }[x],
                key="sel_tipo_produto",
            )

            with st.form("form_produto", clear_on_submit=True):
                c1, c2, c3 = st.columns([2, 1, 1])
                nome_prod = c1.text_input("Nome do Produto *")
                sku = c2.text_input("SKU / Código")
                cat_nome = c3.selectbox("Categoria", options=["(Nenhuma)"] + list(cat_map.keys()))

                c4, c5 = st.columns(2)
                preco_venda = c4.number_input("Preço de Venda (R$)", min_value=0.0, step=10.0, format="%.2f")
                estoque_min = c5.number_input("Estoque Mínimo", min_value=0, value=1, step=1)

                modelo_id = None
                armazenamento = None
                ram = None
                cor = None
                componente = None
                descricao = None
                modelos_comp_ids = []

                if tipo_selecionado == "aparelho":
                    a1, a2, a3, a4 = st.columns(4)
                    mod_nome = a1.selectbox("Modelo Celular *", options=list(mod_map.keys()) if mod_map else ["Cadastre um modelo antes"])
                    modelo_id = mod_map.get(mod_nome)
                    armazenamento = a2.number_input("Armazenamento (GB)", min_value=0, value=128, step=64)
                    ram = a3.number_input("RAM (GB)", min_value=0, value=4, step=2)
                    cor = a4.text_input("Cor")

                elif tipo_selecionado == "acessorio":
                    ac1, ac2 = st.columns([1, 2])
                    cor = ac1.text_input("Cor")
                    descricao = ac2.text_input("Descrição / Detalhes")

                elif tipo_selecionado == "peca":
                    p1, p2 = st.columns([1, 2])
                    componente = p1.text_input("Componente (ex: Tela, Bateria, Conector)")
                    descricao = p2.text_input("Observação / Qualidade (ex: OLED, Original)")
                    mods_sel = st.multiselect("Modelos Compatíveis", options=list(mod_map.keys()))
                    modelos_comp_ids = [mod_map[m] for m in mods_sel]

                if st.form_submit_button("Salvar Produto", type="primary"):
                    try:
                        dados = schemas.ProdutoBaseCreate(
                            tipo=cast(Literal["aparelho", "acessorio", "peca"], tipo_selecionado),
                            nome=nome_prod,
                            sku=sku,
                            categoria_id=cat_map.get(cat_nome),
                            preco_venda=Decimal(str(preco_venda)),
                            estoque_minimo=int(estoque_min),
                            modelo_celular_id=modelo_id,
                            armazenamento_gb=int(armazenamento) if armazenamento and armazenamento > 0 else None,
                            ram_gb=int(ram) if ram and ram > 0 else None,
                            cor=cor,
                            componente=componente,
                            descricao=descricao,
                            modelos_compativeis_ids=modelos_comp_ids,
                        )
                        with get_db() as db:
                            service.criar_produto(db, dados, usuario_id)
                        st.success("Produto cadastrado! O saldo inicial é 0 (dê entrada via Compras).")
                        st.rerun()
                    except (ValidationError, ValueError) as e:
                        st.error(f"Erro: {e}")

        with get_db() as db:
            produtos = service.listar_produtos(db)
            if produtos:
                linhas = []
                for p in produtos:
                    detalhe = "-"
                    if p.tipo == "aparelho" and p.aparelho_modelo:
                        m = p.aparelho_modelo.modelo_celular
                        detalhe = f"{m.marca.nome} {m.nome} ({p.aparelho_modelo.armazenamento_gb or '?'}GB)"
                    elif p.tipo == "peca" and p.peca:
                        comps = ", ".join(mc.nome for mc in p.peca.modelos_compativeis)
                        detalhe = f"{p.peca.componente or 'Peça'} [{comps or 'Sem compat.'}]"
                    elif p.tipo == "acessorio" and p.acessorio:
                        detalhe = p.acessorio.cor or p.acessorio.descricao or "-"

                    linhas.append({
                        "ID": p.id,
                        "Tipo": p.tipo.capitalize(),
                        "Nome": p.nome,
                        "SKU": p.sku or "-",
                        "Detalhes": detalhe,
                        "Venda (R$)": float(p.preco_venda),
                        "Custo Médio (R$)": float(p.custo_medio),
                        "Estoque": p.estoque_atual,
                    })
                st.dataframe(linhas, use_container_width=True, hide_index=True)
            else:
                st.info("Nenhum produto cadastrado ainda.")

    # 4. CATÁLOGOS AUXILIARES
    with aba_aux:
        col_esq, col_dir = st.columns(2)

        with col_esq:
            st.subheader("🏷️ Marcas e Modelos de Celular")
            with st.form("form_marca", clear_on_submit=True):
                nome_marca = st.text_input("Nova Marca (ex: Apple, Samsung, Motorola)")
                if st.form_submit_button("Adicionar Marca"):
                    try:
                        with get_db() as db:
                            service.criar_marca(db, schemas.MarcaCreate(nome=nome_marca))
                        st.success("Marca adicionada!")
                        st.rerun()
                    except (ValidationError, ValueError) as e:
                        st.error(str(e))

            with get_db() as db:
                marcas = service.listar_marcas(db)
                marca_map = {m.nome: m.id for m in marcas}

            if marca_map:
                with st.form("form_modelo", clear_on_submit=True):
                    m_sel = st.selectbox("Marca", options=list(marca_map.keys()))
                    nome_mod = st.text_input("Novo Modelo (ex: iPhone 13, Galaxy A54)")
                    if st.form_submit_button("Adicionar Modelo"):
                        try:
                            with get_db() as db:
                                service.criar_modelo_celular(
                                    db,
                                    schemas.ModeloCelularCreate(marca_id=marca_map[m_sel], nome=nome_mod),
                                )
                            st.success("Modelo adicionado!")
                            st.rerun()
                        except (ValidationError, ValueError) as e:
                            st.error(str(e))

            with get_db() as db:
                modelos_lista = service.listar_modelos_celular(db)
                if modelos_lista:
                    st.dataframe(
                        [{"Marca": m.marca.nome, "Modelo": m.nome} for m in modelos_lista],
                        use_container_width=True,
                        hide_index=True,
                    )

        with col_dir:
            st.subheader("📁 Categorias de Produtos")
            with st.form("form_categoria", clear_on_submit=True):
                nome_cat = st.text_input("Nova Categoria (ex: Telas, Baterias, Capas)")
                if st.form_submit_button("Adicionar Categoria"):
                    try:
                        with get_db() as db:
                            service.criar_categoria(db, schemas.CategoriaCreate(nome=nome_cat))
                        st.success("Categoria adicionada!")
                        st.rerun()
                    except (ValidationError, ValueError) as e:
                        st.error(str(e))

            st.subheader("🛠️ Catálogo de Serviços (Mão de Obra)")
            with st.form("form_servico", clear_on_submit=True):
                s1, s2 = st.columns([2, 1])
                nome_srv = s1.text_input("Nome do Serviço (ex: Troca de Tela)")
                preco_srv = s2.number_input("Preço Padrão (R$)", min_value=0.0, step=10.0, format="%.2f")
                if st.form_submit_button("Adicionar Serviço"):
                    try:
                        with get_db() as db:
                            service.criar_servico(
                                db,
                                schemas.ServicoCreate(nome=nome_srv, preco_padrao=Decimal(str(preco_srv))),
                            )
                        st.success("Serviço adicionado!")
                        st.rerun()
                    except (ValidationError, ValueError) as e:
                        st.error(str(e))

            with get_db() as db:
                servicos_lista = service.listar_servicos(db)
                if servicos_lista:
                    st.dataframe(
                        [{"Serviço": s.nome, "Preço Padrão (R$)": float(s.preco_padrao)} for s in servicos_lista],
                        use_container_width=True,
                        hide_index=True,
                    )

            st.subheader("⚠️ Tipos de Defeito (Diagnóstico OS)")
            with st.form("form_defeito", clear_on_submit=True):
                nome_def = st.text_input("Tipo de Defeito (ex: Tela Quebrada, Não Carrega, Oxidação)")
                if st.form_submit_button("Adicionar Tipo de Defeito"):
                    try:
                        with get_db() as db:
                            service.criar_tipo_defeito(db, schemas.TipoDefeitoCreate(nome=nome_def))
                        st.success("Tipo de defeito adicionado!")
                        st.rerun()
                    except (ValidationError, ValueError) as e:
                        st.error(str(e))

            with get_db() as db:
                defeitos_lista = service.listar_tipos_defeito(db)
                if defeitos_lista:
                    st.dataframe(
                        [{"ID": d.id, "Defeito": d.nome} for d in defeitos_lista],
                        use_container_width=True,
                        hide_index=True,
                    )