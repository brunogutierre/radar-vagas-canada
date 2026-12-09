import { TestBed } from '@angular/core/testing';
import { provideRouter, Router, withComponentInputBinding } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { routes } from '../../app.routes';
import { Autenticacao } from '../../core/auth/autenticacao';
import { AutenticacaoFalsa } from '../../core/auth/autenticacao-falsa';
import { DemoApi } from '../../core/dados/demo-api';
import { RadarApi } from '../../core/dados/radar-api';

async function abrir(url: string, api = new DemoApi()) {
  TestBed.configureTestingModule({
    providers: [
      provideRouter(routes, withComponentInputBinding()),
      { provide: RadarApi, useValue: api },
      { provide: Autenticacao, useValue: new AutenticacaoFalsa({ usuario: { email: 'a' } }) },
    ],
  });
  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl(url);
  await harness.fixture.whenStable();
  const el = harness.routeNativeElement!;
  const estavel = () => harness.fixture.whenStable();
  const escolher = async (indice: number, valor: string) => {
    const select = el.querySelectorAll('select')[indice];
    select.value = valor;
    select.dispatchEvent(new Event('change'));
    await estavel();
    await estavel();
  };
  const historico = () =>
    [...el.querySelectorAll('.linha-do-tempo p')].map((p) => p.textContent?.trim());
  return { el, api, escolher, historico, estavel };
}

describe('VagaPage', () => {
  it('mostra dados, motivos, extras e descrição da vaga', async () => {
    const { el } = await abrir('/vagas/bruno/1');
    expect(el.querySelector('h1')?.textContent).toBe('Développeur(se) Angular sénior');
    expect(el.querySelector('.eyebrow')?.textContent?.trim()).toBe('Quebec · Québec');
    expect(el.textContent).toContain('Boréal Logiciels');
    expect(el.querySelector('.motivos')?.textContent).toContain('Empresa com LMIA recente');
    const [primeiro] = el.querySelectorAll('.motivos li');
    expect(primeiro.getAttribute('data-tom')).toBe('positivo');
    expect(primeiro.textContent).toContain('Ponto a favor:');
    expect(primeiro.textContent).not.toContain('+');
    expect(el.querySelector('.extras')?.textContent).toContain('Job Bank');
    const [fonte] = el.querySelectorAll('.extras div');
    expect([
      fonte.querySelector('dt')?.textContent,
      fonte.querySelector('dd')?.textContent,
    ]).toEqual(['Fonte', 'Job Bank']);
    expect(el.querySelector('.encerrada')).toBeNull();
    expect(el.querySelector('.descricao')?.textContent).toContain('développeur Angular');
    expect(el.querySelector('.vazio')?.textContent).toBe('Nada registrado ainda.');
  });

  it('mudar status e índice salva e entra no histórico', async () => {
    const { el, api, escolher, historico } = await abrir('/vagas/bruno/1');
    await escolher(0, 'interessante');
    expect(el.querySelector('.mensagem')?.textContent?.trim()).toBe('Status salvo.');
    await escolher(1, 'baixo');
    await escolher(1, 'automatico');
    expect((await api.obterVaga('bruno', 1))?.status).toBe('interessante');
    expect(historico()).toEqual([
      'Índice: Baixo → automático',
      'Índice: automático → Baixo',
      'Status: Nova → Interessante',
    ]);
  });

  it('adiciona anotação e limpa o campo; ignora texto vazio', async () => {
    const { el, historico, estavel } = await abrir('/vagas/monica/6');
    const campo = el.querySelector('textarea')!;
    const enviar = async () => {
      el.querySelector<HTMLButtonElement>('.nota button')!.click();
      await estavel();
      await estavel();
    };
    campo.value = '   ';
    await enviar();
    expect(historico()).toEqual([]);
    campo.value = 'Enviei o currículo\npelo site';
    await enviar();
    expect(historico()).toEqual(['Enviei o currículo\npelo site']);
    expect(campo.value).toBe('');
  });

  it('avisa quando salvar falha', async () => {
    const api = new DemoApi();
    vi.spyOn(api, 'mudarStatus').mockRejectedValue(new Error('rls'));
    const { el, escolher } = await abrir('/vagas/bruno/1', api);
    await escolher(0, 'descartada');
    expect(el.querySelector('.mensagem')?.textContent).toContain('Não foi possível salvar');
  });

  it('vaga do programa Rural mostra a situação e a comunidade', async () => {
    const { el } = await abrir('/vagas/bruno/5');
    expect(el.querySelector('.eyebrow')?.textContent?.trim()).toBe('Rural · Timmins e região');
    expect(el.querySelector('.programa')?.textContent?.replace(/\s+/g, ' ').trim()).toBe(
      'Programa Rural: Empresa designada · Timmins e região (RCIP/FCIP)',
    );
  });

  it('vaga encerrada avisa e mostra a fonte da empresa', async () => {
    const vagas = await new DemoApi().listarVagas('monica');
    const fechada = vagas.find((v) => v.fechada_em)!;
    const { el } = await abrir(`/vagas/monica/${fechada.id}`);
    expect(el.querySelector('.encerrada')?.textContent).toContain('Anúncio fora do ar desde');
    expect(el.querySelector('.extras')?.textContent).toContain('Site da empresa (SmartRecruiters)');
  });

  it('vaga de outro perfil não aparece', async () => {
    const { el } = await abrir('/vagas/monica/1');
    expect(el.textContent).toContain('Vaga não encontrada para Mônica.');
  });

  it('erro ao carregar permite tentar de novo', async () => {
    const api = new DemoApi();
    vi.spyOn(api, 'obterVaga').mockRejectedValueOnce(new Error('offline'));
    const { el, estavel } = await abrir('/vagas/bruno/1', api);
    el.querySelector<HTMLButtonElement>('[role=alert] button')!.click();
    await estavel();
    expect(el.querySelector('h1')?.textContent).toBe('Développeur(se) Angular sénior');
  });

  it('id inválido volta para a lista', async () => {
    await abrir('/vagas/bruno/abc');
    expect(TestBed.inject(Router).url).toBe('/vagas/bruno');
  });
});
