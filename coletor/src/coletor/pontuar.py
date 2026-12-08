"""Pontuação determinística de uma vaga para cada perfil (sem IA).

As regras saem dos currículos do Bruno e da Mônica (resumo no README):
- Bruno: sênior, Angular moderno (signals, NgRx, design system, web components),
  fullstack com Java/Spring; permis fechado, então precisa de empregador disposto a LMIA.
- Mônica: analista funcional SAP MM/SD (configuração, UAT, suporte, treinamento), não
  programadora; antes, analista fiscal usando SAP. Francês em francização.

Resultado por perfil:
- relevancia (0 a 3): quanto o cargo combina com o perfil; 0 = não mostrar;
- prioridade (só Bruno, 1 a 4): 1 frontend Angular · 2 fullstack Angular/Java ·
  3 fullstack/backend Java · 4 outra vaga com Angular ou Java;
- indice (alto/médio/baixo): relevância + ajustes (senioridade, idioma, imigração) + empresa;
- motivos: frases curtas, com prefixo de sentido ("+ " a favor, sinal de menos U+2212 contra,
  sem prefixo informativo), em ordem de peso. O site mostra os primeiros no cartão.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from coletor.nomes import sem_acento
from coletor.rural import Elegibilidade

Indice = Literal["alto", "medio", "baixo"]
ANOS_LMIA_RECENTE = 2
CONTRA = "\u2212 "  # sinal de menos tipográfico: o site lê o prefixo para destacar o motivo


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


class _Notas:
    """Acumula (pontos, texto) e devolve os motivos com prefixo, em ordem de peso."""

    def __init__(self) -> None:
        self.itens: list[tuple[int, str]] = []

    def add(self, pontos: int, texto: str) -> int:
        self.itens.append((pontos, texto))
        return pontos

    def motivos(self) -> list[str]:
        def chave(item: tuple[int, str]) -> tuple[int, int]:
            pontos = item[0]
            return (0, -pontos) if pontos > 0 else (1, 0) if pontos == 0 else (2, pontos)

        prefixo = {1: "+ ", 0: "", -1: CONTRA}
        return [prefixo[(p > 0) - (p < 0)] + t for p, t in sorted(self.itens, key=chave)]


def _normalizar(texto: str | None) -> str:
    return (
        " " + " ".join(re.sub(r"[^a-z0-9+#/]+", " ", sem_acento(texto or "").lower()).split()) + " "
    )


def _tem(texto: str, *padroes: str) -> bool:
    return any(re.search(p, texto) for p in padroes)


def _achados(texto: str, rotulados: tuple[tuple[str, str], ...]) -> list[str]:
    return [rotulo for padrao, rotulo in rotulados if re.search(padrao, texto)]


# ---------------------------------------------------------------- padrões comuns

_DEV = (
    r" developer ", r" developpeu", r" programmer ", r" programmeu", r" software engineer",
    r" ingenieur(e)? logiciel", r" software develop", r" analyste programmeu", r" web develop",
)  # fmt: skip
_CHEFIA = (
    r" manager ", r" director ", r" directeur", r" directrice", r" gestionnaire ", r" chef ",
    r" vice president", r" head of ", r" vp ",
)  # fmt: skip
_FRANCES = (
    r" francais (avance|courant|excellent|impeccable)",
    r" excellente? maitrise (du|de la langue) f",
    r" bilingue ", r" bilingual ", r" fluent in french", r" french (is )?(required|mandatory)",
    r" maitrise du francais", r" francais (ecrit et parle|parle et ecrit)",
)  # fmt: skip

# ---------------------------------------------------------------- Bruno

_JUNIOR = (
    r" intern(ship)? ", r" stage ", r" stagiaire ", r" co op ", r" student ", r" etudiant",
    r" junior ", r" jr ", r" entry level ", r" debutant", r" new grad",
)  # fmt: skip
_ANGULAR = (r" angular",)
_JAVA = (r" java ", r" spring", r" j2ee ", r" jee ")
_FRONT = (
    r" front ?end ", r" frontend ", r" ui developer ", r" developpeu(r|se)s? front",
    r" ui engineer", r" web developer ",
)  # fmt: skip
_FULL = (r" full ?stack ", r" fullstack ", r" pleine pile ")
_BACK = (r" back ?end ", r" backend ")
_SENIOR = (
    r" senior ", r" sr ", r" lead ", r" staff ", r" principal ", r" intermediate ",
    r" architect", r" confirme",
)  # fmt: skip
_OUTRAS_STACKS = (
    (r" react", "React"), (r" vue(js)? ", "Vue"), (r" svelte ", "Svelte"),
    (r" python ", "Python"), (r" net | dotnet | c# ", ".NET/C#"), (r" php ", "PHP"),
    (r" ruby ", "Ruby"), (r" golang | go lang ", "Go"), (r" node(js)? ", "Node.js"),
    (r" kotlin ", "Kotlin"), (r" swift ", "Swift"), (r" rust ", "Rust"), (r" c\+\+ ", "C++"),
    (r" abap ", "ABAP"), (r" salesforce ", "Salesforce"), (r" cobol ", "COBOL"),
)  # fmt: skip
_STACKS_FRONT = {"React", "Vue", "Svelte"}
_COMPETENCIAS_CV = (
    (r" design system", "design system"), (r" web components? ", "web components"),
    (r" stencil", "StencilJS"), (r" micro ?front ?ends? ", "micro-frontends"),
    (r" ngrx ", "NgRx"), (r" rxjs ", "RxJS"), (r" signals ", "Signals"),
    (r" nx ", "Nx"), (r" cypress ", "Cypress"), (r" typescript ", "TypeScript"),
)  # fmt: skip
_COM_LMIA = (r" lmia ", r" sponsorship (is )?(available|offered|provided)", r" will sponsor ")
_SEM_PATROCINIO = (
    r" no (visa )?sponsorship", r" (unable|not able) to sponsor", r" (do|does|will) not sponsor",
    r" (do|does|will) not (offer|provide) (visa )?sponsorship",
    r" citizen(s|ship)? (only|required)", r" must be a canadian citizen",
    r" canadian citizens? (and|or) permanent residents? only",
    r" citoyennete canadienne (requise|exigee)",
)  # fmt: skip
_HABILITACAO = (
    r" secret (level )?(security )?clearance", r" top secret ", r" cote de securite secret",
)  # fmt: skip


def _cargo_bruno(titulo: str, texto: str, notas: _Notas) -> tuple[int, int | None]:
    """Papel (frontend/fullstack/backend) vem do título; a stack, do título + descrição."""
    if _tem(titulo, *_JUNIOR):
        notas.add(0, "Estágio/júnior: fora do perfil sênior")
        return 0, None
    angular, java = _tem(texto, *_ANGULAR), _tem(texto, *_JAVA)
    front, full, back = _tem(titulo, *_FRONT), _tem(titulo, *_FULL), _tem(titulo, *_BACK)
    dev = _tem(titulo, *_DEV) or front or full or back
    onde = "no título" if _tem(titulo, *_ANGULAR, *_JAVA) else "na descrição"
    outras = _achados(texto, _OUTRAS_STACKS)
    if angular and (full or java):
        notas.add(3, f"Angular {onde}")
        notas.add(1, "Fullstack Angular/Java")
        return 3, 2
    if angular:
        notas.add(3, f"Angular {onde}")
        return (3, 1) if dev or onde == "no título" else (2, 4)
    if java and (full or back):
        notas.add(2, f"Java/Spring {onde}")
        notas.add(1, "Fullstack" if full else "Backend")
        return (3, 3) if full else (2, 3)
    if java and dev:
        notas.add(2, f"Java/Spring {onde}")
        return 2, 3
    if java:
        notas.add(1, "Java mencionado")
        return 1, 4
    if not dev:
        return 0, None
    titulo_outra = [s for s in _achados(titulo, _OUTRAS_STACKS) if s not in _STACKS_FRONT]
    if titulo_outra and not front:
        notas.add(0, f"Stack diferente: {', '.join(titulo_outra)}")
        return 0, None
    if front:
        stacks = [s for s in outras if s in _STACKS_FRONT]
        notas.add(1, f"Frontend em outra stack ({', '.join(stacks)})" if stacks else "Frontend")
        return 1, None
    if outras:
        notas.add(-1, f"Stack diferente: {', '.join(outras)}")
        return 1, None
    notas.add(0, "Stack não informada: conferir se usa Angular/Java")
    return 1, None


def _ajustes_bruno(titulo: str, texto: str, extras: Mapping[str, object], notas: _Notas) -> int:
    ajuste = 0
    if _tem(titulo, *_CHEFIA) and not _tem(titulo, r" tech(nical)? lead "):
        ajuste += notas.add(-2, "Gestão de pessoas (não técnico)")
    elif _tem(titulo, *_SENIOR):
        ajuste += notas.add(1, "Nível sênior/lead")
    if competencias := _achados(texto, _COMPETENCIAS_CV):
        ajuste += notas.add(1, f"Do seu CV: {', '.join(competencias[:3])}")
    if extras.get("aceita_sem_permis") is True or _tem(texto, *_COM_LMIA):
        ajuste += notas.add(1, "Aceita quem não tem permis (provável LMIA)")
    if extras.get("so_cidadaos") is True or _tem(texto, *_SEM_PATROCINIO):
        ajuste += notas.add(-2, "Só cidadão/residente permanente")
    if _tem(texto, *_HABILITACAO):
        ajuste += notas.add(-2, "Exige habilitação de segurança")
    return ajuste


# ---------------------------------------------------------------- Mônica

_SAP = (r" sap ", r" s/4", r" s4 ?hana ", r" ecc ")
_ERP = (r" erp ", r" oracle (ebs|fusion|cloud erp)", r" dynamics 365 ", r" netsuite ")
_TECNICO_SAP = (
    r" abap ", r" basis ", r" developer ", r" developpeu", r" programmer ", r" programmeu",
    r" architect", r" technical (consultant|lead|analyst)", r" consultant(e)? techni",
    r" security ", r" securite ", r" successfactors ", r" hcm ", r" bw ", r" bi developer",
    r" data engineer", r" btp developer", r" integration (developer|specialist)", r" cpi ",
)  # fmt: skip
_FUNCIONAL = (
    r" functional", r" fonctionnel", r" analyst", r" analyste ", r" consultant", r" conseill",
    r" specialist", r" specialiste", r" support ", r" lead ", r" coordinator", r" coordonnat",
)  # fmt: skip
_MODULOS = (
    (r" mm ", "MM"), (r" sd ", "SD"), (r" procure(ment)? to pay| p2p ", "P2P"),
    (r" order to cash| o2c ", "O2C"), (r" purchas| procurement | approvisionnement", "compras"),
    (r" supply chain", "supply chain"), (r" logisti", "logística"),
    (r" billing | facturation ", "faturamento"),
)  # fmt: skip
_ANALISTA_SISTEMAS = (
    r" business (systems? )?analyst", r" analyste d affaires", r" functional analyst",
    r" analyste fonctionnel", r" erp (analyst|specialist|consultant|coordinator)",
    r" application support", r" support (applicatif|analyst)", r" analyste en soutien",
    r" systems analyst", r" business process analyst",
)  # fmt: skip
_FINANCAS = (
    r" accounts? (payable|receivable)", r" comptes (fournisseurs|clients|payables|recevables)",
    r" accounting (clerk|technician|assistant)", r" technicien(ne)? (en )?comptab",
    r" commis (comptable|aux comptes)", r" billing (clerk|specialist|analyst)",
    r" ap/ar ", r" a/p ", r" a/r ",
)  # fmt: skip
_COMPRAS = (r" buyer ", r" acheteu", r" purchasing (agent|clerk|coordinator)", r" procurement ")
_FISCAL = (r" tax ", r" taxes ", r" fiscal", r" fiscalit", r" commodity tax", r" sales tax")
_ADMIN = (
    r" administrative assistant", r" admin(istrative)? (assistant|officer|coordinator|clerk)",
    r" adjoint(e)? administrati", r" agent(e)? administrati", r" agent(e)? de bureau",
    r" office (administrator|assistant|coordinator|manager)", r" secretaire", r" secretary ",
    r" commis de bureau", r" adjoint(e)? de direction", r" executive assistant",
    r" technicien(ne)? en administration",
)  # fmt: skip


def _cargo_monica(titulo: str, texto: str, notas: _Notas) -> int:
    """Família da vaga pelo título; SAP/ERP e módulos podem vir da descrição."""
    sap_titulo, sap_texto = _tem(titulo, *_SAP), _tem(texto, *_SAP)
    erp_texto = sap_texto or _tem(texto, *_ERP)
    if sap_titulo or _tem(titulo, *_ERP):
        if _tem(titulo, *_TECNICO_SAP):
            notas.add(0, "SAP técnico/programação: fora do perfil funcional")
            return 0
        modulos = _achados(texto, _MODULOS)
        if modulos and _tem(titulo, *_FUNCIONAL):
            notas.add(3, f"SAP funcional ({', '.join(modulos[:3])})")
            return 3
        notas.add(2, "SAP/ERP funcional" if _tem(titulo, *_FUNCIONAL) else "SAP/ERP")
        return 2
    if _tem(titulo, *_ANALISTA_SISTEMAS):
        if erp_texto:
            notas.add(3, "Analista funcional com SAP/ERP")
            return 3
        notas.add(2, "Analista de negócios/sistemas")
        return 2
    if _tem(titulo, *_FINANCAS):
        if erp_texto:
            notas.add(2, "Contas a pagar/receber com SAP/ERP")
            return 2
        notas.add(1, "Contas a pagar/receber")
        return 1
    if _tem(titulo, *_COMPRAS) and erp_texto:
        notas.add(2, "Compras com SAP/ERP (experiência MM)")
        return 2
    if _tem(titulo, *_FISCAL) and not _tem(titulo, *_CHEFIA):
        notas.add(2 if erp_texto else 1, "Fiscal com SAP/ERP" if erp_texto else "Fiscal")
        return 2 if erp_texto else 1
    if _tem(titulo, *_ADMIN):
        notas.add(1, "Administrativo (alternativa)")
        return 1
    return 0


def _ajustes_monica(titulo: str, texto: str, extras: Mapping[str, object], notas: _Notas) -> int:
    ajuste = 0
    if _tem(titulo, *_CHEFIA) and not _tem(titulo, r" office manager "):
        ajuste += notas.add(-1, "Cargo de chefia")
    idiomas = _normalizar(str(extras.get("idiomas") or ""))
    so_frances = _tem(idiomas, r" french ", r" francais ") and not _tem(idiomas, r" or ", r" ou ")
    if so_frances or _tem(texto, *_FRANCES):
        ajuste += notas.add(-1, "Exige francês avançado")
    return ajuste


# ---------------------------------------------------------------- programa Rural

# Ocupações (NOC 2021) de cada perfil, de `perfis.json` da base de empresas: no Rural, uma
# vaga numa delas conta mesmo que o título não diga muito ("office clerk", "bookkeeper").
NOCS_PERFIL = {
    "bruno": frozenset({"21230", "21231", "21232", "21233", "21234", "21222", "21223", "22220"}),
    "monica": frozenset({
        "13100", "13110", "13111", "12200", "14100", "14101", "14200", "14201", "11201",
        "21221", "21222",
    }),
}  # fmt: skip


def _relevancia_rural(
    pessoa: str, relevancia: int, rural: Elegibilidade | None, noc: str | None, notas: _Notas
) -> int:
    """Ocupação do perfil que é prioritária na comunidade Rural: caminho direto para a
    residência permanente. A vaga passa a valer pelo menos 2, mesmo com título genérico
    ("bookkeeper", "office assistant") ou de família alternativa (administrativo)."""
    if rural is None or rural.situacao == "comunidade" or noc not in NOCS_PERFIL[pessoa]:
        return relevancia
    if relevancia < 2:
        notas.add(1, f"Ocupação do seu perfil (NOC {noc})")
    return max(relevancia, 2)


def _bonus_rural(rural: Elegibilidade | None, notas: _Notas) -> int:
    if rural is None:
        return 0
    if rural.situacao == "designada":
        return notas.add(2, f"Empresa designada no Rural: {rural.rotulo}")
    if rural.situacao == "ocupacao":
        return notas.add(1, f"Ocupação prioritária no Rural: {rural.rotulo}")
    notas.add(0, f"Comunidade do Rural: {rural.rotulo}")
    return 0


# ---------------------------------------------------------------- empresa e índice


def _bonus_empresa(
    contexto: ContextoEmpresa | None,
    grupo: str | None,
    provincia: str | None,
    hoje: date,
    notas: _Notas,
) -> int:
    if contexto is None:
        notas.add(0, "Empresa fora da base de LMIA/AIP")
        return 0
    bonus = 0
    if (
        contexto.ultimo_lmia_fim
        and (hoje - contexto.ultimo_lmia_fim).days <= 365 * ANOS_LMIA_RECENTE
    ):
        bonus += notas.add(1, f"Empresa com LMIA recente ({contexto.ultimo_lmia})")
    elif contexto.ultimo_lmia:
        notas.add(0, f"Último LMIA antigo ({contexto.ultimo_lmia})")
    if grupo == "atlantico" and provincia in contexto.aip_provincias:
        bonus += notas.add(1, f"Designada no AIP ({provincia})")
    if contexto.global_talent:
        notas.add(0, "Já usou o Global Talent Stream")
    return bonus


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
    extras: Mapping[str, object] | None = None,
    rural: Elegibilidade | None = None,
) -> Pontuacao:
    """Pontua uma vaga para um perfil. Relevância 0 significa "não mostrar".

    `extras` vem da fonte (ex.: Job Bank): `aceita_sem_permis`, `so_cidadaos`, `idiomas`,
    `noc`. `rural`: a vaga é de uma comunidade dos programas Rural/FCIP (ver `coletor.rural`).
    """
    extras = extras or {}
    titulo_n = _normalizar(titulo)
    texto = _normalizar(f"{titulo} {descricao or ''}")
    notas = _Notas()
    prioridade = None
    if pessoa == "bruno":
        relevancia, prioridade = _cargo_bruno(titulo_n, texto, notas)
    else:
        relevancia = _cargo_monica(titulo_n, texto, notas)
    noc = extras.get("noc")
    relevancia = _relevancia_rural(pessoa, relevancia, rural, noc if isinstance(noc, str) else None,
                                   notas)  # fmt: skip
    if relevancia == 0:
        return Pontuacao(0, "baixo", notas.motivos())
    if pessoa == "bruno":
        ajuste = _ajustes_bruno(titulo_n, texto, extras, notas)
    else:
        ajuste = _ajustes_monica(titulo_n, texto, extras, notas)
    ajuste += _bonus_empresa(contexto, grupo, provincia, hoje or date.today(), notas)
    ajuste += _bonus_rural(rural, notas)
    return Pontuacao(relevancia, _indice(relevancia + ajuste), notas.motivos(), prioridade)
