import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { ROTULO_INDICE, ROTULO_RURAL, ROTULO_STATUS, Vaga } from '../../core/dados/modelos';
import { RouterLink } from '@angular/router';
import { Icon } from '../icon/icon';
import { empresaDaVaga, localDaVaga, resumoMotivos } from './rotulos';

/** Uma vaga na lista: cartão no celular, linha a partir de 900 px (só CSS). */
@Component({
  selector: 'app-vaga-card',
  imports: [DatePipe, Icon, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let v = vaga();
    <article class="cartao" [attr.data-indice]="v.indice_efetivo">
      <div class="selos">
        <span class="indice">
          <span class="visually-hidden">Índice</span>
          {{ rotuloIndice[v.indice_efetivo] }}
          @if (v.indice_manual) {
            <span class="visually-hidden">(definido à mão)</span><span aria-hidden="true">*</span>
          }
        </span>
        @if (recente()) {
          <span class="nova">Nova</span>
        }
        @if (v.rural) {
          <span class="rural">Rural</span>
        }
        @if (v.fechada_em) {
          <span class="encerrada">Encerrada</span>
        }
        @if (v.status !== 'novo') {
          <span class="status">{{ rotuloStatus[v.status] }}</span>
        }
      </div>

      <div class="principal">
        <h2 class="titulo">
          <a [routerLink]="['/vagas', v.pessoa_id, v.id]">{{ v.titulo }}</a>
        </h2>
        <ul class="meta">
          <li><app-icon name="building" />{{ empresa() }}</li>
          <li><app-icon name="map-pin" />{{ local() }}</li>
          @if (v.rural) {
            <li class="programa">
              <app-icon name="sprout" /><span class="visually-hidden">Programa Rural:</span>
              {{ rotuloRural[v.rural] }}{{ v.rural_comunidade ? ' · ' + v.rural_comunidade : '' }}
            </li>
          }
        </ul>
      </div>

      @if (motivos().length) {
        <ul class="porque" aria-label="Por que interessa">
          @for (m of motivos(); track m.texto) {
            <li [attr.data-tom]="m.tom">
              @if (m.tom === 'negativo') {
                <span aria-hidden="true">−</span><span class="visually-hidden">Ponto contra:</span>
              }
              {{ m.texto }}
            </li>
          }
        </ul>
      }

      <div class="rodape">
        @if (v.publicada_em) {
          <span class="data"
            ><app-icon name="calendar" /><span class="visually-hidden">Publicada em</span>
            {{ v.publicada_em | date: 'd MMM' }}</span
          >
        }
        @if (v.salario) {
          <span class="salario">{{ v.salario }}</span>
        }
        <a class="btn btn--ghost btn--compacto" [href]="v.url" target="_blank" rel="noopener">
          Ver anúncio <app-icon name="external-link" />
          <span class="visually-hidden">(abre em nova aba)</span>
        </a>
      </div>
    </article>
  `,
  styleUrl: './vaga-card.scss',
})
export class VagaCard {
  readonly vaga = input.required<Vaga>();
  /** Calculado pela página (depende do relógio). */
  readonly recente = input(false);

  protected readonly rotuloIndice = ROTULO_INDICE;
  protected readonly rotuloStatus = ROTULO_STATUS;
  protected readonly rotuloRural = ROTULO_RURAL;
  protected readonly empresa = computed(() => empresaDaVaga(this.vaga()));
  protected readonly local = computed(() => localDaVaga(this.vaga()));
  protected readonly motivos = computed(() => resumoMotivos(this.vaga().motivos));
}
