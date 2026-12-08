"""Programa Rural (RCIP) e Rural Francophone (FCIP): a vaga se qualifica?

Requisitos do programa (ver docs da Referência Base): a oferta precisa vir de uma
**empresa designada** pela comunidade e estar numa **ocupação prioritária** (NOC) dela.
Os dados públicos de cada comunidade ficam em `dados/` (fontes e datas no próprio
arquivo). Resultado para uma vaga, do mais forte ao mais fraco:

- "designada": empresa da lista da comunidade (e NOC prioritário, quando a lista existe);
- "ocupacao": NOC prioritário na comunidade, empresa ainda não designada;
- "comunidade": só o local bate (NOC desconhecido ou fora da lista).
"""

import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Literal

from coletor.casar import Casador
from coletor.grupos import ATLANTICO, chave_cidade
from coletor.nomes import apelidos, chave

Situacao = Literal["designada", "ocupacao", "comunidade"]
_FORCA: dict[Situacao, int] = {"designada": 3, "ocupacao": 2, "comunidade": 1}


@dataclass(frozen=True, slots=True)
class Comunidade:
    id: str
    nome: str
    provincia: str
    programas: dict[str, frozenset[str] | None]  # programa → NOCs (None = não publicado)
    url: str


@dataclass(frozen=True, slots=True)
class Elegibilidade:
    situacao: Situacao
    comunidade: str  # "Timmins e região"
    programa: str  # "RCIP", "FCIP" ou "RCIP/FCIP"
    id_comunidade: str
    provincia: str

    @property
    def rotulo(self) -> str:
        return f"{self.comunidade} ({self.programa})"

    @property
    def grupo_rural(self) -> bool:
        """Fora do Atlântico, a vaga vai para o grupo "rural" (no Atlântico fica no AIP)."""
        return self.provincia not in ATLANTICO


class Rural:
    """Consulta às comunidades e às empresas designadas (carregadas uma vez)."""

    def __init__(
        self,
        comunidades: list[Comunidade],
        cidades: dict[tuple[str, str], list[str]],
        designadas: dict[tuple[str, str], Casador],
    ) -> None:
        self._comunidades = {c.id: c for c in comunidades}
        self._cidades = cidades
        self._designadas = designadas

    @property
    def comunidades(self) -> list[Comunidade]:
        return list(self._comunidades.values())

    def avaliar(
        self, cidade: str | None, provincia: str | None, noc: str | None, empresa: str | None
    ) -> Elegibilidade | None:
        """A melhor situação da vaga entre as comunidades/programas do local."""
        melhor: Elegibilidade | None = None
        prov = (provincia or "").upper()
        for id_com in self._cidades.get((chave_cidade(cidade), prov), []):
            com = self._comunidades[id_com]
            for programa, nocs in com.programas.items():
                situacao = self._situacao(com.id, programa, nocs, noc, empresa)
                atual = Elegibilidade(situacao, com.nome, programa, com.id, com.provincia)
                if melhor is None or _FORCA[situacao] > _FORCA[melhor.situacao]:
                    melhor = atual
                elif melhor.id_comunidade == com.id and situacao == melhor.situacao:
                    melhor = Elegibilidade(situacao, com.nome, "RCIP/FCIP", com.id, com.provincia)
        return melhor

    def _situacao(
        self,
        id_com: str,
        programa: str,
        nocs: frozenset[str] | None,
        noc: str | None,
        empresa: str | None,
    ) -> Situacao:
        noc_ok = nocs is None or (noc is not None and noc in nocs)
        casador = self._designadas.get((id_com, programa))
        designada = bool(casador and empresa and (c := casador.casar(empresa)) and c.confirmado)
        if designada and noc_ok:
            return "designada"
        if nocs is not None and noc in nocs:
            return "ocupacao"
        return "comunidade"


def _ler_comunidades(dados: dict) -> tuple[list[Comunidade], dict[tuple[str, str], list[str]]]:
    comunidades, cidades = [], defaultdict(list)
    for c in dados["comunidades"]:
        programas = {p: frozenset(n) if n is not None else None for p, n in c["programas"].items()}
        comunidades.append(Comunidade(c["id"], c["nome"], c["provincia"], programas, c["url"]))
        for municipio in c["municipios"]:
            chave_local = (chave_cidade(municipio), c["provincia"])
            if c["id"] not in cidades[chave_local]:
                cidades[chave_local].append(c["id"])
    return comunidades, dict(cidades)


def _ler_designadas(linhas: list[dict[str, str]]) -> dict[tuple[str, str], Casador]:
    por_lista: dict[tuple[str, str], list[str]] = defaultdict(list)
    for linha in linhas:
        por_lista[(linha["comunidade"], linha["programa"])].append(linha["empresa"])
    casadores = {}
    for lista, nomes in por_lista.items():
        chaves = [(chave(n), i) for i, n in enumerate(nomes)]
        apelidos_ = {a: i for i, n in enumerate(nomes) for a in apelidos(n)}
        casadores[lista] = Casador(chaves, apelidos_)
    return casadores


@cache
def carregar() -> Rural:
    """Lê os arquivos de `coletor/dados` (empacotados com o coletor)."""
    pasta = resources.files("coletor") / "dados"
    dados = json.loads((pasta / "comunidades_rurais.json").read_text(encoding="utf-8"))
    with (pasta / "empresas_designadas.csv").open(encoding="utf-8") as arquivo:
        linhas = list(csv.DictReader(arquivo))
    comunidades, cidades = _ler_comunidades(dados)
    return Rural(comunidades, cidades, _ler_designadas(linhas))
