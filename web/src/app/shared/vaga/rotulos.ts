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
