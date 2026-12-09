import streamlit as st

from erp.repositories import estoque as repo, produtos
from erp.services.estoque import TIPOS
from erp.ui.componentes import cabecalho
from erp.ui.operacoes import coluna_data, coluna_moeda, filtro_periodo, tabela

cabecalho("Movimentações de estoque", "Extrato de entradas, saídas, estornos e ajustes. "
                                      "Registros imutáveis: correções são feitas por estorno.")

opcoes = {p["id"]: f"{p['sku']} — {p['nome']}" for p in produtos.opcoes()}
c1, c2, c3 = st.columns([3, 2, 2])
produto = c1.selectbox("Produto", [None, *opcoes], key="mov_produto",
                       format_func=lambda i: "Todos os produtos" if i is None else opcoes[i])
tipo = c2.selectbox("Tipo", [None, *TIPOS], key="mov_tipo",
                    format_func=lambda t: "Todos os tipos" if t is None else TIPOS[t])
with c3:
    inicio, fim = filtro_periodo("movimentacoes", dias=30)

linhas = repo.listar_movimentacoes(produto, tipo, inicio, fim)
for linha in linhas:
    linha["tipo_nome"] = TIPOS[linha["tipo"]]
    linha["origem"] = (f"Compra nº {linha['compra_id']}" if linha["compra_id"] else
                       f"Venda nº {linha['venda_id']}" if linha["venda_id"] else
                       f"OS nº {linha['os_id']}" if linha["os_id"] else "Inventário")
st.caption(f"{len(linhas)} movimentação(ões) · entradas: "
           f"{sum(l['quantidade'] for l in linhas if l['quantidade'] > 0)} · saídas: "
           f"{-sum(l['quantidade'] for l in linhas if l['quantidade'] < 0)}")
tabela(linhas, {
    "criado_em": coluna_data("Data", True), "sku": "SKU", "produto": "Produto",
    "tipo_nome": "Tipo", "quantidade": st.column_config.NumberColumn("Qtd.", format="%+d"),
    "saldo_apos": "Saldo após", "custo_unitario": coluna_moeda("Custo unit."),
    "origem": "Origem", "usuario": "Usuário", "observacao": "Observação",
})
