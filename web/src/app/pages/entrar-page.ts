import { ChangeDetectionStrategy, Component, inject, input, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { Autenticacao } from '../core/auth/autenticacao';

/** Login por e-mail e senha (o cadastro público fica desligado no Supabase). */
@Component({
  selector: 'app-entrar-page',
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'page' },
  template: `
    <header class="page-header">
      <p class="eyebrow">Acesso restrito</p>
      <h1>Entrar</h1>
      @if (demo) {
        <p class="lead">
          Modo demonstração: este site não tem banco configurado e mostra vagas fictícias.
        </p>
      }
    </header>

    <form class="cartao" [formGroup]="form" (ngSubmit)="entrar()" novalidate>
      @if (!demo) {
        <label for="email">E-mail</label>
        <input id="email" type="email" formControlName="email" autocomplete="username" required />
        <label for="senha">Senha</label>
        <input
          id="senha"
          type="password"
          formControlName="senha"
          autocomplete="current-password"
          required
        />
      }
      @if (erro()) {
        <p class="erro" role="alert">{{ erro() }}</p>
      }
      <button class="btn btn--primary" type="submit" [disabled]="enviando()">
        {{ demo ? 'Ver a demonstração' : enviando() ? 'Entrando…' : 'Entrar' }}
      </button>
    </form>
  `,
  styles: `
    .cartao {
      display: grid;
      gap: var(--sp-2);
      max-inline-size: 26rem;
      padding: var(--sp-5);
      border: 1px solid var(--border);
      border-radius: var(--r-lg);
      background: var(--surface);
    }

    label {
      font-weight: var(--fw-medium);
    }

    input {
      min-block-size: var(--target);
      margin-block-end: var(--sp-3);
      padding-inline: var(--sp-3);
      border: 1px solid var(--border-strong);
      border-radius: var(--r-sm);
      background: var(--bg);
      color: var(--text);
      font: inherit;
    }

    .erro {
      margin: 0 0 var(--sp-2);
      color: light-dark(#a1262b, #ff9d9d);
      font-weight: var(--fw-medium);
    }
  `,
})
export class EntrarPage {
  /** Para onde voltar depois do login (query ?volta=). */
  readonly volta = input<string>();

  private readonly autenticacao = inject(Autenticacao);
  private readonly router = inject(Router);
  protected readonly demo = this.autenticacao.demo;
  protected readonly erro = signal<string | null>(null);
  protected readonly enviando = signal(false);
  protected readonly form = inject(NonNullableFormBuilder).group({
    email: ['', [Validators.required, Validators.email]],
    senha: ['', Validators.required],
  });

  protected async entrar(): Promise<void> {
    if (!this.demo && this.form.invalid) {
      this.erro.set('Preencha e-mail e senha.');
      return;
    }
    this.enviando.set(true);
    this.erro.set(null);
    const { email, senha } = this.form.getRawValue();
    const erro = await this.autenticacao.entrar(email, senha);
    this.enviando.set(false);
    if (erro) {
      this.erro.set(erro);
      return;
    }
    const volta = this.volta();
    // só caminhos internos: evita redirecionar para outro site
    await this.router.navigateByUrl(
      volta?.startsWith('/') && !volta.startsWith('//') ? volta : '/',
    );
  }
}
