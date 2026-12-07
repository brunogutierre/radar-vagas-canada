import { EnvironmentProviders, makeEnvironmentProviders } from '@angular/core';
import { createClient } from '@supabase/supabase-js';
import { Autenticacao, AutenticacaoDemo } from './auth/autenticacao';
import { AutenticacaoSupabase } from './auth/autenticacao-supabase';
import { ConfigRadar, CONFIG_RADAR } from './config';
import { DemoApi } from './dados/demo-api';
import { RadarApi } from './dados/radar-api';
import { SupabaseApi } from './dados/supabase-api';

/** Com config: Supabase (dados e login). Sem config: demonstração em memória. */
export function provideRadar(config: ConfigRadar | null): EnvironmentProviders {
  if (!config) {
    return makeEnvironmentProviders([
      { provide: CONFIG_RADAR, useValue: null },
      { provide: RadarApi, useValue: new DemoApi() },
      { provide: Autenticacao, useValue: new AutenticacaoDemo() },
    ]);
  }
  const cliente = createClient(config.supabaseUrl, config.supabaseChave);
  return makeEnvironmentProviders([
    { provide: CONFIG_RADAR, useValue: config },
    { provide: RadarApi, useValue: new SupabaseApi(cliente) },
    { provide: Autenticacao, useValue: new AutenticacaoSupabase(cliente) },
  ]);
}
