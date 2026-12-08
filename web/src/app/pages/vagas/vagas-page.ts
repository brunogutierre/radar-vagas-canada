import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  resource,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import {
  INDICES,
  ROTULO_GRUPO,
  ROTULO_INDICE,
  ROTULO_STATUS,
  STATUS,
} from '../../core/dados/modelos';
import { RadarApi } from '../../core/dados/radar-api';
import { nomeDaPessoa, PessoaId } from '../../core/pessoas';
import { Icon } from '../../shared/icon/icon';
import { VagaCard } from '../../shared/vaga/vaga-card';
import {
  contarPorGrupo,
  ehRecente,
  filtrar,
  filtrarBase,
  filtrarSemGrupo,
  lerFiltros,
} from './filtros';

/**
 * Vagas de um perfil. Grupo, status, índice e Rural ficam na URL (?grupo=&status=&indice=&rural=1):
 * o filtro sobrevive ao recarregar, ao voltar e pode ser compartilhado.
 */
@Component({
  selector: 'app-vagas-page',
  imports: [Icon, RouterLink, VagaCard],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'page' },
  templateUrl: './vagas-page.html',
  styleUrl: './vagas-page.scss',
})
export class VagasPage {
  readonly pessoa = input.required<PessoaId>();
  readonly grupo = input<string>();
  readonly status = input<string>();
  readonly indice = input<string>();
  readonly rural = input<string>();

  private readonly api = inject(RadarApi);
  private readonly router = inject(Router);

  protected readonly nome = computed(() => nomeDaPessoa(this.pessoa()));
  protected readonly vagas = resource({
    params: () => this.pessoa(),
    loader: ({ params }) => this.api.listarVagas(params),
  });
  protected readonly filtros = computed(() =>
    lerFiltros({
      grupo: this.grupo(),
      status: this.status(),
      indice: this.indice(),
      rural: this.rural(),
    }),
  );
  private readonly todas = computed(() => (this.vagas.hasValue() ? this.vagas.value() : []));
  protected readonly visiveis = computed(() => filtrar(this.todas(), this.filtros()));
  protected readonly abas = computed(() => {
    const candidatas = filtrarSemGrupo(this.todas(), this.filtros());
    return [
      { grupo: 'todos', rotulo: 'Todos', total: candidatas.length },
      ...contarPorGrupo(candidatas).map((g) => ({ ...g, rotulo: ROTULO_GRUPO[g.grupo] })),
    ];
  });
  /** Elegíveis ao Rural no filtro de status e índice atual (todos os grupos). */
  protected readonly totalRural = computed(
    () => filtrarBase(this.todas(), this.filtros()).filter((v) => v.rural !== null).length,
  );
  protected readonly recentes = computed(() => {
    const agora = new Date();
    return new Set(
      this.todas()
        .filter((v) => ehRecente(v, agora))
        .map((v) => v.id),
    );
  });

  protected readonly opcoesStatus = [
    { valor: 'ativas', rotulo: 'Ativas (sem recusadas e descartadas)' },
    { valor: 'todas', rotulo: 'Todas' },
    ...STATUS.map((s) => ({ valor: s, rotulo: ROTULO_STATUS[s] })),
  ];
  protected readonly opcoesIndice = [
    { valor: 'todos', rotulo: 'Todos' },
    ...INDICES.map((i) => ({ valor: i, rotulo: ROTULO_INDICE[i] })),
  ];

  protected alternarRural(): void {
    void this.router.navigate([], {
      queryParams: { rural: this.filtros().rural ? null : 1 },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  protected filtrarPor(campo: 'status' | 'indice', evento: Event): void {
    const valor = (evento.target as HTMLSelectElement).value;
    void this.router.navigate([], {
      queryParams: { [campo]: valor },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }
}
