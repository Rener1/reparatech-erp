import json

import streamlit as st

from erp.repositories import auditoria
from erp.ui.componentes import cabecalho

cabecalho("Log de operações", "Rastreabilidade: quem fez o quê e quando (RN14).")

entidade = st.text_input("Filtrar por entidade (ex.: usuario, venda, ordem_servico)").strip() or None
linhas = auditoria.listar(limite=500, entidade=entidade)
for linha in linhas:
    if linha["detalhes"] is not None:
        linha["detalhes"] = json.dumps(linha["detalhes"], ensure_ascii=False, default=str)
st.dataframe(
    linhas, hide_index=True,
    column_config={
        "criado_em": st.column_config.DatetimeColumn("Data/hora", format="DD/MM/YYYY HH:mm:ss"),
        "usuario": "Usuário", "acao": "Ação", "entidade": "Entidade",
        "entidade_id": "ID", "detalhes": st.column_config.JsonColumn("Detalhes"),
    },
)
