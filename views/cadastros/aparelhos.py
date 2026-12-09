import streamlit as st

from erp.perfis import ADMIN
from erp.repositories import aparelhos as repo, auxiliares, clientes
from erp.services import aparelhos as service
from erp.ui.componentes import (acoes_registro, cabecalho, executar_acao, filtros_busca,
                                indice, tabela_selecionavel, usuario_logado)
from erp.validacao import formatar_documento

TABELA = "tabela_aparelhos"
TIPOS = {"SMARTPHONE": "Smartphone", "TABLET": "Tablet", "NOTEBOOK": "Notebook", "OUTRO": "Outro"}

cabecalho("Aparelhos", "Aparelhos dos clientes. Um mesmo aparelho pode ter várias ordens de serviço.")
executor = usuario_logado()

opcoes_clientes = {c["id"]: c["nome"] + (f" ({formatar_documento(c['cpf_cnpj'])})"
                                         if c["cpf_cnpj"] else "")
                   for c in clientes.opcoes()}
opcoes_modelos = {m["id"]: f"{m['marca']} {m['nome']} · {TIPOS[m['tipo']]}"
                  for m in auxiliares.modelos(incluir_inativos=False)}


def formulario(a: dict | None, chave: str) -> dict | None:
    d = a or {}
    with st.form(chave):
        c1, c2 = st.columns(2)
        cliente = c1.selectbox("Cliente *", list(opcoes_clientes), format_func=opcoes_clientes.get,
                               index=indice(list(opcoes_clientes), d.get("cliente_id"), None),
                               placeholder="Digite para buscar...", key=f"{chave}_cliente")
        modelo = c2.selectbox("Modelo *", list(opcoes_modelos), format_func=opcoes_modelos.get,
                              index=indice(list(opcoes_modelos), d.get("modelo_id"), None),
                              placeholder="Digite para buscar...", key=f"{chave}_modelo")
        c1, c2 = st.columns([2, 1])
        imei = c1.text_input("IMEI / nº de série", value=d.get("imei_serie") or "",
                             help="IMEIs (15 dígitos) têm o dígito verificador conferido. "
                                  "No celular: *#06#", key=f"{chave}_imei")
        cor = c2.text_input("Cor", value=d.get("cor") or "", key=f"{chave}_cor")
        obs = st.text_area("Observações", value=d.get("observacoes") or "", height=68,
                           key=f"{chave}_obs")
        if st.form_submit_button("Salvar" if a else "Cadastrar", type="primary"):
            return {"cliente_id": cliente, "modelo_id": modelo, "imei_serie": imei,
                    "cor": cor, "observacoes": obs}
    return None


consulta, novo = st.tabs(["Consultar", "Novo aparelho"])

with consulta:
    busca, inativos = filtros_busca("aparelhos", "Cliente, marca, modelo ou IMEI")
    linhas = repo.listar(busca, incluir_inativos=inativos)
    for linha in linhas:
        linha["tipo_nome"] = TIPOS[linha["tipo"]]
    selecionado = tabela_selecionavel(linhas, TABELA, {
        "cliente": "Cliente", "marca": "Marca", "modelo": "Modelo", "tipo_nome": "Tipo",
        "imei_serie": "IMEI / série", "cor": "Cor",
        "ativo": st.column_config.CheckboxColumn("Ativo"),
    })
    if selecionado:
        st.subheader(f"{selecionado['marca']} {selecionado['modelo']} — {selecionado['cliente']}")
        dados_tab, historico = st.tabs(["Dados", "Ordens de serviço"])
        with dados_tab:
            dados = formulario(selecionado, f"form_aparelho_{selecionado['id']}")
            if dados:
                executar_acao(service.atualizar, executor, selecionado["id"], dados,
                              sucesso="Aparelho atualizado.")
            acoes_registro(selecionado, executor, service.remover, service.reativar, TABELA,
                           f"{selecionado['marca']} {selecionado['modelo']}")
        with historico:
            st.dataframe(repo.historico_os(selecionado["id"]), hide_index=True, column_config={
                "id": "OS",
                "data_abertura": st.column_config.DatetimeColumn("Abertura", format="DD/MM/YYYY"),
                "defeito_relatado": "Defeito relatado", "status": "Status",
                "valor_total": st.column_config.NumberColumn("Total", format="R$ %.2f"),
                "em_garantia": st.column_config.CheckboxColumn("Garantia")})

with novo:
    if executor["perfil"] == ADMIN:
        st.caption("Modelo não está na lista? Cadastre em **Cadastros → Tabelas auxiliares**.")
    else:
        st.caption("Modelo não está na lista? Peça a um administrador para cadastrá-lo.")
    dados = formulario(None, "form_aparelho_novo")
    if dados:
        executar_acao(service.criar, executor, dados, sucesso="Aparelho cadastrado.",
                      limpar=("form_aparelho_novo",))
