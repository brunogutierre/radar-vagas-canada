import { inject } from '@angular/core';
import { Router, Routes } from '@angular/router';
import { ehPessoa } from './core/pessoas';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'vagas/bruno' },
  {
    path: 'vagas/:pessoa',
    canMatch: [
      (_route: unknown, segmentos: { path: string }[]) =>
        ehPessoa(segmentos[1]?.path) || inject(Router).parseUrl('/vagas/bruno'),
    ],
    loadComponent: () => import('./pages/vagas-page').then((m) => m.VagasPage),
    title: 'Vagas · Radar de Vagas',
  },
  { path: '**', redirectTo: 'vagas/bruno' },
];
