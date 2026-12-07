# Bancada Smart

Sistema de gestão para assistências técnicas de smartphones, com módulos de
ordens de serviço, vendas, compras, cadastros, estoque, financeiro e usuários.
A interface é feita com Streamlit, os dados são armazenados em PostgreSQL e o
acesso dos usuários é feito com uma conta Google.

## Requisitos

- Python 3.14 ou superior
- PostgreSQL acessível pela máquina que executa a aplicação
- Uma aplicação OAuth do Google configurada para autenticação
- [uv](https://docs.astral.sh/uv/) (recomendado) ou `pip`

## Configuração

1. Clone o repositório e entre na pasta do projeto.
2. Configure a variável `DATABASE_URL` em um arquivo `.env` na raiz:

   ```dotenv
   DATABASE_URL=postgresql+psycopg://usuario:senha@localhost:5432/bancada_smart
   ```

   Use as credenciais e o endereço do seu PostgreSQL. Para bancos hospedados
   que exigem SSL, acrescente `?sslmode=require` ao final da URL.

3. Crie `.streamlit/secrets.toml` para a autenticação Google:

   ```toml
   [auth]
   redirect_uri = "http://localhost:8501/oauth2callback"
   cookie_secret = "substitua-por-um-valor-secreto-aleatorio"

   [auth.google]
   client_id = "seu-client-id"
   client_secret = "seu-client-secret"
   server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
   ```

   Crie um cliente OAuth do tipo aplicação Web no Google Cloud e cadastre
   `http://localhost:8501/oauth2callback` como URI de redirecionamento autorizado.
   Para publicar o sistema, use a URL HTTPS pública da aplicação como URI de
   redirecionamento e atualize `redirect_uri` e as configurações do cliente
   OAuth. Gere um `cookie_secret` privado e mantenha-o fora do controle de versão.

   Os arquivos `.env` e `.streamlit/*` são ignorados pelo Git. Não compartilhe
   nem versione credenciais, chaves ou segredos.

## Instalação e execução

Com `uv`, a partir da raiz do projeto:

```bash
uv sync
uv run alembic upgrade head
uv run streamlit run src/bancada_smart/app.py
```

Alternativamente, use `pip`:

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
alembic upgrade head
streamlit run src/bancada_smart/app.py
```

No Windows, ative o ambiente virtual com `.venv\Scripts\activate` antes de
instalar as dependências. A aplicação ficará disponível, por padrão, em
`http://localhost:8501`.

As migrações devem ser aplicadas antes da primeira execução e novamente sempre
que o projeto receber novas migrações. O primeiro usuário que entrar com Google
é cadastrado com perfil de administrador; os usuários seguintes começam como
operadores, e um administrador pode gerenciar os perfis na tela **Usuários &
Acesso**.
