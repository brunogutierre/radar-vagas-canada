import { Vaga } from '../../core/dados/modelos';
import { contarPorGrupo, ehRecente, filtrar, lerFiltros, saiuDoAr } from './filtros';

function vaga(dados: Partial<Vaga>): Vaga {
  return {
    id: 1,
    fonte: 'jobbank',
    pessoa_id: 'bruno',
    status: 'novo',
    relevancia: 3,
    prioridade: null,
    motivos: [],
    indice_efetivo: 'medio',
    indice: 'medio',
    indice_manual: null,
    titulo: 't',
    url: 'https://x',
    empresa_nome: null,
    empresa: null,
    cidade: null,
    provincia: null,
    grupo: 'quebec',
    regiao: null,
    modalidade: null,
    salario: null,
    publicada_em: null,
    primeira_vez: '2026-12-01T08:00:00Z',
    ultima_vez: '2026-12-01T08:00:00Z',
    fechada_em: null,
    ultimo_lmia: null,
    aip_provincias: null,
    global_talent: null,
    rural: null,
    rural_comunidade: null,
    ...dados,
  };
}

describe('lerFiltros', () => {
  it('usa os padrões quando não há parâmetro ou ele é inválido', () => {
    expect(lerFiltros({})).toEqual({
      grupo: 'todos',
      status: 'ativas',
      indice: 'todos',
      rural: false,
    });
    expect(lerFiltros({ grupo: 'marte', status: 'x', indice: '' })).toEqual(lerFiltros({}));
  });

  it('aceita valores conhecidos', () => {
    expect(
      lerFiltros({ grupo: 'atlantico', status: 'recusado', indice: 'alto', rural: '1' }),
    ).toEqual({ grupo: 'atlantico', status: 'recusado', indice: 'alto', rural: true });
    expect(lerFiltros({ rural: 'sim' }).rural).toBe(false);
  });
});

describe('filtrar', () => {
  const vagas = [
    vaga({ id: 1, indice_efetivo: 'baixo' }),
    vaga({ id: 2, indice_efetivo: 'alto', prioridade: 3 }),
    vaga({ id: 3, indice_efetivo: 'alto', prioridade: 1 }),
    vaga({ id: 4, indice_efetivo: 'alto', primeira_vez: '2026-12-05T08:00:00Z' }),
    vaga({ id: 5, indice_efetivo: 'alto', status: 'descartada' }),
    vaga({ id: 6, indice_efetivo: 'medio', grupo: 'atlantico', status: 'recusado' }),
    vaga({ id: 7, indice_efetivo: 'medio', grupo: null }),
    vaga({ id: 8, indice_efetivo: 'baixo', grupo: 'rural', rural: 'ocupacao', status: 'recusado' }),
    vaga({
      id: 9,
      indice_efetivo: 'medio',
      grupo: 'atlantico',
      rural: 'comunidade',
      primeira_vez: '2026-12-03T08:00:00Z',
    }),
  ];
  const ids = (f: Parameters<typeof lerFiltros>[0]) =>
    filtrar(vagas, lerFiltros(f)).map((v) => v.id);

  it('padrão: ativas, ordenadas por índice, prioridade e novidade', () => {
    expect(ids({})).toEqual([3, 2, 4, 9, 7, 1]);
  });

  it('por grupo (sem grupo conta como "outros")', () => {
    expect(ids({ grupo: 'outros' })).toEqual([7]);
    expect(ids({ grupo: 'atlantico', status: 'todas' })).toEqual([9, 6]);
  });

  it('por status e índice', () => {
    expect(ids({ status: 'descartada' })).toEqual([5]);
    expect(ids({ status: 'todas', indice: 'medio' })).toEqual([9, 6, 7]);
  });

  it('só programa Rural, junto com os outros filtros', () => {
    expect(ids({ rural: '1' })).toEqual([9]);
    expect(ids({ rural: '1', status: 'todas' })).toEqual([9, 8]);
    expect(ids({ rural: '1', grupo: 'quebec' })).toEqual([]);
  });
});

describe('vagas que saíram do ar', () => {
  const vagas = [
    vaga({ id: 1, fechada_em: '2026-12-07T08:00:00Z' }),
    vaga({ id: 2, fechada_em: '2026-12-07T08:00:00Z', status: 'cadastro_feito' }),
    vaga({ id: 3 }),
  ];
  const ids = (status?: string) => filtrar(vagas, lerFiltros({ status })).map((v) => v.id);

  it('somem da lista padrão só se ainda estão como "Nova"', () => {
    expect(saiuDoAr(vagas[0])).toBe(true);
    expect(saiuDoAr(vagas[1])).toBe(false);
    expect(ids().sort()).toEqual([2, 3]);
  });

  it('aparecem em "Todas" e no filtro do próprio status', () => {
    expect(ids('todas').sort()).toEqual([1, 2, 3]);
    expect(ids('novo').sort()).toEqual([1, 3]);
  });
});

describe('contarPorGrupo', () => {
  it('só grupos com vagas, na ordem das abas', () => {
    const vagas = [vaga({ grupo: 'remoto' }), vaga({ grupo: 'quebec' }), vaga({ grupo: 'quebec' })];
    expect(contarPorGrupo(vagas)).toEqual([
      { grupo: 'quebec', total: 2 },
      { grupo: 'remoto', total: 1 },
    ]);
  });
});

describe('ehRecente', () => {
  const agora = new Date('2026-12-06T12:00:00Z');
  it.each([
    ['2026-12-06T08:00:00Z', true],
    ['2026-12-05T01:00:00Z', true],
    ['2026-12-04T23:00:00Z', false],
  ])('%s → %s', (primeiraVez, esperado) => {
    expect(ehRecente(vaga({ primeira_vez: primeiraVez }), agora)).toBe(esperado);
  });
});
