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
| `coletor.cli` | Linha de comando (`python -m coletor …`) |

## Comandos

```bash
export RADAR_DB_URL=postgresql://…   # URL do Postgres com service role (Supabase: pooler, porta 6543)
python -m coletor seed --base /caminho/empresas.db [--dry-run]
```

O `seed` é idempotente:
- atualiza os dados oficiais das empresas;
- preserva `notas` e `site`, editados no app;
- recria só os apelidos de origem LMIA/AIP.
