import { bootstrapApplication } from '@angular/platform-browser';
import { App } from './app/app';
import { criarAppConfig } from './app/app.config';
import { carregarConfig } from './app/core/config';

carregarConfig()
  .then((config) => bootstrapApplication(App, criarAppConfig(config)))
  .catch((err) => console.error(err));
