# coletor

Pacote Python que busca vagas, normaliza, casa com a base de empresas, pontua e grava no banco. Visão geral e decisões no [README principal](../README.md).

## Desenvolvimento

```bash
cd coletor
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/pytest --cov
```

## Módulos

| Módulo | Função |
|---|---|
| `coletor.nomes` | Normalização de nomes de empresas (`chave`, razão social × nome comercial, apelidos) |
| `coletor.seed` | Carga das empresas relevantes da base local (`empresas.db`) no banco |
| `coletor.http` | Cliente HTTP educado: intervalo por host, novas tentativas em 429/5xx, `Retry-After` |
| `coletor.modelos` | `VagaBruta`, o formato comum que toda fonte devolve |
| `coletor.fontes.jobbank` | Busca e página de vaga do Job Bank (HTML; TLS 1.2 por incompatibilidade do servidor) |
| `coletor.consultas` | Consultas de cada perfil (NOCs e palavras-chave) |
| `coletor.grupos` | Cidade/província → grupo de caminho de PR (Quebec, grandes cidades, Atlântico…) |
| `coletor.casar` | Casa o nome do empregador com a base (exato, apelido, razão social, similaridade) |
| `coletor.pontuar` | Relevância, prioridade, índice e motivos por perfil (regras, sem IA) |
| `coletor.repo` | Leitura e gravação no banco (nunca sobrescreve o que é editado no app) |
| `coletor.coletar` | Orquestra a rodada: buscar → avaliar → detalhar → gravar |
| `coletor.repontuar` | Recalcula a pontuação das vagas gravadas depois de mudar as regras |
| `coletor.cli` | Linha de comando (`python -m coletor …`) |

## Comandos

```bash
export RADAR_DB_URL=postgresql://…   # URL do Postgres com service role (Supabase: "Session pooler", porta 5432)
python -m coletor seed --base /caminho/empresas.db [--dry-run]
python -m coletor coletar [--dry-run] [--carga-inicial] [--limite-detalhes N]
python -m coletor repontuar [--dry-run]   # depois de mudar as regras de pontuação
```

Os testes de banco (`test_seed`, `test_repo`, `test_repontuar`) precisam de `RADAR_PG_TESTE` apontando para um Postgres descartável; sem ela, são pulados.

O `seed` é idempotente:
- atualiza os dados oficiais das empresas;
- preserva `notas` e `site`, editados no app;
- recria só os apelidos de origem LMIA/AIP.
