import { ehPessoa, nomeDaPessoa } from './pessoas';

describe('pessoas', () => {
  it('reconhece só os perfis cadastrados', () => {
    expect(ehPessoa('bruno')).toBe(true);
    expect(ehPessoa('monica')).toBe(true);
    expect(ehPessoa('Bruno')).toBe(false);
    expect(ehPessoa(undefined)).toBe(false);
  });

  it('dá o nome com acento', () => {
    expect(nomeDaPessoa('monica')).toBe('Mônica');
  });
});
