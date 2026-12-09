from decimal import Decimal

import streamlit as st

from erp.repositories import compras as repo, fornecedores, produtos
from erp.services import compras as service
from erp.ui.componentes import cabecalho, executar_acao, moeda, tabela_selecionavel, usuario_logado
from erp.ui.operacoes import (badge_status, coluna_data, coluna_moeda, editor_itens,
                              filtro_periodo, seletor_pagamento, tabela)

TABELA = "tabela_compras"
cabecalho("Compras", "Pedidos a fornecedores. O recebimento dá entrada no estoque e gera as "
                     "contas a pagar.")
executor = usuario_logado()

pedidos, novo = st.tabs(["Pedidos", "Novo pedido"])

with pedidos:
    c1, c2 = st.columns([1, 2])
    status = c1.selectbox("Situação", [None, *service.STATUS], key="status_compras",
                          format_func=lambda s: "Todas" if s is None else service.STATUS[s])
    with c2:
        inicio, fim = filtro_periodo("compras", dias=90, rotulo="Data do pedido")
    linhas = repo.listar(status, inicio, fim)
    for linha in linhas:
        linha["situacao"] = service.STATUS[linha["status"]]
    selecionada = tabela_selecionavel(linhas, TABELA, {
        "id": "Nº", "data_pedido": coluna_data("Pedido", True), "fornecedor": "Fornecedor",
        "qtd_itens": "Itens", "valor_total": coluna_moeda("Total"), "situacao": "Situação",
        "numero_nota": "NF", "forma_pagamento": "Pagamento",
    })

    if selecionada:
        c = selecionada
        st.subheader(f"Compra nº {c['id']} — {c['fornecedor']}")
        badge_status(c["status"], service.STATUS)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Produtos", moeda(c["valor_produtos"]))
        m2.metric("Frete", moeda(c["valor_frete"]))
        m3.metric("Total", moeda(c["valor_total"]))
        m4.metric("Pagamento", f"{c['forma_pagamento']} {c['parcelas']}x"
                  if c["parcelas"] > 1 else c["forma_pagamento"] or "—")
        tabela(repo.itens(c["id"]), {"sku": "SKU", "produto": "Produto", "quantidade": "Qtd.",
                                     "custo_unitario": coluna_moeda("Custo unit."),
                                     "valor_total": coluna_moeda("Total")})
        if c["observacao"]:
            st.caption(f"Observação: {c['observacao']}")

        if c["status"] == "PEDIDO":
            with st.form(f"receber_{c['id']}"):
                st.markdown("**Receber mercadoria**")
                st.caption("Dá entrada dos itens no estoque (custo médio com frete rateado) e "
                           "gera as contas a pagar.")
                nota = st.text_input("Número da nota fiscal", key=f"nota_{c['id']}")
                if st.form_submit_button("Confirmar recebimento", type="primary"):
                    executar_acao(service.receber, executor, c["id"], nota,
                                  sucesso="Compra recebida: estoque e contas a pagar atualizados.")
            with st.popover("Cancelar pedido", icon=":material/cancel:"):
                motivo = st.text_input("Motivo", key=f"motivo_compra_{c['id']}")
                if st.button("Confirmar cancelamento", key=f"cancelar_compra_{c['id']}"):
                    executar_acao(service.cancelar, executor, c["id"], motivo,
                                  sucesso="Pedido cancelado.")
        elif c["status"] == "RECEBIDA":
            st.markdown("**Contas a pagar geradas**")
            tabela(repo.titulos(c["id"]), {
                "parcela": "Parcela", "valor": coluna_moeda("Valor"),
                "valor_pago": coluna_moeda("Pago"), "data_vencimento": coluna_data("Vencimento"),
                "status": "Situação"})
        else:
            st.warning(f"Cancelada: {c['motivo_cancelamento']}")

with novo:
    opcoes_forn = {f["id"]: f["nome"] for f in fornecedores.opcoes()}
    lista_produtos = produtos.opcoes()
    opcoes_prod = {p["id"]: f"{p['sku']} — {p['nome']} (custo médio {moeda(p['custo_medio'])})"
                   for p in lista_produtos}
    if not opcoes_forn or not opcoes_prod:
        st.warning("Cadastre ao menos um fornecedor e um produto antes de registrar compras.")
    else:
        fornecedor = st.selectbox("Fornecedor", list(opcoes_forn), format_func=opcoes_forn.get,
                                  index=None, placeholder="Selecione...", key="nova_compra_forn")
        st.markdown("**Itens** — adicione linhas na tabela")
        itens = editor_itens("nova_compra_itens", opcoes_prod, com_custo=True)
        valor_itens = sum(Decimal(str(i["custo"] or 0)) * (i["quantidade"] or 0) for i in itens)
        c1, c2 = st.columns([1, 3])
        frete = c1.number_input("Frete (R$)", min_value=0.0, step=1.0, format="%.2f",
                                key="nova_compra_frete")
        with c2:
            forma, parcelas = seletor_pagamento("nova_compra")
        obs = st.text_input("Observação", key="nova_compra_obs")
        st.metric("Total do pedido", moeda(valor_itens + Decimal(str(frete))))
        if st.button("Registrar pedido", type="primary"):
            executar_acao(
                service.criar_pedido, executor, fornecedor,
                [{"produto_id": i["id"], "quantidade": i["quantidade"],
                  "custo_unitario": i["custo"]} for i in itens],
                forma, parcelas, frete, obs,
                sucesso=lambda n: f"Pedido nº {n} registrado. Receba-o na aba Pedidos quando a "
                                  "mercadoria chegar.",
                limpar=("nova_compra",))
