import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { nomeDaPessoa, PessoaId } from '../core/pessoas';

/** Lista de vagas de um perfil (a lista em si chega com a camada de dados). */
@Component({
  selector: 'app-vagas-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'page' },
  template: `
    <header class="page-header">
      <p class="eyebrow">Vagas</p>
      <h1>{{ nome() }}</h1>
    </header>
  `,
})
export class VagasPage {
  readonly pessoa = input.required<PessoaId>();
  protected readonly nome = computed(() => nomeDaPessoa(this.pessoa()));
}
