import { Signal, signal } from '@angular/core';

export interface Usuario {
  email: string;
}

/** Login. Duas implementações: Supabase Auth e demonstração (sempre "logado"). */
export abstract class Autenticacao {
  /** undefined = ainda verificando a sessão salva; null = deslogado. */
  abstract readonly usuario: Signal<Usuario | null | undefined>;
  abstract readonly demo: boolean;
  /** Devolve a mensagem de erro, ou null quando deu certo. */
  abstract entrar(email: string, senha: string): Promise<string | null>;
  abstract sair(): Promise<void>;
}

export class AutenticacaoDemo extends Autenticacao {
  readonly demo = true;
  private readonly atual = signal<Usuario | null>({ email: 'demonstração' });
  readonly usuario = this.atual.asReadonly();

  async entrar(): Promise<string | null> {
    this.atual.set({ email: 'demonstração' });
    return null;
  }

  async sair(): Promise<void> {
    this.atual.set(null);
  }
}
