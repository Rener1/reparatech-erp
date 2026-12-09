from datetime import timedelta

import streamlit as st

from erp.perfis import TECNICO
from erp.repositories import aparelhos, clientes, ordens_servico as repo, produtos, servicos
from erp.services import ordens_servico as service
from erp.ui import comprovantes
from erp.ui.componentes import cabecalho, executar_acao, moeda, tabela_selecionavel, usuario_logado
from erp.ui.operacoes import (badge_status, coluna_data, coluna_moeda, editor_itens,
                              filtro_periodo, seletor_pagamento, tabela)
from erp.tempo import hoje
from erp.validacao import formatar_telefone

TABELA = "tabela_os"
ST = service.STATUS
cabecalho("Ordens de serviço", "Recepção, diagnóstico, orçamento, conserto e entrega.")
executor = usuario_logado()
perfil = executor["perfil"]
na_recepcao = perfil in service.RECEPCAO
na_bancada = perfil in service.BANCADA


def comprovante(os_id: int, entrega: bool, chave: str) -> None:
    os_ = repo.buscar_completa(os_id)
    html = comprovantes.ordem_servico(os_, repo.servicos(os_id), repo.pecas(os_id),
                                      repo.titulos(os_id), entrega)
    nome = "entrega" if entrega else "entrada"
    st.download_button(f"Comprovante de {nome}", html, file_name=f"os-{os_id}-{nome}.html",
                       mime="text/html", icon=":material/receipt_long:", key=chave,
                       on_click="ignore")


def bloco_orcamento(os_: dict) -> None:
    serv, pecas = repo.servicos(os_["id"]), repo.pecas(os_["id"])
    if not serv and not pecas:
        return
    st.markdown("**Orçamento**" + (" — em garantia, sem cobrança (RN06)" if os_["em_garantia"] else ""))
    linhas = [{"tipo": "Serviço", "descricao": s["servico"], "quantidade": s["quantidade"],
               "preco": s["preco_unitario"], "total": s["valor_total"], "situacao": ""}
              for s in serv]
    linhas += [{"tipo": "Peça", "descricao": f"{p['sku']} — {p['produto']}",
                "quantidade": p["quantidade"], "preco": p["preco_unitario"],
                "total": p["valor_total"],
                "situacao": "Aplicada" if p["aplicada"] else f"Estoque: {p['saldo_atual']}"}
               for p in pecas]
    tabela(linhas, {"tipo": "Tipo", "descricao": "Descrição", "quantidade": "Qtd.",
                    "preco": coluna_moeda("Preço unit."), "total": coluna_moeda("Total"),
                    "situacao": "Situação"})
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Serviços", moeda(os_["valor_servicos"]))
    c2.metric("Peças", moeda(os_["valor_pecas"]))
    c3.metric("Desconto", moeda(os_["desconto"]))
    c4.metric("Total", moeda(os_["valor_total"]))


def acao_orcamento(os_: dict) -> None:
    opcoes_serv = {s["id"]: f"{s['nome']} · {moeda(s['preco'])}" for s in servicos.opcoes()}
    opcoes_pecas = {p["id"]: f"{p['sku']} — {p['nome']} · {moeda(p['preco_venda'])} · "
                             f"estoque {p['saldo_atual']}" for p in produtos.opcoes()}
    chave = f"orc_{os_['id']}"
    with st.form(chave):
        st.markdown("**Diagnóstico e orçamento**")
        defeito = st.text_area("Defeito constatado *", value=os_["defeito_constatado"] or "",
                               height=68, key=f"{chave}_defeito")
        laudo = st.text_area("Laudo técnico", value=os_["laudo_tecnico"] or "", height=68,
                             key=f"{chave}_laudo")
        st.caption("Serviços (mão de obra)")
        serv = editor_itens(f"{chave}_serv", opcoes_serv, rotulo_item="Serviço", max_qtd=20,
                            iniciais=[{"item": s["servico_id"], "quantidade": s["quantidade"]}
                                      for s in repo.servicos(os_["id"])])
        st.caption("Peças (saem do estoque ao iniciar o conserto)")
        pecas = editor_itens(f"{chave}_pecas", opcoes_pecas, rotulo_item="Peça", max_qtd=100,
                             iniciais=[{"item": p["produto_id"], "quantidade": p["quantidade"]}
                                       for p in repo.pecas(os_["id"])])
        desconto = st.number_input("Desconto (R$)", min_value=0.0, step=5.0, format="%.2f",
                                   value=float(os_["desconto"]), key=f"{chave}_desconto")
        if st.form_submit_button("Enviar orçamento para aprovação", type="primary"):
            executar_acao(service.registrar_orcamento, executor, os_["id"], defeito,
                          [{"servico_id": s["id"], "quantidade": s["quantidade"]} for s in serv],
                          [{"produto_id": p["id"], "quantidade": p["quantidade"]} for p in pecas],
                          desconto, laudo,
                          sucesso=lambda t: f"Orçamento de {moeda(t)} enviado para aprovação.")


def acoes(os_: dict) -> None:
    """Ações disponíveis conforme o status da OS e o perfil do usuário."""
    s, oid = os_["status"], os_["id"]

    if s == "ABERTA" and na_bancada:
        tecnicos = {t["id"]: t["nome"] for t in repo.tecnicos()}
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        tecnico = c1.selectbox("Técnico responsável", list(tecnicos), format_func=tecnicos.get,
                               index=list(tecnicos).index(executor["id"])
                               if executor["id"] in tecnicos else 0, key=f"tec_{oid}",
                               disabled=perfil == TECNICO)
        if c2.button("Iniciar diagnóstico", type="primary", key=f"diag_{oid}"):
            executar_acao(service.iniciar_diagnostico, executor, oid, tecnico,
                          sucesso="Diagnóstico iniciado.")

    elif s == "EM_DIAGNOSTICO" and na_bancada:
        acao_orcamento(os_)

    elif s == "AGUARDANDO_APROVACAO":
        if na_recepcao:
            st.markdown("**Decisão do cliente**")
            obs = st.text_input("Observação (opcional)", key=f"obs_decisao_{oid}")
            c1, c2, c3 = st.columns(3)
            if c1.button("Cliente aprovou", type="primary", icon=":material/thumb_up:",
                         key=f"aprovar_{oid}"):
                executar_acao(service.registrar_decisao, executor, oid, True, obs,
                              sucesso="Orçamento aprovado.")
            if c2.button("Cliente reprovou", icon=":material/thumb_down:", key=f"reprovar_{oid}"):
                executar_acao(service.registrar_decisao, executor, oid, False, obs,
                              sucesso="Orçamento reprovado: aparelho aguardando devolução.")
        with st.popover("Revisar orçamento", icon=":material/edit:"):
            motivo = st.text_input("Motivo da revisão", key=f"motivo_rev_{oid}")
            if st.button("Voltar para diagnóstico", key=f"revisar_{oid}"):
                executar_acao(service.revisar_orcamento, executor, oid, motivo,
                              sucesso="OS voltou para diagnóstico.")

    elif s == "APROVADA" and na_bancada:
        faltando = [p for p in repo.pecas(oid) if not p["aplicada"]
                    and p["saldo_atual"] < p["quantidade"]]
        for p in faltando:
            st.warning(f"Falta estoque de {p['sku']} — {p['produto']}: precisa {p['quantidade']}, "
                       f"há {p['saldo_atual']}. Registre/receba uma compra.",
                       icon=":material/inventory_2:")
        if st.button("Iniciar conserto", type="primary", key=f"exec_{oid}",
                     help="As peças do orçamento saem do estoque."):
            executar_acao(service.iniciar_execucao, executor, oid,
                          sucesso="Conserto iniciado: peças baixadas do estoque.")

    elif s == "EM_EXECUCAO" and na_bancada:
        with st.form(f"concluir_{oid}"):
            laudo = st.text_area("Laudo final", value=os_["laudo_tecnico"] or "",
                                 key=f"laudo_final_{oid}")
            if st.form_submit_button("Concluir (aparelho testado)", type="primary"):
                executar_acao(service.concluir, executor, oid, laudo,
                              sucesso="OS concluída: avise o cliente para retirar.")

    elif s == "PRONTA" and na_recepcao:
        st.markdown(f"**Entrega ao cliente** — total {moeda(os_['valor_total'])}")
        forma, parcelas = (None, 1)
        if os_["valor_total"] > 0:
            forma, parcelas = seletor_pagamento(f"entrega_{oid}")
        else:
            st.caption("Sem cobrança (garantia).")
        if st.button("Registrar entrega", type="primary", key=f"entregar_{oid}"):
            executar_acao(service.entregar, executor, oid, forma, parcelas,
                          sucesso="Aparelho entregue. Garantia iniciada.")

    elif s == "REPROVADA" and na_recepcao:
        st.markdown(f"**Devolução** — taxa de diagnóstico {moeda(os_['taxa_diagnostico'])} (RN04)")
        forma = None
        if os_["taxa_diagnostico"] > 0:
            forma, _ = seletor_pagamento(f"devolucao_{oid}", permitir_parcelas=False)
        if st.button("Registrar devolução", type="primary", key=f"devolver_{oid}"):
            executar_acao(service.devolver, executor, oid, forma,
                          sucesso="Aparelho devolvido ao cliente.")

    if s in ("ABERTA", "EM_DIAGNOSTICO", "AGUARDANDO_APROVACAO", "APROVADA", "EM_EXECUCAO") \
            and na_recepcao:
        with st.popover("Cancelar OS", icon=":material/cancel:"):
            if s == "EM_EXECUCAO":
                st.caption("As peças já aplicadas voltam ao estoque.")
            motivo = st.text_input("Motivo", key=f"motivo_cancel_{oid}")
            if st.button("Confirmar cancelamento", key=f"cancelar_{oid}"):
                executar_acao(service.cancelar, executor, oid, motivo, sucesso="OS cancelada.")


painel, nova = st.tabs(["Painel", "Nova OS"])

with painel:
    contagem = repo.contagem_por_status()
    cols = st.columns(5)
    for col, status in zip(cols, ["ABERTA", "EM_DIAGNOSTICO", "AGUARDANDO_APROVACAO",
                                  "EM_EXECUCAO", "PRONTA"]):
        col.metric(ST[status], contagem.get(status, 0), border=True)

    c1, c2, c3 = st.columns([2, 2, 2])
    filtro_status = c1.multiselect("Situação", list(ST), default=service.EM_ANDAMENTO,
                                   format_func=ST.get, key="status_os",
                                   placeholder="Todas")
    with c2:
        inicio, fim = filtro_periodo("os", dias=180, rotulo="Abertura")
    busca = c3.text_input("Buscar", placeholder="Nº, cliente, modelo ou defeito",
                          key="busca_os")
    minhas = perfil == TECNICO and st.toggle("Somente minhas OS e a fila sem técnico", value=True,
                                         key="minhas_os")
    linhas = repo.listar(filtro_status, inicio, fim, busca,
                         executor["id"] if minhas else None)
    for linha in linhas:
        linha["situacao"] = ST[linha["status"]]
        linha["garantia"] = "Garantia" if linha["em_garantia"] else ""
        linha["atrasada"] = ("⚠️" if linha["previsao_entrega"] and linha["previsao_entrega"] < hoje()
                             and linha["status"] in service.EM_ANDAMENTO else "")
    selecionada = tabela_selecionavel(linhas, TABELA, {
        "atrasada": st.column_config.TextColumn("", help="Previsão de entrega vencida"),
        "id": "OS", "data_abertura": coluna_data("Abertura", True), "cliente": "Cliente",
        "aparelho": "Aparelho", "defeito_relatado": "Defeito", "situacao": "Situação",
        "tecnico": "Técnico", "valor_total": coluna_moeda("Total"),
        "previsao_entrega": coluna_data("Previsão"), "garantia": "",
    })

    if selecionada:
        os_ = repo.buscar_completa(selecionada["id"])
        st.subheader(f"OS nº {os_['id']} — {os_['aparelho']}")
        b1, b2 = st.columns([1, 6])
        with b1:
            badge_status(os_["status"], ST)
        if os_["em_garantia"]:
            b2.badge(f"Garantia da OS nº {os_['os_origem_id']}", color="violet")
        c1, c2, c3 = st.columns(3)
        c1.markdown(f"**Cliente**  \n{os_['cliente']}  \n{formatar_telefone(os_['telefone'])}")
        c2.markdown(f"**Aparelho**  \n{os_['aparelho']}  \n"
                    f"{os_['imei_serie'] or ''} {('· ' + os_['cor']) if os_['cor'] else ''}")
        c3.markdown(f"**Técnico**  \n{os_['tecnico'] or '—'}  \n"
                    f"Previsão: {os_['previsao_entrega']:%d/%m/%Y}" if os_["previsao_entrega"]
                    else f"**Técnico**  \n{os_['tecnico'] or '—'}")
        st.markdown(f"**Defeito relatado:** {os_['defeito_relatado']}")
        if os_["estado_aparelho"] or os_["acessorios_deixados"]:
            st.caption(f"Estado: {os_['estado_aparelho'] or '—'} · "
                       f"Acessórios: {os_['acessorios_deixados'] or 'nenhum'}")
        if os_["defeito_constatado"]:
            st.markdown(f"**Diagnóstico:** {os_['defeito_constatado']}")

        bloco_orcamento(os_)
        st.divider()
        acoes(os_)

        d1, d2, _ = st.columns([1, 1, 2])
        with d1:
            comprovante(os_["id"], False, f"comp_ent_{os_['id']}")
        if os_["status"] in ("ENTREGUE", "DEVOLVIDA"):
            with d2:
                comprovante(os_["id"], True, f"comp_sai_{os_['id']}")
        if os_["status"] == "ENTREGUE" and os_["garantia_ate"]:
            if service.os_garantia_disponivel(os_, hoje()):
                st.info(f"Em garantia até {os_['garantia_ate']:%d/%m/%Y}. Para um retorno, abra "
                        "uma **Nova OS** e selecione esta como origem.", icon=":material/verified:")
            else:
                st.caption(f"Garantia encerrada em {os_['garantia_ate']:%d/%m/%Y}.")

        with st.expander("Linha do tempo", icon=":material/timeline:"):
            hist = repo.historico(os_["id"])
            for h in hist:
                h["etapa"] = ST.get(h["status_novo"], h["status_novo"])
            tabela(hist, {"criado_em": coluna_data("Data", True), "etapa": "Etapa",
                          "usuario": "Usuário", "observacao": "Observação"})
            titulos = repo.titulos(os_["id"])
            if titulos:
                st.markdown("**Contas a receber**")
                tabela(titulos, {"parcela": "Parcela", "valor": coluna_moeda("Valor"),
                                 "valor_recebido": coluna_moeda("Recebido"),
                                 "data_vencimento": coluna_data("Vencimento"),
                                 "status": "Situação"})

with nova:
    if not na_recepcao:
        st.info("A abertura de OS é feita pela recepção (atendente ou administrador).")
    else:
        opcoes_cli = {c["id"]: c["nome"] for c in clientes.opcoes()}
        cliente = st.selectbox("Cliente *", list(opcoes_cli), format_func=opcoes_cli.get,
                               index=None, placeholder="Digite para buscar...",
                               key="nova_os_cliente")
        st.page_link("views/cadastros/clientes.py", label="Cadastrar novo cliente",
                     icon=":material/person_add:")
        if cliente:
            lista_ap = aparelhos.opcoes_do_cliente(cliente)
            opcoes_ap = {a["id"]: a["descricao"] + (f" · {a['imei_serie']}" if a["imei_serie"] else "")
                         for a in lista_ap}
            if not opcoes_ap:
                st.warning("Este cliente não tem aparelhos cadastrados.")
                st.page_link("views/cadastros/aparelhos.py", label="Cadastrar aparelho",
                             icon=":material/smartphone:")
            else:
                aparelho = st.selectbox("Aparelho *", list(opcoes_ap), format_func=opcoes_ap.get,
                                        key="nova_os_aparelho")
                # OS entregues deste aparelho ainda na garantia (RN05)
                garantias = {o["id"]: f"OS nº {o['id']} — entregue em {o['data_entrega']:%d/%m/%Y}, "
                                      f"garantia até {o['garantia_ate']:%d/%m/%Y}"
                             for o in repo.listar(["ENTREGUE"], hoje() - timedelta(days=400), hoje())
                             if o["aparelho_id"] == aparelho and service.os_garantia_disponivel(o, hoje())}
                origem = None
                if garantias:
                    origem = st.selectbox("Retorno em garantia?", [None, *garantias],
                                          format_func=lambda i: "Não — atendimento novo"
                                          if i is None else garantias[i], key="nova_os_origem")
                with st.form("nova_os_form"):
                    defeito = st.text_area("Defeito relatado pelo cliente *", key="nova_os_defeito")
                    c1, c2 = st.columns(2)
                    estado = c1.text_area("Estado do aparelho na entrada",
                                          placeholder="Riscos, trincas, amassados...",
                                          key="nova_os_estado")
                    acessorios = c2.text_area("Acessórios deixados",
                                              placeholder="Capinha, carregador, chip...",
                                              key="nova_os_acessorios")
                    previsao = st.date_input("Previsão de entrega", value=None, min_value=hoje(),
                                             format="DD/MM/YYYY", key="nova_os_previsao")
                    if st.form_submit_button("Abrir OS", type="primary"):
                        executar_acao(service.abrir, executor, cliente, aparelho, defeito, estado,
                                      acessorios, previsao, origem,
                                      sucesso=lambda n: f"OS nº {n} aberta. Imprima o comprovante "
                                                        "de entrada no Painel.",
                                      limpar=("nova_os",))
