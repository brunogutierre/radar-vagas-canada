import { TestBed } from '@angular/core/testing';
import { provideRouter, Router, withComponentInputBinding } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { routes } from '../app.routes';
import { Autenticacao } from '../core/auth/autenticacao';
import { AutenticacaoFalsa } from '../core/auth/autenticacao-falsa';
import { DemoApi } from '../core/dados/demo-api';
import { RadarApi } from '../core/dados/radar-api';

async function abrir(autenticacao: AutenticacaoFalsa, url = '/entrar') {
  TestBed.configureTestingModule({
    providers: [
      provideRouter(routes, withComponentInputBinding()),
      { provide: Autenticacao, useValue: autenticacao },
      { provide: RadarApi, useValue: new DemoApi() },
    ],
  });
  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl(url);
  const el = harness.routeNativeElement!;
  const preencher = (seletor: string, valor: string) => {
    const input = el.querySelector<HTMLInputElement>(seletor)!;
    input.value = valor;
    input.dispatchEvent(new Event('input'));
  };
  const enviar = async () => {
    el.querySelector<HTMLButtonElement>('button[type=submit]')!.click();
    await harness.fixture.whenStable();
  };
  return { el, preencher, enviar, harness };
}

describe('EntrarPage', () => {
  it('exige e-mail e senha', async () => {
    const autenticacao = new AutenticacaoFalsa({ usuario: null });
    const { el, enviar } = await abrir(autenticacao);
    await enviar();
    expect(el.querySelector('[role=alert]')?.textContent).toContain('Preencha e-mail e senha');
    expect(autenticacao.entradas).toEqual([]);
  });

  it('mostra o erro do login', async () => {
    const autenticacao = new AutenticacaoFalsa({ usuario: null });
    autenticacao.erroAoEntrar = 'E-mail ou senha incorretos.';
    const { el, preencher, enviar } = await abrir(autenticacao);
    preencher('#email', 'a@b.ca');
    preencher('#senha', 'errada');
    await enviar();
    expect(el.querySelector('[role=alert]')?.textContent).toContain('incorretos');
  });

  it('depois do login volta para a página pedida', async () => {
    const autenticacao = new AutenticacaoFalsa({ usuario: null });
    const { preencher, enviar } = await abrir(autenticacao, '/entrar?volta=%2Fvagas%2Fmonica');
    preencher('#email', 'a@b.ca');
    preencher('#senha', 'certa');
    await enviar();
    expect(autenticacao.entradas).toEqual([['a@b.ca', 'certa']]);
    expect(TestBed.inject(Router).url).toBe('/vagas/monica');
  });

  it('ignora volta para outro site', async () => {
    const autenticacao = new AutenticacaoFalsa({ usuario: null });
    const { preencher, enviar } = await abrir(autenticacao, '/entrar?volta=%2F%2Fmal.com');
    preencher('#email', 'a@b.ca');
    preencher('#senha', 'certa');
    await enviar();
    expect(TestBed.inject(Router).url).toBe('/vagas/bruno');
  });

  it('na demonstração não pede senha', async () => {
    const autenticacao = new AutenticacaoFalsa({ demo: true, usuario: null });
    const { el, enviar } = await abrir(autenticacao);
    expect(el.querySelector('input')).toBeNull();
    expect(el.textContent).toContain('Modo demonstração');
    await enviar();
    expect(TestBed.inject(Router).url).toBe('/vagas/bruno');
  });
});
