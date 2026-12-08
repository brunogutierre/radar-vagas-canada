import { createClient } from '@supabase/supabase-js';
import { AutenticacaoSupabase } from './auth/autenticacao-supabase';
import { ConfigRadar } from './config';
import { SupabaseApi } from './dados/supabase-api';
import type { Implementacoes } from './provedores';

/** Único ponto que importa o supabase-js em tempo de execução (chunk carregado sob demanda). */
export function implementacoesSupabase(config: ConfigRadar): Implementacoes {
  const cliente = createClient(config.supabaseUrl, config.supabaseChave);
  return { api: new SupabaseApi(cliente), autenticacao: new AutenticacaoSupabase(cliente) };
}
