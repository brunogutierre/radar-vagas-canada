import { carregarConfig } from './config';

const ok = { supabaseUrl: 'https://abc.supabase.co', supabaseChave: 'sb_publishable_x' };

function resposta(corpo: unknown, status = 200): typeof fetch {
  return async () => new Response(JSON.stringify(corpo), { status });
}

describe('carregarConfig', () => {
  it('usa o config.json válido', async () => {
    expect(await carregarConfig(resposta(ok))).toEqual(ok);
  });

  it.each([
    ['sem arquivo', resposta({}, 404)],
    ['sem chave', resposta({ supabaseUrl: ok.supabaseUrl })],
    ['url sem https', resposta({ ...ok, supabaseUrl: 'http://abc.supabase.co' })],
    ['json inválido', (async () => new Response('<html>')) as typeof fetch],
    [
      'falha de rede',
      (async () => {
        throw new TypeError('offline');
      }) as typeof fetch,
    ],
  ])('%s → modo demonstração', async (_caso, buscar) => {
    expect(await carregarConfig(buscar)).toBeNull();
  });
});
