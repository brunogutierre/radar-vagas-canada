import { registerLocaleData } from '@angular/common';
import localePt from '@angular/common/locales/pt';
import { ApplicationConfig, LOCALE_ID, provideBrowserGlobalErrorListeners } from '@angular/core';
import { provideRouter, withComponentInputBinding } from '@angular/router';
import { routes } from './app.routes';
import { ConfigRadar } from './core/config';
import { provideRadar } from './core/provedores';

registerLocaleData(localePt);

/** A config (Supabase ou demonstração) é lida antes do bootstrap, em main.ts. */
export function criarAppConfig(config: ConfigRadar | null): ApplicationConfig {
  return {
    providers: [
      provideBrowserGlobalErrorListeners(),
      // withComponentInputBinding: parâmetros de rota (ex.: :pessoa) chegam como input()
      provideRouter(routes, withComponentInputBinding()),
      { provide: LOCALE_ID, useValue: 'pt-BR' },
      provideRadar(config),
    ],
  };
}
