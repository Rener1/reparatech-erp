"""Cria as tabelas e os dados de referência no banco.

Uso (na raiz do projeto):
    python scripts/init_db.py            # cria schema + dados de referência
    python scripts/init_db.py --reset    # APAGA tudo e recria (pede confirmação)

A URL do banco vem da variável DATABASE_URL ou de .streamlit/secrets.toml.
"""
from __future__ import annotations

import argparse
import os
import sys
import tomllib
from pathlib import Path

import psycopg2

RAIZ = Path(__file__).resolve().parent.parent


def database_url() -> str:
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    secrets = RAIZ / ".streamlit" / "secrets.toml"
    if not secrets.exists():
        sys.exit("Defina DATABASE_URL ou crie .streamlit/secrets.toml (veja secrets.toml.example).")
    return tomllib.loads(secrets.read_text())["database"]["url"]


def executar_arquivo(cur, nome: str) -> None:
    print(f"-> {nome}")
    cur.execute((RAIZ / "db" / nome).read_text())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="apaga e recria todas as tabelas")
    args = parser.parse_args()

    if args.reset:
        resposta = input("Isso APAGA TODOS OS DADOS do banco. Digite 'apagar' para confirmar: ")
        if resposta.strip() != "apagar":
            sys.exit("Cancelado.")

    with psycopg2.connect(database_url()) as conn, conn.cursor() as cur:
        if args.reset:
            executar_arquivo(cur, "reset.sql")
        executar_arquivo(cur, "schema.sql")
        executar_arquivo(cur, "seed.sql")
    print("Banco pronto.")


if __name__ == "__main__":
    main()
