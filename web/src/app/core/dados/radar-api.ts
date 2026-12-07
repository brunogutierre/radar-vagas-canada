import { PessoaId } from '../pessoas';
import { Evento, Indice, Status, Vaga, VagaDetalhe } from './modelos';

/**
 * Acesso aos dados do radar. Duas implementações: Supabase (produção) e demonstração
 * (em memória, dados fictícios), escolhida conforme exista ou não o config.json.
 * Status e índice manual geram eventos no banco (trigger); a demo imita isso.
 */
export abstract class RadarApi {
  abstract listarVagas(pessoa: PessoaId): Promise<Vaga[]>;
  abstract obterVaga(pessoa: PessoaId, id: number): Promise<VagaDetalhe | null>;
  abstract listarEventos(pessoa: PessoaId, vagaId: number): Promise<Evento[]>;
  abstract mudarStatus(pessoa: PessoaId, vagaId: number, status: Status): Promise<void>;
  abstract mudarIndice(pessoa: PessoaId, vagaId: number, indice: Indice | null): Promise<void>;
  abstract anotar(pessoa: PessoaId, vagaId: number, texto: string): Promise<void>;
}
