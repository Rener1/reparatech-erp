# ReparaTech ERP

ERP simplificado de uma assistência técnica de celulares, tablets e notebooks.
Projeto da disciplina Sistemas de Informação e Tecnologias (UFAPE, 2026.2).

**Stack obrigatória:** Python · Streamlit · PostgreSQL (Supabase) · login com Google · Streamlit Community Cloud.

## Arquitetura

```
app.py                  Ponto de entrada: login Google → usuário do sistema → menu por perfil
erp/
  db.py                 Conexão com o PostgreSQL e helpers (transacao, consultar, executar)
  perfis.py             Perfis de usuário e verificação de permissão
  excecoes.py           RegraNegocioError (mensagens exibidas ao usuário)
  repositories/         CAMADA DE DADOS: SQL de cada entidade, sem regras de negócio
  services/             CAMADA DE NEGÓCIO: validações, regras (RNxx), transações e auditoria
  ui/                   Componentes de interface e definição do menu/permissões
views/                  CAMADA DE INTERFACE: uma página Streamlit por funcionalidade
db/
  schema.sql            Tabelas, restrições, triggers e views
  seed.sql              Dados de referência (formas de pagamento, categorias, serviços...)
  reset.sql             Apaga tudo (só para desenvolvimento)
scripts/init_db.py      Aplica schema + seed no banco
scripts/simular_operacao.py  Gera meses de histórico usando as regras do sistema
docs/                   Definição do negócio e documentação técnica (MER, integração, regras)
```

Uma ação de página segue o caminho `views/*` → `services/*` (regras + transação) →
`repositories/*` (SQL) → banco. Operações que afetam vários módulos (ex.: uma venda
baixa o estoque e gera conta a receber) rodam numa única transação:

```python
with transacao() as conn:
    ...  # tudo aqui é confirmado junto, ou nada é gravado
```

O banco também protege as regras críticas, mesmo se o código falhar: o estoque nunca
fica negativo (RN01), movimentações e baixas não podem ser alteradas nem apagadas (RN09),
e a baixa não pode passar do saldo em aberto do título (RN12).

## Onde conferir cada ponto

| O que avaliar | Onde está no código |
|---|---|
| Funcionalidades | `views/`, uma página por tela. O menu e as permissões por perfil ficam em `erp/ui/navegacao.py`. |
| Regras de negócio | `erp/services/`: cada regra aparece como `RNxx` nos comentários e nas mensagens de erro. As regras críticas também são garantidas pelo banco em `db/schema.sql` (CHECKs e triggers). |
| Integração entre módulos | `compras.receber` (entrada no estoque com custo médio + contas a pagar), `ordens_servico.iniciar_execucao` (baixa das peças), `ordens_servico.entregar` e `vendas.finalizar` (contas a receber), `vendas.cancelar` e `compras.cancelar` (estornos). |
| Banco de dados | `db/schema.sql` (tabelas, chaves, restrições, triggers e views) e `db/seed.sql` (dados de referência). |
| Consistência | Cada operação roda numa única transação (`erp/db.py`, `transacao()`). O saldo é mantido pelo trigger `tg_movimentacao_saldo`. Movimentações, baixas e o log não podem ser alterados. A view `v_conferencia_estoque` compara o saldo com o histórico. |
| Rastreabilidade | Toda operação grava em `log_operacao`, que aparece na tela Administração → Log de operações. |

A documentação técnica (MER, regras RN01–RN26 e fluxo de integração) fica em `docs/` e é entregue separadamente.

## Configuração (uma vez)

### 1. Banco no Supabase
1. Crie um projeto em [supabase.com](https://supabase.com) (região São Paulo).
2. Clique em **Connect** e copie a string do **Session pooler** (porta 5432).
3. Copie `.streamlit/secrets.toml.example` para `.streamlit/secrets.toml` e cole a URL em `[database] url`, trocando `[SENHA]` pela senha do banco.
4. Crie as tabelas: `python scripts/init_db.py`. Outra opção é colar `db/schema.sql` e depois `db/seed.sql` no SQL Editor do Supabase.

### 2. Login com Google
1. No [Google Cloud Console](https://console.cloud.google.com/), crie um projeto.
2. Em **APIs e serviços → Tela de consentimento OAuth**, escolha o tipo **Externo**.
3. Em **Credenciais → Criar credenciais → ID do cliente OAuth**, escolha **Aplicativo da Web** e adicione as **URIs de redirecionamento autorizadas**:
   - `http://localhost:8501/oauth2callback`
   - `https://<nome-do-app>.streamlit.app/oauth2callback`, depois do deploy
4. Copie o client ID e o client secret para `[auth.google]` no `secrets.toml`.
5. Gere o `cookie_secret` com `python -c "import secrets; print(secrets.token_hex(32))"`.
6. Coloque o seu e-mail em `[app] admins`. Ele vira administrador no primeiro login, e os demais usuários são cadastrados pela tela **Administração → Usuários**.

> ⚠️ Enquanto a tela de consentimento estiver em modo **Teste**, só os e-mails adicionados como
> "usuários de teste" conseguem entrar. Antes da avaliação, adicione o e-mail do professor
> (ou publique o app) **e** cadastre esse e-mail em Administração → Usuários.

### 3. Rodar localmente
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

### 4. Publicar no Streamlit Community Cloud
1. Envie o código para o GitHub. O `secrets.toml` fica fora pelo `.gitignore`.
2. Em [share.streamlit.io](https://share.streamlit.io), escolha **Create app**, selecione o repositório e use `app.py` como arquivo principal.
3. Em **Advanced settings**, escolha Python 3.12 e cole o conteúdo do `secrets.toml` com `redirect_uri` apontando para a URL de produção.

## Histórico de operação (dados para a 2ª VA)

```bash
python scripts/simular_operacao.py --meses 6
```

Simula 6 meses de funcionamento da loja até ontem: clientes chegando, OS passando por todas
as etapas, vendas, compras de reposição, pagamentos, inadimplência e despesas mensais. O script
**não grava nada direto no banco**: chama os mesmos services das telas, então todas as regras
de negócio, integrações e a auditoria se aplicam. Leva alguns segundos localmente; no Supabase,
alguns minutos.
