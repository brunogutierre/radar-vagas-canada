import { TestBed } from '@angular/core/testing';
import { provideRouter, Router, withComponentInputBinding } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { App } from './app';
import { routes } from './app.routes';

describe('App', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [App],
      providers: [provideRouter(routes, withComponentInputBinding())],
    });
  });

  it('mostra um link de vagas para cada perfil', async () => {
    const fixture = TestBed.createComponent(App);
    await fixture.whenStable();
    const links = [...fixture.nativeElement.querySelectorAll('.main-nav a')].map(
      (a: HTMLAnchorElement) => [a.textContent?.trim(), a.getAttribute('href')],
    );
    expect(links).toEqual([
      ['Vagas · Bruno', '/vagas/bruno'],
      ['Vagas · Mônica', '/vagas/monica'],
    ]);
  });

  it('o link "pular" leva o foco ao conteúdo', async () => {
    const fixture = TestBed.createComponent(App);
    await fixture.whenStable();
    const el: HTMLElement = fixture.nativeElement;
    el.querySelector<HTMLAnchorElement>('.skip-link')!.click();
    expect(document.activeElement).toBe(el.querySelector('main'));
  });
});

describe('rotas', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideRouter(routes, withComponentInputBinding())],
    }),
  );

  it.each([
    ['/', '/vagas/bruno'],
    ['/vagas/monica', '/vagas/monica'],
    ['/vagas/fulano', '/vagas/bruno'],
    ['/nao-existe', '/vagas/bruno'],
  ])('%s → %s', async (url, esperado) => {
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl(url);
    expect(TestBed.inject(Router).url).toBe(esperado);
  });

  it('a página recebe o perfil da rota', async () => {
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/vagas/monica');
    expect(harness.routeNativeElement?.querySelector('h1')?.textContent).toBe('Mônica');
  });
});
