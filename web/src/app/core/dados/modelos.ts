import { PessoaId } from '../pessoas';

export const STATUS = [
  'novo',
  'interessante',
  'cadastro_feito',
  'aguardando_entrevista',
  'entrevista_marcada',
  'sucesso',
  'recusado',
  'descartada',
] as const;
export type Status = (typeof STATUS)[number];

export const ROTULO_STATUS: Record<Status, string> = {
  novo: 'Nova',
  interessante: 'Interessante',
  cadastro_feito: 'Cadastro feito',
  aguardando_entrevista: 'Aguardando entrevista',
  entrevista_marcada: 'Entrevista marcada',
  sucesso: 'Oferta / sucesso',
  recusado: 'Recusado',
  descartada: 'Descartada',
};

export const INDICES = ['alto', 'medio', 'baixo'] as const;
export type Indice = (typeof INDICES)[number];

export const ROTULO_INDICE: Record<Indice, string> = {
  alto: 'Alto',
  medio: 'Médio',
  baixo: 'Baixo',
};

/** Grupos por caminho de residência permanente, na ordem em que aparecem nas abas. */
export const GRUPOS = [
  'quebec',
  'grandes_cidades',
  'atlantico',
  'rural',
  'remoto',
  'outros',
] as const;
export type Grupo = (typeof GRUPOS)[number];

export const ROTULO_GRUPO: Record<Grupo, string> = {
  quebec: 'Quebec',
  grandes_cidades: 'Grandes cidades',
  atlantico: 'Atlântico',
  rural: 'Rural',
  remoto: 'Remoto',
  outros: 'Outros',
};

/**
 * Programas Rural (RCIP) e Rural Francophone (FCIP). O coletor marca a melhor situação:
 * empresa designada pela comunidade > ocupação (NOC) prioritária > só o local.
 */
export const SITUACOES_RURAL = ['designada', 'ocupacao', 'comunidade'] as const;
export type SituacaoRural = (typeof SITUACOES_RURAL)[number];

export const ROTULO_RURAL: Record<SituacaoRural, string> = {
  designada: 'Empresa designada',
  ocupacao: 'Ocupação prioritária',
  comunidade: 'Comunidade do programa',
};

/** De onde a vaga veio (vaga.fonte). Fontes novas sem rótulo aparecem com o nome cru. */
export const ROTULO_FONTE: Record<string, string> = {
  jobbank: 'Job Bank',
  greenhouse: 'Site da empresa (Greenhouse)',
  lever: 'Site da empresa (Lever)',
  ashby: 'Site da empresa (Ashby)',
  smartrecruiters: 'Site da empresa (SmartRecruiters)',
};

export function rotuloFonte(fonte: string): string {
  return ROTULO_FONTE[fonte] ?? fonte;
}

export type Modalidade = 'presencial' | 'hibrido' | 'remoto';

/** Linha da lista (v_vaga_pessoa sem a descrição, que é grande). */
export interface Vaga {
  id: number;
  fonte: string;
  pessoa_id: PessoaId;
  status: Status;
  relevancia: number;
  prioridade: number | null;
  motivos: string[];
  indice_efetivo: Indice;
  indice: Indice;
  indice_manual: Indice | null;
  titulo: string;
  url: string;
  empresa_nome: string | null;
  /** Nome na base de empresas, quando a vaga foi casada com uma. */
  empresa: string | null;
  cidade: string | null;
  provincia: string | null;
  grupo: Grupo | null;
  regiao: string | null;
  modalidade: Modalidade | null;
  salario: string | null;
  publicada_em: string | null;
  primeira_vez: string;
  ultima_vez: string;
  fechada_em: string | null;
  ultimo_lmia: string | null;
  aip_provincias: string[] | null;
  global_talent: boolean | null;
  rural: SituacaoRural | null;
  /** Ex.: "Timmins e região (FCIP)". */
  rural_comunidade: string | null;
}

export const COLUNAS_LISTA: readonly (keyof Vaga)[] = [
  'id',
  'fonte',
  'pessoa_id',
  'status',
  'relevancia',
  'prioridade',
  'motivos',
  'indice_efetivo',
  'indice',
  'indice_manual',
  'titulo',
  'url',
  'empresa_nome',
  'empresa',
  'cidade',
  'provincia',
  'grupo',
  'regiao',
  'modalidade',
  'salario',
  'publicada_em',
  'primeira_vez',
  'ultima_vez',
  'fechada_em',
  'ultimo_lmia',
  'aip_provincias',
  'global_talent',
  'rural',
  'rural_comunidade',
];

/** Página da vaga: a linha da lista mais descrição e dados da fonte. */
export interface VagaDetalhe extends Vaga {
  descricao: string | null;
  extras: Record<string, unknown>;
  match_conf: number | null;
}

export interface Evento {
  id: number;
  tipo: 'status' | 'indice' | 'nota';
  de: string | null;
  para: string | null;
  texto: string | null;
  criado_em: string;
}
