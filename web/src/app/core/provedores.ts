import { EnvironmentProviders, makeEnvironmentProviders } from '@angular/core';
import { Autenticacao, AutenticacaoDemo } from './auth/autenticacao';
import { ConfigRadar } from './config';
import { DemoApi } from './dados/demo-api';
import { RadarApi } from './dados/radar-api';

export interface Implementacoes {
  api: RadarApi;
  autenticacao: Autenticacao;
}

export function implementacoesDemo(): Implementacoes {
  return { api: new DemoApi(), autenticacao: new AutenticacaoDemo() };
}

/**
 * Com config: Supabase (dados e login). Sem config: demonstração em memória.
 * O supabase-js (~100 kB) é carregado sob demanda: a demonstração nem o baixa.
 */
export async function criarImplementacoes(config: ConfigRadar | null): Promise<Implementacoes> {
  if (!config) return implementacoesDemo();
  const { implementacoesSupabase } = await import('./supabase');
  return implementacoesSupabase(config);
}

export function provideRadar(impl: Implementacoes = implementacoesDemo()): EnvironmentProviders {
  return makeEnvironmentProviders([
    { provide: RadarApi, useValue: impl.api },
    { provide: Autenticacao, useValue: impl.autenticacao },
  ]);
}
