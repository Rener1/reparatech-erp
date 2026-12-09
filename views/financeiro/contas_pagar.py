import streamlit as st

from erp.repositories import auxiliares, fornecedores
from erp.services import financeiro as service
from erp.tempo import hoje
from erp.ui.componentes import cabecalho, executar_acao, usuario_logado
from erp.ui.titulos import pagina_titulos

cabecalho("Contas a pagar", "Geradas pelo recebimento das compras e pelas despesas lançadas aqui.")
executor = usuario_logado()

titulos, nova = st.tabs(["Títulos", "Nova despesa"])
with titulos:
    pagina_titulos("PAGAR")

with nova:
    categorias = {c["id"]: c["nome"] for c in auxiliares.categorias_financeiras(
        incluir_inativos=False, tipo="DESPESA") if not c["codigo"]}
    opcoes_forn = {f["id"]: f["nome"] for f in fornecedores.opcoes()}
    with st.form("nova_despesa"):
        descricao = st.text_input("Descrição *", placeholder="Ex.: Aluguel de janeiro",
                                  key="nova_despesa_desc")
        c1, c2 = st.columns(2)
        categoria = c1.selectbox("Categoria *", list(categorias), format_func=categorias.get,
                                 index=None, key="nova_despesa_cat")
        fornecedor = c2.selectbox("Fornecedor (opcional)", [None, *opcoes_forn],
                                  format_func=lambda i: "—" if i is None else opcoes_forn[i],
                                  key="nova_despesa_forn")
        c1, c2, c3 = st.columns(3)
        valor = c1.number_input("Valor total (R$) *", min_value=0.0, step=10.0, format="%.2f",
                                key="nova_despesa_valor")
        vencimento = c2.date_input("1º vencimento *", value=hoje(), format="DD/MM/YYYY",
                                   key="nova_despesa_venc")
        parcelas = c3.number_input("Parcelas (mensais)", min_value=1, max_value=24, value=1,
                                   key="nova_despesa_parc")
        if st.form_submit_button("Lançar despesa", type="primary"):
            executar_acao(service.lancar_despesa, executor, descricao, categoria, valor,
                          vencimento, parcelas, fornecedor,
                          sucesso=lambda ids: f"{len(ids)} conta(s) a pagar lançada(s).",
                          limpar=("nova_despesa",))
