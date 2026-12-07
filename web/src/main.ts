import { bootstrapApplication } from '@angular/platform-browser';
import { App } from './app/app';
import { criarAppConfig } from './app/app.config';
import { carregarConfig } from './app/core/config';
import { criarImplementacoes } from './app/core/provedores';

carregarConfig()
  .then(criarImplementacoes)
  .then((impl) => bootstrapApplication(App, criarAppConfig(impl)))
  .catch((err) => console.error(err));
