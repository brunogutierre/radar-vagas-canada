import { ChangeDetectionStrategy, Component, ElementRef, viewChild } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { SiteHeader } from './layout/site-header';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, SiteHeader],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <a class="skip-link" href="#main" (click)="irParaConteudo($event)">Pular para o conteúdo</a>
    <app-site-header />
    <main id="main" tabindex="-1" #main>
      <router-outlet />
    </main>
  `,
})
export class App {
  private readonly main = viewChild.required<ElementRef<HTMLElement>>('main');

  /** Sem JavaScript o link pula para #main; com ele, o foco também vai para o conteúdo. */
  protected irParaConteudo(evento: Event): void {
    evento.preventDefault();
    this.main().nativeElement.focus();
  }
}
