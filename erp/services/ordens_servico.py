"""Operacional — Ordem de Serviço (atividade principal da assistência).

Fluxo (RN03, transições permitidas em TRANSICOES):

  ABERTA → EM_DIAGNOSTICO → AGUARDANDO_APROVACAO ─┬→ APROVADA → EM_EXECUCAO → PRONTA → ENTREGUE
                                ↑_____revisão_____│
                                                  └→ REPROVADA → DEVOLVIDA
  (CANCELADA a partir das etapas anteriores à conclusão)

Integrações:
  * Cadastros: cliente, aparelho, catálogo de serviços, produtos (peças).
  * Estoque: as peças do orçamento saem do estoque ao iniciar a execução
    (RN01); voltam por estorno se a OS for cancelada.
  * Financeiro: conta a receber na entrega (serviços + peças) ou da taxa de
    diagnóstico na devolução de OS reprovada (RN04).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.engine import Connection

from erp import validacao as v
from erp.db import transacao
from erp.excecoes import RegraNegocioError
from erp.perfis import ADMIN, ATENDENTE, TECNICO, exigir_perfil
from erp.repositories import auditoria, base, ordens_servico as repo
from erp.services import estoque, financeiro, parametros
from erp.services.comercial import validar_desconto
from erp.tempo import momento_operacao

STATUS = {
    "ABERTA": "Aberta",
    "EM_DIAGNOSTICO": "Em diagnóstico",
    "AGUARDANDO_APROVACAO": "Aguardando aprovação",
    "APROVADA": "Aprovada",
    "EM_EXECUCAO": "Em execução",
    "PRONTA": "Pronta para retirada",
    "ENTREGUE": "Entregue",
    "REPROVADA": "Reprovada",
    "DEVOLVIDA": "Devolvida",
    "CANCELADA": "Cancelada",
}
EM_ANDAMENTO = ["ABERTA", "EM_DIAGNOSTICO", "AGUARDANDO_APROVACAO", "APROVADA", "EM_EXECUCAO",
                "PRONTA", "REPROVADA"]

TRANSICOES = {
    "ABERTA": {"EM_DIAGNOSTICO", "CANCELADA"},
    "EM_DIAGNOSTICO": {"AGUARDANDO_APROVACAO", "CANCELADA"},
    "AGUARDANDO_APROVACAO": {"APROVADA", "REPROVADA", "EM_DIAGNOSTICO", "CANCELADA"},
    "APROVADA": {"EM_EXECUCAO", "CANCELADA"},
    "EM_EXECUCAO": {"PRONTA", "CANCELADA"},
    "PRONTA": {"ENTREGUE"},
    "REPROVADA": {"DEVOLVIDA"},
    "ENTREGUE": set(),
    "DEVOLVIDA": set(),
    "CANCELADA": set(),
}

RECEPCAO = (ADMIN, ATENDENTE)        # abre, registra decisão do cliente, entrega, cancela
BANCADA = (ADMIN, TECNICO)           # diagnostica, orça, executa


# ---------------------------------------------------------------------
# Núcleo: transição de status com histórico
# ---------------------------------------------------------------------

def _carregar(conn: Connection, os_id: int) -> dict:
    os_ = repo.bloquear(conn, os_id)
    if os_ is None:
        raise RegraNegocioError("Ordem de serviço não encontrada.")
    return os_


def _transicionar(conn: Connection, os_: dict, novo: str, usuario_id: int, momento: datetime,
                  observacao: str | None = None, campos: dict | None = None) -> None:
    atual = os_["status"]
    if novo not in TRANSICOES[atual]:
        raise RegraNegocioError(
            f"Não é possível passar de '{STATUS[atual]}' para '{STATUS[novo]}' (RN03).")
    ultimo = repo.ultimo_evento(conn, os_["id"])
    if ultimo and momento < ultimo:
        raise RegraNegocioError("A data informada é anterior à última etapa da OS.")
    base.atualizar(conn, "ordem_servico", os_["id"], {"status": novo, **(campos or {})})
    repo.inserir_historico(conn, os_["id"], atual, novo, observacao, momento, usuario_id)
    auditoria.registrar(conn, usuario_id, "STATUS", "ordem_servico", os_["id"],
                        {"de": atual, "para": novo, **({"obs": observacao} if observacao else {})})


# ---------------------------------------------------------------------
# Recepção
# ---------------------------------------------------------------------

def abrir(executor: dict, cliente_id: int, aparelho_id: int, defeito_relatado: str,
          estado_aparelho: str | None = None, acessorios_deixados: str | None = None,
          previsao_entrega: date | None = None, os_origem_id: int | None = None,
          momento: datetime | None = None) -> int:
    exigir_perfil(executor, *RECEPCAO)
    momento = momento_operacao(momento)
    defeito = v.texto(defeito_relatado, "o defeito relatado", obrigatorio=True, max_len=2000)
    with transacao() as conn:
        cliente = base.buscar(conn, "cliente", cliente_id or 0)
        if cliente is None or not cliente["ativo"]:
            raise RegraNegocioError("Selecione um cliente ativo.")
        aparelho = base.buscar(conn, "aparelho", aparelho_id or 0)
        if aparelho is None or not aparelho["ativo"] or aparelho["cliente_id"] != cliente["id"]:
            raise RegraNegocioError("Selecione um aparelho ativo deste cliente.")
        if previsao_entrega and previsao_entrega < momento.date():
            raise RegraNegocioError("A previsão de entrega não pode ser anterior à abertura.")
        em_garantia = False
        if os_origem_id:
            origem = base.buscar(conn, "ordem_servico", os_origem_id)
            if origem is None or origem["status"] != "ENTREGUE":
                raise RegraNegocioError("A OS de origem precisa ter sido entregue.")
            if origem["aparelho_id"] != aparelho["id"]:
                raise RegraNegocioError("A garantia vale apenas para o mesmo aparelho.")
            if origem["garantia_ate"] is None or momento.date() > origem["garantia_ate"]:
                raise RegraNegocioError(
                    f"Garantia expirada em {origem['garantia_ate']:%d/%m/%Y} (RN05).")
            em_garantia = True
        os_id = repo.inserir(conn, {
            "cliente_id": cliente["id"], "aparelho_id": aparelho["id"],
            "defeito_relatado": defeito,
            "estado_aparelho": v.texto(estado_aparelho, "o estado do aparelho", max_len=1000),
            "acessorios_deixados": v.texto(acessorios_deixados, "os acessórios", max_len=500),
            "previsao_entrega": previsao_entrega, "os_origem_id": os_origem_id or None,
            "em_garantia": em_garantia, "data_abertura": momento, "criado_por": executor["id"]})
        repo.inserir_historico(conn, os_id, None, "ABERTA",
                               f"Garantia da OS #{os_origem_id}" if em_garantia else None,
                               momento, executor["id"])
        auditoria.registrar(conn, executor["id"], "CRIAR", "ordem_servico", os_id,
                            {"cliente": cliente["nome"], "garantia": em_garantia})
    return os_id


# ---------------------------------------------------------------------
# Bancada
# ---------------------------------------------------------------------

def iniciar_diagnostico(executor: dict, os_id: int, tecnico_id: int | None = None,
                        momento: datetime | None = None) -> None:
    exigir_perfil(executor, *BANCADA)
    momento = momento_operacao(momento)
    tecnico_id = tecnico_id or executor["id"]
    tecnico = base.buscar(None, "usuario", tecnico_id)
    if tecnico is None or not tecnico["ativo"] or tecnico["perfil"] not in (TECNICO, ADMIN):
        raise RegraNegocioError("Selecione um técnico ativo.")
    with transacao() as conn:
        os_ = _carregar(conn, os_id)
        _transicionar(conn, os_, "EM_DIAGNOSTICO", executor["id"], momento,
                      f"Técnico: {tecnico['nome']}", {"tecnico_id": tecnico["id"]})


def registrar_orcamento(executor: dict, os_id: int, defeito_constatado: str,
                        servicos: list[dict], pecas: list[dict], desconto=0,
                        laudo_tecnico: str | None = None, momento: datetime | None = None) -> Decimal:
    """Diagnóstico + orçamento → aguardando aprovação do cliente. Retorna o total."""
    exigir_perfil(executor, *BANCADA)
    momento = momento_operacao(momento)
    defeito = v.texto(defeito_constatado, "o defeito constatado", obrigatorio=True,
                      max_len=2000)
    with transacao() as conn:
        os_ = _carregar(conn, os_id)
        if os_["status"] != "EM_DIAGNOSTICO":
            raise RegraNegocioError("O orçamento é feito durante o diagnóstico.")
        garantia = os_["em_garantia"]
        itens_servico, itens_peca, vistos = [], [], set()
        for s in servicos or []:
            if not s.get("servico_id"):
                continue
            servico = base.buscar(conn, "servico", s["servico_id"])
            if servico is None or not servico["ativo"] or ("S", servico["id"]) in vistos:
                raise RegraNegocioError("Serviço inválido, inativo ou repetido.")
            vistos.add(("S", servico["id"]))
            qtd = v.inteiro(s.get("quantidade", 1), "a quantidade do serviço", minimo=1, maximo=20)
            # RN06: em garantia não se cobra mão de obra
            itens_servico.append((servico["id"], qtd, Decimal("0") if garantia else servico["preco"]))
        for p in pecas or []:
            if not p.get("produto_id"):
                continue
            produto = base.buscar(conn, "produto", p["produto_id"])
            if produto is None or not produto["ativo"] or ("P", produto["id"]) in vistos:
                raise RegraNegocioError("Peça inválida, inativa ou repetida.")
            vistos.add(("P", produto["id"]))
            qtd = v.inteiro(p.get("quantidade", 1), f"a quantidade de {produto['sku']}",
                            minimo=1, maximo=100)
            # Em garantia a peça vira custo da empresa
            itens_peca.append((produto["id"], qtd,
                               Decimal("0") if garantia else produto["preco_venda"]))
        if not itens_servico and not itens_peca:
            raise RegraNegocioError("Inclua pelo menos um serviço ou peça no orçamento.")
        valor_servicos = sum((q * p for _, q, p in itens_servico), Decimal("0"))
        valor_pecas = sum((q * p for _, q, p in itens_peca), Decimal("0"))
        desconto = validar_desconto(executor, valor_servicos + valor_pecas, desconto)

        repo.apagar_itens_orcamento(conn, os_id)
        for servico_id, qtd, preco in itens_servico:
            repo.inserir_servico(conn, os_id, servico_id, qtd, preco, momento, executor["id"])
        for produto_id, qtd, preco in itens_peca:
            repo.inserir_peca(conn, os_id, produto_id, qtd, preco, momento, executor["id"])
        total = valor_servicos + valor_pecas - desconto
        _transicionar(conn, os_, "AGUARDANDO_APROVACAO", executor["id"], momento,
                      f"Orçamento: R$ {total:.2f}", {
                          "defeito_constatado": defeito,
                          "laudo_tecnico": v.texto(laudo_tecnico, "o laudo", max_len=4000),
                          "valor_servicos": valor_servicos, "valor_pecas": valor_pecas,
                          "desconto": desconto})
        return total


def revisar_orcamento(executor: dict, os_id: int, motivo: str,
                      momento: datetime | None = None) -> None:
    exigir_perfil(executor, ADMIN, ATENDENTE, TECNICO)
    motivo = v.texto(motivo, "o motivo da revisão", obrigatorio=True, max_len=500)
    momento = momento_operacao(momento)
    with transacao() as conn:
        _transicionar(conn, _carregar(conn, os_id), "EM_DIAGNOSTICO", executor["id"], momento,
                      f"Revisão do orçamento: {motivo}")


def registrar_decisao(executor: dict, os_id: int, aprovado: bool, observacao: str | None = None,
                      momento: datetime | None = None) -> None:
    """Decisão do cliente sobre o orçamento (RN02). Reprovação gera taxa de diagnóstico (RN04)."""
    exigir_perfil(executor, *RECEPCAO)
    momento = momento_operacao(momento)
    obs = v.texto(observacao, "a observação", max_len=500)
    with transacao() as conn:
        os_ = _carregar(conn, os_id)
        if aprovado:
            _transicionar(conn, os_, "APROVADA", executor["id"], momento,
                          obs or "Orçamento aprovado pelo cliente", {"data_aprovacao": momento})
        else:
            taxa = Decimal("0") if os_["em_garantia"] else parametros.taxa_diagnostico()
            _transicionar(conn, os_, "REPROVADA", executor["id"], momento,
                          obs or "Orçamento reprovado pelo cliente", {"taxa_diagnostico": taxa})


def iniciar_execucao(executor: dict, os_id: int, momento: datetime | None = None) -> None:
    """As peças do orçamento saem do estoque (RN01): sem peça, não há conserto."""
    exigir_perfil(executor, *BANCADA)
    momento = momento_operacao(momento)
    with transacao() as conn:
        os_ = _carregar(conn, os_id)
        if os_["status"] != "APROVADA":
            raise RegraNegocioError("Só OS aprovadas podem entrar em execução (RN02).")
        for peca in repo.pecas(os_id, conn):
            if not peca["aplicada"]:
                custo = estoque.saida(conn, executor["id"], peca["produto_id"],
                                      peca["quantidade"], "SAIDA_OS", momento, os_id=os_id)
                repo.marcar_peca_aplicada(conn, peca["id"], custo, momento, executor["id"])
        _transicionar(conn, os_, "EM_EXECUCAO", executor["id"], momento)


def concluir(executor: dict, os_id: int, laudo_final: str | None = None,
             momento: datetime | None = None) -> None:
    exigir_perfil(executor, *BANCADA)
    momento = momento_operacao(momento)
    with transacao() as conn:
        os_ = _carregar(conn, os_id)
        campos = {"data_conclusao": momento}
        laudo = v.texto(laudo_final, "o laudo", max_len=4000)
        if laudo:
            campos["laudo_tecnico"] = laudo
        _transicionar(conn, os_, "PRONTA", executor["id"], momento, "Reparo concluído e testado",
                      campos)


# ---------------------------------------------------------------------
# Saída do aparelho
# ---------------------------------------------------------------------

def entregar(executor: dict, os_id: int, forma_pagamento_id: int | None = None, parcelas=1,
             momento: datetime | None = None) -> None:
    """Entrega ao cliente: gera a conta a receber e inicia a garantia (RN05)."""
    exigir_perfil(executor, *RECEPCAO)
    momento = momento_operacao(momento)
    with transacao() as conn:
        os_ = _carregar(conn, os_id)
        campos = {"data_entrega": momento,
                  "garantia_ate": momento.date() + timedelta(days=parametros.garantia_dias())}
        if os_["valor_total"] > 0:
            forma, parcelas = financeiro.validar_pagamento(forma_pagamento_id, parcelas)
            campos.update(forma_pagamento_id=forma["id"], parcelas=parcelas)
        _transicionar(conn, os_, "ENTREGUE", executor["id"], momento,
                      f"Garantia até {campos['garantia_ate']:%d/%m/%Y}", campos)
        if os_["valor_total"] > 0:
            financeiro.gerar_receber(conn, executor["id"], descricao=f"OS #{os_id}",
                                     categoria_codigo="RECEITA_SERVICO",
                                     valor=os_["valor_total"], forma=forma, parcelas=parcelas,
                                     momento=momento, cliente_id=os_["cliente_id"], os_id=os_id)


def devolver(executor: dict, os_id: int, forma_pagamento_id: int | None = None,
             momento: datetime | None = None) -> None:
    """Devolução de aparelho com orçamento reprovado; cobra a taxa de diagnóstico (RN04)."""
    exigir_perfil(executor, *RECEPCAO)
    momento = momento_operacao(momento)
    with transacao() as conn:
        os_ = _carregar(conn, os_id)
        taxa = os_["taxa_diagnostico"]
        campos = {"data_entrega": momento}
        if taxa > 0:
            forma, _ = financeiro.validar_pagamento(forma_pagamento_id, 1)
            campos.update(forma_pagamento_id=forma["id"], parcelas=1)
        _transicionar(conn, os_, "DEVOLVIDA", executor["id"], momento,
                      f"Taxa de diagnóstico: R$ {taxa:.2f}", campos)
        if taxa > 0:
            financeiro.gerar_receber(conn, executor["id"],
                                     descricao=f"Taxa de diagnóstico — OS #{os_id}",
                                     categoria_codigo="TAXA_DIAGNOSTICO", valor=taxa, forma=forma,
                                     parcelas=1, momento=momento, cliente_id=os_["cliente_id"],
                                     os_id=os_id)


def cancelar(executor: dict, os_id: int, motivo: str, momento: datetime | None = None) -> None:
    """Cancela antes da conclusão; peças já aplicadas voltam ao estoque (RN09)."""
    exigir_perfil(executor, *RECEPCAO)
    motivo = v.texto(motivo, "o motivo", obrigatorio=True, max_len=500)
    momento = momento_operacao(momento)
    with transacao() as conn:
        os_ = _carregar(conn, os_id)
        for peca in repo.pecas(os_id, conn):
            if peca["aplicada"]:
                estoque.estorno(conn, executor["id"], peca["produto_id"], peca["quantidade"],
                                "ESTORNO_OS", momento, peca["custo_unitario"], os_id=os_id,
                                observacao=motivo)
        _transicionar(conn, os_, "CANCELADA", executor["id"], momento, motivo)


def os_garantia_disponivel(os_: dict, referencia: date) -> bool:
    return (os_["status"] == "ENTREGUE" and os_["garantia_ate"] is not None
            and referencia <= os_["garantia_ate"])
