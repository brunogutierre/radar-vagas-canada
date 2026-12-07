import { TestBed } from '@angular/core/testing';
import { Autenticacao } from './auth/autenticacao';
import { DemoApi } from './dados/demo-api';
import { RadarApi } from './dados/radar-api';
import { SupabaseApi } from './dados/supabase-api';
import { criarImplementacoes, provideRadar } from './provedores';

describe('criarImplementacoes', () => {
  it('sem config usa a demonstração', async () => {
    TestBed.configureTestingModule({ providers: [provideRadar(await criarImplementacoes(null))] });
    expect(TestBed.inject(RadarApi)).toBeInstanceOf(DemoApi);
    expect(TestBed.inject(Autenticacao).demo).toBe(true);
  });

  it('com config usa o Supabase', async () => {
    const config = { supabaseUrl: 'https://abc.supabase.co', supabaseChave: 'sb_publishable_x' };
    TestBed.configureTestingModule({
      providers: [provideRadar(await criarImplementacoes(config))],
    });
    expect(TestBed.inject(RadarApi)).toBeInstanceOf(SupabaseApi);
    expect(TestBed.inject(Autenticacao).demo).toBe(false);
  });
});
