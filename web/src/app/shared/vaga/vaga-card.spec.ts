import { TestBed } from '@angular/core/testing';
import { LOCALE_ID } from '@angular/core';
import { registerLocaleData } from '@angular/common';
import localePt from '@angular/common/locales/pt';
import { provideRouter } from '@angular/router';
import { DemoApi } from '../../core/dados/demo-api';
import { Vaga } from '../../core/dados/modelos';
import { empresaDaVaga, lerMotivo, localDaVaga, resumoMotivos } from './rotulos';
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
    expect(el.textContent).toContain('Publicada em');
    expect(el.querySelector('.data')?.textContent).toContain('4 dez.');
    const porque = [...el.querySelectorAll('.porque li')];
    expect(porque.map((li) => li.getAttribute('data-tom'))).toEqual([
      'positivo',
      'positivo',
      'positivo',
    ]);
    expect(porque[0].textContent?.trim()).toBe('Angular no título');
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

  it('o ponto contra aparece no resumo, marcado para leitor de tela', async () => {
    const vagas = await new DemoApi().listarVagas('bruno');
    const vaga = vagas.find((v) => v.motivos.some((m) => m.startsWith('−')))!;
    const el = await renderizar(vaga);
    const contra = el.querySelector('.porque [data-tom="negativo"]');
    expect(contra?.textContent).toContain('Ponto contra:');
    expect(contra?.textContent).toContain('Exige habilitação de segurança');
    expect(el.querySelectorAll('.porque li')).toHaveLength(3);
  });

  it('vaga do programa Rural tem selo e a comunidade', async () => {
    const vagas = await new DemoApi().listarVagas('bruno');
    const rural = await renderizar(vagas.find((v) => v.rural)!);
    expect(rural.querySelector('.selos .rural')?.textContent).toBe('Rural');
    expect(rural.querySelector('.meta .programa')?.textContent?.replace(/\s+/g, ' ').trim()).toBe(
      'Programa Rural: Empresa designada · Timmins e região (RCIP/FCIP)',
    );
    TestBed.resetTestingModule();
    const comum = await renderizar(vagas.find((v) => !v.rural)!);
    expect(comum.querySelector('.rural, .programa')).toBeNull();
  });

  it('vaga fora do ar ganha o selo "Encerrada"', async () => {
    const [vaga] = await new DemoApi().listarVagas('bruno');
    const aberta = await renderizar(vaga);
    expect(aberta.querySelector('.encerrada')).toBeNull();
    TestBed.resetTestingModule();
    const fechada = await renderizar({ ...vaga, fechada_em: '2026-12-07T08:00:00Z' });
    expect(fechada.querySelector('.selos .encerrada')?.textContent).toBe('Encerrada');
  });

  it('sem motivos, não mostra o bloco', async () => {
    const [vaga] = await new DemoApi().listarVagas('bruno');
    const el = await renderizar({ ...vaga, motivos: [] });
    expect(el.querySelector('.porque')).toBeNull();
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

describe('motivos', () => {
  it('lê o sentido pelo prefixo', () => {
    expect(lerMotivo('+ Angular no título')).toEqual({
      texto: 'Angular no título',
      tom: 'positivo',
    });
    expect(lerMotivo('− Exige cidadania')).toEqual({ texto: 'Exige cidadania', tom: 'negativo' });
    expect(lerMotivo('- Cargo de chefia')).toEqual({ texto: 'Cargo de chefia', tom: 'negativo' });
    expect(lerMotivo('Angular')).toEqual({ texto: 'Angular', tom: 'neutro' }); // dados antigos
  });

  it('resumo: positivos primeiro, informativos depois', () => {
    const r = resumoMotivos(['Info', '+ A', '+ B', '+ C', '+ D']);
    expect(r.map((m) => m.texto)).toEqual(['A', 'B', 'C']);
    expect(resumoMotivos(['Info', '+ A']).map((m) => m.texto)).toEqual(['A', 'Info']);
  });

  it('resumo: o negativo mais forte sempre entra', () => {
    const r = resumoMotivos(['+ A', '+ B', '+ C', '− X', '− Y']);
    expect(r.map((m) => m.texto)).toEqual(['A', 'B', 'X']);
    expect(resumoMotivos(['− X'], 3).map((m) => m.tom)).toEqual(['negativo']);
  });
});
