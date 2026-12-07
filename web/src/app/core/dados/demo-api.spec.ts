import { DemoApi } from './demo-api';

describe('DemoApi', () => {
  let api: DemoApi;

  beforeEach(() => (api = new DemoApi()));

  it('lista as vagas de cada perfil sem a descrição', async () => {
    const bruno = await api.listarVagas('bruno');
    const monica = await api.listarVagas('monica');
    expect(bruno.length).toBeGreaterThan(0);
    expect(monica.length).toBeGreaterThan(0);
    expect(bruno.every((v) => v.pessoa_id === 'bruno' && v.status === 'novo')).toBe(true);
    expect('descricao' in bruno[0]).toBe(false);
  });

  it('não mistura perfis', async () => {
    const [vagaDoBruno] = await api.listarVagas('bruno');
    expect(await api.obterVaga('monica', vagaDoBruno.id)).toBeNull();
    await expect(api.anotar('monica', vagaDoBruno.id, 'x')).rejects.toThrow('não encontrada');
  });

  it('mudar status registra evento e não altera cópias já entregues', async () => {
    const [vaga] = await api.listarVagas('bruno');
    await api.mudarStatus('bruno', vaga.id, 'interessante');
    await api.mudarStatus('bruno', vaga.id, 'interessante'); // sem mudança, sem evento
    await api.mudarStatus('bruno', vaga.id, 'cadastro_feito');
    expect(vaga.status).toBe('novo');
    expect((await api.obterVaga('bruno', vaga.id))?.status).toBe('cadastro_feito');
    const eventos = await api.listarEventos('bruno', vaga.id);
    expect(eventos.map((e) => [e.de, e.para])).toEqual([
      ['interessante', 'cadastro_feito'],
      ['novo', 'interessante'],
    ]);
  });

  it('índice manual tem prioridade e pode ser removido', async () => {
    const [vaga] = await api.listarVagas('monica');
    await api.mudarIndice('monica', vaga.id, 'baixo');
    expect((await api.obterVaga('monica', vaga.id))?.indice_efetivo).toBe('baixo');
    await api.mudarIndice('monica', vaga.id, 'baixo');
    await api.mudarIndice('monica', vaga.id, null);
    const depois = await api.obterVaga('monica', vaga.id);
    expect([depois?.indice_manual, depois?.indice_efetivo]).toEqual([null, vaga.indice]);
    expect(await api.listarEventos('monica', vaga.id)).toHaveLength(2);
  });

  it('notas entram na linha do tempo, mais recente primeiro', async () => {
    const [vaga] = await api.listarVagas('bruno');
    await api.anotar('bruno', vaga.id, 'Primeira');
    await api.anotar('bruno', vaga.id, 'Segunda');
    const textos = (await api.listarEventos('bruno', vaga.id)).map((e) => e.texto);
    expect(textos).toEqual(['Segunda', 'Primeira']);
  });
});
