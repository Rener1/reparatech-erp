import streamlit as st

from erp.repositories import auxiliares, produtos as repo
from erp.services import produtos as service
from erp.ui.componentes import (acoes_registro, cabecalho, executar_acao, indice, moeda,
                                tabela_selecionavel, usuario_logado)

TABELA = "tabela_produtos"

cabecalho("Produtos", "Peças usadas nos consertos e acessórios vendidos no balcão.")
executor = usuario_logado()

categorias = {c["id"]: c["nome"] for c in auxiliares.categorias_produto(incluir_inativos=False)}
locais = {l["id"]: f"{l['codigo']} — {l['descricao']}"
          for l in auxiliares.locais_estoque(incluir_inativos=False)}
modelos = {m["id"]: f"{m['marca']} {m['nome']}" for m in auxiliares.modelos(incluir_inativos=False)}


def _select_opcional(container, rotulo, opcoes: dict, valor, chave, ajuda=None):
    lista = [None] + list(opcoes)
    return container.selectbox(rotulo, lista, index=indice(lista, valor),
                               format_func=lambda i: "—" if i is None else opcoes[i],
                               key=chave, help=ajuda)


def formulario(p: dict | None, chave: str) -> dict | None:
    d = p or {}
    with st.form(chave):
        c1, c2, c3 = st.columns([1, 3, 1])
        sku = c1.text_input("SKU *", value=d.get("sku") or "", key=f"{chave}_sku",
                            help="Código interno. Ex.: TEL-A15, BAT-IP11")
        nome = c2.text_input("Nome *", value=d.get("nome") or "", key=f"{chave}_nome")
        tipo = c3.selectbox("Tipo *", list(service.TIPOS), format_func=service.TIPOS.get,
                            index=indice(list(service.TIPOS), d.get("tipo")), key=f"{chave}_tipo")
        c1, c2, c3 = st.columns(3)
        categoria = c1.selectbox("Categoria *", list(categorias), format_func=categorias.get,
                                 index=indice(list(categorias), d.get("categoria_id"), None),
                                 key=f"{chave}_categoria")
        modelo = _select_opcional(c2, "Modelo compatível", modelos, d.get("modelo_compativel_id"),
                                  f"{chave}_modelo", "Para peças específicas de um aparelho.")
        local = _select_opcional(c3, "Local no estoque", locais, d.get("local_id"),
                                 f"{chave}_local")
        c1, c2, c3 = st.columns(3)
        unidade = c1.selectbox("Unidade", service.UNIDADES,
                               index=indice(service.UNIDADES, d.get("unidade") or "UN"),
                               key=f"{chave}_unidade")
        preco = c2.number_input("Preço de venda (R$) *", min_value=0.0, step=1.0, format="%.2f",
                                value=float(d.get("preco_venda") or 0), key=f"{chave}_preco")
        minimo = c3.number_input("Estoque mínimo", min_value=0, step=1,
                                 value=int(d.get("estoque_minimo") or 0), key=f"{chave}_minimo",
                                 help="Abaixo deste saldo o produto entra no alerta de reposição.")
        if st.form_submit_button("Salvar" if p else "Cadastrar", type="primary"):
            return {"sku": sku, "nome": nome, "tipo": tipo, "categoria_id": categoria,
                    "modelo_compativel_id": modelo, "local_id": local, "unidade": unidade,
                    "preco_venda": preco, "estoque_minimo": minimo}
    return None


consulta, novo = st.tabs(["Consultar", "Novo produto"])

with consulta:
    c1, c2, c3, c4 = st.columns([3, 2, 1, 1], vertical_alignment="bottom")
    busca = c1.text_input("Buscar", placeholder="Nome ou SKU", label_visibility="collapsed",
                          key="busca_produtos")
    filtro_cat = c2.selectbox("Categoria", [None] + list(categorias), label_visibility="collapsed",
                              format_func=lambda i: "Todas as categorias" if i is None
                              else categorias[i], key="cat_produtos")
    filtro_tipo = c3.selectbox("Tipo", [None] + list(service.TIPOS), label_visibility="collapsed",
                               format_func=lambda t: "Todos" if t is None else service.TIPOS[t],
                               key="tipo_produtos")
    inativos = c4.toggle("Inativos", key="inativos_produtos")

    linhas = repo.listar(busca, filtro_cat, filtro_tipo, inativos)
    for linha in linhas:
        linha["tipo_nome"] = service.TIPOS[linha["tipo"]]
        custo = float(linha["custo_medio"])
        preco = float(linha["preco_venda"])
        linha["margem"] = (preco - custo) / preco if custo and preco else None
        linha["repor"] = "⚠️" if linha["abaixo_minimo"] and linha["ativo"] else ""
    selecionado = tabela_selecionavel(linhas, TABELA, {
        "repor": st.column_config.TextColumn("", width="small",
                                             help="Saldo igual ou abaixo do mínimo (RN13)"),
        "sku": "SKU", "nome": "Produto", "tipo_nome": "Tipo", "categoria": "Categoria",
        "local": "Local",
        "preco_venda": st.column_config.NumberColumn("Preço", format="R$ %.2f"),
        "custo_medio": st.column_config.NumberColumn("Custo médio", format="R$ %.2f"),
        "margem": st.column_config.NumberColumn("Margem", format="percent"),
        "saldo_atual": "Saldo", "estoque_minimo": "Mínimo",
        "ativo": st.column_config.CheckboxColumn("Ativo"),
    })

    if selecionado:
        st.subheader(f"{selecionado['sku']} — {selecionado['nome']}")
        c1, c2, c3 = st.columns(3)
        c1.metric("Saldo em estoque", selecionado["saldo_atual"], border=True)
        c2.metric("Custo médio", moeda(selecionado["custo_medio"]), border=True)
        c3.metric("Margem", "—" if selecionado["margem"] is None
                  else f"{selecionado['margem']:.0%}".replace(".", ","), border=True)
        st.caption("Saldo e custo médio são atualizados automaticamente pelas compras, vendas, "
                   "ordens de serviço e ajustes de inventário.")
        if selecionado["custo_medio"] and selecionado["preco_venda"] < selecionado["custo_medio"]:
            st.warning("O preço de venda está abaixo do custo médio.", icon=":material/warning:")
        dados = formulario(selecionado, f"form_produto_{selecionado['id']}")
        if dados:
            executar_acao(service.atualizar, executor, selecionado["id"], dados,
                          sucesso="Produto atualizado.")
        acoes_registro(selecionado, executor, service.remover, service.reativar, TABELA,
                       selecionado["nome"])

with novo:
    if not categorias:
        st.warning("Cadastre uma categoria de produto em Tabelas auxiliares antes.")
    st.caption("O produto é criado com saldo zero. A entrada no estoque acontece pelo "
               "recebimento de uma compra.")
    dados = formulario(None, "form_produto_novo")
    if dados:
        executar_acao(service.criar, executor, dados, sucesso="Produto cadastrado.",
                      limpar=("form_produto_novo",))
