import { TestBed } from '@angular/core/testing';
import { provideRouter, Router, withComponentInputBinding } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { routes } from '../../app.routes';
import { RadarApi } from '../dados/radar-api';
import { DemoApi } from '../dados/demo-api';
import { Autenticacao } from './autenticacao';
import { AutenticacaoFalsa } from './autenticacao-falsa';

function configurar(autenticacao: AutenticacaoFalsa) {
  TestBed.configureTestingModule({
    providers: [
      provideRouter(routes, withComponentInputBinding()),
      { provide: Autenticacao, useValue: autenticacao },
      { provide: RadarApi, useValue: new DemoApi() },
    ],
  });
}

describe('guardas de login', () => {
  it('sem sessão manda para /entrar guardando a volta', async () => {
    configurar(new AutenticacaoFalsa({ usuario: null }));
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/vagas/monica');
    expect(TestBed.inject(Router).url).toBe('/entrar?volta=%2Fvagas%2Fmonica');
  });

  it('espera a verificação da sessão salva', async () => {
    const autenticacao = new AutenticacaoFalsa(); // usuario undefined: verificando
    configurar(autenticacao);
    const harness = await RouterTestingHarness.create();
    const navegacao = harness.navigateByUrl('/vagas/bruno');
    autenticacao.sessao.set({ email: 'a@b.ca' });
    await navegacao;
    expect(TestBed.inject(Router).url).toBe('/vagas/bruno');
  });

  it('com sessão, /entrar vai para o início', async () => {
    configurar(new AutenticacaoFalsa({ usuario: { email: 'a@b.ca' } }));
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/entrar');
    expect(TestBed.inject(Router).url).toBe('/vagas/bruno');
  });
});
