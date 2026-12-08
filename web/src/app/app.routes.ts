import { inject } from '@angular/core';
import { Router, Routes } from '@angular/router';
import { exigeLogin, somenteDeslogado } from './core/auth/guardas';
import { ehPessoa } from './core/pessoas';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'vagas/bruno' },
  {
    path: 'entrar',
    canMatch: [somenteDeslogado],
    loadComponent: () => import('./pages/entrar-page').then((m) => m.EntrarPage),
    title: 'Entrar · Radar de Vagas',
  },
  {
    path: 'vagas/:pessoa',
    canMatch: [
      (_route: unknown, segmentos: { path: string }[]) =>
        ehPessoa(segmentos[1]?.path) || inject(Router).parseUrl('/vagas/bruno'),
      exigeLogin,
    ],
    loadComponent: () => import('./pages/vagas/vagas-page').then((m) => m.VagasPage),
    title: 'Vagas · Radar de Vagas',
  },
  {
    path: 'vagas/:pessoa/:id',
    canMatch: [
      (_route: unknown, segmentos: { path: string }[]) =>
        (ehPessoa(segmentos[1]?.path) && /^\d+$/.test(segmentos[2]?.path ?? '')) ||
        inject(Router).parseUrl('/vagas/bruno'),
      exigeLogin,
    ],
    loadComponent: () => import('./pages/vaga/vaga-page').then((m) => m.VagaPage),
    title: 'Vaga · Radar de Vagas',
  },
  { path: '**', redirectTo: 'vagas/bruno' },
];
