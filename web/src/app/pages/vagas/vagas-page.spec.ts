import { TestBed } from '@angular/core/testing';
import { provideRouter, Router, withComponentInputBinding } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { routes } from '../../app.routes';
import { Autenticacao } from '../../core/auth/autenticacao';
import { AutenticacaoFalsa } from '../../core/auth/autenticacao-falsa';
import { DemoApi } from '../../core/dados/demo-api';
import { RadarApi } from '../../core/dados/radar-api';

async function abrir(url: string, api: RadarApi = new DemoApi()) {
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
  const titulos = () => [...el.querySelectorAll('app-vaga-card h2')].map((h) => h.textContent);
  const abas = () =>
    [...el.querySelectorAll('.abas a')].map((a) => a.textContent!.replace(/\s+/g, ' ').trim());
  return { harness, el, titulos, abas };
}

describe('VagasPage', () => {
  it('lista as vagas do perfil, maior índice primeiro, com abas por grupo', async () => {
    const { el, titulos, abas } = await abrir('/vagas/bruno');
    expect(el.querySelector('h1')?.textContent).toBe('Bruno');
    expect(titulos()[0]).toBe('Développeur(se) Angular sénior');
    expect(titulos()).toHaveLength(5);
    expect(abas()).toEqual(['Todos 5', 'Quebec 1', 'Grandes cidades 2', 'Atlântico 1', 'Rural 1']);
    expect(el.querySelector('[aria-current=page]')?.textContent).toContain('Todos');
  });

  it('filtra pelo grupo da URL', async () => {
    const { el, titulos } = await abrir('/vagas/bruno?grupo=atlantico');
    expect(titulos()).toEqual(['Senior Java Backend Developer']);
    expect(el.querySelector('[aria-current=page]')?.textContent).toContain('Atlântico');
  });

  it('o select de status muda a URL e a lista', async () => {
    const api = new DemoApi();
    const [vaga] = await api.listarVagas('monica');
    await api.mudarStatus('monica', vaga.id, 'descartada');
    const { harness, el, titulos } = await abrir('/vagas/monica', api);
    expect(titulos()).not.toContain(vaga.titulo);

    const select = el.querySelectorAll('select')[0];
    select.value = 'descartada';
    select.dispatchEvent(new Event('change'));
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/vagas/monica?status=descartada');
    expect(titulos()).toEqual([vaga.titulo]);
  });

  it('o botão Rural liga e desliga o filtro na URL', async () => {
    const { harness, el, titulos, abas } = await abrir('/vagas/monica');
    const botao = el.querySelector<HTMLButtonElement>('button.programa')!;
    expect(botao.getAttribute('aria-pressed')).toBe('false');
    expect(botao.textContent).toContain('1');

    botao.click();
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/vagas/monica?rural=1');
    expect(botao.getAttribute('aria-pressed')).toBe('true');
    expect(titulos()).toEqual(['Accounts Receivable Clerk (SAP)']);
    expect(abas()).toEqual(['Todos 1', 'Rural 1']);

    botao.click();
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/vagas/monica');
    expect(titulos().length).toBeGreaterThan(1);
  });

  it('vaga encerrada e ainda "Nova" só aparece em "Todas"', async () => {
    const { titulos } = await abrir('/vagas/monica');
    expect(titulos()).not.toContain('SAP SD Functional Consultant');
    TestBed.resetTestingModule();
    const todas = await abrir('/vagas/monica?status=todas');
    expect(todas.titulos()).toContain('SAP SD Functional Consultant');
  });

  it('avisa quando o filtro não tem vagas', async () => {
    const { el } = await abrir('/vagas/monica?status=sucesso');
    expect(el.textContent).toContain('Nenhuma vaga neste filtro.');
  });

  it('mostra erro e permite tentar de novo', async () => {
    const api = new DemoApi();
    const listar = vi
      .spyOn(api, 'listarVagas')
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValue([]);
    const { harness, el } = await abrir('/vagas/bruno', api);
    expect(el.querySelector('[role=alert]')?.textContent).toContain('Não foi possível');
    el.querySelector<HTMLButtonElement>('[role=alert] button')!.click();
    await harness.fixture.whenStable();
    expect(listar).toHaveBeenCalledTimes(2);
    expect(el.textContent).toContain('Nenhuma vaga neste filtro.');
  });
});
