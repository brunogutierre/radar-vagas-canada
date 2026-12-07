import { InjectionToken } from '@angular/core';

/** Conexão com o Supabase. URL e chave pública (publishable/anon): não são segredos. */
export interface ConfigRadar {
  supabaseUrl: string;
  supabaseChave: string;
}

/** null = modo demonstração (sem config.json). */
export const CONFIG_RADAR = new InjectionToken<ConfigRadar | null>('CONFIG_RADAR');

function valida(dados: unknown): dados is ConfigRadar {
  const c = dados as Partial<ConfigRadar> | null;
  return (
    typeof c?.supabaseUrl === 'string' &&
    c.supabaseUrl.startsWith('https://') &&
    typeof c.supabaseChave === 'string' &&
    c.supabaseChave.length > 0
  );
}

/**
 * Lê `config.json` (gerado no deploy, fora do git) antes de iniciar o app.
 * Sem o arquivo, ou com conteúdo inválido, o app roda em modo demonstração.
 */
export async function carregarConfig(buscar: typeof fetch = fetch): Promise<ConfigRadar | null> {
  try {
    const resposta = await buscar('config.json', { cache: 'no-store' });
    if (!resposta.ok) return null;
    const dados: unknown = await resposta.json();
    return valida(dados) ? dados : null;
  } catch {
    return null;
  }
}
