import { inject, Injector } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { CanMatchFn, Router, UrlSegment } from '@angular/router';
import { filter, firstValueFrom } from 'rxjs';
import { Autenticacao, Usuario } from './autenticacao';

/** Espera a verificação da sessão salva terminar (usuario deixa de ser undefined). */
export async function sessaoAtual(
  autenticacao: Autenticacao,
  injector: Injector,
): Promise<Usuario | null> {
  const atual = autenticacao.usuario();
  if (atual !== undefined) return atual;
  const definido = toObservable(autenticacao.usuario, { injector }).pipe(
    filter((u): u is Usuario | null => u !== undefined),
  );
  return firstValueFrom(definido);
}

/** Páginas com dados: sem login, vai para /entrar e volta depois. */
export const exigeLogin: CanMatchFn = async (_rota, segmentos: UrlSegment[]) => {
  const router = inject(Router);
  if (await sessaoAtual(inject(Autenticacao), inject(Injector))) return true;
  const volta = '/' + segmentos.map((s) => s.path).join('/');
  return router.createUrlTree(['/entrar'], { queryParams: { volta } });
};

/** /entrar com sessão ativa não faz sentido: vai para o início. */
export const somenteDeslogado: CanMatchFn = async () => {
  const router = inject(Router);
  const usuario = await sessaoAtual(inject(Autenticacao), inject(Injector));
  return usuario ? router.parseUrl('/') : true;
};
