import type { SupabaseClient } from '@supabase/supabase-js';
import { PessoaId } from '../pessoas';
import { COLUNAS_LISTA, Evento, Indice, Status, Vaga, VagaDetalhe } from './modelos';
import { RadarApi } from './radar-api';

/** Limite de linhas por consulta do PostgREST no Supabase (padrão do projeto). */
export const MAXIMO_LINHAS = 1000;

interface Resultado<T> {
  data: T | null;
  error: { message: string } | null;
}

function dados<T>({ data, error }: Resultado<T>): T {
  if (error) throw new Error(error.message);
  return data as T;
}

/**
 * Leitura pela visão v_vaga_pessoa; escrita só nas colunas liberadas pela RLS
 * (vaga_pessoa.status e indice_manual; evento do tipo nota). O banco registra os
 * eventos de status e índice por trigger.
 */
export class SupabaseApi extends RadarApi {
  constructor(private readonly cliente: SupabaseClient) {
    super();
  }

  async listarVagas(pessoa: PessoaId): Promise<Vaga[]> {
    return dados(
      await this.cliente
        .from('v_vaga_pessoa')
        .select(COLUNAS_LISTA.join(','))
        .eq('pessoa_id', pessoa)
        .order('primeira_vez', { ascending: false })
        .limit(MAXIMO_LINHAS),
    ) as unknown as Vaga[];
  }

  async obterVaga(pessoa: PessoaId, id: number): Promise<VagaDetalhe | null> {
    return dados(
      await this.cliente
        .from('v_vaga_pessoa')
        .select('*')
        .eq('pessoa_id', pessoa)
        .eq('id', id)
        .maybeSingle(),
    ) as VagaDetalhe | null;
  }

  async listarEventos(pessoa: PessoaId, vagaId: number): Promise<Evento[]> {
    return dados(
      await this.cliente
        .from('evento')
        .select('id,tipo,de,para,texto,criado_em')
        .eq('pessoa_id', pessoa)
        .eq('vaga_id', vagaId)
        .order('criado_em', { ascending: false }),
    ) as Evento[];
  }

  async mudarStatus(pessoa: PessoaId, vagaId: number, status: Status): Promise<void> {
    await this.atualizar(pessoa, vagaId, { status });
  }

  async mudarIndice(pessoa: PessoaId, vagaId: number, indice: Indice | null): Promise<void> {
    await this.atualizar(pessoa, vagaId, { indice_manual: indice });
  }

  async anotar(pessoa: PessoaId, vagaId: number, texto: string): Promise<void> {
    dados(
      await this.cliente
        .from('evento')
        .insert({ vaga_id: vagaId, pessoa_id: pessoa, tipo: 'nota', texto }),
    );
  }

  private async atualizar(pessoa: PessoaId, vagaId: number, campos: Record<string, unknown>) {
    dados(
      await this.cliente
        .from('vaga_pessoa')
        .update(campos)
        .eq('pessoa_id', pessoa)
        .eq('vaga_id', vagaId),
    );
  }
}
