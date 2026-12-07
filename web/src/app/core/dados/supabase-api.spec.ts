import { SupabaseClient } from '@supabase/supabase-js';
import { SupabaseApi } from './supabase-api';

type Chamada = [string, ...unknown[]];

/** Cliente falso: registra a cadeia de chamadas e resolve com o resultado configurado. */
function clienteFalso(resultado: { data?: unknown; error?: { message: string } | null } = {}) {
  const chamadas: Chamada[] = [];
  const consulta: Record<string, unknown> = {
    then: (ok: (r: unknown) => unknown) => ok({ data: null, error: null, ...resultado }),
  };
  for (const metodo of ['select', 'eq', 'order', 'limit', 'maybeSingle', 'insert', 'update']) {
    consulta[metodo] = (...args: unknown[]) => {
      chamadas.push([metodo, ...args]);
      return consulta;
    };
  }
  const cliente = {
    from: (tabela: string) => {
      chamadas.push(['from', tabela]);
      return consulta;
    },
  } as unknown as SupabaseClient;
  return { cliente, chamadas };
}

describe('SupabaseApi', () => {
  it('lista pela visão, sem a descrição, mais novas primeiro', async () => {
    const { cliente, chamadas } = clienteFalso({ data: [{ id: 1 }] });
    expect(await new SupabaseApi(cliente).listarVagas('bruno')).toEqual([{ id: 1 }]);
    expect(chamadas[0]).toEqual(['from', 'v_vaga_pessoa']);
    expect(String(chamadas[1][1])).not.toContain('descricao');
    expect(chamadas.slice(2)).toEqual([
      ['eq', 'pessoa_id', 'bruno'],
      ['order', 'primeira_vez', { ascending: false }],
      ['limit', 1000],
    ]);
  });

  it('busca uma vaga completa do perfil', async () => {
    const { cliente, chamadas } = clienteFalso({ data: null });
    expect(await new SupabaseApi(cliente).obterVaga('monica', 7)).toBeNull();
    expect(chamadas).toContainEqual(['eq', 'id', 7]);
    expect(chamadas).toContainEqual(['eq', 'pessoa_id', 'monica']);
  });

  it('lista eventos da vaga', async () => {
    const { cliente, chamadas } = clienteFalso({ data: [] });
    await new SupabaseApi(cliente).listarEventos('bruno', 3);
    expect(chamadas[0]).toEqual(['from', 'evento']);
    expect(chamadas).toContainEqual(['order', 'criado_em', { ascending: false }]);
  });

  it('escreve só status e índice manual em vaga_pessoa', async () => {
    const { cliente, chamadas } = clienteFalso();
    const api = new SupabaseApi(cliente);
    await api.mudarStatus('bruno', 3, 'interessante');
    await api.mudarIndice('bruno', 3, null);
    expect(chamadas.filter(([m]) => m === 'update')).toEqual([
      ['update', { status: 'interessante' }],
      ['update', { indice_manual: null }],
    ]);
  });

  it('nota vira evento', async () => {
    const { cliente, chamadas } = clienteFalso();
    await new SupabaseApi(cliente).anotar('monica', 9, 'Liguei para o RH');
    expect(chamadas).toContainEqual([
      'insert',
      { vaga_id: 9, pessoa_id: 'monica', tipo: 'nota', texto: 'Liguei para o RH' },
    ]);
  });

  it('erro do banco vira exceção', async () => {
    const { cliente } = clienteFalso({ error: { message: 'permission denied' } });
    await expect(new SupabaseApi(cliente).anotar('bruno', 1, 'x')).rejects.toThrow(
      'permission denied',
    );
  });
});
