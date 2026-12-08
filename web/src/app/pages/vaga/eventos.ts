import { Evento, Indice, ROTULO_INDICE, ROTULO_STATUS, Status } from '../../core/dados/modelos';

const rotuloStatus = (s: string | null) => (s ? (ROTULO_STATUS[s as Status] ?? s) : '—');
const rotuloIndice = (i: string | null) => (i ? (ROTULO_INDICE[i as Indice] ?? i) : 'automático');

/** Texto de um evento da linha do tempo. */
export function descreverEvento(evento: Evento): string {
  switch (evento.tipo) {
    case 'status':
      return `Status: ${rotuloStatus(evento.de)} → ${rotuloStatus(evento.para)}`;
    case 'indice':
      return `Índice: ${rotuloIndice(evento.de)} → ${rotuloIndice(evento.para)}`;
    default:
      return evento.texto ?? '';
  }
}

/** Dados extras da fonte que valem mostrar, com rótulo em português. */
export function extrasVisiveis(
  extras: Record<string, unknown>,
): { rotulo: string; valor: string }[] {
  const rotulos: Record<string, string> = {
    origem_anuncio: 'Origem do anúncio',
    tipo_emprego: 'Tipo de emprego',
    valida_ate: 'Aberta até',
    quem_pode: 'Quem pode se candidatar',
    site_empresa: 'Site da empresa',
  };
  return Object.entries(rotulos)
    .filter(([chave]) => extras[chave] != null && extras[chave] !== '')
    .map(([chave, rotulo]) => {
      const valor = extras[chave];
      return { rotulo, valor: Array.isArray(valor) ? valor.join('; ') : String(valor) };
    });
}
