import { Modalidade, Vaga } from '../../core/dados/modelos';

const MODALIDADE: Record<Modalidade, string> = {
  presencial: 'Presencial',
  hibrido: 'Híbrido',
  remoto: 'Remoto',
};

/** "Québec, QC · Híbrido" (partes ausentes somem). */
export function localDaVaga(vaga: Pick<Vaga, 'cidade' | 'provincia' | 'modalidade'>): string {
  const lugar = [vaga.cidade, vaga.provincia].filter(Boolean).join(', ');
  const modalidade = vaga.modalidade ? MODALIDADE[vaga.modalidade] : null;
  return [lugar, modalidade].filter(Boolean).join(' · ') || 'Local não informado';
}

/** Nome da empresa: o da base (casado) tem prioridade sobre o do anúncio. */
export function empresaDaVaga(vaga: Pick<Vaga, 'empresa' | 'empresa_nome'>): string {
  return vaga.empresa ?? vaga.empresa_nome ?? 'Empresa não informada';
}

export type Tom = 'positivo' | 'negativo' | 'neutro';

export interface Motivo {
  texto: string;
  tom: Tom;
}

/**
 * O coletor marca o sentido de cada motivo com um prefixo: "+ Angular no título",
 * "− Exige cidadania". Sem prefixo, o motivo é informativo (e os dados antigos continuam
 * legíveis).
 */
export function lerMotivo(bruto: string): Motivo {
  const prefixo = bruto.charAt(0);
  if (prefixo === '+') return { texto: bruto.slice(1).trim(), tom: 'positivo' };
  if (prefixo === '−' || prefixo === '-') return { texto: bruto.slice(1).trim(), tom: 'negativo' };
  return { texto: bruto.trim(), tom: 'neutro' };
}

/**
 * Resumo do "por que" para a lista: até `n` motivos, mantendo a ordem do coletor (por peso).
 * Positivos vêm primeiro; o negativo mais forte sempre aparece, porque é um alerta.
 */
export function resumoMotivos(motivos: readonly string[], n = 3): Motivo[] {
  const lidos = motivos.map(lerMotivo);
  const negativo = lidos.find((m) => m.tom === 'negativo');
  const ordem: Tom[] = ['positivo', 'neutro', 'negativo'];
  const resumo = ordem.flatMap((tom) => lidos.filter((m) => m.tom === tom)).slice(0, n);
  if (negativo && !resumo.includes(negativo)) resumo[resumo.length - 1] = negativo;
  return resumo;
}
