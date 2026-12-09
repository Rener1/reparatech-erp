"""Simula meses de operação da ReparaTech usando as REGRAS DO PRÓPRIO SISTEMA.

Nada é inserido direto no banco: o script chama os mesmos services que as
telas usam (abrir OS, orçar, vender, receber compra, dar baixa...), com datas
retroativas. Todas as regras de negócio, integrações e a auditoria valem.

Objetivo: gerar volume de dados para análise temporal (2ª VA).
⚠️ Confirme com o professor se dados gerados desta forma são aceitos.

Uso (na raiz do projeto, com o banco já criado por init_db.py):
    python scripts/simular_operacao.py              # 6 meses até ontem
    python scripts/simular_operacao.py --meses 4 --semente 7
"""
from __future__ import annotations

import argparse
import heapq
import logging
import os
import random
import sys
import tomllib
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
logging.getLogger("streamlit").setLevel(logging.ERROR)

if not os.environ.get("DATABASE_URL"):
    secrets = RAIZ / ".streamlit" / "secrets.toml"
    if not secrets.exists():
        sys.exit("Defina DATABASE_URL ou crie .streamlit/secrets.toml.")
    os.environ["DATABASE_URL"] = tomllib.loads(secrets.read_text())["database"]["url"]

from erp.db import consultar, consultar_um  # noqa: E402
from erp.excecoes import RegraNegocioError  # noqa: E402
from erp.repositories import auxiliares, usuarios as usuarios_repo  # noqa: E402
from erp.services import (aparelhos, clientes, compras, financeiro, fornecedores,  # noqa: E402
                          ordens_servico as os_service, produtos, usuarios, vendas)
from erp.tempo import FUSO, hoje  # noqa: E402

# ---------------------------------------------------------------------
# Dados de referência da simulação
# ---------------------------------------------------------------------
NOMES = ["Ana", "Bruno", "Carla", "Daniel", "Eduarda", "Felipe", "Gabriela", "Henrique", "Isabela",
         "João", "Karina", "Lucas", "Mariana", "Nicolas", "Olívia", "Pedro", "Rafaela", "Samuel",
         "Tatiane", "Vinícius", "Larissa", "Mateus", "Beatriz", "Gustavo", "Letícia", "Rodrigo",
         "Camila", "Thiago", "Juliana", "Diego", "Patrícia", "André", "Fernanda", "Ricardo"]
SOBRENOMES = ["Silva", "Santos", "Oliveira", "Souza", "Lima", "Pereira", "Ferreira", "Costa",
              "Rodrigues", "Almeida", "Nascimento", "Araújo", "Melo", "Barbosa", "Cavalcanti",
              "Gomes", "Ribeiro", "Martins", "Rocha", "Monteiro"]
CIDADES = ["Garanhuns", "Garanhuns", "Garanhuns", "Caetés", "Saloá", "São João", "Lajedo",
           "Canhotinho", "Jupi", "Paranatama"]
CORES = ["Preto", "Branco", "Azul", "Grafite", "Verde", "Rosa", "Prata", None]

# modelo → (preço tela, preço bateria, preço conector) para as peças específicas
MODELOS_PECAS = {
    ("Samsung", "Galaxy A15"): (280, 140, 90),
    ("Samsung", "Galaxy A54"): (520, 170, 110),
    ("Samsung", "Galaxy S23"): (1150, 260, 160),
    ("Apple", "iPhone 11"): (480, 220, 150),
    ("Apple", "iPhone 13"): (890, 290, 180),
    ("Motorola", "Moto G54"): (300, 150, 90),
    ("Motorola", "Moto G84"): (380, 160, 95),
    ("Xiaomi", "Redmi Note 13"): (330, 150, 90),
    ("Xiaomi", "Poco X6"): (420, 170, 100),
}
# popularidade dos modelos nas OS (peso)
PESO_MODELO = [9, 5, 2, 6, 4, 8, 5, 7, 3]

ACESSORIOS = [  # sku, nome, categoria, preço, custo, mínimo, demanda relativa
    ("PEL-VID", "Película de vidro 3D", "Películas", 30, 6, 30, 10),
    ("PEL-HID", "Película hidrogel", "Películas", 45, 12, 15, 4),
    ("CAP-SIL", "Capa de silicone", "Capas", 35, 9, 25, 8),
    ("CAP-ANT", "Capa antichoque", "Capas", 55, 16, 15, 5),
    ("CAR-20W", "Carregador turbo 20W", "Carregadores e cabos", 79, 32, 8, 4),
    ("CAB-USBC", "Cabo USB-C 1m", "Carregadores e cabos", 29, 8, 20, 7),
    ("CAB-LIGHT", "Cabo Lightning 1m", "Carregadores e cabos", 39, 12, 12, 4),
    ("FON-BT", "Fone Bluetooth TWS", "Fones de ouvido", 119, 55, 6, 2),
    ("FON-P2", "Fone com fio P2", "Fones de ouvido", 25, 7, 12, 3),
]
FORNECEDORES = [
    ("Distribuidora Agreste Peças LTDA", "Agreste Peças", "Caruaru", 2),
    ("Mega Cell Atacado de Acessórios LTDA", "MegaCell", "Recife", 4),
    ("Componentes Brasil Importação LTDA", "CompBrasil", "São Paulo", 7),
]
# defeito → (serviço, peça: 'tela'/'bateria'/'conector'/None, peso, prob. aprovação)
DEFEITOS = [
    ("Tela quebrada após queda", "Troca de tela", "tela", 34, 0.88),
    ("Bateria descarregando muito rápido", "Troca de bateria", "bateria", 22, 0.90),
    ("Não carrega / carregamento intermitente", "Troca de conector de carga", "conector", 16, 0.92),
    ("Caiu na água e não liga", "Limpeza por oxidação", None, 8, 0.70),
    ("Não liga", "Reparo de placa", None, 7, 0.55),
    ("Aparelho lento e travando", "Formatação e reinstalação", None, 8, 0.85),
    ("Câmera embaçada / não foca", "Troca de câmera", None, 5, 0.65),
]
DESPESAS_FIXAS = [("Aluguel da loja", "Aluguel", 1800, 5), ("Energia e internet", "Energia e internet",
                  420, 10), ("Salários e pró-labore", "Salários e pró-labore", 6200, 5),
                  ("Simples Nacional", "Impostos", 0, 20)]  # imposto = 6% do faturamento


def cpf_aleatorio(rng: random.Random) -> str:
    base = [rng.randint(0, 9) for _ in range(9)]
    for pesos in (range(10, 1, -1), range(11, 1, -1)):
        resto = sum(d * p for d, p in zip(base, pesos)) % 11
        base.append(0 if resto < 2 else 11 - resto)
    return "".join(map(str, base))


def cnpj_aleatorio(rng: random.Random) -> str:
    base = [rng.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    for p in (pesos, [6] + pesos):
        resto = sum(d * q for d, q in zip(base, p)) % 11
        base.append(0 if resto < 2 else 11 - resto)
    return "".join(map(str, base))


def imei_aleatorio(rng: random.Random) -> str:
    digitos = [rng.randint(0, 9) for _ in range(14)]
    soma = 0
    for i, d in enumerate(digitos):
        if i % 2 == 1:
            d *= 2
            d = d - 9 if d > 9 else d
        soma += d
    return "".join(map(str, digitos)) + str((10 - soma % 10) % 10)


@dataclass
class OSAndamento:
    id: int
    proxima: datetime
    etapa: str
    tecnico: dict
    aprovacao: float
    em_garantia: bool = False
    tentativas_peca: int = 0


@dataclass
class Simulador:
    rng: random.Random
    semente: int = 0
    usuarios: dict = field(default_factory=dict)
    formas: dict = field(default_factory=dict)
    andamento: list[OSAndamento] = field(default_factory=list)
    compras_pendentes: list[tuple[datetime, int]] = field(default_factory=list)
    pecas: dict = field(default_factory=dict)     # (modelo_id, tipo) -> produto_id
    servicos: dict = field(default_factory=dict)  # nome -> id
    aparelhos_por_cliente: dict = field(default_factory=dict)
    clientes: list = field(default_factory=list)
    fornecedores: list = field(default_factory=list)
    retornos: list[tuple[date, int, int, int]] = field(default_factory=list)  # data, cliente, aparelho, os
    contagem: dict = field(default_factory=lambda: {"os": 0, "vendas": 0, "compras": 0,
                                                    "recusas": 0, "garantias": 0})

    # ---------------- preparação (cadastros via services) ----------------
    def preparar(self) -> None:
        adm = consultar_um("SELECT * FROM usuario WHERE perfil = 'ADMIN' AND ativo ORDER BY id LIMIT 1")
        if adm is None:
            adm = usuarios_repo.buscar_por_email("gerente@example.com") or usuarios.autenticar(
                "gerente@example.com", "Gerente da Loja", ["gerente@example.com"])
        self.usuarios["admin"] = adm
        for chave, email, nome, perfil in [
                ("atendente", "carla.atendimento@example.com", "Carla Atendimento", "ATENDENTE"),
                ("tec_rapido", "bruno.tecnico@example.com", "Bruno (técnico)", "TECNICO"),
                ("tec_cuidadoso", "ana.tecnica@example.com", "Ana (técnica)", "TECNICO"),
                ("financeiro", "diego.financeiro@example.com", "Diego Financeiro", "FINANCEIRO")]:
            u = usuarios_repo.buscar_por_email(email)
            if u is None:
                usuarios.criar(adm, email, nome, perfil)
                u = usuarios_repo.buscar_por_email(email)
            self.usuarios[chave] = u
        self.formas = {f["tipo"]: f for f in auxiliares.formas_pagamento(incluir_inativos=False)}
        self.servicos = {s["nome"]: s["id"] for s in consultar("SELECT id, nome FROM servico")}
        fin = self.usuarios["financeiro"]

        for razao, fantasia, cidade, prazo in FORNECEDORES:
            existente = consultar_um("SELECT id FROM fornecedor WHERE razao_social = :r", {"r": razao})
            fid = existente["id"] if existente else fornecedores.criar(fin, {
                "razao_social": razao, "nome_fantasia": fantasia, "cnpj": cnpj_aleatorio(self.rng),
                "cidade": cidade, "uf": "PE" if cidade != "São Paulo" else "SP",
                "prazo_entrega_dias": prazo})
            self.fornecedores.append((fid, prazo))

        categorias = {c["nome"]: c["id"] for c in auxiliares.categorias_produto()}
        modelos = {(m["marca"], m["nome"]): m["id"] for m in auxiliares.modelos()}
        for (marca, nome), precos in MODELOS_PECAS.items():
            mid = modelos[(marca, nome)]
            for tipo, preco, cat, prefixo, rotulo in zip(
                    ("tela", "bateria", "conector"), precos,
                    ("Telas e displays", "Baterias", "Conectores e flex"),
                    ("TEL", "BAT", "CON"), ("Tela", "Bateria", "Conector de carga")):
                sku = f"{prefixo}-{marca[:3].upper()}-{nome.replace(' ', '').upper()[-8:]}"
                pid = self._produto(fin, sku, f"{rotulo} {marca} {nome}", "PECA",
                                    categorias[cat], preco, 2, mid)
                self.pecas[(mid, tipo)] = pid
        self.acessorios = []
        for sku, nome, cat, preco, _custo, minimo, demanda in ACESSORIOS:
            pid = self._produto(fin, sku, nome, "ACESSORIO", categorias[cat], preco, minimo, None)
            self.acessorios.append((pid, demanda))
        self.modelos_os = [modelos[m] for m in MODELOS_PECAS]
        self.custos = {r["id"]: r for r in consultar("SELECT id, sku, preco_venda FROM produto")}
        self.custo_acessorio = {self._id_sku(sku): Decimal(c) for sku, _, _, _, c, _, _ in ACESSORIOS}

    def _id_sku(self, sku: str) -> int:
        return consultar_um("SELECT id FROM produto WHERE sku = :s", {"s": sku})["id"]

    def _produto(self, executor, sku, nome, tipo, categoria, preco, minimo, modelo) -> int:
        existente = consultar_um("SELECT id FROM produto WHERE sku = :s", {"s": sku})
        if existente:
            return existente["id"]
        return produtos.criar(executor, {"sku": sku, "nome": nome, "tipo": tipo,
                                         "categoria_id": categoria, "preco_venda": preco,
                                         "estoque_minimo": minimo,
                                         "modelo_compativel_id": modelo})

    def custo_compra(self, produto_id: int) -> Decimal:
        if produto_id in self.custo_acessorio:
            base = self.custo_acessorio[produto_id]
        else:  # peças: custo ≈ 45% do preço de venda
            base = Decimal(self.custos[produto_id]["preco_venda"]) * Decimal("0.45")
        return (base * Decimal(str(self.rng.uniform(0.92, 1.08)))).quantize(Decimal("0.01"))

    # ---------------- cadastros que crescem com o tempo ----------------
    def novo_cliente(self, momento: datetime) -> int:
        nome = f"{self.rng.choice(NOMES)} {self.rng.choice(SOBRENOMES)} {self.rng.choice(SOBRENOMES)}"
        while True:
            try:
                cid = clientes.criar(self.usuarios["atendente"], {
                    "tipo_pessoa": "F", "nome": nome,
                    "cpf_cnpj": cpf_aleatorio(self.rng) if self.rng.random() < 0.8 else None,
                    "telefone": f"879{self.rng.randint(10000000, 99999999)}",
                    "cidade": self.rng.choice(CIDADES), "uf": "PE"})
                break
            except RegraNegocioError:
                continue  # CPF repetido: sorteia outro
        self.clientes.append(cid)
        return cid

    def aparelho_do_cliente(self, cliente_id: int) -> int:
        lista = self.aparelhos_por_cliente.setdefault(cliente_id, [])
        if lista and self.rng.random() < 0.85:
            return self.rng.choice(lista)
        modelo = self.rng.choices(self.modelos_os, PESO_MODELO)[0]
        aid = aparelhos.criar(self.usuarios["atendente"], {
            "cliente_id": cliente_id, "modelo_id": modelo,
            "imei_serie": imei_aleatorio(self.rng) if self.rng.random() < 0.7 else None,
            "cor": self.rng.choice(CORES)})
        lista.append(aid)
        return aid

    def escolher_cliente(self, momento: datetime) -> int:
        if not self.clientes or self.rng.random() < 0.55:
            return self.novo_cliente(momento)
        return self.rng.choice(self.clientes)

    # ---------------- reposição de estoque ----------------
    def repor(self, momento: datetime, produtos_urgentes: set[int] | None = None) -> None:
        pendentes = {r["produto_id"] for r in consultar(
            """SELECT DISTINCT i.produto_id FROM compra_item i JOIN compra c ON c.id = i.compra_id
                WHERE c.status = 'PEDIDO'""")}
        baixos = consultar("""SELECT id, estoque_minimo, saldo_atual, tipo FROM produto
                               WHERE ativo AND saldo_atual <= estoque_minimo""")
        itens = []
        for p in baixos:
            if p["id"] in pendentes:
                continue
            alvo = p["estoque_minimo"] * 3 if p["tipo"] == "ACESSORIO" else self.rng.randint(3, 6)
            itens.append({"produto_id": p["id"], "quantidade": max(alvo - p["saldo_atual"], 1),
                          "custo_unitario": self.custo_compra(p["id"])})
        for pid in (produtos_urgentes or set()) - pendentes - {i["produto_id"] for i in itens}:
            itens.append({"produto_id": pid, "quantidade": self.rng.randint(2, 4),
                          "custo_unitario": self.custo_compra(pid)})
        if not itens:
            return
        fornecedor, prazo = self.rng.choice(self.fornecedores)
        forma = self.formas["BOLETO"] if self.rng.random() < 0.7 else self.formas["PIX"]
        parcelas = self.rng.choice([1, 2, 3]) if forma["tipo"] == "BOLETO" else 1
        cid = compras.criar_pedido(self.usuarios["financeiro"], fornecedor, itens, forma["id"],
                                   parcelas, valor_frete=self.rng.choice([0, 15, 25, 40]),
                                   momento=momento)
        chegada = momento + timedelta(days=prazo + self.rng.randint(0, 2), hours=1)
        self.compras_pendentes.append((chegada, cid))
        self.contagem["compras"] += 1

    def compras_que_chegam(self, dia: date) -> list[int]:
        chegando = [cid for chegada, cid in self.compras_pendentes if chegada.date() <= dia]
        self.compras_pendentes = [(c, i) for c, i in self.compras_pendentes if i not in chegando]
        return chegando

    def receber_compra(self, compra_id: int, momento: datetime) -> None:
        compras.receber(self.usuarios["financeiro"], compra_id, f"{self.rng.randint(1000, 99999)}",
                        momento=momento)

    # ---------------- vendas de balcão ----------------
    def venda(self, momento: datetime) -> None:
        n_itens = self.rng.choices([1, 2, 3], [70, 24, 6])[0]
        escolhidos = set()
        while len(escolhidos) < n_itens:
            escolhidos.add(self.rng.choices([a for a, _ in self.acessorios],
                                            [d for _, d in self.acessorios])[0])
        itens = [{"produto_id": p, "quantidade": self.rng.choices([1, 2], [85, 15])[0]}
                 for p in escolhidos]
        tipo = self.rng.choices(["PIX", "DINHEIRO", "CARTAO_DEBITO", "CARTAO_CREDITO"],
                                [40, 18, 17, 25])[0]
        forma = self.formas[tipo]
        parcelas = self.rng.choice([1, 1, 2, 3]) if tipo == "CARTAO_CREDITO" else 1
        cliente = self.escolher_cliente(momento) if tipo == "CARTAO_CREDITO" or \
            self.rng.random() < 0.3 else None
        subtotal = sum(self.custos[i["produto_id"]]["preco_venda"] * i["quantidade"] for i in itens)
        desconto = (subtotal * Decimal("0.05")).quantize(Decimal("0.01")) \
            if self.rng.random() < 0.12 else 0
        try:
            vendas.vender(self.usuarios["atendente"], cliente, itens, forma["id"], parcelas,
                          desconto, momento=momento)
            self.contagem["vendas"] += 1
        except RegraNegocioError:
            self.contagem["recusas"] += 1  # sem estoque: cliente vai embora sem comprar

    # ---------------- ordens de serviço ----------------
    def abrir_os(self, momento: datetime, retorno: tuple | None = None) -> OSAndamento | None:
        atendente = self.usuarios["atendente"]
        if retorno:
            _, cliente, aparelho, origem = retorno
            defeito = "Retorno: mesmo defeito do reparo anterior"
        else:
            cliente = self.escolher_cliente(momento)
            aparelho = self.aparelho_do_cliente(cliente)
            defeito = self.rng.choices(DEFEITOS, [d[3] for d in DEFEITOS])[0][0]
            origem = None
        try:
            oid = os_service.abrir(atendente, cliente, aparelho, defeito,
                                   self.rng.choice([None, "Riscos leves", "Tela trincada",
                                                    "Carcaça amassada"]),
                                   self.rng.choice([None, "Capinha", "Chip", "Carregador"]),
                                   (momento + timedelta(days=self.rng.randint(2, 5))).date(),
                                   origem, momento=momento)
        except RegraNegocioError:
            return None
        tecnico = self.rng.choice([self.usuarios["tec_rapido"], self.usuarios["tec_cuidadoso"]])
        info = next((d for d in DEFEITOS if d[0] == defeito), DEFEITOS[0])
        nova = OSAndamento(oid, momento + timedelta(hours=self.rng.uniform(0.5, 20)),
                           "DIAGNOSTICO", tecnico, info[4], bool(origem))
        self.andamento.append(nova)
        self.contagem["os"] += 1
        self.contagem["garantias"] += bool(origem)
        return nova

    def _orcamento(self, o: OSAndamento) -> tuple[list, list]:
        os_ = consultar_um("""SELECT os.defeito_relatado, a.modelo_id, os.os_origem_id
                                FROM ordem_servico os JOIN aparelho a ON a.id = os.aparelho_id
                               WHERE os.id = :id""", {"id": o.id})
        defeito = os_["defeito_relatado"]
        if os_["os_origem_id"]:
            servs = consultar("SELECT servico_id FROM os_servico WHERE os_id = :id",
                              {"id": os_["os_origem_id"]})
            pecas = consultar("SELECT produto_id, quantidade FROM os_peca WHERE os_id = :id",
                              {"id": os_["os_origem_id"]})
            return ([{"servico_id": s["servico_id"]} for s in servs],
                    [{"produto_id": p["produto_id"], "quantidade": p["quantidade"]} for p in pecas])
        info = next(d for d in DEFEITOS if d[0] == defeito)
        servicos = [{"servico_id": self.servicos[info[1]]}]
        pecas = []
        if info[2]:
            pecas.append({"produto_id": self.pecas[(os_["modelo_id"], info[2])], "quantidade": 1})
        if info[2] == "tela" and self.rng.random() < 0.25:  # aproveita e troca a película
            servicos_extra = self._id_sku("PEL-VID")
            pecas.append({"produto_id": servicos_extra, "quantidade": 1})
        return servicos, pecas

    def avancar_os(self, o: OSAndamento, agora_sim: datetime) -> None:
        """Executa a próxima etapa da OS e agenda a seguinte."""
        u, tec = self.usuarios, o.tecnico
        rapido = tec["id"] == u["tec_rapido"]["id"]
        m = o.proxima
        if o.etapa == "DIAGNOSTICO":
            os_service.iniciar_diagnostico(tec, o.id, momento=m)
            o.etapa, o.proxima = "ORCAMENTO", m + timedelta(hours=self.rng.uniform(1, 6 if rapido else 12))
        elif o.etapa == "ORCAMENTO":
            servs, pecas = self._orcamento(o)
            os_service.registrar_orcamento(tec, o.id, "Defeito confirmado em bancada", servs, pecas,
                                           momento=m)
            o.etapa, o.proxima = "DECISAO", m + timedelta(hours=self.rng.uniform(2, 30))
        elif o.etapa == "DECISAO":
            aprovado = o.em_garantia or self.rng.random() < o.aprovacao
            os_service.registrar_decisao(u["atendente"], o.id, aprovado, momento=m)
            o.etapa = "EXECUCAO" if aprovado else "DEVOLUCAO"
            o.proxima = m + timedelta(hours=self.rng.uniform(1, 10) if aprovado else
                                      self.rng.uniform(4, 72))
        elif o.etapa == "EXECUCAO":
            try:
                os_service.iniciar_execucao(tec, o.id, momento=m)
            except RegraNegocioError:
                # aguardando peça: pede compra urgente e tenta de novo amanhã
                faltando = {p["produto_id"] for p in consultar(
                    """SELECT i.produto_id FROM os_peca i JOIN produto p ON p.id = i.produto_id
                        WHERE i.os_id = :id AND NOT i.aplicada AND p.saldo_atual < i.quantidade""",
                    {"id": o.id})}
                self.repor(m, faltando)
                o.tentativas_peca += 1
                if o.tentativas_peca > 12:
                    os_service.cancelar(u["atendente"], o.id, "Peça indisponível no fornecedor",
                                        momento=m)
                    o.etapa = "FIM"
                else:
                    o.proxima = m + timedelta(days=1)
                return
            horas = self.rng.uniform(1, 8) if rapido else self.rng.uniform(4, 30)
            o.etapa, o.proxima = "CONCLUSAO", m + timedelta(hours=horas)
        elif o.etapa == "CONCLUSAO":
            os_service.concluir(tec, o.id, "Reparo realizado e aparelho testado", momento=m)
            o.etapa, o.proxima = "ENTREGA", m + timedelta(hours=self.rng.uniform(2, 96))
        elif o.etapa == "ENTREGA":
            total = consultar_um("SELECT valor_total FROM ordem_servico WHERE id = :id",
                                 {"id": o.id})["valor_total"]
            tipo = self.rng.choices(["PIX", "DINHEIRO", "CARTAO_DEBITO", "CARTAO_CREDITO", "BOLETO"],
                                    [38, 12, 15, 30, 5])[0]
            parcelas = 1
            if tipo == "CARTAO_CREDITO":
                parcelas = self.rng.choice([1, 2, 3, 4]) if total > 300 else 1
            elif tipo == "BOLETO":
                parcelas = self.rng.choice([1, 2])
            os_service.entregar(u["atendente"], o.id, self.formas[tipo]["id"], parcelas, momento=m)
            # retorno em garantia: técnico "rápido" tem mais retrabalho
            if not o.em_garantia and self.rng.random() < (0.09 if rapido else 0.03):
                volta = m.date() + timedelta(days=self.rng.randint(5, 70))
                dados = consultar_um("SELECT cliente_id, aparelho_id FROM ordem_servico WHERE id=:i",
                                     {"i": o.id})
                self.retornos.append((volta, dados["cliente_id"], dados["aparelho_id"], o.id))
            o.etapa = "FIM"
        elif o.etapa == "DEVOLUCAO":
            os_service.devolver(u["atendente"], o.id, self.formas["PIX"]["id"], momento=m)
            o.etapa = "FIM"

    # ---------------- financeiro ----------------
    def _destino(self, chave: str, titulo_id: int) -> random.Random:
        """Sorteio fixo por título: a decisão de pagar (e quando) não muda a cada dia."""
        return random.Random(f"{self.semente}-{chave}-{titulo_id}")

    def pagar_e_receber(self, dia: date) -> None:
        fin = self.usuarios["financeiro"]
        quando = datetime.combine(dia, time(17, 0), FUSO)
        # contas a pagar: a loja paga no vencimento ou com até 4 dias de atraso
        for c in consultar("""SELECT id, valor - valor_pago AS saldo, data_vencimento FROM conta_pagar
                               WHERE status IN ('ABERTA','PARCIAL') AND data_vencimento <= :d""",
                           {"d": dia}):
            atraso = self._destino("pagar", c["id"]).choices([0, 1, 2, 4], [75, 12, 8, 5])[0]
            if dia >= c["data_vencimento"] + timedelta(days=atraso):
                financeiro.baixar(fin, "PAGAR", c["id"], c["saldo"], self.formas["PIX"]["id"],
                                  momento=quando)
        for c in consultar("""SELECT cr.id, cr.valor - cr.valor_recebido AS saldo, cr.status,
                                     cr.data_vencimento, f.tipo, f.id AS forma_id
                                FROM conta_receber cr JOIN forma_pagamento f ON f.id = cr.forma_pagamento_id
                               WHERE cr.status IN ('ABERTA','PARCIAL') AND cr.data_vencimento <= :d""",
                           {"d": dia}):
            if c["tipo"] == "CARTAO_CREDITO":
                # a operadora do cartão repassa no vencimento
                financeiro.baixar(fin, "RECEBER", c["id"], c["saldo"], c["forma_id"], momento=quando)
            elif c["tipo"] == "BOLETO" and c["status"] == "ABERTA":
                destino = self._destino("receber", c["id"])
                sorte, atraso = destino.random(), destino.choice([0, 0, 0, 2, 5, 12, 25])
                if dia < c["data_vencimento"] + timedelta(days=atraso):
                    continue
                if sorte < 0.80:      # paga (em dia ou com atraso)
                    financeiro.baixar(fin, "RECEBER", c["id"], c["saldo"], c["forma_id"],
                                      momento=quando)
                elif sorte < 0.88:    # paga só metade e some
                    financeiro.baixar(fin, "RECEBER", c["id"], (c["saldo"] / 2).quantize(
                        Decimal("0.01")), c["forma_id"], momento=quando)
                # restante (12%): inadimplência

    def despesas_do_mes(self, dia: date) -> None:
        fin = self.usuarios["financeiro"]
        categorias = {c["nome"]: c["id"] for c in auxiliares.categorias_financeiras()}
        mes_anterior = (dia.replace(day=1) - timedelta(days=1))
        faturamento = consultar_um(
            """SELECT COALESCE(sum(valor), 0) AS v FROM conta_receber
                WHERE status <> 'CANCELADA' AND date_trunc('month', data_emissao) =
                      date_trunc('month', CAST(:d AS DATE))""", {"d": mes_anterior})["v"]
        for descricao, categoria, valor, dia_venc in DESPESAS_FIXAS:
            if categoria == "Impostos":
                valor = (faturamento * Decimal("0.06")).quantize(Decimal("0.01"))
                if valor <= 0:
                    continue
            elif categoria == "Energia e internet":
                valor = Decimal(valor) * Decimal(str(self.rng.uniform(0.85, 1.25)))
            financeiro.lancar_despesa(fin, f"{descricao} — {dia:%m/%Y}", categorias[categoria],
                                      Decimal(valor).quantize(Decimal("0.01")),
                                      dia.replace(day=dia_venc), 1,
                                      momento=datetime.combine(dia, time(8, 5), FUSO))

    # ---------------- relógio ----------------
    def simular_dia(self, dia: date) -> None:
        if dia.day == 1:
            self.despesas_do_mes(dia)
        aberto = dia.weekday() < 6  # segunda a sábado
        sazonal = 1.35 if dia.month == 12 else (1.15 if dia.month in (1, 7) else 1.0)
        # mercadoria chega às 9h30 (entra na mesma fila cronológica dos demais eventos)
        eventos: list[tuple[datetime, str, object]] = [
            (datetime.combine(dia, time(9, 30), FUSO), "compra", cid)
            for cid in self.compras_que_chegam(dia)]
        if aberto:
            horas = (8, 13) if dia.weekday() == 5 else (8, 18)
            n_os = self.rng.choices([1, 2, 3, 4, 5, 6], [8, 18, 26, 24, 15, 9])[0]
            n_vendas = self.rng.choices([0, 1, 2, 3, 4, 5], [10, 20, 26, 22, 14, 8])[0]
            for _ in range(round(n_os * sazonal)):
                eventos.append((self._hora(dia, horas), "os", None))
            for _ in range(round(n_vendas * sazonal)):
                eventos.append((self._hora(dia, horas), "venda", None))
            for r in [r for r in self.retornos if r[0] <= dia]:
                eventos.append((self._hora(dia, horas), "retorno", r))
                self.retornos.remove(r)
        # Fila em ordem cronológica: quando uma OS avança, a etapa seguinte volta
        # para a fila, mantendo estoque e financeiro na ordem real dos fatos.
        fim_expediente = datetime.combine(dia, time(18, 0), FUSO)
        fila: list = []
        contador = 0

        def agendar(momento, tipo, dado):
            nonlocal contador
            contador += 1
            heapq.heappush(fila, (momento, contador, tipo, dado))

        for momento, tipo, dado in eventos:
            agendar(momento, tipo, dado)
        if aberto:
            for o in self.andamento:
                if o.etapa != "FIM":
                    o.proxima = self._proximo_expediente(o.proxima)
                    if o.proxima < fim_expediente:
                        agendar(o.proxima, "andamento", o)
        while fila:
            momento, _, tipo, dado = heapq.heappop(fila)
            if tipo in ("os", "retorno"):
                nova = self.abrir_os(momento, dado)
                if nova and nova.proxima < fim_expediente:
                    agendar(nova.proxima, "andamento", nova)
            elif tipo == "venda":
                self.venda(momento)
            elif tipo == "compra":
                self.receber_compra(dado, momento)
            else:
                self.avancar_os(dado, momento)
                if dado.etapa != "FIM" and dado.proxima < fim_expediente:
                    agendar(dado.proxima, "andamento", dado)
        self.andamento = [o for o in self.andamento if o.etapa != "FIM"]
        if aberto and dia.weekday() in (0, 3):  # pedidos de reposição 2x por semana
            self.repor(datetime.combine(dia, time(18, 10), FUSO))
        self.pagar_e_receber(dia)

    def _hora(self, dia: date, faixa: tuple[int, int]) -> datetime:
        minutos = self.rng.randint(faixa[0] * 60, faixa[1] * 60 - 1)
        return datetime.combine(dia, time(minutos // 60, minutos % 60), FUSO)

    def _proximo_expediente(self, m: datetime) -> datetime:
        if m.hour >= 18 or m.weekday() == 6:
            m = (m + timedelta(days=1)).replace(hour=8, minute=self.rng.randint(0, 59))
        elif m.hour < 8:
            m = m.replace(hour=8, minute=self.rng.randint(0, 59))
        while m.weekday() == 6:
            m += timedelta(days=1)
        return m


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--meses", type=int, default=6, help="meses de histórico (padrão 6)")
    parser.add_argument("--semente", type=int, default=2026, help="semente aleatória")
    args = parser.parse_args()

    existentes = consultar_um("SELECT count(*) AS n FROM ordem_servico")["n"]
    if existentes:
        resposta = input(f"O banco já tem {existentes} OS. Simular mesmo assim? [s/N] ")
        if resposta.strip().lower() != "s":
            sys.exit("Cancelado.")

    sim = Simulador(random.Random(args.semente), args.semente)
    print("Preparando cadastros...")
    sim.preparar()
    fim = hoje() - timedelta(days=1)
    inicio = fim - timedelta(days=round(args.meses * 30.4))
    # estoque inicial: uma compra grande no primeiro dia
    sim.repor(datetime.combine(inicio - timedelta(days=8), time(10, 0), FUSO),
              {p for p in sim.pecas.values()} | {a for a, _ in sim.acessorios})
    for cid in sim.compras_que_chegam(inicio):  # estoque inicial chega antes do início
        sim.receber_compra(cid, datetime.combine(inicio - timedelta(days=1), time(9), FUSO))

    dia = inicio
    while dia <= fim:
        sim.simular_dia(dia)
        if dia.day == 1 or dia == fim:
            print(f"  {dia:%m/%Y} ... OS: {sim.contagem['os']}, vendas: {sim.contagem['vendas']}, "
                  f"compras: {sim.contagem['compras']}")
        dia += timedelta(days=1)
    print("Concluído:", sim.contagem)
    print("OS ainda em andamento:", len(sim.andamento),
          "| retornos em garantia previstos para depois de hoje:", len(sim.retornos))


if __name__ == "__main__":
    main()
