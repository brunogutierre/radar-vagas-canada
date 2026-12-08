-- Leitura explícita para usuários logados.
--
-- Desde 30/05/2026 os projetos novos do Supabase não concedem mais privilégios automáticos
-- em tabelas novas do esquema public aos papéis da Data API (anon/authenticated). Sem
-- SELECT, o site recebia "permission denied" (42501) ao ler v_vaga_pessoa.
-- Ref.: https://supabase.com/changelog/45329-breaking-change-tables-not-exposed-to-data-and-graphql-api-automatically
--
-- Continua valendo o modelo de 20261206000100_acesso_rls.sql: o SELECT só libera o acesso
-- à tabela; quem enxerga as linhas é a RLS (somente membros cadastrados em pessoa).
-- anon segue sem nenhum privilégio. Idempotente em projetos antigos, que já tinham o grant.

grant usage on schema public to authenticated;
grant select on all tables in schema public to authenticated;
