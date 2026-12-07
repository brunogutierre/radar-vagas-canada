import { AuthError, Session, SupabaseClient } from '@supabase/supabase-js';
import { AutenticacaoDemo } from './autenticacao';
import { AutenticacaoSupabase, mensagemDeErro } from './autenticacao-supabase';

function clienteFalso(erro: AuthError | null = null) {
  let ouvinte: (evento: string, sessao: Session | null) => void = () => undefined;
  const auth = {
    onAuthStateChange: (fn: typeof ouvinte) => {
      ouvinte = fn;
      return { data: { subscription: { unsubscribe: () => undefined } } };
    },
    signInWithPassword: vi.fn(async () => ({ error: erro })),
    signOut: vi.fn(async () => ({ error: null })),
  };
  const emitir = (sessao: Session | null) => ouvinte('SIGNED_IN', sessao);
  return { cliente: { auth } as unknown as SupabaseClient, auth, emitir };
}

describe('AutenticacaoSupabase', () => {
  it('começa verificando e segue os eventos de sessão', () => {
    const { cliente, emitir } = clienteFalso();
    const autenticacao = new AutenticacaoSupabase(cliente);
    expect(autenticacao.usuario()).toBeUndefined();
    emitir({ user: { email: 'a@b.ca' } } as Session);
    expect(autenticacao.usuario()).toEqual({ email: 'a@b.ca' });
    emitir(null);
    expect(autenticacao.usuario()).toBeNull();
    expect(autenticacao.demo).toBe(false);
  });

  it('entrar devolve null quando dá certo', async () => {
    const { cliente, auth } = clienteFalso();
    expect(await new AutenticacaoSupabase(cliente).entrar('a@b.ca', 'senha')).toBeNull();
    expect(auth.signInWithPassword).toHaveBeenCalledWith({ email: 'a@b.ca', password: 'senha' });
  });

  it('entrar devolve a mensagem traduzida', async () => {
    const erro = new AuthError('Invalid login credentials', 400, 'invalid_credentials');
    const { cliente } = clienteFalso(erro);
    expect(await new AutenticacaoSupabase(cliente).entrar('a', 'b')).toBe(
      'E-mail ou senha incorretos.',
    );
  });

  it('sair encerra a sessão', async () => {
    const { cliente, auth } = clienteFalso();
    await new AutenticacaoSupabase(cliente).sair();
    expect(auth.signOut).toHaveBeenCalled();
  });

  it.each([
    [new AuthError('x', 429), 'Muitas tentativas. Espere um pouco e tente de novo.'],
    [new AuthError('Email not confirmed', 400), 'Não foi possível entrar: Email not confirmed'],
  ])('mensagemDeErro', (erro, esperado) => {
    expect(mensagemDeErro(erro)).toBe(esperado);
  });
});

describe('AutenticacaoDemo', () => {
  it('já começa logada e permite sair e entrar', async () => {
    const autenticacao = new AutenticacaoDemo();
    expect(autenticacao.demo).toBe(true);
    expect(autenticacao.usuario()).not.toBeNull();
    await autenticacao.sair();
    expect(autenticacao.usuario()).toBeNull();
    expect(await autenticacao.entrar()).toBeNull();
    expect(autenticacao.usuario()).not.toBeNull();
  });
});
