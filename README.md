# Radar de Vagas Canadá

Sistema pessoal que procura todos os dias vagas de emprego no Canadá em empresas com histórico de contratar estrangeiros. As vagas ficam organizadas por perfil e por caminho de residência permanente, e o sistema acompanha cada candidatura.

> Status: **em desenvolvimento**. Este README registra a arquitetura e as decisões; ele é atualizado a cada fase.

## Objetivo

- Encontrar vagas novas, de madrugada e sem custo de IA, em empresas que já receberam LMIA positiva ou são designadas no Programa de Imigração do Atlântico (AIP) ou nos pilotos rurais (RCIP/FCIP).
- Mostrar as vagas numa página por perfil, com:
  - empresa e contexto (último LMIA, AIP, Global Talent Stream);
  - link para se inscrever;
  - índice de interesse: alto, médio ou baixo.
- Agrupar as vagas pelo caminho de PR possível: Quebec, Grandes cidades (Express Entry), Atlântico (AIP), Rural (RCIP/FCIP), Remoto e Outros.
- Registrar status (cadastro feito, aguardando entrevista, recusado, sucesso…) e anotações por vaga.

## Arquitetura

```
GitHub Actions (cron diário + execução manual)
  └─ coletor (Python) ──(pooler Postgres, service role)──► Supabase (Postgres + Auth + RLS)
                                                                  ▲
GitHub Pages: app Angular ──(supabase-js, anon key, login)────────┤
                                                                  │
Gmail: alertas de vaga ──(Apps Script, chave pública + segredo)───┘
```

| Pasta | Conteúdo |
|---|---|
| `coletor/` | Pacote Python: adaptadores de fontes, normalização, casamento de empresas, pontuação, gravação |
| `web/` | App Angular (SPA estática) |
| `supabase/migrations/` | Esquema do banco e políticas de acesso (RLS) |
| `apps-script/` | Script do Gmail que envia os alertas de vaga para o banco ([guia](apps-script/README.md)) |
| `.github/workflows/` | CI, coleta diária, deploy do site |

## Como a coleta funciona

O ponto mais difícil do sistema: são milhares de empresas-alvo, e cada uma publica vagas num lugar diferente (Workday, Greenhouse, Lever, Oracle, SmartRecruiters, site próprio, só LinkedIn…). Por isso o coletor combina duas estratégias.

1. **Busca por cargo, depois casa a empresa com a base.** Consulta fontes amplas por palavra-chave e ocupação (NOC) e depois casa o nome do empregador com a base de empresas.
   - Job Bank (busca pública do governo, por NOC e palavra-chave, últimas 48 h). Empregadores que pedem LMIA em geral precisam anunciar lá, e o site também agrega Indeed, Talent.com e outros parceiros.
   - Agregadores com API gratuita: Adzuna e Jooble.
   - Alertas por e-mail do LinkedIn, Indeed, Jobillico, Talent.com e Eluta. Um Apps Script no Gmail envia cada alerta para a tabela `alerta_email` ([guia](apps-script/README.md)), e o coletor extrai as vagas. Workopolis e Glassdoor ficaram de fora porque hoje repetem as vagas do Indeed ([Wikipedia](https://en.wikipedia.org/wiki/Workopolis), [Glassdoor](https://www.glassdoor.ca/about/onelogin/)).
2. **Vigiar empresas prioritárias.** Greenhouse, Lever, Ashby e SmartRecruiters publicam a lista de vagas de cada empresa em JSON público.
   - **Descoberta** (`descobrir-ats`): toda noite, procura o quadro de mais 100 empresas, as de maior sugestão primeiro. Tenta slugs derivados do nome.
     - Um quadro só é aceito se tiver vaga no Canadá e o nome da empresa na plataforma conferir.
     - Quando a plataforma não informa o nome, o slug precisa ser o nome inteiro, o que evita homônimos como "double".
     - Uma empresa procurada só é procurada de novo depois de 180 dias.
   - **Coleta** (`coletar-ats`): lê a lista completa de cada quadro achado.
     - As vagas já vêm com a descrição, então não é preciso ler a página de cada uma.
     - As vagas que saem da lista ganham `fechada_em`.
     - Um quadro com 3 falhas seguidas vira `quebrada`.
   - **Workday:** usado por várias grandes empresas (CGI, Desjardins, Ubisoft), não tem slug previsível. Pode ser cadastrado à mão em `fonte_empresa` numa próxima etapa.

**Rodada noturna** (`.github/workflows/coletar.yml`, 08:00 UTC, ou manual em *Actions → Coletar vagas*):
1. roda as consultas de cada perfil (`coletor/src/coletor/consultas.py`); uma consulta com falha não derruba as outras;
2. vagas já conhecidas só têm `ultima_vez` atualizada;
3. vagas novas são avaliadas pelo título; as relevantes têm a página completa lida (descrição, título original, "quem pode se candidatar") e são reavaliadas;
4. grava vaga e pontuação por perfil, sem tocar em status, índice manual e notas;
5. registra a rodada na tabela `execucao` (status `ok`, `parcial` ou `erro`).

Sem o segredo `RADAR_DB_URL`, o workflow termina sem fazer nada (útil em forks).

A pontuação é **determinística** (regras sobre título, descrição e contexto da empresa) e guarda os "motivos" de cada nota, que aparecem na interface.

### Regras de avaliação (tiradas dos currículos)

`índice = relevância do cargo (0–3) + ajustes + bônus da empresa`. Resultado: **alto** ≥ 4, **médio** = 3, **baixo** ≤ 2. Relevância 0 não aparece.

**Bruno** (sênior; Angular moderno, design system, web components; Java/Spring; permis fechado):

| Sinal | Efeito |
|---|---|
| Angular (título ou descrição) | relevância 3; com Java/fullstack, prioridade 2 |
| Java/Spring fullstack · backend · só citado | relevância 3 · 2 · 1 |
| Frontend em outra stack (React, Vue) | relevância 1 |
| Outra stack no título (Python, .NET, ABAP…) · júnior/estágio | não aparece |
| Sênior, lead, staff, principal, architect | +1 |
| Competências do CV na descrição (design system, NgRx, web components, Nx, Cypress…) | +1 |
| Aceita quem não tem permis / LMIA / sponsorship | +1 |
| Gestão de pessoas (manager, director; tech lead não conta) | −2 |
| Só cidadão/residente permanente, sem sponsorship, habilitação Secret | −2 |

**Mônica** (analista funcional SAP MM/SD, não programadora; fiscal com SAP; francês em francização):

| Sinal | Efeito |
|---|---|
| SAP funcional com módulo (MM, SD, P2P, O2C, compras, supply chain) | relevância 3 |
| SAP/ERP sem módulo · analista de negócios/sistemas, suporte de aplicações | relevância 2 (3 se a descrição citar SAP/ERP) |
| Contas a pagar/receber · compras · fiscal | relevância 2 com SAP/ERP; 1 sem (compras sem SAP não aparece) |
| Administrativo | relevância 1 (alternativa) |
| SAP técnico: ABAP, BASIS, segurança, arquitetura, SuccessFactors, desenvolvimento | não aparece |
| Chefia no título | −1 |
| Exige francês avançado (texto ou idioma "French" no Job Bank) | −1 |

**Empresa** (os dois): LMIA nos últimos 2 anos +1; designada no AIP na província da vaga +1.

Os motivos são gravados com prefixo de sentido (`+` a favor, `−` contra, sem prefixo informativo), em ordem de peso; o site mostra os mais fortes no cartão.

Depois de mudar as regras, rode **Actions → Coletar vagas → repontuar** (ou `python -m coletor repontuar`): recalcula as vagas gravadas sem perder status, índice manual e anotações, e tira de cada perfil só as vagas que ficaram irrelevantes e que ninguém tocou.

### Programa Rural (RCIP) e Rural Francophone (FCIP)

Para residência permanente por esses programas, a oferta precisa vir de uma **empresa designada** pela comunidade e estar numa **ocupação prioritária** (NOC) dela ([IRCC](https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/rural-franco-pilots.html)). Não há lista central: cada comunidade publica as suas no próprio site.

- `coletor/src/coletor/dados/comunidades_rurais.json`: as 18 comunidades (14 RCIP e 6 FCIP; Sudbury e Timmins nos dois), com municípios, NOCs prioritários por programa, site e situação do intake. Fontes e data da leitura no arquivo.
- `coletor/src/coletor/dados/empresas_designadas.csv`: empresas designadas das comunidades que publicam a lista, com a data de cada lista.
- Cada vaga recebe `rural`:
  - `designada`: empresa da lista;
  - `ocupacao`: NOC prioritário;
  - `comunidade`: só o local.
- O NOC vem da página da vaga no Job Bank.
- Uma consulta nacional de ocupações de escritório e contabilidade traz as vagas dessas comunidades. O Job Bank ignora a cidade na URL de busca, então o coletor descarta as que não são de uma comunidade.
- As listas mudam todo ano. As de 2027 saem a partir de janeiro, e o RCIP vira programa permanente em 2027. Para atualizar:
  1. edite o JSON e o CSV;
  2. rode **repontuar**.
- As listas de empresas designadas servem só para cruzar com vagas **publicadas**. As comunidades pedem que candidatos não contatem as empresas da lista diretamente.

## Decisões de projeto

| Decisão | Por quê |
|---|---|
| **Coletor em Python, sem IA na rotina diária** | Milhares de consultas por dia sairiam caras com IA. Python tem o melhor ecossistema para HTTP e parsing (httpx, rapidfuzz, JSON-LD) e reaproveita a normalização de nomes já usada na base de empresas. |
| **Alertas por e-mail via Apps Script no Gmail do dono** | É o único caminho permitido para LinkedIn e Indeed, que proíbem raspagem. Dispensa e-mail novo e senha de app. O script só entrega o e-mail; a extração fica no coletor, testada, para que uma mudança de layout se resolva no repositório. A entrada no banco usa um segredo próprio e só insere. |
| **GitHub Actions + Supabase + GitHub Pages** | Custo zero, sem servidor para manter e acesso pelo celular de qualquer lugar. O computador pessoal não precisa ficar ligado de madrugada. |
| **Supabase com RLS** | Postgres de verdade, com login e regras de acesso no banco. O site só usa a chave pública (anon); a chave de serviço fica nos Secrets do GitHub e é usada só pelo coletor. |
| **Sem scraping de LinkedIn e Indeed** | Os termos de uso proíbem robôs, e a conta pode ser bloqueada. O coletor lê os alertas de vaga que chegam por e-mail (IMAP, somente leitura) e não segue os links. |
| **APIs e feeds públicos, com boa conduta** | Limite de requisições por host, cache HTTP (ETag), backoff, robots.txt e consultas leves (uma busca por empresa por dia). |
| **Chave natural para empresas** | O identificador da empresa é o nome normalizado (sem acentos, pontuação e sufixos como Inc/Ltd), mais uma tabela de apelidos. Isso permite reimportar as listas oficiais sem quebrar vínculos. |
| **Dados pessoais fora do git** | O repositório é público. Anotações, status e listas de trabalho ficam só no banco, protegidos por login. As fixtures de teste são sintéticas. |
| **Angular 22 com design system próprio em SCSS** | Mesmo design ("Canopy") do projeto [hire-gts-quebec](https://github.com/brunogutierre/hire-gts-quebec): tokens CSS, claro e escuro, mobile-first, acessível. |

## Stack

- **Coletor:** Python 3.13, httpx, rapidfuzz, psycopg, pytest, ruff.
- **Banco:** Supabase (Postgres 15+, Auth, RLS).
- **Web:** Angular 22 (standalone, OnPush, signals), SCSS, Vitest, ESLint e Prettier.
- **CI/CD:** GitHub Actions e GitHub Pages.

## Como rodar e testar

### Coletor

```bash
cd coletor
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/pytest --cov          # cobertura mínima de 80%
```

O CI (`.github/workflows/ci.yml`) roda os mesmos passos em cada PR.

**Carga das empresas.** A base de empresas (`empresas.db`) é gerada fora deste repositório, a partir das listas oficiais de LMIA e AIP. Ela não é versionada.

```bash
export RADAR_DB_URL=postgresql://…   # service role; no Supabase, o "Session pooler" (porta 5432, IPv4)
coletor/.venv/bin/python -m coletor seed --base /caminho/empresas.db
```

Entram cerca de 94 mil empresas, uns 70 MB no banco, que se encaixam em pelo menos um destes critérios:
- sugestão ≥ 2 para algum dos perfis;
- designadas no AIP;
- com LMIA nos últimos 3 anos, em qualquer ocupação. Para quem tem permis fechado, um empregador acostumado a pedir LMIA já é um sinal forte.

**Coleta.**

```bash
coletor/.venv/bin/python -m coletor coletar --dry-run   # só imprime; sem RADAR_DB_URL nem lê o banco
coletor/.venv/bin/python -m coletor coletar             # grava (precisa de RADAR_DB_URL)
coletor/.venv/bin/python -m coletor coletar --carga-inicial --limite-detalhes 300
```

O Job Bank pede 5 s entre requisições (robots.txt). Por isso, a leitura das páginas de vaga tem limite por rodada (`--limite-detalhes`, padrão 120, cerca de 10 min).

### Web (Angular)

```bash
cd web
npm ci
npm start                 # http://localhost:4200/radar-vagas-canada/
npm run lint && npm run format:check
npm run test:ci           # Vitest, cobertura mínima de 80%
npm run build
```

- **Base visual copiada do hire-gts-quebec:** `src/styles/` (tokens "Canopy", base, layout, botões, fontes), `public/fonts/` e o componente de ícones.
- **Padrões:** componentes standalone, `OnPush`, signals, parâmetros de rota como `input()` e páginas carregadas sob demanda.
- **Sem SSR e sem i18n:** o app fica atrás de login (não há o que pré-renderizar para busca) e é usado só em português.

**Publicação.** `.github/workflows/deploy.yml` publica o site no GitHub Pages a cada merge na `main` que mexe em `web/`. Também dá para disparar à mão.
- A URL e a chave pública do Supabase vêm das *Variables* `SUPABASE_URL` e `SUPABASE_CHAVE` do repositório e viram `config.json` no build.
- Sem elas, o site publicado é a **demonstração**, com vagas e empresas fictícias.
- A chave pública pode ficar exposta: quem protege os dados é a RLS, e só os dois logins cadastrados em `pessoa` leem alguma coisa.

### Banco (migrações e regras de acesso)

As migrações ficam em `supabase/migrations/`. Os testes aplicam as migrações num Postgres descartável, com um stub mínimo do ambiente Supabase (`supabase/tests/stub_supabase.sql`: papéis `anon`, `authenticated` e `service_role`, `auth.uid()`). Eles verificam as regras de acesso de cada papel.

```bash
podman run -d --name radar-pg -e POSTGRES_PASSWORD=teste -p 54329:5432 postgres:17   # ou docker
export RADAR_PG_TESTE=postgresql://postgres:teste@127.0.0.1:54329/postgres
coletor/.venv/bin/pytest supabase/tests
```

**Modelo de acesso:**

| Papel | Pode |
|---|---|
| `anon` (sem login) | Nada |
| Usuário logado sem perfil em `pessoa` | Nada (consultas voltam vazias) |
| Membro (Bruno ou Mônica) | Ler tudo. Mudar status e índice manual das vagas, registrar notas, anotar empresas (`notas`, `site`) e cadastrar ou corrigir fontes de vagas |
| `service_role` (coletor) | Tudo; a chave fica só nos Secrets do GitHub |

- Toda mudança de status ou de índice gera automaticamente um registro em `evento`, por gatilho no banco.
- O histórico não pode ser apagado pelo app.

As instruções do site são adicionadas quando essa parte for implementada.

## Fontes de dados

- [Positive LMIA Employers List (ESDC, dados abertos)](https://open.canada.ca/data/en/dataset/90fed587-1364-4f33-a9ee-208181dc0b97)
- Listas de empresas designadas do AIP (NB, NS, PE, NL) e dos pilotos rurais (RCIP/FCIP)
- [Job Bank](https://www.jobbank.gc.ca/)

## Licença

[MIT](LICENSE)
