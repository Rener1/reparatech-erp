"""Comprovantes em HTML (abrem no navegador e podem ser impressos ou salvos em PDF)."""
from __future__ import annotations

from html import escape

from erp.tempo import FUSO
from erp.validacao import formatar_documento, formatar_telefone

EMPRESA = "ReparaTech Assistência Técnica"

_ESTILO = """
<style>
 body { font-family: Arial, sans-serif; max-width: 720px; margin: 24px auto; color: #222; }
 h1 { font-size: 20px; margin: 0; } h2 { font-size: 15px; margin: 18px 0 6px; }
 .topo { display: flex; justify-content: space-between; border-bottom: 2px solid #222;
         padding-bottom: 8px; }
 table { width: 100%; border-collapse: collapse; font-size: 13px; }
 th, td { border-bottom: 1px solid #ddd; padding: 5px; text-align: left; }
 td.n, th.n { text-align: right; }
 .total { font-size: 15px; font-weight: bold; text-align: right; margin-top: 8px; }
 .rodape { margin-top: 32px; font-size: 12px; color: #555; }
 .assinatura { margin-top: 48px; border-top: 1px solid #222; width: 280px; padding-top: 4px;
               font-size: 12px; }
 @media print { body { margin: 0; } }
</style>
"""


def _moeda(valor) -> str:
    return f"R$ {float(valor or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _data(valor, com_hora: bool = True) -> str:
    if valor is None:
        return "—"
    if hasattr(valor, "astimezone"):
        valor = valor.astimezone(FUSO)
        return valor.strftime("%d/%m/%Y %H:%M" if com_hora else "%d/%m/%Y")
    return valor.strftime("%d/%m/%Y")


def _documento(titulo: str, numero: str, data, corpo: str) -> str:
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<title>{escape(titulo)} {escape(numero)}</title>{_ESTILO}</head><body>
<div class="topo"><div><h1>{EMPRESA}</h1><div>{escape(titulo)}</div></div>
<div style="text-align:right"><b>{escape(numero)}</b><br>{_data(data)}</div></div>
{corpo}
<div class="rodape">Documento gerado pelo ReparaTech ERP.</div></body></html>"""


def _tabela(cabecalho: list[str], linhas: list[list[str]], numericas: set[int]) -> str:
    th = "".join(f'<th class="{"n" if i in numericas else ""}">{escape(c)}</th>'
                 for i, c in enumerate(cabecalho))
    trs = "".join("<tr>" + "".join(f'<td class="{"n" if i in numericas else ""}">{escape(str(c))}</td>'
                                   for i, c in enumerate(l)) + "</tr>" for l in linhas)
    return f"<table><tr>{th}</tr>{trs}</table>"


def venda(v: dict, itens: list[dict], titulos: list[dict]) -> str:
    cliente = escape(v["cliente_nome"])
    if v.get("cpf_cnpj"):
        cliente += f" — {formatar_documento(v['cpf_cnpj'])}"
    corpo = f"<h2>Cliente</h2><div>{cliente}</div><h2>Itens</h2>"
    corpo += _tabela(["Produto", "Qtd.", "Preço unit.", "Total"],
                     [[f"{i['sku']} — {i['produto']}", i["quantidade"], _moeda(i["preco_unitario"]),
                       _moeda(i["valor_total"])] for i in itens], {1, 2, 3})
    corpo += f"""<div class="total">Subtotal: {_moeda(v['subtotal'])}<br>
        Desconto: {_moeda(v['desconto'])}<br>Total: {_moeda(v['total'])}</div>
        <h2>Pagamento</h2><div>{escape(v.get('forma_pagamento') or '—')}
        {f"em {v['parcelas']}x" if v.get('parcelas', 1) > 1 else ''}</div>"""
    if titulos and len(titulos) > 1:
        corpo += _tabela(["Parcela", "Vencimento", "Valor"],
                         [[t["parcela"], _data(t["data_vencimento"], False), _moeda(t["valor"])]
                          for t in titulos], {2})
    corpo += f"<div class='rodape'>Atendido por {escape(v['vendedor'])}.</div>"
    return _documento("Comprovante de venda", f"Venda nº {v['id']}", v.get("data_venda"), corpo)


def ordem_servico(os_: dict, servicos: list[dict], pecas: list[dict], titulos: list[dict],
                  entrega: bool) -> str:
    corpo = f"""<h2>Cliente</h2><div>{escape(os_['cliente'])}
        {(' — ' + formatar_documento(os_['cpf_cnpj'])) if os_.get('cpf_cnpj') else ''}
        · Tel.: {formatar_telefone(os_.get('telefone'))}</div>
        <h2>Aparelho</h2><div>{escape(os_['aparelho'])}
        {(' · IMEI/série: ' + escape(os_['imei_serie'])) if os_.get('imei_serie') else ''}
        {(' · Cor: ' + escape(os_['cor'])) if os_.get('cor') else ''}</div>
        <h2>Defeito relatado</h2><div>{escape(os_['defeito_relatado'])}</div>
        <h2>Estado na entrada</h2><div>{escape(os_.get('estado_aparelho') or '—')}</div>
        <h2>Acessórios deixados</h2><div>{escape(os_.get('acessorios_deixados') or 'Nenhum')}</div>"""
    if os_.get("em_garantia"):
        corpo += f"<h2>Garantia</h2><div>Atendimento em garantia da OS nº {os_['os_origem_id']}.</div>"
    if entrega:
        if os_.get("defeito_constatado"):
            corpo += f"<h2>Diagnóstico</h2><div>{escape(os_['defeito_constatado'])}</div>"
        if os_.get("laudo_tecnico"):
            corpo += f"<h2>Laudo técnico</h2><div>{escape(os_['laudo_tecnico'])}</div>"
        if servicos or pecas:
            corpo += "<h2>Serviços e peças</h2>" + _tabela(
                ["Descrição", "Qtd.", "Preço unit.", "Total"],
                [[s["servico"], s["quantidade"], _moeda(s["preco_unitario"]), _moeda(s["valor_total"])]
                 for s in servicos] +
                [[f"Peça: {p['produto']}", p["quantidade"], _moeda(p["preco_unitario"]),
                  _moeda(p["valor_total"])] for p in pecas], {1, 2, 3})
            corpo += f"""<div class="total">Desconto: {_moeda(os_['desconto'])}<br>
                Total: {_moeda(os_['valor_total'])}</div>"""
        if os_["status"] == "DEVOLVIDA":
            corpo += (f"<h2>Orçamento não aprovado</h2><div>Taxa de diagnóstico: "
                      f"{_moeda(os_['taxa_diagnostico'])}</div>")
        if os_.get("garantia_ate"):
            corpo += (f"<h2>Garantia</h2><div>Serviço garantido até "
                      f"<b>{_data(os_['garantia_ate'], False)}</b>, para o mesmo defeito "
                      "(CDC, art. 26, II).</div>")
        if titulos:
            corpo += f"<h2>Pagamento</h2><div>{escape(os_.get('forma_pagamento') or '')}</div>"
            corpo += _tabela(["Parcela", "Vencimento", "Valor", "Situação"],
                             [[t["parcela"], _data(t["data_vencimento"], False), _moeda(t["valor"]),
                               t["status"].capitalize()] for t in titulos], {2})
        corpo += "<div class='assinatura'>Recebi o aparelho nas condições acima</div>"
    else:
        if os_.get("previsao_entrega"):
            corpo += f"<h2>Previsão</h2><div>{_data(os_['previsao_entrega'], False)}</div>"
        corpo += ("<div class='rodape'>Apresente este comprovante para retirar o aparelho. "
                  "O orçamento será informado antes de qualquer reparo.</div>"
                  "<div class='assinatura'>Assinatura do cliente</div>")
    titulo = "Comprovante de entrega" if entrega else "Comprovante de entrada"
    data = os_.get("data_entrega") if entrega else os_["data_abertura"]
    return _documento(titulo, f"OS nº {os_['id']}", data, corpo)
