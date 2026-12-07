-- Esquema inicial do Radar de Vagas Canadá.
-- Tabelas: pessoas, empresas (com apelidos e vínculos rurais), mapa cidade → grupo de PR,
-- fontes de vagas por empresa, vagas, acompanhamento por pessoa, eventos e execuções do coletor.

-- ---------------------------------------------------------------- pessoas

create table public.pessoa (
  id text primary key check (id in ('bruno', 'monica')),
  nome text not null,
  user_id uuid unique references auth.users (id) on delete set null
);
comment on table public.pessoa is 'Perfis que acompanham vagas; user_id liga ao login do Supabase Auth.';

-- ---------------------------------------------------------------- empresas

create table public.empresa (
  id bigint generated always as identity primary key,
  chave text not null unique,
  nome text not null,
  outros_nomes text[] not null default '{}',
  provincias text[] not null default '{}',
  provincia_principal text,
  cidades text[] not null default '{}',
  tipo_empresa text,
  primeiro_lmia text,
  ultimo_lmia text,
  ultimo_lmia_fim date,
  vagas_lmia integer not null default 0,
  programas_lmia text[] not null default '{}',
  global_talent boolean not null default false,
  aip_provincias text[] not null default '{}',
  principais_nocs text[] not null default '{}',
  ramo_estimado text,
  bruno_sugestao smallint not null default 0 check (bruno_sugestao between 0 and 3),
  bruno_nocs text[] not null default '{}',
  monica_sugestao smallint not null default 0 check (monica_sugestao between 0 and 3),
  monica_nocs text[] not null default '{}',
  site text,
  notas text,
  atualizado_em timestamptz not null default now()
);
comment on column public.empresa.chave is
  'Nome normalizado (coletor.nomes.chave): identificador estável entre reimportações.';

create table public.empresa_alias (
  alias_chave text primary key,
  empresa_id bigint not null references public.empresa (id) on delete cascade,
  origem text not null check (origem in ('lmia', 'aip', 'rural', 'manual', 'casamento')),
  criado_em timestamptz not null default now()
);
create index on public.empresa_alias (empresa_id);

create table public.comunidade_rural (
  id integer generated always as identity primary key,
  programa text not null check (programa in ('RCIP', 'FCIP')),
  nome text not null,
  provincia text not null,
  nocs_prioritarios text[] not null default '{}',
  url text,
  unique (programa, nome)
);

create table public.empresa_rural (
  empresa_id bigint not null references public.empresa (id) on delete cascade,
  comunidade_id integer not null references public.comunidade_rural (id) on delete cascade,
  primary key (empresa_id, comunidade_id)
);

-- ---------------------------------------------------------------- grupos de PR

create table public.cidade_grupo (
  cidade_chave text not null,
  provincia text not null,
  cidade text not null,
  grupo text not null
    check (grupo in ('quebec', 'grandes_cidades', 'atlantico', 'rural', 'remoto', 'outros')),
  regiao text,
  comunidade_id integer references public.comunidade_rural (id) on delete set null,
  primary key (cidade_chave, provincia)
);
comment on table public.cidade_grupo is
  'Mapa cidade → grupo de caminho de PR (e região, ex.: "Toronto e região").';

-- ---------------------------------------------------------------- fontes de vagas

create table public.fonte_empresa (
  id integer generated always as identity primary key,
  empresa_id bigint not null references public.empresa (id) on delete cascade,
  tipo text not null check (tipo in (
    'greenhouse', 'lever', 'ashby', 'smartrecruiters', 'workday', 'oracle', 'njoyn', 'jsonld', 'outro'
  )),
  slug text not null,
  url text,
  config jsonb not null default '{}',
  status text not null default 'pendente'
    check (status in ('pendente', 'ativa', 'quebrada', 'desativada')),
  origem text not null default 'descoberta' check (origem in ('descoberta', 'manual')),
  falhas_seguidas integer not null default 0,
  verificada_em timestamptz,
  ultimo_sucesso_em timestamptz,
  unique (tipo, slug)
);
create index on public.fonte_empresa (empresa_id);

-- ---------------------------------------------------------------- vagas

create table public.vaga (
  id bigint generated always as identity primary key,
  fonte text not null,
  externo_id text not null,
  url text not null,
  titulo text not null,
  empresa_nome text,
  empresa_id bigint references public.empresa (id) on delete set null,
  match_conf real check (match_conf between 0 and 1),
  cidade text,
  provincia text,
  grupo text
    check (grupo in ('quebec', 'grandes_cidades', 'atlantico', 'rural', 'remoto', 'outros')),
  regiao text,
  modalidade text check (modalidade in ('presencial', 'hibrido', 'remoto')),
  idioma text check (idioma in ('en', 'fr', 'bilingue')),
  salario text,
  descricao text,
  publicada_em date,
  primeira_vez timestamptz not null default now(),
  ultima_vez timestamptz not null default now(),
  fechada_em timestamptz,
  duplicata_de bigint references public.vaga (id) on delete set null,
  unique (fonte, externo_id)
);
create index on public.vaga (empresa_id);
create index on public.vaga (primeira_vez desc);

create table public.vaga_pessoa (
  vaga_id bigint not null references public.vaga (id) on delete cascade,
  pessoa_id text not null references public.pessoa (id),
  relevancia smallint not null default 0 check (relevancia between 0 and 3),
  indice text not null default 'baixo' check (indice in ('alto', 'medio', 'baixo')),
  motivos jsonb not null default '[]',
  indice_manual text check (indice_manual in ('alto', 'medio', 'baixo')),
  status text not null default 'novo' check (status in (
    'novo', 'interessante', 'cadastro_feito', 'aguardando_entrevista', 'entrevista_marcada',
    'recusado', 'sucesso', 'descartada'
  )),
  atualizado_em timestamptz not null default now(),
  primary key (vaga_id, pessoa_id)
);
create index on public.vaga_pessoa (pessoa_id, status);

create table public.evento (
  id bigint generated always as identity primary key,
  vaga_id bigint not null references public.vaga (id) on delete cascade,
  pessoa_id text not null references public.pessoa (id),
  tipo text not null check (tipo in ('status', 'indice', 'nota')),
  de text,
  para text,
  texto text,
  autor uuid default auth.uid(),
  criado_em timestamptz not null default now(),
  check (tipo <> 'nota' or texto is not null)
);
create index on public.evento (vaga_id, pessoa_id, criado_em desc);

create table public.execucao (
  id bigint generated always as identity primary key,
  fonte text not null,
  iniciada_em timestamptz not null default now(),
  terminada_em timestamptz,
  status text not null default 'rodando' check (status in ('rodando', 'ok', 'parcial', 'erro')),
  vagas_vistas integer not null default 0,
  vagas_novas integer not null default 0,
  erros integer not null default 0,
  detalhes jsonb not null default '{}'
);
create index on public.execucao (iniciada_em desc);

-- ---------------------------------------------------------------- gatilhos

create function public.tocar_atualizado_em() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.atualizado_em := now();
  return new;
end;
$$;

create trigger empresa_atualizado_em before update on public.empresa
  for each row execute function public.tocar_atualizado_em();
create trigger vaga_pessoa_atualizado_em before update on public.vaga_pessoa
  for each row execute function public.tocar_atualizado_em();

-- Toda mudança de status ou de índice manual vira um evento: o histórico não depende do app.
create function public.registrar_mudanca_vaga_pessoa() returns trigger
language plpgsql set search_path = '' as $$
begin
  if new.status is distinct from old.status then
    insert into public.evento (vaga_id, pessoa_id, tipo, de, para)
    values (new.vaga_id, new.pessoa_id, 'status', old.status, new.status);
  end if;
  if new.indice_manual is distinct from old.indice_manual then
    insert into public.evento (vaga_id, pessoa_id, tipo, de, para)
    values (new.vaga_id, new.pessoa_id, 'indice', old.indice_manual, new.indice_manual);
  end if;
  return new;
end;
$$;

create trigger vaga_pessoa_eventos after update on public.vaga_pessoa
  for each row execute function public.registrar_mudanca_vaga_pessoa();

-- ---------------------------------------------------------------- visões

-- Vaga do ponto de vista de uma pessoa, com o índice efetivo (manual tem prioridade).
create view public.v_vaga_pessoa with (security_invoker = true) as
select
  vp.pessoa_id, vp.status, vp.relevancia, vp.motivos,
  coalesce(vp.indice_manual, vp.indice) as indice_efetivo, vp.indice, vp.indice_manual,
  vp.atualizado_em,
  v.*,
  e.nome as empresa, e.ultimo_lmia, e.global_talent, e.aip_provincias,
  e.bruno_sugestao, e.monica_sugestao
from public.vaga_pessoa vp
join public.vaga v on v.id = vp.vaga_id
left join public.empresa e on e.id = v.empresa_id;
