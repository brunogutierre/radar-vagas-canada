"""Pontuação determinística de uma vaga para cada perfil (sem IA).

Resultado por perfil:
- relevancia (0 a 3): quanto o cargo combina com o perfil; 0 = não mostrar;
- prioridade (só Bruno, 1 a 4): 1 frontend Angular · 2 fullstack Angular/Java ·
  3 fullstack/backend Java · 4 outra vaga com Angular ou Java;
- indice (alto/médio/baixo): relevância + bônus da empresa (LMIA recente, AIP...);
- motivos: frases curtas que explicam a nota, mostradas no app.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from coletor.nomes import sem_acento

Indice = Literal["alto", "medio", "baixo"]
ANOS_LMIA_RECENTE = 2


@dataclass(frozen=True, slots=True)
class ContextoEmpresa:
    """O que a base sabe da empresa casada com a vaga."""

    ultimo_lmia: str | None = None  # ex.: "2026Q2"
    ultimo_lmia_fim: date | None = None
    global_talent: bool = False
    aip_provincias: tuple[str, ...] = ()
    sugestao: int = 0  # sugestão da base para o perfil em questão (0 a 3)


@dataclass(frozen=True, slots=True)
class Pontuacao:
    relevancia: int
    indice: Indice
    motivos: list[str] = field(default_factory=list)
    prioridade: int | None = None


def _normalizar(texto: str | None) -> str:
    return (
        " " + " ".join(re.sub(r"[^a-z0-9+#/]+", " ", sem_acento(texto or "").lower()).split()) + " "
    )


def _tem(texto: str, *padroes: str) -> bool:
    return any(re.search(p, texto) for p in padroes)


# ---------------------------------------------------------------- padrões

_EXCLUIR_BRUNO = (
    r" intern(ship)? ",
    r" stage ",
    r" stagiaire ",
    r" co op ",
    r" student ",
    r" etudiant",
    r" junior ",
    r" jr ",
    r" entry level ",
    r" debutant",
)
_ANGULAR = (r" angular", r" angularjs ")
_JAVA = (r" java ", r" spring", r" j2ee ", r" jee ")
_FRONT = (
    r" front ?end ",
    r" frontend ",
    r" ui developer ",
    r" developpeur(se)? front",
    r" web developer ",
)
_FULL = (r" full ?stack ", r" fullstack ", r" pleine pile ")
_BACK = (r" back ?end ", r" backend ")
_DEV = (
    r" developer ",
    r" developpeur",
    r" programmer ",
    r" programmeur",
    r" software engineer",
    r" ingenieur(e)? logiciel",
    r" software develop",
    r" analyste programmeur",
    r" web develop",
)

# Stacks que indicam vaga fora do foco (quando não há Angular/Java)
_OUTRAS_STACKS = (
    (r" python ", "Python"), (r" \.net | dotnet | c# ", ".NET/C#"), (r" php ", "PHP"),
    (r" ruby ", "Ruby"), (r" golang | go lang ", "Go"), (r" react ", "React"),
    (r" vue ", "Vue"), (r" node(\.?js)? ", "Node.js"), (r" kotlin ", "Kotlin"),
    (r" swift ", "Swift"), (r" rust ", "Rust"), (r" c\+\+ ", "C++"),
)  # fmt: skip

_SAP = (r" sap ", r" s/4", r" s4 ?hana ", r" erp ", r" abap ", r" fico ", r" successfactors ")
_SISTEMAS = (
    r" business systems? analyst",
    r" functional analyst",
    r" analyste fonctionnel",
    r" analyste d affaires",
    r" business analyst",
    r" systems analyst",
    r" ariba ",
)
_ADMIN = (
    r" administrative assistant",
    r" admin assistant",
    r" adjoint(e)? administrati",
    r" agent(e)? administrati",
    r" administrative (officer|coordinator|clerk)",
    r" office (administrator|assistant|coordinator)",
    r" secretaire",
    r" secretary ",
    r" commis de bureau",
    r" adjoint(e)? de direction",
    r" executive assistant",
)
_RECEPCAO = (r" receptionist", r" receptionniste")
_CHEFIA = (
    r" manager ",
    r" director ",
    r" directeur",
    r" directrice",
    r" gestionnaire ",
    r" chef ",
    r" vice president",
    r" head of ",
)


# ---------------------------------------------------------------- regras por perfil


def _cargo_bruno(titulo: str, texto: str) -> tuple[int, int | None, list[str]]:
    """Papel (frontend/fullstack/backend) vem do título; a stack, do título + descrição."""
    if _tem(titulo, *_EXCLUIR_BRUNO):
        return 0, None, ["Estágio/júnior: fora do perfil pleno/sênior"]
    angular, java = _tem(texto, *_ANGULAR), _tem(texto, *_JAVA)
    front, full, back = _tem(titulo, *_FRONT), _tem(titulo, *_FULL), _tem(titulo, *_BACK)
    dev = _tem(titulo, *_DEV) or front or full or back
    origem = "" if _tem(titulo, *_ANGULAR, *_JAVA) else " (descrição)"
    if angular and (full or java):
        return 3, 2, [f"Angular{origem}", "Fullstack/Java" if full else "Java"]
    if angular:
        return 3, 1, [f"Angular{origem}", "Frontend"] if front else [f"Angular{origem}"]
    if java and (full or back or dev):
        return 3, 3, [f"Java{origem}", "Fullstack" if full else "Backend/desenvolvimento"]
    if java:
        return 2, 4, [f"Java mencionado{origem}"]
    if not dev:
        return 0, None, []
    if outras := sorted({nome for padrao, nome in _OUTRAS_STACKS if re.search(padrao, texto)}):
        return 1, None, [f"Stack diferente: {', '.join(outras)}"]
    return 2, None, ["Desenvolvimento, stack não informada: conferir se usa Angular/Java"]


def _cargo_monica(titulo: str, texto: str) -> tuple[int, list[str]]:
    """Área vem do título + descrição; chefia só do título ("reports to the manager")."""
    if _tem(texto, *_SAP):
        relevancia, motivos = 3, ["SAP/ERP"]
    elif _tem(texto, *_SISTEMAS):
        relevancia, motivos = 2, ["Analista de sistemas/negócios (próximo de SAP)"]
    elif _tem(texto, *_ADMIN):
        relevancia, motivos = 2, ["Assistente administrativa"]
    elif _tem(texto, *_RECEPCAO):
        relevancia, motivos = 1, ["Recepção (administrativo de entrada)"]
    else:
        return 0, []
    if _tem(titulo, *_CHEFIA):
        relevancia -= 1
        motivos.append("Cargo de chefia")
    return max(relevancia, 0), motivos


def _bonus_empresa(
    contexto: ContextoEmpresa | None, grupo: str | None, provincia: str | None, hoje: date
) -> tuple[int, list[str]]:
    if contexto is None:
        return 0, ["Empresa fora da base de LMIA/AIP"]
    bonus, motivos = 0, []
    if (
        contexto.ultimo_lmia_fim
        and (hoje - contexto.ultimo_lmia_fim).days <= 365 * ANOS_LMIA_RECENTE
    ):
        bonus += 1
        motivos.append(f"Empresa com LMIA recente ({contexto.ultimo_lmia})")
    elif contexto.ultimo_lmia:
        motivos.append(f"Último LMIA antigo ({contexto.ultimo_lmia})")
    if grupo == "atlantico" and provincia in contexto.aip_provincias:
        bonus += 1
        motivos.append(f"Designada no AIP ({provincia})")
    if contexto.global_talent:
        motivos.append("Já usou o Global Talent Stream")
    return bonus, motivos


def _indice(pontos: int) -> Indice:
    if pontos >= 4:
        return "alto"
    if pontos == 3:
        return "medio"
    return "baixo"


def pontuar(
    pessoa: Literal["bruno", "monica"],
    titulo: str,
    descricao: str | None = None,
    contexto: ContextoEmpresa | None = None,
    grupo: str | None = None,
    provincia: str | None = None,
    hoje: date | None = None,
    aceita_sem_permis: bool = False,
) -> Pontuacao:
    """Pontua uma vaga para um perfil. Relevância 0 significa "não mostrar".

    `aceita_sem_permis`: a vaga aceita candidatos sem permis de trabalho, o que indica
    empregador disposto a pedir LMIA (bônus para o Bruno, que tem permis fechado).
    """
    texto = _normalizar(f"{titulo} {descricao or ''}")
    prioridade = None
    if pessoa == "bruno":
        relevancia, prioridade, motivos = _cargo_bruno(_normalizar(titulo), texto)
    else:
        relevancia, motivos = _cargo_monica(_normalizar(titulo), texto)
    if relevancia == 0:
        return Pontuacao(0, "baixo", motivos)
    bonus, motivos_empresa = _bonus_empresa(contexto, grupo, provincia, hoje or date.today())
    if aceita_sem_permis and pessoa == "bruno":
        bonus += 1
        motivos_empresa.append("Aceita candidatos sem permis (provável LMIA)")
    return Pontuacao(relevancia, _indice(relevancia + bonus), motivos + motivos_empresa, prioridade)
