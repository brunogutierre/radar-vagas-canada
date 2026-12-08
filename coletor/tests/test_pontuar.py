from datetime import date

import pytest

from coletor.pontuar import CONTRA, ContextoEmpresa, pontuar

HOJE = date(2026, 12, 6)
LMIA_RECENTE = ContextoEmpresa(ultimo_lmia="2026Q2", ultimo_lmia_fim=date(2026, 6, 30))
LMIA_ANTIGO = ContextoEmpresa(ultimo_lmia="2019Q1", ultimo_lmia_fim=date(2019, 3, 31))


# ---------------------------------------------------------------- Bruno: cargo e stack


@pytest.mark.parametrize(
    ("titulo", "relevancia", "prioridade"),
    [
        ("Senior Angular Front-End Developer", 3, 1),
        ("Développeur Angular", 3, 1),
        ("Full Stack Developer (Angular / Java)", 3, 2),
        ("Angular + Spring Boot Developer", 3, 2),
        ("Développeur Java full stack", 3, 3),
        ("Senior Java Backend Developer", 2, 3),
        ("Java Developer", 2, 3),
        ("QA Analyst - Java", 1, 4),
        ("Senior Frontend Developer", 1, None),
        ("software developer", 1, None),
        ("JavaScript Developer", 1, None),  # JavaScript não é Java
        ("Python Developer", 0, None),
        ("Senior .NET Developer", 0, None),
        ("SAP ABAP Developer", 0, None),
        ("Mechanical Engineer", 0, None),
        ("Junior Angular Developer", 0, None),
        ("Stagiaire développeur Java", 0, None),
        ("Accountant", 0, None),
    ],
)
def test_cargo_bruno(titulo, relevancia, prioridade):
    p = pontuar("bruno", titulo, hoje=HOJE)
    assert (p.relevancia, p.prioridade) == (relevancia, prioridade)


@pytest.mark.parametrize(
    ("titulo", "descricao", "relevancia", "prioridade", "motivo"),
    [
        ("software developer", "We use Angular 18 and TypeScript", 3, 1, "+ Angular na descrição"),
        ("Full Stack Developer", "Spring Boot, Java 21, Angular", 3, 2, "+ Angular na descrição"),
        ("Backend Developer", "Java 17 and Kafka", 2, 3, "+ Java/Spring na descrição"),
        ("Senior Front-End Developer", "React, Next.js", 1, None, "+ Frontend em outra stack (React)"),  # noqa: E501
        ("Backend Software Engineer", "Python, FastAPI", 1, None, f"{CONTRA}Stack diferente: Python"),  # noqa: E501
        ("QA Analyst", "Angular e2e tests", 2, 4, "+ Angular na descrição"),
        ("software developer", "Great team", 1, None, "Stack não informada: conferir se usa Angular/Java"),  # noqa: E501
    ],
)  # fmt: skip
def test_descricao_define_a_stack(titulo, descricao, relevancia, prioridade, motivo):
    p = pontuar("bruno", titulo, descricao, hoje=HOJE)
    assert (p.relevancia, p.prioridade) == (relevancia, prioridade)
    assert motivo in p.motivos


def test_descricao_nao_promove_estagio():
    p = pontuar("bruno", "Developer intern", "Angular", hoje=HOJE)
    assert (p.relevancia, p.motivos) == (0, ["Estágio/júnior: fora do perfil sênior"])


# ---------------------------------------------------------------- Bruno: ajustes


def test_senioridade_e_competencias_do_cv_sobem_o_indice():
    p = pontuar("bruno", "Senior Angular Developer", "NgRx, design system and Cypress", hoje=HOJE)
    assert p.indice == "alto"
    assert p.motivos[:2] == ["+ Angular no título", "+ Nível sênior/lead"]
    assert "+ Do seu CV: design system, NgRx, Cypress" in p.motivos


def test_tech_lead_nao_e_gestao_mas_manager_e():
    lead = pontuar("bruno", "Angular Tech Lead", hoje=HOJE)
    gerente = pontuar("bruno", "Engineering Manager - Angular", hoje=HOJE)
    assert "+ Nível sênior/lead" in lead.motivos
    assert gerente.indice == "baixo"
    assert f"{CONTRA}Gestão de pessoas (não técnico)" in gerente.motivos


@pytest.mark.parametrize(
    ("descricao", "extras", "motivo"),
    [
        ("Must be a Canadian citizen.", {}, f"{CONTRA}Só cidadão/residente permanente"),
        ("We do not offer visa sponsorship", {}, f"{CONTRA}Só cidadão/residente permanente"),
        (None, {"so_cidadaos": True}, f"{CONTRA}Só cidadão/residente permanente"),
        ("Secret security clearance required", {}, f"{CONTRA}Exige habilitação de segurança"),
    ],
)
def test_barreiras_de_imigracao_penalizam(descricao, extras, motivo):
    p = pontuar("bruno", "Angular Developer", descricao, contexto=LMIA_RECENTE, hoje=HOJE,
                extras=extras)  # fmt: skip
    assert p.indice == "baixo"
    assert p.motivos[-1] == motivo  # pontos contra vão para o fim


def test_aceitar_sem_permis_da_bonus_so_ao_bruno():
    extras = {"aceita_sem_permis": True}
    bruno = pontuar("bruno", "Java developer", hoje=HOJE, extras=extras)
    monica = pontuar("monica", "administrative assistant", hoje=HOJE, extras=extras)
    assert bruno.indice == "medio"
    assert "+ Aceita quem não tem permis (provável LMIA)" in bruno.motivos
    assert monica.indice == "baixo"


# ---------------------------------------------------------------- Mônica


@pytest.mark.parametrize(
    ("titulo", "descricao", "relevancia"),
    [
        ("SAP MM Functional Consultant", None, 3),
        ("Analyste fonctionnel SAP SD", None, 3),
        ("SAP Consultant", "Support for procurement and order to cash", 3),
        ("SAP FICO Consultant", None, 2),
        ("Consultante SAP S/4HANA", None, 2),
        ("SAP Practice Manager", None, 2),  # relevância; a chefia pesa no índice
        ("Business Systems Analyst", None, 2),
        ("Business Analyst", "ERP implementation (SAP S/4HANA)", 3),
        ("Application Support Analyst", None, 2),
        ("Accounts Payable Clerk", "Data entry in SAP", 2),
        ("Accounts Payable Clerk", None, 1),
        ("Buyer", "Purchase orders in SAP MM", 2),
        ("Buyer", None, 0),
        ("Tax Analyst", None, 1),
        ("Adjointe administrative", None, 1),
        ("administrative assistant", None, 1),
        ("Receptionist", None, 0),
        ("SAP ABAP Developer", None, 0),
        ("Développeuse SAP", None, 0),
        ("SAP Basis Administrator", None, 0),
        ("SAP Security Analyst", None, 0),
        ("SAP SuccessFactors Consultant", None, 0),
        ("SAP Solution Architect", None, 0),
        ("software developer", None, 0),
    ],
)
def test_cargo_monica(titulo, descricao, relevancia):
    assert pontuar("monica", titulo, descricao, hoje=HOJE).relevancia == relevancia


def test_sap_tecnico_explica_a_exclusao():
    p = pontuar("monica", "SAP ABAP Developer", hoje=HOJE)
    assert p.motivos == ["SAP técnico/programação: fora do perfil funcional"]


def test_chefia_so_pelo_titulo():
    chefe = pontuar("monica", "SAP MM Lead Manager", "MM", contexto=LMIA_RECENTE, hoje=HOJE)
    assistente = pontuar("monica", "Executive Assistant", "Reports to the Director", hoje=HOJE)
    assert f"{CONTRA}Cargo de chefia" in chefe.motivos
    assert f"{CONTRA}Cargo de chefia" not in assistente.motivos


@pytest.mark.parametrize(
    ("descricao", "extras"),
    [
        ("Excellente maîtrise du français écrit et parlé", {}),
        ("Bilingue (français et anglais) obligatoire", {}),
        (None, {"idiomas": "French"}),
        (None, {"idiomas": "English and French"}),
    ],
)
def test_frances_avancado_penaliza_so_a_monica(descricao, extras):
    monica = pontuar("monica", "SAP MM Analyst", descricao, contexto=LMIA_RECENTE, hoje=HOJE,
                     extras=extras)  # fmt: skip
    bruno = pontuar("bruno", "Angular Developer", descricao, contexto=LMIA_RECENTE, hoje=HOJE,
                    extras=extras)  # fmt: skip
    assert f"{CONTRA}Exige francês avançado" in monica.motivos
    assert monica.indice == "medio"
    assert bruno.indice == "alto"


def test_ingles_ou_frances_nao_penaliza():
    p = pontuar("monica", "SAP MM Analyst", hoje=HOJE, extras={"idiomas": "English or French"})
    assert f"{CONTRA}Exige francês avançado" not in p.motivos


# ---------------------------------------------------------------- índice e empresa


def test_indice_alto_com_lmia_recente():
    p = pontuar("bruno", "Angular Developer", contexto=LMIA_RECENTE, hoje=HOJE)
    assert p.indice == "alto"
    assert "+ Empresa com LMIA recente (2026Q2)" in p.motivos


def test_indice_medio_sem_empresa_na_base():
    p = pontuar("bruno", "Angular Developer", hoje=HOJE)
    assert p.indice == "medio"
    assert "Empresa fora da base de LMIA/AIP" in p.motivos


def test_lmia_antigo_nao_da_bonus():
    p = pontuar("bruno", "software developer", contexto=LMIA_ANTIGO, hoje=HOJE)
    assert p.indice == "baixo"
    assert "Último LMIA antigo (2019Q1)" in p.motivos


def test_aip_so_conta_na_provincia_designada():
    aip = ContextoEmpresa(aip_provincias=("NS",), global_talent=True)
    em_ns = pontuar("monica", "Business Analyst", contexto=aip, grupo="atlantico",
                    provincia="NS", hoje=HOJE)  # fmt: skip
    em_nb = pontuar("monica", "Business Analyst", contexto=aip, grupo="atlantico",
                    provincia="NB", hoje=HOJE)  # fmt: skip
    assert em_ns.indice == "medio"
    assert "+ Designada no AIP (NS)" in em_ns.motivos
    assert em_nb.indice == "baixo"
    assert "Já usou o Global Talent Stream" in em_nb.motivos


def test_irrelevante_nao_calcula_empresa():
    p = pontuar("monica", "Truck driver", contexto=LMIA_RECENTE, hoje=HOJE)
    assert (p.relevancia, p.indice, p.motivos) == (0, "baixo", [])


def test_motivos_em_ordem_de_peso():
    p = pontuar("bruno", "Senior Full Stack Developer", "Angular, Java. Must be a Canadian citizen",
                contexto=LMIA_RECENTE, hoje=HOJE)  # fmt: skip
    assert p.motivos == [
        "+ Angular na descrição",
        "+ Fullstack Angular/Java",
        "+ Nível sênior/lead",
        "+ Empresa com LMIA recente (2026Q2)",
        f"{CONTRA}Só cidadão/residente permanente",
    ]
