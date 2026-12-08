import { ChangeDetectionStrategy, Component, ElementRef, inject, viewChild } from '@angular/core';
import { Router, RouterOutlet } from '@angular/router';
import { Autenticacao } from './core/auth/autenticacao';
import { SiteHeader } from './layout/site-header';
import { Icon } from './shared/icon/icon';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, SiteHeader, Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <a class="skip-link" href="#main" (click)="irParaConteudo($event)">Pular para o conteúdo</a>
    <app-site-header>
      @if (autenticacao.demo) {
        <span class="selo-demo">Demonstração</span>
      }
      @if (autenticacao.usuario()) {
        <button class="btn btn--ghost btn--compacto" type="button" (click)="sair()">
          <app-icon name="log-out" />
          Sair
        </button>
      }
    </app-site-header>
    <main id="main" tabindex="-1" #main>
      <router-outlet />
    </main>
  `,
  styles: `
    .selo-demo {
      padding: var(--sp-1) var(--sp-3);
      border-radius: var(--r-full);
      background: var(--accent);
      color: var(--on-accent);
      font: var(--fw-semibold) var(--fs-xs) / var(--lh-snug) var(--font-mono);
      text-transform: uppercase;
      letter-spacing: var(--tracking-caps);
    }
  `,
})
export class App {
  protected readonly autenticacao = inject(Autenticacao);
  private readonly router = inject(Router);
  private readonly main = viewChild.required<ElementRef<HTMLElement>>('main');

  /** Sem JavaScript o link pula para #main; com ele, o foco também vai para o conteúdo. */
  protected irParaConteudo(evento: Event): void {
    evento.preventDefault();
    this.main().nativeElement.focus();
  }

  protected async sair(): Promise<void> {
    await this.autenticacao.sair();
    await this.router.navigateByUrl('/entrar');
  }
}
