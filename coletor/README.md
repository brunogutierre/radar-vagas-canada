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
