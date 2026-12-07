import { signal } from '@angular/core';
import { Autenticacao, Usuario } from './autenticacao';

/** Para testes: sessão controlada à mão e resposta de login configurável. */
export class AutenticacaoFalsa extends Autenticacao {
  readonly demo: boolean;
  readonly sessao = signal<Usuario | null | undefined>(undefined);
  readonly usuario = this.sessao.asReadonly();
  erroAoEntrar: string | null = null;
  readonly entradas: [string, string][] = [];

  constructor({ demo = false, usuario }: { demo?: boolean; usuario?: Usuario | null } = {}) {
    super();
    this.demo = demo;
    this.sessao.set(usuario);
  }

  async entrar(email: string, senha: string): Promise<string | null> {
    this.entradas.push([email, senha]);
    if (!this.erroAoEntrar) this.sessao.set({ email });
    return this.erroAoEntrar;
  }

  async sair(): Promise<void> {
    this.sessao.set(null);
  }
}
