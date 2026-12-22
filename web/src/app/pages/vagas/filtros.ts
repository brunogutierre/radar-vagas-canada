import { GRUPOS, Grupo, Indice, INDICES, Status, STATUS, Vaga } from '../../core/dados/modelos';

/** Status que saem da lista padrão ("ativas"). */
export const ENCERRADOS: readonly Status[] = ['recusado', 'descartada'];

export type FiltroStatus = 'ativas' | 'todas' | Status;
export type FiltroGrupo = 'todos' | Grupo;
export type FiltroIndice = 'todos' | Indice;

export interface Filtros {
  grupo: FiltroGrupo;
  status: FiltroStatus;
  indice: FiltroIndice;
  /** Só vagas elegíveis ao programa Rural (?rural=1). */
  rural: boolean;
}

/** Valores da URL (query params) → filtros válidos; o que não se reconhece vira o padrão. */
export function lerFiltros(params: {
  grupo?: string | null;
  status?: string | null;
  indice?: string | null;
  rural?: string | null;
}): Filtros {
  const de = <T extends string>(
    valor: string | null | undefined,
    validos: readonly T[],
    padrao: T,
  ) => (validos.includes(valor as T) ? (valor as T) : padrao);
  return {
    grupo: de<FiltroGrupo>(params.grupo, ['todos', ...GRUPOS], 'todos'),
    status: de<FiltroStatus>(params.status, ['ativas', 'todas', ...STATUS], 'ativas'),
    indice: de<FiltroIndice>(params.indice, ['todos', ...INDICES], 'todos'),
    rural: params.rural === '1',
  };
}

/**
 * A empresa tirou o anúncio do ar (só as fontes que dão a lista completa sabem disso).
 * Some da lista padrão só se ninguém mexeu nela; em acompanhamento, continua visível.
 */
export function saiuDoAr(vaga: Vaga): boolean {
  return vaga.fechada_em !== null && vaga.status === 'novo';
}

function passaStatus(vaga: Vaga, status: FiltroStatus): boolean {
  if (status === 'todas') return true;
  if (status === 'ativas') return !ENCERRADOS.includes(vaga.status) && !saiuDoAr(vaga);
  return vaga.status === status;
}

const PESO_INDICE: Record<Indice, number> = { alto: 0, medio: 1, baixo: 2 };

/**
 * Ordem: índice efetivo (alto primeiro), prioridade do perfil (1 = melhor; sem prioridade
 * por último) e, no empate, as que apareceram primeiro no radar mais recentemente.
 */
export function comparar(a: Vaga, b: Vaga): number {
  return (
    PESO_INDICE[a.indice_efetivo] - PESO_INDICE[b.indice_efetivo] ||
    (a.prioridade ?? 9) - (b.prioridade ?? 9) ||
    b.primeira_vez.localeCompare(a.primeira_vez)
  );
}

/** Aplica status e índice (não o grupo nem o Rural: os botões mostram a contagem de cada um). */
export function filtrarBase(vagas: readonly Vaga[], f: Filtros): Vaga[] {
  return vagas.filter(
    (v) => passaStatus(v, f.status) && (f.indice === 'todos' || v.indice_efetivo === f.indice),
  );
}

/** Status, índice e Rural (não o grupo: as abas mostram a contagem de cada grupo). */
export function filtrarSemGrupo(vagas: readonly Vaga[], f: Filtros): Vaga[] {
  return filtrarBase(vagas, f).filter((v) => !f.rural || v.rural !== null);
}

export function filtrar(vagas: readonly Vaga[], f: Filtros): Vaga[] {
  return filtrarSemGrupo(vagas, f)
    .filter((v) => f.grupo === 'todos' || (v.grupo ?? 'outros') === f.grupo)
    .sort(comparar);
}

/** Quantas vagas há em cada grupo (só os que têm alguma), na ordem das abas. */
export function contarPorGrupo(vagas: readonly Vaga[]): { grupo: Grupo; total: number }[] {
  const totais = new Map<Grupo, number>();
  for (const v of vagas) {
    const g = v.grupo ?? 'outros';
    totais.set(g, (totais.get(g) ?? 0) + 1);
  }
  return GRUPOS.filter((g) => totais.has(g)).map((grupo) => ({ grupo, total: totais.get(grupo)! }));
}

/** Vaga que entrou no radar nas últimas 36 h (uma rodada noturna e folga de atraso do cron). */
export function ehRecente(vaga: Vaga, agora = new Date()): boolean {
  return agora.getTime() - new Date(vaga.primeira_vez).getTime() < 36 * 3600 * 1000;
}
