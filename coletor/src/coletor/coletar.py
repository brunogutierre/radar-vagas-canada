"""Orquestra uma rodada de coleta: buscar → avaliar → detalhar as relevantes → gravar.

Fluxo para o Job Bank:
1. roda as consultas (uma falha não derruba as demais) e junta as vagas sem repetição;
2. vagas já conhecidas só têm `ultima_vez` atualizada;
3. vagas novas são avaliadas pelo título; as relevantes para alguém ganham a página
   completa (com limite por rodada, por causa do Crawl-delay) e são reavaliadas;
4. grava as relevantes com a pontuação de cada perfil.
"""

import logging
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

import psycopg

from coletor import repo
from coletor.casar import Casamento
from coletor.fontes import jobbank
from coletor.fontes.jobbank import Consulta
from coletor.grupos import classificar
from coletor.http import ClienteHttp, ErroHttp
from coletor.modelos import VagaBruta
from coletor.pontuar import Pontuacao, pontuar
from coletor.rural import Elegibilidade
from coletor.rural import carregar as carregar_rural

PESSOAS: tuple[Literal["bruno", "monica"], ...] = ("bruno", "monica")
LIMITE_DETALHES = 120  # ~10 min com o Crawl-delay de 5 s

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Avaliacao:
    vaga: VagaBruta
    grupo: str
    regiao: str | None
    casamento: Casamento | None
    pontuacoes: dict[str, Pontuacao]
    rural: Elegibilidade | None = None

    @property
    def relevante(self) -> bool:
        return any(p.relevancia > 0 for p in self.pontuacoes.values())

    @property
    def vale_detalhar(self) -> bool:
        """Relevante pelo título, ou numa comunidade Rural (o NOC só vem na página)."""
        return self.relevante or self.rural is not None


@dataclass
class Resumo:
    vistas: int = 0
    conhecidas: int = 0
    novas_relevantes: int = 0
    detalhadas: int = 0
    por_pessoa: dict[str, int] = field(default_factory=dict)
    erros: list[str] = field(default_factory=list)
    avaliacoes: list[Avaliacao] = field(default_factory=list)

    @property
    def status(self) -> str:
        return "parcial" if self.erros else "ok"

    def detalhes(self) -> dict:
        return {
            "conhecidas": self.conhecidas,
            "detalhadas": self.detalhadas,
            "por_pessoa": self.por_pessoa,
            "erros": self.erros[:20],
        }


def avaliar(vaga: VagaBruta, refs: repo.Referencias | None, hoje: date) -> Avaliacao:
    """Classifica, casa a empresa e pontua a vaga para cada perfil (sem rede, sem banco)."""
    grupo, regiao = classificar(
        vaga.cidade, vaga.provincia, vaga.modalidade, refs.sobrescritas if refs else None
    )
    noc = vaga.extras.get("noc")
    elegibilidade = carregar_rural().avaliar(
        vaga.cidade, vaga.provincia, noc if isinstance(noc, str) else None, vaga.empresa_nome
    )
    if elegibilidade and elegibilidade.grupo_rural and grupo != "remoto":
        grupo, regiao = "rural", elegibilidade.comunidade
    if vaga.extras.get("so_rural") is True and elegibilidade is None:
        sem_interesse = Pontuacao(0, "baixo", ["Fora das comunidades do programa Rural"])
        return Avaliacao(vaga, grupo, regiao, None, dict.fromkeys(PESSOAS, sem_interesse))
    casamento = refs.casador.casar(vaga.empresa_nome) if refs else None
    dados = None
    if refs and casamento and casamento.confirmado:
        dados = refs.empresas.get(casamento.empresa_id)
    pontuacoes = {
        pessoa: pontuar(
            pessoa,
            vaga.titulo,
            vaga.descricao,
            contexto=dados.contexto(pessoa) if dados else None,
            grupo=grupo,
            provincia=vaga.provincia,
            hoje=hoje,
            extras=vaga.extras,
            rural=elegibilidade,
        )
        for pessoa in PESSOAS
    }
    return Avaliacao(vaga, grupo, regiao, casamento, pontuacoes, elegibilidade)


def avaliar_novas(
    novas: Iterable[VagaBruta],
    refs: repo.Referencias | None,
    detalhar: Callable[[VagaBruta], VagaBruta],
    hoje: date,
    resumo: Resumo,
    limite_detalhes: int = LIMITE_DETALHES,
) -> list[Avaliacao]:
    """Avalia as vagas novas; as relevantes pelo título (ou de comunidades Rurais) são
    detalhadas e reavaliadas."""
    relevantes = []
    for vaga in novas:
        avaliacao = avaliar(vaga, refs, hoje)
        if not avaliacao.vale_detalhar:
            continue
        if resumo.detalhadas < limite_detalhes:
            try:
                avaliacao = avaliar(detalhar(vaga), refs, hoje)
                resumo.detalhadas += 1
            except ErroHttp as erro:
                resumo.erros.append(f"detalhe {vaga.externo_id}: {erro}")
        if avaliacao.relevante:
            relevantes.append(avaliacao)
    return relevantes


def buscar_todas(
    cliente: ClienteHttp, consultas: Sequence[Consulta], dias: int | None, resumo: Resumo
) -> dict[str, VagaBruta]:
    vagas: dict[str, VagaBruta] = {}
    for consulta in consultas:
        try:
            for vaga in jobbank.buscar(cliente, consulta, dias):
                vagas.setdefault(vaga.externo_id, vaga)
        except ErroHttp as erro:
            resumo.erros.append(f"consulta {consulta.nome}: {erro}")
            log.warning("Consulta %s falhou: %s", consulta.nome, erro)
    return vagas


def coletar_jobbank(
    conn: psycopg.Connection | None,
    cliente: ClienteHttp,
    consultas: Sequence[Consulta],
    *,
    dias: int | None = 2,
    gravar: bool = True,
    limite_detalhes: int = LIMITE_DETALHES,
    hoje: date | None = None,
) -> Resumo:
    """Uma rodada no Job Bank. Com `gravar=False` (ou sem conexão) nada é escrito."""
    hoje = hoje or date.today()
    resumo = Resumo()
    vagas = buscar_todas(cliente, consultas, dias, resumo)
    resumo.vistas = len(vagas)

    refs = repo.carregar_referencias(conn) if conn else None
    conhecidas = repo.externos_existentes(conn, jobbank.FONTE, vagas) if conn else set()
    resumo.conhecidas = len(conhecidas)
    novas = (v for k, v in vagas.items() if k not in conhecidas)

    def detalhar(vaga: VagaBruta) -> VagaBruta:
        return jobbank.detalhar(cliente, vaga)

    resumo.avaliacoes = avaliar_novas(novas, refs, detalhar, hoje, resumo, limite_detalhes)
    resumo.novas_relevantes = len(resumo.avaliacoes)
    resumo.por_pessoa = {
        p: sum(a.pontuacoes[p].relevancia > 0 for a in resumo.avaliacoes) for p in PESSOAS
    }

    if conn and gravar:
        repo.marcar_vistas(conn, jobbank.FONTE, sorted(conhecidas))
        for a in resumo.avaliacoes:
            repo.gravar_vaga(conn, a.vaga, a.grupo, a.regiao, a.casamento, a.pontuacoes, a.rural)
        conn.commit()
    return resumo
