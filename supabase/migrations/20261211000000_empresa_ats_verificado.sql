-- Descoberta das plataformas de recrutamento (coletor descobrir-ats): marca quando cada
-- empresa foi procurada, para a rodada seguinte seguir com as próximas e para refazer a
-- busca depois de alguns meses (empresas trocam de plataforma).
alter table public.empresa add column ats_verificado_em timestamptz;
comment on column public.empresa.ats_verificado_em is
  'Última vez que o coletor procurou o quadro de vagas da empresa nas plataformas (ATS).';
