"""Estruturas de dados comuns aos adaptadores."""

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

Modalidade = Literal["presencial", "hibrido", "remoto"]


@dataclass(frozen=True, slots=True)
class VagaBruta:
    """Vaga como veio da fonte, já com os campos básicos extraídos.

    `fonte` + `externo_id` identificam a vaga de forma única (unique no banco).
    """

    fonte: str
    externo_id: str
    url: str
    titulo: str
    empresa_nome: str | None = None
    cidade: str | None = None
    provincia: str | None = None
    modalidade: Modalidade | None = None
    salario: str | None = None
    descricao: str | None = None
    publicada_em: date | None = None
    extras: dict[str, str | bool] = field(default_factory=dict)
