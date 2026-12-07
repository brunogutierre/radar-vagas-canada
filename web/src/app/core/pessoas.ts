/** Os dois perfis acompanhados (mesmos ids da tabela `pessoa`). */
export const PESSOAS = [
  { id: 'bruno', nome: 'Bruno' },
  { id: 'monica', nome: 'Mônica' },
] as const;

export type PessoaId = (typeof PESSOAS)[number]['id'];

export function ehPessoa(valor: unknown): valor is PessoaId {
  return PESSOAS.some((p) => p.id === valor);
}

export function nomeDaPessoa(id: PessoaId): string {
  return PESSOAS.find((p) => p.id === id)?.nome ?? id;
}
