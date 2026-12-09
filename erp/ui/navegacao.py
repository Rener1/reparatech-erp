"""Menu do sistema e permissões por página (RN15).

Cada página declara quais perfis podem acessá-la. O `st.navigation` recebe
apenas as páginas permitidas ao perfil do usuário; páginas fora da lista
não podem ser abertas nem pela URL.
"""
from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from erp.perfis import ADMIN, ATENDENTE, FINANCEIRO, TECNICO, TODOS


@dataclass(frozen=True)
class Pagina:
    arquivo: str
    titulo: str
    icone: str
    perfis: frozenset[str]
    padrao: bool = False


def _p(*perfis: str) -> frozenset[str]:
    return frozenset(perfis)


MENU: dict[str, list[Pagina]] = {
    "": [
        Pagina("views/inicio.py", "Início", ":material/home:", TODOS, padrao=True),
    ],
    "Operacional": [
        Pagina("views/operacional/ordens_servico.py", "Ordens de serviço", ":material/build:",
               _p(ADMIN, ATENDENTE, TECNICO)),
    ],
    "Vendas": [
        Pagina("views/vendas/vendas.py", "Vendas", ":material/point_of_sale:",
               _p(ADMIN, ATENDENTE)),
    ],
    "Compras": [
        Pagina("views/compras/compras.py", "Compras", ":material/shopping_cart:",
               _p(ADMIN, FINANCEIRO)),
    ],
    "Estoque": [
        Pagina("views/estoque/saldos.py", "Saldos", ":material/inventory_2:", TODOS),
        Pagina("views/estoque/movimentacoes.py", "Movimentações", ":material/swap_vert:",
               _p(ADMIN, FINANCEIRO, TECNICO)),
        Pagina("views/estoque/inventario.py", "Ajuste de inventário", ":material/fact_check:",
               _p(ADMIN)),
    ],
    "Financeiro": [
        Pagina("views/financeiro/contas_receber.py", "Contas a receber", ":material/call_received:",
               _p(ADMIN, FINANCEIRO)),
        Pagina("views/financeiro/contas_pagar.py", "Contas a pagar", ":material/call_made:",
               _p(ADMIN, FINANCEIRO)),
        Pagina("views/financeiro/fluxo_caixa.py", "Fluxo de caixa", ":material/account_balance:",
               _p(ADMIN, FINANCEIRO)),
    ],
    "Cadastros": [
        Pagina("views/cadastros/clientes.py", "Clientes", ":material/person:",
               _p(ADMIN, ATENDENTE)),
        Pagina("views/cadastros/aparelhos.py", "Aparelhos", ":material/smartphone:",
               _p(ADMIN, ATENDENTE, TECNICO)),
        Pagina("views/cadastros/fornecedores.py", "Fornecedores", ":material/local_shipping:",
               _p(ADMIN, FINANCEIRO)),
        Pagina("views/cadastros/produtos.py", "Produtos", ":material/category:",
               _p(ADMIN, FINANCEIRO)),
        Pagina("views/cadastros/servicos.py", "Serviços", ":material/handyman:", _p(ADMIN)),
        Pagina("views/cadastros/tabelas_auxiliares.py", "Tabelas auxiliares", ":material/list:",
               _p(ADMIN)),
    ],
    "Administração": [
        Pagina("views/admin/usuarios.py", "Usuários", ":material/group:", _p(ADMIN)),
        Pagina("views/admin/parametros.py", "Parâmetros", ":material/tune:", _p(ADMIN)),
        Pagina("views/admin/log_operacoes.py", "Log de operações", ":material/history:",
               _p(ADMIN)),
    ],
}


def paginas_do_perfil(perfil: str) -> dict[str, list[st.Page]]:
    menu: dict[str, list[st.Page]] = {}
    for secao, paginas in MENU.items():
        permitidas = [
            st.Page(p.arquivo, title=p.titulo, icon=p.icone, default=p.padrao)
            for p in paginas if perfil in p.perfis
        ]
        if permitidas:
            menu[secao] = permitidas
    return menu
