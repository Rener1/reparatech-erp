from decimal import Decimal

import streamlit as st

from erp.perfis import ADMIN
from erp.repositories import clientes, produtos, vendas as repo
from erp.services import parametros, vendas as service
from erp.ui import comprovantes
from erp.ui.componentes import cabecalho, executar_acao, moeda, tabela_selecionavel, usuario_logado
from erp.ui.operacoes import (badge_status, coluna_data, coluna_moeda, editor_itens,
                              filtro_periodo, seletor_pagamento, tabela)

TABELA = "tabela_vendas"
cabecalho("Vendas", "Vendas de balcão de acessórios e peças.")
executor = usuario_logado()


def botao_comprovante(venda_id: int, chave: str) -> None:
    v = repo.buscar_completa(venda_id)
    html = comprovantes.venda(v, repo.itens(venda_id), repo.titulos(venda_id))
    st.download_button("Comprovante", html, file_name=f"venda-{venda_id}.html", mime="text/html",
                       icon=":material/receipt_long:", key=chave, on_click="ignore")


nova, historico = st.tabs(["Nova venda", "Vendas e orçamentos"])

with nova:
    ultima = st.session_state.get("ultima_venda")
    if ultima:
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.success(f"Venda nº {ultima} registrada.", icon=":material/check_circle:")
        with c2:
            botao_comprovante(ultima, "comprovante_ultima")

    opcoes_cli = {c["id"]: c["nome"] for c in clientes.opcoes()}
    cliente = st.selectbox("Cliente", [None, *opcoes_cli], key="nova_venda_cliente",
                           format_func=lambda i: "Consumidor final" if i is None else opcoes_cli[i],
                           help="Obrigatório para vendas a prazo.")
    lista = {p["id"]: p for p in produtos.opcoes()}
    opcoes_prod = {i: f"{p['sku']} — {p['nome']} · {moeda(p['preco_venda'])} · estoque {p['saldo_atual']}"
                   for i, p in lista.items()}
    st.markdown("**Itens** — adicione linhas na tabela")
    itens = editor_itens("nova_venda_itens", opcoes_prod)
    subtotal = sum(lista[i["id"]]["preco_venda"] * (i["quantidade"] or 0) for i in itens)

    c1, c2 = st.columns([1, 3])
    limite = parametros.desconto_max_percentual()
    desconto = c1.number_input("Desconto (R$)", min_value=0.0, step=1.0, format="%.2f",
                               key="nova_venda_desconto",
                               help=f"Acima de {limite}% do subtotal só com administrador (RN08).")
    with c2:
        forma, parcelas = seletor_pagamento("nova_venda")
    obs = st.text_input("Observação", key="nova_venda_obs")
    m1, m2, m3 = st.columns(3)
    m1.metric("Subtotal", moeda(subtotal))
    m2.metric("Desconto", moeda(desconto))
    m3.metric("Total", moeda(Decimal(str(subtotal)) - Decimal(str(desconto))))

    itens_servico = [{"produto_id": i["id"], "quantidade": i["quantidade"]} for i in itens]
    b1, b2, _ = st.columns([1, 1, 2])
    if b1.button("Finalizar venda", type="primary", icon=":material/point_of_sale:"):
        def _vender():
            venda_id = service.vender(executor, cliente, itens_servico, forma, parcelas,
                                      desconto, obs)
            st.session_state["ultima_venda"] = venda_id
            return venda_id
        executar_acao(_vender, sucesso=lambda n: f"Venda nº {n} finalizada.",
                      limpar=("nova_venda",))
    if b2.button("Salvar como orçamento", icon=":material/request_quote:"):
        executar_acao(service.salvar_orcamento, executor, cliente, itens_servico, desconto, obs,
                      sucesso=lambda n: f"Orçamento nº {n} salvo.", limpar=("nova_venda",))

with historico:
    c1, c2 = st.columns([1, 2])
    status = c1.selectbox("Situação", [None, *service.STATUS], key="status_vendas",
                          format_func=lambda s: "Todas" if s is None else service.STATUS[s])
    with c2:
        inicio, fim = filtro_periodo("vendas", dias=30)
    linhas = repo.listar(status, inicio, fim)
    for linha in linhas:
        linha["situacao"] = service.STATUS[linha["status"]]
    total_finalizadas = sum(l["total"] for l in linhas if l["status"] == "FINALIZADA")
    st.caption(f"{sum(l['status'] == 'FINALIZADA' for l in linhas)} venda(s) finalizada(s) no "
               f"período · {moeda(total_finalizadas)}")
    selecionada = tabela_selecionavel(linhas, TABELA, {
        "id": "Nº", "data": coluna_data("Data", True), "cliente": "Cliente",
        "qtd_itens": "Itens", "total": coluna_moeda("Total"), "situacao": "Situação",
        "forma_pagamento": "Pagamento", "vendedor": "Vendedor",
    })
    if selecionada:
        v = selecionada
        st.subheader(f"Venda nº {v['id']} — {v['cliente']}")
        badge_status(v["status"], service.STATUS)
        tabela(repo.itens(v["id"]), {
            "sku": "SKU", "produto": "Produto", "quantidade": "Qtd.",
            "preco_unitario": coluna_moeda("Preço unit."), "valor_total": coluna_moeda("Total")})
        m1, m2, m3 = st.columns(3)
        m1.metric("Subtotal", moeda(v["subtotal"]))
        m2.metric("Desconto", moeda(v["desconto"]))
        m3.metric("Total", moeda(v["total"]))

        if v["status"] == "ORCAMENTO":
            st.markdown("**Finalizar orçamento**")
            forma_o, parcelas_o = seletor_pagamento(f"finalizar_{v['id']}")
            if st.button("Finalizar venda", type="primary", key=f"finalizar_{v['id']}"):
                executar_acao(service.finalizar, executor, v["id"], forma_o, parcelas_o,
                              sucesso="Venda finalizada.")
        elif v["status"] == "FINALIZADA":
            st.markdown("**Recebimento**")
            tabela(repo.titulos(v["id"]), {
                "parcela": "Parcela", "valor": coluna_moeda("Valor"),
                "valor_recebido": coluna_moeda("Recebido"),
                "data_vencimento": coluna_data("Vencimento"), "status": "Situação"})
            botao_comprovante(v["id"], f"comprovante_{v['id']}")
        else:
            st.warning(f"Cancelada: {v['motivo_cancelamento']}")

        pode_cancelar = v["status"] == "ORCAMENTO" or (
            v["status"] == "FINALIZADA" and executor["perfil"] == ADMIN)
        if pode_cancelar:
            with st.popover("Cancelar", icon=":material/cancel:"):
                if v["status"] == "FINALIZADA":
                    st.caption("Os itens voltam ao estoque; parcelas em aberto são canceladas e "
                               "o que já foi pago é devolvido ao cliente (RN09).")
                motivo = st.text_input("Motivo", key=f"motivo_venda_{v['id']}")
                if st.button("Confirmar cancelamento", key=f"cancelar_venda_{v['id']}"):
                    executar_acao(service.cancelar, executor, v["id"], motivo,
                                  sucesso=lambda d: "Venda cancelada." + (
                                      f" Devolvido ao cliente: {moeda(d)}." if d else ""))
        elif v["status"] == "FINALIZADA":
            st.caption("Cancelamento de venda finalizada: somente administrador (RN22).")
