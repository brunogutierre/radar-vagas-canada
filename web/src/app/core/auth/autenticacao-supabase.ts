import { signal } from '@angular/core';
import type { AuthError, Session, SupabaseClient } from '@supabase/supabase-js';
import { Autenticacao, Usuario } from './autenticacao';

function usuarioDa(sessao: Session | null): Usuario | null {
  return sessao?.user ? { email: sessao.user.email ?? '' } : null;
}

/** Traduz os erros mais comuns do Supabase Auth; o resto aparece como veio. */
export function mensagemDeErro(erro: AuthError): string {
  if (erro.code === 'invalid_credentials') return 'E-mail ou senha incorretos.';
  if (erro.status === 429) return 'Muitas tentativas. Espere um pouco e tente de novo.';
  return `Não foi possível entrar: ${erro.message}`;
}

export class AutenticacaoSupabase extends Autenticacao {
  readonly demo = false;
  private readonly atual = signal<Usuario | null | undefined>(undefined);
  readonly usuario = this.atual.asReadonly();

  constructor(private readonly cliente: SupabaseClient) {
    super();
    // A sessão fica no localStorage; o evento inicial diz se ainda é válida.
    cliente.auth.onAuthStateChange((_evento, sessao) => this.atual.set(usuarioDa(sessao)));
  }

  async entrar(email: string, senha: string): Promise<string | null> {
    const { error } = await this.cliente.auth.signInWithPassword({ email, password: senha });
    return error ? mensagemDeErro(error) : null;
  }

  async sair(): Promise<void> {
    await this.cliente.auth.signOut();
  }
}
