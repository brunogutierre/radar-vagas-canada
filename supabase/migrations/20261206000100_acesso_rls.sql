-- Regras de acesso.
--
-- Modelo: só os perfis cadastrados em `pessoa` (ligados a um login) acessam os dados.
--   * anon (sem login): nada.
--   * authenticated + membro: lê tudo; escreve só o acompanhamento (vaga_pessoa, evento),
--     as notas/site da empresa e as fontes de vagas (correções manuais).
--   * service_role (coletor, nos Secrets do GitHub): ignora RLS.
--
-- Defesa em camadas: RLS em todas as tabelas + privilégios de coluna (o Supabase concede
-- tudo a anon/authenticated por padrão; aqui retiramos o que não deve existir).

create function public.eh_membro() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.pessoa where user_id = auth.uid());
$$;
comment on function public.eh_membro() is
  'Verdadeiro se o usuário logado é um dos perfis cadastrados. security definer evita recursão na RLS de pessoa.';

revoke all on function public.eh_membro() from public, anon;
grant execute on function public.eh_membro() to authenticated;

-- ---------------------------------------------------------------- privilégios

revoke all on all tables in schema public from anon;
revoke insert, update, delete, truncate on all tables in schema public from authenticated;

grant update (status, indice_manual) on public.vaga_pessoa to authenticated;
grant insert on public.evento to authenticated;
grant update (notas, site) on public.empresa to authenticated;
grant insert (empresa_id, tipo, slug, url, config, status, origem) on public.fonte_empresa
  to authenticated;
grant update (tipo, slug, url, config, status) on public.fonte_empresa to authenticated;

-- ---------------------------------------------------------------- RLS

alter table public.pessoa enable row level security;
alter table public.empresa enable row level security;
alter table public.empresa_alias enable row level security;
alter table public.comunidade_rural enable row level security;
alter table public.empresa_rural enable row level security;
alter table public.cidade_grupo enable row level security;
alter table public.fonte_empresa enable row level security;
alter table public.vaga enable row level security;
alter table public.vaga_pessoa enable row level security;
alter table public.evento enable row level security;
alter table public.execucao enable row level security;

-- Leitura para membros em todas as tabelas
create policy membro_le on public.pessoa for select to authenticated using (public.eh_membro());
create policy membro_le on public.empresa for select to authenticated using (public.eh_membro());
create policy membro_le on public.empresa_alias for select to authenticated using (public.eh_membro());
create policy membro_le on public.comunidade_rural for select to authenticated using (public.eh_membro());
create policy membro_le on public.empresa_rural for select to authenticated using (public.eh_membro());
create policy membro_le on public.cidade_grupo for select to authenticated using (public.eh_membro());
create policy membro_le on public.fonte_empresa for select to authenticated using (public.eh_membro());
create policy membro_le on public.vaga for select to authenticated using (public.eh_membro());
create policy membro_le on public.vaga_pessoa for select to authenticated using (public.eh_membro());
create policy membro_le on public.evento for select to authenticated using (public.eh_membro());
create policy membro_le on public.execucao for select to authenticated using (public.eh_membro());

-- Escritas permitidas (as colunas já estão limitadas pelos privilégios acima)
create policy membro_atualiza on public.vaga_pessoa for update to authenticated
  using (public.eh_membro()) with check (public.eh_membro());

create policy membro_registra on public.evento for insert to authenticated
  with check (public.eh_membro() and autor = auth.uid());

create policy membro_anota on public.empresa for update to authenticated
  using (public.eh_membro()) with check (public.eh_membro());

create policy membro_cadastra on public.fonte_empresa for insert to authenticated
  with check (public.eh_membro() and origem = 'manual');
create policy membro_corrige on public.fonte_empresa for update to authenticated
  using (public.eh_membro()) with check (public.eh_membro());
