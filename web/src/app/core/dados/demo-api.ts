import { PessoaId } from '../pessoas';
import { VAGAS_DEMO } from './demo-dados';
import { COLUNAS_LISTA, Evento, Indice, Status, Vaga, VagaDetalhe } from './modelos';
import { RadarApi } from './radar-api';

/** Dados fictícios em memória: o app funciona sem Supabase (desenvolvimento e vitrine). */
export class DemoApi extends RadarApi {
  private readonly vagas = new Map<PessoaId, VagaDetalhe[]>();
  private readonly eventos = new Map<string, Evento[]>();
  private proximoEvento = 1;

  constructor(dados = VAGAS_DEMO) {
    super();
    let id = 1;
    for (const pessoa of ['bruno', 'monica'] as const) {
      this.vagas.set(
        pessoa,
        dados[pessoa].map((v) => ({
          ...v,
          id: id++,
          pessoa_id: pessoa,
          status: 'novo',
          indice_manual: null,
          indice_efetivo: v.indice,
        })),
      );
    }
  }

  async listarVagas(pessoa: PessoaId): Promise<Vaga[]> {
    return this.doPerfil(pessoa).map((v) => resumo(v));
  }

  async obterVaga(pessoa: PessoaId, id: number): Promise<VagaDetalhe | null> {
    const vaga = this.buscar(pessoa, id);
    return vaga ? structuredClone(vaga) : null;
  }

  async listarEventos(pessoa: PessoaId, vagaId: number): Promise<Evento[]> {
    return [...(this.eventos.get(`${pessoa}:${vagaId}`) ?? [])].reverse();
  }

  async mudarStatus(pessoa: PessoaId, vagaId: number, status: Status): Promise<void> {
    const vaga = this.exigir(pessoa, vagaId);
    if (vaga.status === status) return;
    this.registrar(pessoa, vagaId, { tipo: 'status', de: vaga.status, para: status, texto: null });
    vaga.status = status;
  }

  async mudarIndice(pessoa: PessoaId, vagaId: number, indice: Indice | null): Promise<void> {
    const vaga = this.exigir(pessoa, vagaId);
    if (vaga.indice_manual === indice) return;
    this.registrar(pessoa, vagaId, {
      tipo: 'indice',
      de: vaga.indice_manual,
      para: indice,
      texto: null,
    });
    vaga.indice_manual = indice;
    vaga.indice_efetivo = indice ?? vaga.indice;
  }

  async anotar(pessoa: PessoaId, vagaId: number, texto: string): Promise<void> {
    this.exigir(pessoa, vagaId);
    this.registrar(pessoa, vagaId, { tipo: 'nota', de: null, para: null, texto });
  }

  private doPerfil(pessoa: PessoaId): VagaDetalhe[] {
    return this.vagas.get(pessoa) ?? [];
  }

  private buscar(pessoa: PessoaId, id: number): VagaDetalhe | undefined {
    return this.doPerfil(pessoa).find((v) => v.id === id);
  }

  private exigir(pessoa: PessoaId, id: number): VagaDetalhe {
    const vaga = this.buscar(pessoa, id);
    if (!vaga) throw new Error(`Vaga ${id} não encontrada para ${pessoa}`);
    return vaga;
  }

  private registrar(pessoa: PessoaId, vagaId: number, evento: Omit<Evento, 'id' | 'criado_em'>) {
    const chave = `${pessoa}:${vagaId}`;
    const lista = this.eventos.get(chave) ?? [];
    lista.push({ ...evento, id: this.proximoEvento++, criado_em: new Date().toISOString() });
    this.eventos.set(chave, lista);
  }
}

function resumo(vaga: VagaDetalhe): Vaga {
  return Object.fromEntries(
    COLUNAS_LISTA.map((c) => [c, structuredClone(vaga[c])]),
  ) as unknown as Vaga;
}
