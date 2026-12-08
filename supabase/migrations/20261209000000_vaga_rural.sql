-- Programa Rural (RCIP) e Rural Francophone (FCIP): elegibilidade calculada pelo coletor
-- a partir dos dados públicos de cada comunidade (coletor/src/coletor/dados).
--   designada  = empresa da lista de designadas da comunidade (e ocupação prioritária)
--   ocupacao   = ocupação (NOC) prioritária na comunidade
--   comunidade = só o local bate
alter table public.vaga
  add column rural text check (rural in ('designada', 'ocupacao', 'comunidade')),
  add column rural_comunidade text;
comment on column public.vaga.rural_comunidade is 'Ex.: "Timmins e região (FCIP)".';
create index on public.vaga (rural) where rural is not null;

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

-- Mesmo modelo de acesso de antes (ver 20261208000000_grants_data_api.sql).
revoke all on public.v_vaga_pessoa from anon;
revoke insert, update, delete, truncate on public.v_vaga_pessoa from authenticated;
grant select on public.v_vaga_pessoa to authenticated;
