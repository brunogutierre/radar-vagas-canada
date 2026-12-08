-- Imita o mínimo do ambiente Supabase num Postgres comum, para testar migrações e RLS
-- localmente e no CI sem a Supabase CLI/Docker:
--   * papéis anon, authenticated e service_role (este ignora RLS);
--   * esquema auth com auth.users e auth.uid() lendo o claim "sub" do JWT;
--   * privilégios padrão dos projetos criados a partir de 30/05/2026: tabelas e sequências
--     novas do public NÃO são concedidas a anon/authenticated (as migrações concedem
--     explicitamente o que for preciso).

-- Papéis valem para o servidor inteiro: só cria se ainda não existirem.
do $$
begin
  if not exists (select from pg_roles where rolname = 'anon') then
    create role anon nologin noinherit;
  end if;
  if not exists (select from pg_roles where rolname = 'authenticated') then
    create role authenticated nologin noinherit;
  end if;
  if not exists (select from pg_roles where rolname = 'service_role') then
    create role service_role nologin noinherit bypassrls;
  end if;
end
$$;

create schema auth;
create table auth.users (id uuid primary key, email text);

create function auth.uid() returns uuid language sql stable as $$
  select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
$$;

grant usage on schema auth to anon, authenticated, service_role;
grant execute on function auth.uid() to anon, authenticated, service_role;
grant usage on schema public to anon, authenticated, service_role;

alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;
alter default privileges in schema public grant all on functions to anon, authenticated, service_role;
