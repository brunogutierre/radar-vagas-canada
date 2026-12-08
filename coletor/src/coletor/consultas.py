"""Buscas feitas nas fontes amplas (Job Bank e, depois, agregadores).

Cada consulta traz vagas; quem decide se a vaga interessa a cada perfil é a pontuação.
NOCs na versão 2021 (5 dígitos), a usada pelo Job Bank.
"""

from coletor.fontes.jobbank import Consulta

JOBBANK_BRUNO = (
    Consulta("noc-21234-web", {"fn21": "21234"}),
    Consulta("noc-21232-software-dev", {"fn21": "21232"}),
    Consulta("noc-21231-software-eng", {"fn21": "21231"}),
    Consulta("kw-angular", {"searchstring": "angular"}),
    Consulta("kw-java", {"searchstring": "java"}),
    Consulta("kw-full-stack", {"searchstring": "full stack"}),
)

JOBBANK_MONICA = (
    Consulta("noc-21221-business-systems", {"fn21": "21221"}),
    Consulta("noc-21222-info-systems", {"fn21": "21222"}),
    Consulta("noc-13110-admin-assistant", {"fn21": "13110"}),
    Consulta("noc-13100-admin-officer", {"fn21": "13100"}),
    Consulta("kw-sap", {"searchstring": "SAP"}),
)

# Programa Rural: ocupações do perfil da Mônica que aparecem nas listas prioritárias das
# comunidades (contabilidade, apoio de escritório). A busca é nacional (o Job Bank ignora a
# cidade na URL); o coletor só aproveita as vagas das comunidades (ver coletor.rural).
JOBBANK_RURAL = (
    Consulta(
        "rural-escritorio",
        {"fn21": ("12200", "14100", "14101", "14200", "14201", "13111")},
        so_rural=True,
    ),
)

# As consultas amplas vêm primeiro: uma vaga achada por elas não fica restrita ao Rural.
JOBBANK = JOBBANK_BRUNO + JOBBANK_MONICA + JOBBANK_RURAL
