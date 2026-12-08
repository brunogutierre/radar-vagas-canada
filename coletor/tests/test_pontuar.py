from datetime import date

import pytest

from coletor.pontuar import ContextoEmpresa, pontuar

HOJE = date(2026, 12, 6)
LMIA_RECENTE = ContextoEmpresa(ultimo_lmia="2026Q2", ultimo_lmia_fim=date(2026, 6, 30))
LMIA_ANTIGO = ContextoEmpresa(ultimo_lmia="2019Q1", ultimo_lmia_fim=date(2019, 3, 31))


# ---------------------------------------------------------------- Bruno


@pytest.mark.parametrize(
    ("titulo", "relevancia", "prioridade"),
    [
        ("Senior Angular Front-End Developer", 3, 1),
        ("Développeur Angular", 3, 1),
        ("Full Stack Developer (Angular / Java)", 3, 2),
        ("Angular + Spring Boot Developer", 3, 2),
        ("Senior Java Backend Developer", 3, 3),
        ("Développeur Java full stack", 3, 3),
        ("QA Analyst - Java", 2, 4),
        ("software developer", 2, None),
        ("Web Developer", 2, None),
        ("JavaScript Developer", 2, None),  # JavaScript não é Java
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
        ("software developer", "We use Angular 18 and TypeScript", 3, 1, "Angular (descrição)"),
        ("Full Stack Developer", "Spring Boot, Java 21, Angular", 3, 2, "Angular (descrição)"),
        ("Backend Developer", "Java 17 and Kafka", 3, 3, "Java (descrição)"),
        ("Backend Software Engineer", "Python, FastAPI", 1, None, "Stack diferente: Python"),
        (
            "Web developer",
            "React, Node.js and C#",
            1,
            None,
            "Stack diferente: .NET/C#, Node.js, React",
        ),
        ("QA Analyst", "Selenium with Java", 2, 4, "Java mencionado (descrição)"),
        ("software developer", "Great team, hybrid work", 2, None, None),
    ],
)
def test_descricao_define_a_stack(titulo, descricao, relevancia, prioridade, motivo):
    p = pontuar("bruno", titulo, descricao, hoje=HOJE)
    assert (p.relevancia, p.prioridade) == (relevancia, prioridade)
    if motivo:
        assert motivo in p.motivos


def test_descricao_nao_promove_estagio():
    assert pontuar("bruno", "Developer intern", "Angular", hoje=HOJE).relevancia == 0


# ---------------------------------------------------------------- Mônica


@pytest.mark.parametrize(
    ("titulo", "relevancia"),
    [
        ("SAP FICO Consultant", 3),
        ("Consultante SAP S/4HANA", 3),
        ("ERP Functional Analyst", 3),
        ("Business Systems Analyst", 2),
        ("Adjointe administrative", 2),
        ("administrative assistant", 2),
        ("Secrétaire-réceptionniste", 2),
        ("Receptionist", 1),
        ("SAP Practice Manager", 2),  # chefia: -1
        ("Office Manager", 0),  # "office manager" não é assistente; e chefia
        ("software developer", 0),
    ],
)
def test_cargo_monica(titulo, relevancia):
    assert pontuar("monica", titulo, hoje=HOJE).relevancia == relevancia


def test_monica_usa_descricao():
    assert pontuar("monica", "Consultant", "Implementation of SAP MM", hoje=HOJE).relevancia == 3


def test_chefia_na_descricao_nao_penaliza():
    p = pontuar("monica", "Executive Assistant", "Reports to the Director", hoje=HOJE)
    assert p.relevancia == 2


# ---------------------------------------------------------------- índice e empresa


def test_indice_alto_com_lmia_recente():
    p = pontuar("bruno", "Angular Developer", contexto=LMIA_RECENTE, hoje=HOJE)
    assert p.indice == "alto"
    assert "Empresa com LMIA recente (2026Q2)" in p.motivos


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
    em_ns = pontuar("monica", "Administrative assistant", contexto=aip, grupo="atlantico",
                    provincia="NS", hoje=HOJE)  # fmt: skip
    em_nb = pontuar("monica", "Administrative assistant", contexto=aip, grupo="atlantico",
                    provincia="NB", hoje=HOJE)  # fmt: skip
    assert em_ns.indice == "medio"
    assert "Designada no AIP (NS)" in em_ns.motivos
    assert em_nb.indice == "baixo"
    assert "Já usou o Global Talent Stream" in em_nb.motivos


def test_irrelevante_nao_calcula_empresa():
    p = pontuar("monica", "Truck driver", contexto=LMIA_RECENTE, hoje=HOJE)
    assert (p.relevancia, p.indice, p.motivos) == (0, "baixo", [])


def test_aceitar_sem_permis_da_bonus_so_ao_bruno():
    bruno = pontuar("bruno", "software developer", hoje=HOJE, aceita_sem_permis=True)
    monica = pontuar("monica", "administrative assistant", hoje=HOJE, aceita_sem_permis=True)
    assert bruno.indice == "medio"
    assert "Aceita candidatos sem permis (provável LMIA)" in bruno.motivos
    assert monica.indice == "baixo"
