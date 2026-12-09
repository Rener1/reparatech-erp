"""Componentes e helpers reutilizados pelas páginas (camada de interface)."""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Callable

import streamlit as st
from sqlalchemy.exc import DBAPIError, IntegrityError

from erp.excecoes import RegraNegocioError


def usuario_logado() -> dict:
    """Usuário do sistema vinculado ao login Google (definido em app.py)."""
    return st.session_state["usuario"]


def executar_acao(fn: Callable[..., Any], *args: Any,
                  sucesso: str | Callable[[Any], str] | None = None,
                  recarregar: bool = True, limpar: tuple[str, ...] = (), **kwargs: Any) -> bool:
    """Executa uma ação de service exibindo erros de forma amigável.

    Em caso de sucesso, guarda a mensagem (texto fixo ou função do resultado)
    para exibir após recarregar a página, limpa o estado cujas chaves começam
    com um dos prefixos em `limpar` (ex.: seleção de tabela, campos de um
    formulário de cadastro) e recarrega. Em caso de erro,
    mostra a mensagem e retorna False sem recarregar.
    """
    try:
        resultado = fn(*args, **kwargs)
    except RegraNegocioError as e:
        st.error(str(e), icon=":material/block:")
        return False
    except IntegrityError as e:
        st.error(f"Operação recusada pelo banco de dados: {_mensagem_banco(e)}",
                 icon=":material/database:")
        return False
    except DBAPIError as e:
        st.error(f"Erro no banco de dados: {_mensagem_banco(e)}", icon=":material/error:")
        return False
    if sucesso:
        st.session_state["_mensagem_sucesso"] = sucesso(resultado) if callable(sucesso) else sucesso
    for chave in list(st.session_state.keys()):
        if any(str(chave).startswith(prefixo) for prefixo in limpar):
            del st.session_state[chave]
    if recarregar:
        st.rerun()
    return True


def exibir_mensagem_pendente() -> None:
    """Mostra a mensagem de sucesso da ação anterior (chamado em app.py)."""
    mensagem = st.session_state.pop("_mensagem_sucesso", None)
    if mensagem:
        st.toast(mensagem, icon=":material/check_circle:")


def _mensagem_banco(e: DBAPIError) -> str:
    diag = getattr(e.orig, "diag", None)
    if diag is not None and diag.message_primary:
        if getattr(e.orig, "pgcode", None) == "23505":
            return "registro duplicado (" + (diag.message_detail or diag.message_primary) + ")"
        return diag.message_primary
    return str(e.orig)


def moeda(valor: Decimal | float | int | None) -> str:
    valor = valor or 0
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def cabecalho(titulo: str, descricao: str | None = None) -> None:
    st.title(titulo)
    if descricao:
        st.caption(descricao)


def em_construcao(titulo: str, descricao: str, funcionalidades: list[str],
                  integracoes: list[str]) -> None:
    """Placeholder das páginas ainda não implementadas."""
    cabecalho(titulo, descricao)
    st.info("Módulo em construção.", icon=":material/construction:")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Funcionalidades previstas**")
        st.markdown("\n".join(f"- {f}" for f in funcionalidades))
    with c2:
        st.markdown("**Integrações**")
        st.markdown("\n".join(f"- {i}" for i in integracoes))


# ---------------------------------------------------------------------
# Componentes de cadastro
# ---------------------------------------------------------------------

def filtros_busca(chave: str, placeholder: str = "Buscar...") -> tuple[str, bool]:
    c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
    busca = c1.text_input("Buscar", placeholder=placeholder, key=f"busca_{chave}",
                          label_visibility="collapsed")
    inativos = c2.toggle("Mostrar inativos", key=f"inativos_{chave}")
    return busca, inativos


def tabela_selecionavel(linhas: list[dict], chave: str, colunas: dict[str, Any],
                        **kwargs: Any) -> dict | None:
    """Tabela em que o usuário clica numa linha para selecioná-la.

    `colunas` define ordem e rótulos (mesmo formato de column_config).
    Retorna a linha selecionada ou None.
    """
    if not linhas:
        st.info("Nenhum registro encontrado.", icon=":material/search_off:")
        return None
    evento = st.dataframe(
        linhas, key=chave, on_select="rerun", selection_mode="single-row", hide_index=True,
        column_order=list(colunas), column_config=colunas, **kwargs)
    selecionadas = evento.selection.rows
    if selecionadas and selecionadas[0] < len(linhas):
        return linhas[selecionadas[0]]
    st.caption("Clique em uma linha para editar.")
    return None


def acoes_registro(registro: dict, executor: dict, remover: Callable, reativar: Callable,
                   chave_tabela: str, nome: str, *args_extra: Any) -> None:
    """Botão Remover (com confirmação) ou Reativar, conforme o registro esteja ativo.

    `args_extra` são passados antes do id (ex.: nome da tabela nos auxiliares).
    """
    if registro.get("ativo", True):
        with st.popover("Remover", icon=":material/delete:"):
            st.write(f"Remover **{nome}**?")
            st.caption("Se já tiver sido usado em alguma operação, o registro será apenas "
                       "inativado para preservar o histórico (RN10).")
            if st.button("Confirmar remoção", type="primary", key=f"rm_{chave_tabela}_{registro['id']}"):
                executar_acao(
                    remover, executor, *args_extra, registro["id"], limpar=(chave_tabela,),
                    sucesso=lambda r: "Registro excluído." if r == "EXCLUIDO"
                    else "Registro já usado em operações: foi inativado (RN10).")
    else:
        st.warning("Registro inativo: não aparece nas novas operações.", icon=":material/visibility_off:")
        if st.button("Reativar", icon=":material/restore:", key=f"re_{chave_tabela}_{registro['id']}"):
            executar_acao(reativar, executor, *args_extra, registro["id"], sucesso="Registro reativado.")


def indice(opcoes: list, valor: Any, padrao: int | None = 0) -> int | None:
    """Posição de `valor` em `opcoes` (para o parâmetro index de selectbox)."""
    try:
        return opcoes.index(valor)
    except ValueError:
        return padrao
