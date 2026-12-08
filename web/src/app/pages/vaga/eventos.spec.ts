import { Evento } from '../../core/dados/modelos';
import { descreverEvento, extrasVisiveis } from './eventos';

const evento = (dados: Partial<Evento>): Evento => ({
  id: 1,
  tipo: 'nota',
  de: null,
  para: null,
  texto: null,
  criado_em: '2026-12-06T10:00:00Z',
  ...dados,
});

describe('descreverEvento', () => {
  it.each([
    [evento({ tipo: 'status', de: 'novo', para: 'interessante' }), 'Status: Nova → Interessante'],
    [evento({ tipo: 'indice', de: null, para: 'alto' }), 'Índice: automático → Alto'],
    [evento({ tipo: 'indice', de: 'baixo', para: null }), 'Índice: Baixo → automático'],
    [evento({ tipo: 'status', de: null, para: 'xyz' }), 'Status: — → xyz'],
    [evento({ texto: 'Liguei para o RH' }), 'Liguei para o RH'],
  ])('%#', (e, texto) => expect(descreverEvento(e)).toBe(texto));
});

describe('extrasVisiveis', () => {
  it('mostra só os campos conhecidos e preenchidos', () => {
    expect(
      extrasVisiveis({
        origem_anuncio: 'Job Bank',
        quem_pode: ['Cidadãos', 'Estrangeiros sem permis'],
        consulta: 'noc-21234',
        site_empresa: '',
      }),
    ).toEqual([
      { rotulo: 'Origem do anúncio', valor: 'Job Bank' },
      { rotulo: 'Quem pode se candidatar', valor: 'Cidadãos; Estrangeiros sem permis' },
    ]);
  });
});
