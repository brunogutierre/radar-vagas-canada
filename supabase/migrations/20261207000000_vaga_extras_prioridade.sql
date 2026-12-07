-- Dados extras das fontes (origem do anúncio, quem pode se candidatar, site da empresa...)
-- e prioridade do perfil (Bruno: 1 frontend Angular ... 4 outra vaga com Angular/Java).

-- Os dois perfis são fixos (check em pessoa.id): o coletor grava vaga_pessoa mesmo antes
-- de alguém ligar o login (user_id é preenchido depois, no painel do Supabase).
insert into public.pessoa (id, nome) values ('bruno', 'Bruno'), ('monica', 'Mônica')
on conflict (id) do nothing;

alter table public.vaga add column extras jsonb not null default '{}';
alter table public.vaga_pessoa add column prioridade smallint check (prioridade between 1 and 4);

-- A visão expande v.* na criação: recriar para incluir as colunas novas.
drop view public.v_vaga_pessoa;
create view public.v_vaga_pessoa with (security_invoker = true) as
select
  vp.pessoa_id, vp.status, vp.relevancia, vp.prioridade, vp.motivos,
  coalesce(vp.indice_manual, vp.indice) as indice_efetivo, vp.indice, vp.indice_manual,
  vp.atualizado_em,
  v.*,
  e.nome as empresa, e.ultimo_lmia, e.global_talent, e.aip_provincias,
  e.bruno_sugestao, e.monica_sugestao
from public.vaga_pessoa vp
join public.vaga v on v.id = vp.vaga_id
left join public.empresa e on e.id = v.empresa_id;

-- O Supabase concede privilégios padrão a objetos novos: manter o modelo de acesso.
revoke all on public.v_vaga_pessoa from anon;
revoke insert, update, delete, truncate on public.v_vaga_pessoa from authenticated;
