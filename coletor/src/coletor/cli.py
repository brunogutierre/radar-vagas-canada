"""Linha de comando: `python -m coletor <comando>`."""

import argparse
import logging
import os
from collections.abc import Sequence
from pathlib import Path

from coletor import coletar, coletar_ats, consultas, descobrir, repo, repontuar, seed
from coletor.fontes import jobbank
from coletor.http import ClienteHttp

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


def _cmd_coletar(args: argparse.Namespace) -> int:
    url = os.environ.get(VARIAVEL_BANCO)
    if not url and not args.dry_run:
        raise SystemExit(f"Defina {VARIAVEL_BANCO} com a URL do Postgres (service role).")
    dias = None if args.carga_inicial else 2
    with jobbank.cliente_padrao() as cliente:
        if not url:
            resumo = coletar.coletar_jobbank(
                None, cliente, consultas.JOBBANK, dias=dias, limite_detalhes=args.limite_detalhes
            )
            _imprimir(resumo)
            return 0
        with repo.conectar(url) as conn:
            execucao = None if args.dry_run else repo.iniciar_execucao(conn, jobbank.FONTE)
            try:
                resumo = coletar.coletar_jobbank(
                    conn,
                    cliente,
                    consultas.JOBBANK,
                    dias=dias,
                    gravar=not args.dry_run,
                    limite_detalhes=args.limite_detalhes,
                )
            except Exception as erro:
                if execucao is not None:
                    conn.rollback()
                    repo.finalizar_execucao(
                        conn, execucao, status="erro", vistas=0, novas=0, erros=1,
                        detalhes={"erro": repr(erro)[:500]},
                    )  # fmt: skip
                raise
            if execucao is not None:
                repo.finalizar_execucao(
                    conn, execucao, status=resumo.status, vistas=resumo.vistas,
                    novas=resumo.novas_relevantes, erros=len(resumo.erros),
                    detalhes=resumo.detalhes(),
                )  # fmt: skip
    _imprimir(resumo)
    return 0


def _cmd_repontuar(args: argparse.Namespace) -> int:
    with repo.conectar(_url_banco()) as conn:
        resumo = repontuar.repontuar(conn, gravar=not args.dry_run)
    acao = "simulação, nada gravado" if args.dry_run else "gravado"
    log.info("Vagas reavaliadas: %d (%s)", resumo.vagas, acao)
    for (pessoa, mudanca), n in sorted(resumo.mudancas.items()):
        log.info("  %s: %s em %d vaga(s)", pessoa, mudanca, n)
    for pessoa, n in sorted(resumo.incluidas.items()):
        log.info("  %s: %d vaga(s) passam a aparecer", pessoa, n)
    for pessoa, n in sorted(resumo.removidas.items()):
        log.info("  %s: %d vaga(s) intocada(s) deixam de aparecer", pessoa, n)
    return 0


def _cmd_descobrir_ats(args: argparse.Namespace) -> int:
    with repo.conectar(_url_banco()) as conn, ClienteHttp() as cliente:
        resumo = descobrir.descobrir(conn, cliente, limite=args.limite, gravar=not args.dry_run)
    log.info(
        "Empresas procuradas: %d; quadros achados: %d; erros: %d",
        resumo.verificadas, len(resumo.achados), len(resumo.erros),
    )  # fmt: skip
    for a in resumo.achados:
        log.info("  %s → %s/%s (%d vagas no Canadá)", a.empresa, a.tipo, a.slug, a.vagas_canada)
    for erro in resumo.erros:
        log.warning("  erro: %s", erro)
    return 0


def _cmd_coletar_ats(args: argparse.Namespace) -> int:
    with repo.conectar(_url_banco()) as conn, ClienteHttp() as cliente:
        execucao = None if args.dry_run else repo.iniciar_execucao(conn, coletar_ats.FONTE_EXECUCAO)
        resumo = coletar_ats.coletar_ats(conn, cliente, gravar=not args.dry_run)
        if execucao is not None:
            repo.finalizar_execucao(
                conn, execucao, status=resumo.status, vistas=resumo.vistas,
                novas=resumo.novas_relevantes, erros=len(resumo.erros),
                detalhes=resumo.detalhes(),
            )  # fmt: skip
    _imprimir(resumo)
    return 0


def _imprimir(resumo: coletar.Resumo) -> None:
    log.info(
        "Vistas: %d; já conhecidas: %d; novas relevantes: %d (%s); páginas lidas: %d; erros: %d",
        resumo.vistas,
        resumo.conhecidas,
        resumo.novas_relevantes,
        ", ".join(f"{p}: {n}" for p, n in resumo.por_pessoa.items()),
        resumo.detalhadas,
        len(resumo.erros),
    )
    for a in resumo.avaliacoes:
        notas = " | ".join(
            f"{p} {x.indice} r{x.relevancia}" for p, x in a.pontuacoes.items() if x.relevancia
        )
        log.info("  %s @ %s (%s) → %s", a.vaga.titulo, a.vaga.empresa_nome, a.grupo, notas)
    for erro in resumo.erros:
        log.warning("  erro: %s", erro)


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="coletor", description=__doc__)
    sub = parser.add_subparsers(dest="comando", required=True)

    p_seed = sub.add_parser("seed", help="Carrega as empresas da base local no banco")
    p_seed.add_argument("--base", type=Path, required=True, help="Caminho do empresas.db")
    p_seed.add_argument("--dry-run", action="store_true", help="Só lê e conta, sem gravar")
    p_seed.set_defaults(func=_cmd_seed)

    p_col = sub.add_parser("coletar", help="Busca vagas novas e grava as relevantes")
    p_col.add_argument(
        "--carga-inicial", action="store_true", help="Todas as vagas ativas, não só as de 48 h"
    )
    p_col.add_argument("--dry-run", action="store_true", help="Não grava nada no banco")
    p_col.add_argument(
        "--limite-detalhes",
        type=int,
        default=coletar.LIMITE_DETALHES,
        help="Máximo de páginas de vaga lidas na rodada",
    )
    p_col.set_defaults(func=_cmd_coletar)

    p_rep = sub.add_parser(
        "repontuar", help="Recalcula a pontuação das vagas gravadas (após mudar as regras)"
    )
    p_rep.add_argument("--dry-run", action="store_true", help="Só mostra o que mudaria")
    p_rep.set_defaults(func=_cmd_repontuar)

    p_desc = sub.add_parser(
        "descobrir-ats", help="Procura os quadros de vagas das empresas prioritárias"
    )
    p_desc.add_argument("--limite", type=int, default=100, help="Empresas por rodada")
    p_desc.add_argument("--dry-run", action="store_true", help="Não grava nada no banco")
    p_desc.set_defaults(func=_cmd_descobrir_ats)

    p_ats = sub.add_parser(
        "coletar-ats", help="Lê os quadros de vagas das empresas (Greenhouse, Lever…)"
    )
    p_ats.add_argument("--dry-run", action="store_true", help="Não grava nada no banco")
    p_ats.set_defaults(func=_cmd_coletar_ats)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = criar_parser().parse_args(argv)
    return args.func(args)
