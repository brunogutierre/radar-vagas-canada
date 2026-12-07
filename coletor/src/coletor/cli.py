"""Linha de comando: `python -m coletor <comando>`."""

import argparse
import logging
import os
from collections.abc import Sequence
from pathlib import Path

from coletor import seed

VARIAVEL_BANCO = "RADAR_DB_URL"
log = logging.getLogger("coletor")


def _url_banco() -> str:
    url = os.environ.get(VARIAVEL_BANCO)
    if not url:
        raise SystemExit(f"Defina {VARIAVEL_BANCO} com a URL do Postgres (service role).")
    return url


def _cmd_seed(args: argparse.Namespace) -> int:
    url = None if args.dry_run else _url_banco()
    contagem = seed.executar(args.base, url)
    acao = "seriam gravadas" if args.dry_run else "gravadas"
    log.info("Empresas %s: %d; apelidos: %d", acao, contagem["empresas"], contagem["apelidos"])
    return 0


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="coletor", description=__doc__)
    sub = parser.add_subparsers(dest="comando", required=True)

    p_seed = sub.add_parser("seed", help="Carrega as empresas da base local no banco")
    p_seed.add_argument("--base", type=Path, required=True, help="Caminho do empresas.db")
    p_seed.add_argument("--dry-run", action="store_true", help="Só lê e conta, sem gravar")
    p_seed.set_defaults(func=_cmd_seed)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = criar_parser().parse_args(argv)
    return args.func(args)
