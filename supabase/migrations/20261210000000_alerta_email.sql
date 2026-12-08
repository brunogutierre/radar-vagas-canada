-- Alertas de vaga por e-mail (LinkedIn, Indeed, Jobillico, Talent.com, Eluta).
-- Um Google Apps Script no Gmail do Bruno envia cada alerta para receber_alerta(); o coletor
-- lê os pendentes na rodada noturna e extrai as vagas. Ver apps-script/README.md.
--
-- Acesso:
--   * o script usa a chave pública (papel anon) e um segredo próprio, guardado só como hash;
--   * receber_alerta só insere (e ignora repetidos); anon não lê nem altera a tabela;
--   * o site não precisa dos alertas: nenhum acesso para authenticated.

-- Esquema fora da API (o Supabase só expõe public): guarda o hash do segredo.
create schema if not exists privado;
revoke all on schema privado from public;

create table privado.segredo (
  nome text primary key,
  hash bytea not null,
  criado_em timestamptz not null default now()
);

-- Gera (ou troca) o segredo do script e devolve o valor uma única vez.
-- Rode no SQL Editor: select privado.gerar_segredo_alertas();
create function privado.gerar_segredo_alertas() returns text
language plpgsql set search_path = '' as $$
declare
  -- dois UUID v4 = 244 bits aleatórios (gen_random_uuid usa o gerador forte do Postgres)
  segredo text := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
begin
  insert into privado.segredo (nome, hash)
  values ('alertas', sha256(convert_to(segredo, 'UTF8')))
  on conflict (nome) do update set hash = excluded.hash, criado_em = now();
  return segredo;
end
$$;
revoke all on function privado.gerar_segredo_alertas() from public;

create table public.alerta_email (
  id bigint generated always as identity primary key,
  -- id da mensagem no Gmail: o script reenvia sem medo (on conflict do nothing)
  mensagem_id text not null constraint alerta_email_mensagem_unica unique,
  remetente text not null,
  assunto text,
  recebido_em timestamptz not null,
  html text not null,
  criado_em timestamptz not null default now(),
  -- preenchidos pelo coletor
  processado_em timestamptz,
  vagas integer,
  erro text
);
comment on table public.alerta_email is
  'Alertas de vaga recebidos por e-mail, à espera do coletor (processado_em null).';
create index on public.alerta_email (criado_em) where processado_em is null;

alter table public.alerta_email enable row level security;
-- Sem políticas: só o dono (coletor, pela URL de administrador) lê e atualiza.
revoke all on public.alerta_email from anon, authenticated;

-- Domínios aceitos como remetente (segunda barreira, além do filtro do Gmail).
create function privado.remetente_aceito(remetente text) returns boolean
language sql immutable set search_path = '' as $$
  select coalesce(
    lower(substring(remetente from '@([A-Za-z0-9.-]+)>?\s*$'))
      ~ '(^|\.)(linkedin\.com|indeed\.com|jobillico\.com|talent\.com|eluta\.ca)$',
    false
  )
$$;
revoke all on function privado.remetente_aceito(text) from public;

create function public.receber_alerta(
  segredo text,
  mensagem_id text,
  remetente text,
  assunto text,
  recebido_em timestamptz,
  html text
) returns text
language plpgsql security definer set search_path = '' as $$
declare
  esperado bytea;
begin
  select s.hash into esperado from privado.segredo s where s.nome = 'alertas';
  if esperado is null
     or receber_alerta.segredo is null
     or sha256(convert_to(receber_alerta.segredo, 'UTF8')) <> esperado then
    raise exception 'segredo inválido' using errcode = '28000';
  end if;
  if not privado.remetente_aceito(receber_alerta.remetente) then
    raise exception 'remetente não aceito: %', receber_alerta.remetente using errcode = '22023';
  end if;
  if length(receber_alerta.html) > 2000000 then
    raise exception 'e-mail grande demais (% caracteres)', length(receber_alerta.html)
      using errcode = '22001';
  end if;

  insert into public.alerta_email (mensagem_id, remetente, assunto, recebido_em, html)
  values (
    receber_alerta.mensagem_id, receber_alerta.remetente, receber_alerta.assunto,
    receber_alerta.recebido_em, receber_alerta.html
  )
  on conflict on constraint alerta_email_mensagem_unica do nothing;
  return case when found then 'novo' else 'repetido' end;
end
$$;
comment on function public.receber_alerta is
  'Chamada pelo Apps Script do Gmail (POST /rest/v1/rpc/receber_alerta com a chave pública).';

-- O Supabase concede execute em funções novas a anon e authenticated por padrão: restringir.
revoke all on function public.receber_alerta(text, text, text, text, timestamptz, text)
  from public, anon, authenticated;
grant execute on function public.receber_alerta(text, text, text, text, timestamptz, text)
  to anon;
