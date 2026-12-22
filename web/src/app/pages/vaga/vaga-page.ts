import { DatePipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  numberAttribute,
  resource,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import {
  Indice,
  INDICES,
  ROTULO_GRUPO,
  ROTULO_INDICE,
  ROTULO_RURAL,
  ROTULO_STATUS,
  rotuloFonte,
  Status,
  STATUS,
} from '../../core/dados/modelos';
import { RadarApi } from '../../core/dados/radar-api';
import { nomeDaPessoa, PessoaId } from '../../core/pessoas';
import { Icon } from '../../shared/icon/icon';
import { empresaDaVaga, lerMotivo, localDaVaga } from '../../shared/vaga/rotulos';
import { descreverEvento, extrasVisiveis } from './eventos';

/** Página de uma vaga: dados, por que o índice, acompanhamento e linha do tempo. */
@Component({
  selector: 'app-vaga-page',
  imports: [DatePipe, Icon, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'page' },
  templateUrl: './vaga-page.html',
  styleUrl: './vaga-page.scss',
})
export class VagaPage {
  readonly pessoa = input.required<PessoaId>();
  readonly id = input.required({ transform: numberAttribute });

  private readonly api = inject(RadarApi);
  protected readonly nome = computed(() => nomeDaPessoa(this.pessoa()));
  protected readonly vaga = resource({
    params: () => ({ pessoa: this.pessoa(), id: this.id() }),
    loader: ({ params }) => this.api.obterVaga(params.pessoa, params.id),
  });
  protected readonly eventos = resource({
    params: () => ({ pessoa: this.pessoa(), id: this.id() }),
    loader: ({ params }) => this.api.listarEventos(params.pessoa, params.id),
  });

  protected readonly empresa = computed(() => {
    const v = this.vaga.value();
    return v ? empresaDaVaga(v) : '';
  });
  protected readonly local = computed(() => {
    const v = this.vaga.value();
    return v ? localDaVaga(v) : '';
  });
  protected readonly fonte = computed(() => rotuloFonte(this.vaga.value()?.fonte ?? ''));
  protected readonly motivos = computed(() => (this.vaga.value()?.motivos ?? []).map(lerMotivo));
  protected readonly extras = computed(() => extrasVisiveis(this.vaga.value()?.extras ?? {}));

  protected readonly salvando = signal(false);
  protected readonly mensagem = signal<{ tipo: 'ok' | 'erro'; texto: string } | null>(null);

  protected readonly rotuloGrupo = ROTULO_GRUPO;
  protected readonly rotuloRural = ROTULO_RURAL;
  protected readonly rotuloIndice = ROTULO_INDICE;
  protected readonly opcoesStatus = STATUS.map((s) => ({ valor: s, rotulo: ROTULO_STATUS[s] }));
  protected readonly opcoesIndice = INDICES.map((i) => ({ valor: i, rotulo: ROTULO_INDICE[i] }));
  protected readonly descrever = descreverEvento;

  protected mudarStatus(evento: Event): Promise<void> {
    const status = (evento.target as HTMLSelectElement).value as Status;
    return this.salvar('Status salvo.', () =>
      this.api.mudarStatus(this.pessoa(), this.id(), status),
    );
  }

  protected mudarIndice(evento: Event): Promise<void> {
    const valor = (evento.target as HTMLSelectElement).value;
    const indice = valor === 'automatico' ? null : (valor as Indice);
    return this.salvar('Índice salvo.', () =>
      this.api.mudarIndice(this.pessoa(), this.id(), indice),
    );
  }

  protected async anotar(campo: HTMLTextAreaElement): Promise<void> {
    const texto = campo.value.trim();
    if (!texto) return;
    await this.salvar('Anotação adicionada.', async () => {
      await this.api.anotar(this.pessoa(), this.id(), texto);
      campo.value = '';
    });
  }

  private async salvar(sucesso: string, acao: () => Promise<void>): Promise<void> {
    this.salvando.set(true);
    this.mensagem.set(null);
    try {
      await acao();
      this.mensagem.set({ tipo: 'ok', texto: sucesso });
    } catch {
      this.mensagem.set({ tipo: 'erro', texto: 'Não foi possível salvar. Tente de novo.' });
    } finally {
      this.salvando.set(false);
      this.vaga.reload();
      this.eventos.reload();
    }
  }
}
