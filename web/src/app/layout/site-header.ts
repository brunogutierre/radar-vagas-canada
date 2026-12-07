import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { PESSOAS } from '../core/pessoas';
import { Icon } from '../shared/icon/icon';

/**
 * Abaixo de 900px: duas linhas (marca, depois os links), sem menu hambúrguer.
 * A partir de 900px: uma linha fixa no topo. Mesmo desenho do hire-gts-quebec.
 */
@Component({
  selector: 'app-site-header',
  imports: [Icon, RouterLink, RouterLinkActive],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header class="site-header">
      <a class="brand" routerLink="/">
        <span class="brand-mark" aria-hidden="true"><app-icon name="radar" /></span>
        <span class="brand-name">Radar de Vagas</span>
      </a>
      <nav class="main-nav" aria-label="Principal">
        <ul>
          @for (pessoa of pessoas; track pessoa.id) {
            <li>
              <a
                [routerLink]="['/vagas', pessoa.id]"
                routerLinkActive="ativo"
                ariaCurrentWhenActive="page"
                >Vagas · {{ pessoa.nome }}</a
              >
            </li>
          }
        </ul>
      </nav>
      <div class="tools"><ng-content /></div>
    </header>
  `,
  styleUrl: './site-header.scss',
})
export class SiteHeader {
  protected readonly pessoas = PESSOAS;
}
