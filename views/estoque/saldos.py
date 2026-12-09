import streamlit as st

from erp.repositories import auxiliares, estoque as repo
from erp.ui.componentes import cabecalho, moeda
from erp.ui.operacoes import coluna_data, coluna_moeda, tabela

cabecalho("Saldos de estoque", "Quantidade disponível por produto. O saldo muda apenas por "
                               "movimentações (compras, vendas, OS e inventário).")

categorias = {c["id"]: c["nome"] for c in auxiliares.categorias_produto(incluir_inativos=False)}
c1, c2, c3 = st.columns([3, 2, 1], vertical_alignment="bottom")
busca = c1.text_input("Buscar", placeholder="Nome ou SKU", label_visibility="collapsed",
                      key="busca_saldos")
categoria = c2.selectbox("Categoria", [None, *categorias], label_visibility="collapsed",
                         format_func=lambda i: "Todas as categorias" if i is None else categorias[i],
                         key="cat_saldos")
abaixo = c3.toggle("Só a repor", key="repor_saldos")

linhas = repo.listar_saldos(busca, categoria, abaixo)
m1, m2, m3 = st.columns(3)
m1.metric("Produtos", len(linhas), border=True)
m2.metric("Unidades em estoque", sum(l["saldo_atual"] for l in linhas), border=True)
m3.metric("Valor em estoque (custo)", moeda(sum(l["valor_estoque"] for l in linhas)), border=True)

for linha in linhas:
    linha["repor"] = "⚠️" if linha["abaixo_minimo"] else ""
tabela(linhas, {
    "repor": st.column_config.TextColumn("", help="Saldo igual ou abaixo do mínimo (RN13)"),
    "sku": "SKU", "nome": "Produto", "categoria": "Categoria", "local": "Local",
    "saldo_atual": "Saldo", "estoque_minimo": "Mínimo",
    "custo_medio": coluna_moeda("Custo médio"), "valor_estoque": coluna_moeda("Valor (custo)"),
    "preco_venda": coluna_moeda("Preço"), "ultima_movimentacao": coluna_data("Última mov.", True),
})

inconsistentes = repo.conferencia()
if inconsistentes:
    st.error(f"{len(inconsistentes)} produto(s) com saldo diferente do livro de movimentações.")
else:
    st.caption("Conferência: o saldo de todos os produtos bate com o livro de movimentações.")
