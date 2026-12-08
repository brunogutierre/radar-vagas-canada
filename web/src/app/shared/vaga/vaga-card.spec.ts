import { TestBed } from '@angular/core/testing';
import { LOCALE_ID } from '@angular/core';
import { registerLocaleData } from '@angular/common';
import localePt from '@angular/common/locales/pt';
import { provideRouter } from '@angular/router';
import { DemoApi } from '../../core/dados/demo-api';
import { Vaga } from '../../core/dados/modelos';
import { empresaDaVaga, localDaVaga } from './rotulos';
import { VagaCard } from './vaga-card';

registerLocaleData(localePt);

async function renderizar(vaga: Vaga, recente = false) {
  TestBed.configureTestingModule({
    providers: [{ provide: LOCALE_ID, useValue: 'pt-BR' }, provideRouter([])],
  });
  const fixture = TestBed.createComponent(VagaCard);
  fixture.componentRef.setInput('vaga', vaga);
  fixture.componentRef.setInput('recente', recente);
  await fixture.whenStable();
  return fixture.nativeElement as HTMLElement;
}

describe('VagaCard', () => {
  it('mostra índice, empresa, local, motivos e link do anúncio', async () => {
    const [vaga] = await new DemoApi().listarVagas('bruno');
    const el = await renderizar(vaga, true);
    expect(el.querySelector('.indice')?.textContent).toContain('Alto');
    expect(el.querySelector('.nova')).not.toBeNull();
    expect(el.querySelector('.status')).toBeNull(); // "novo" não precisa de selo
    expect(el.textContent).toContain('Boréal Logiciels');
    expect(el.textContent).toContain('Québec, QC · Híbrido');
    expect(el.textContent).toContain('Publicada em 4 dez.');
    expect(el.querySelectorAll('.chips li')).toHaveLength(3);
    const link = el.querySelector<HTMLAnchorElement>('a.btn')!;
    expect([link.href, link.rel]).toEqual([vaga.url, 'noopener']);
    expect(el.querySelector('h2 a')?.getAttribute('href')).toBe(`/vagas/bruno/${vaga.id}`);
  });

  it('marca índice manual e status', async () => {
    const [vaga] = await new DemoApi().listarVagas('monica');
    const el = await renderizar({ ...vaga, status: 'cadastro_feito', indice_manual: 'baixo' });
    expect(el.querySelector('.status')?.textContent).toBe('Cadastro feito');
    expect(el.querySelector('.indice')?.textContent).toContain('definido à mão');
  });
});

describe('rótulos', () => {
  it('local sem dados', () => {
    expect(localDaVaga({ cidade: null, provincia: null, modalidade: null })).toBe(
      'Local não informado',
    );
    expect(localDaVaga({ cidade: null, provincia: 'NB', modalidade: 'remoto' })).toBe(
      'NB · Remoto',
    );
  });

  it('empresa: base, anúncio ou nenhuma', () => {
    expect(empresaDaVaga({ empresa: 'A', empresa_nome: 'B' })).toBe('A');
    expect(empresaDaVaga({ empresa: null, empresa_nome: 'B' })).toBe('B');
    expect(empresaDaVaga({ empresa: null, empresa_nome: null })).toBe('Empresa não informada');
  });
});
