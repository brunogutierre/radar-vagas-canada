"""Casa o nome do empregador de uma vaga com uma empresa da base.

Ordem (do mais confiável ao menos):
1. chave exata ("CGI Inc." → "cgi");
2. apelido conhecido (tabela empresa_alias: nome comercial, grafias do LMIA, confirmações);
3. razão social / partes do nome ("X Ltd o/a Y" → "x", "y");
4. similaridade (rapidfuzz), só para nomes com tamanho suficiente.

A similaridade usa `token_sort_ratio`, que ignora a ordem das palavras mas, ao contrário
de `token_set_ratio`, penaliza nomes muito maiores ("Source Code" ≠ "Source Code Solutions").
Abaixo de LIMIAR_AUTOMATICO o casamento fica marcado como "a confirmar" (match_conf < 0,92).
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from rapidfuzz import fuzz, process

from coletor.nomes import apelidos, chave, parte_legal

LIMIAR_AUTOMATICO = 92
LIMIAR_SUGESTAO = 85
TAMANHO_MINIMO_SIMILARIDADE = 6

Metodo = Literal["exato", "apelido", "parte", "similaridade"]


@dataclass(frozen=True, slots=True)
class Casamento:
    empresa_id: int
    confianca: float  # 0 a 1
    metodo: Metodo

    @property
    def confirmado(self) -> bool:
        return self.confianca * 100 >= LIMIAR_AUTOMATICO


class Casador:
    """Índice em memória das ~22 mil empresas e apelidos, montado uma vez por execução."""

    def __init__(self, empresas: Iterable[tuple[str, int]], apelidos_: Mapping[str, int]) -> None:
        self._por_chave = dict(empresas)
        self._apelidos = dict(apelidos_)
        self._chaves = list(self._por_chave)

    def _direto(self, k: str) -> int | None:
        return self._por_chave.get(k) or self._apelidos.get(k)

    def casar(self, nome: str | None) -> Casamento | None:
        if not nome or not (k := chave(nome)):
            return None
        if k in self._por_chave:
            return Casamento(self._por_chave[k], 1.0, "exato")
        if k in self._apelidos:
            return Casamento(self._apelidos[k], 1.0, "apelido")
        for parte in (chave(parte_legal(nome)), *sorted(apelidos(nome))):
            if parte != k and (empresa_id := self._direto(parte)):
                return Casamento(empresa_id, 0.95, "parte")
        if len(k) < TAMANHO_MINIMO_SIMILARIDADE:
            return None
        achado = process.extractOne(
            k, self._chaves, scorer=fuzz.token_sort_ratio, score_cutoff=LIMIAR_SUGESTAO
        )
        if achado is None:
            return None
        chave_achada, nota, _ = achado
        return Casamento(self._por_chave[chave_achada], round(nota / 100, 3), "similaridade")
