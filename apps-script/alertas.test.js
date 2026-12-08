// Testes do Apps Script no Node (node --test apps-script), com Gmail e Supabase falsos.
const { test, beforeEach } = require('node:test');
const assert = require('node:assert/strict');
const script = require('./alertas.js');

const PROPRIEDADES = {
  SUPABASE_URL: 'https://ref.supabase.co/',
  SUPABASE_CHAVE: 'sb_publishable_abc',
  SEGREDO_ALERTAS: 's3gr3do',
};

function mensagem(id) {
  return {
    getId: () => id,
    getFrom: () => 'LinkedIn Job Alerts <jobalerts-noreply@linkedin.com>',
    getSubject: () => `Alerta ${id}`,
    getDate: () => new Date('2026-12-08T12:00:00Z'),
    getBody: () => `<p>${id}</p>`,
  };
}

function conversa(...ids) {
  const conv = { etiquetas: [], getMessages: () => ids.map(mensagem) };
  conv.addLabel = (etiqueta) => conv.etiquetas.push(etiqueta.nome);
  return conv;
}

let enviados;
let respostas;
let buscas;
let conversas;

beforeEach(() => {
  enviados = [];
  respostas = {};
  buscas = [];
  conversas = [];
  globalThis.PropertiesService = {
    getScriptProperties: () => ({ getProperty: (nome) => PROPRIEDADES[nome] ?? null }),
  };
  globalThis.GmailApp = {
    getUserLabelByName: () => null,
    createLabel: (nome) => ({ nome }),
    search: (consulta, inicio, maximo) => {
      buscas.push([consulta, inicio, maximo]);
      return conversas;
    },
  };
  globalThis.UrlFetchApp = {
    fetch: (url, opcoes) => {
      const corpo = JSON.parse(opcoes.payload);
      enviados.push({ url, opcoes, corpo });
      const [status, texto] = respostas[corpo.mensagem_id] ?? [200, '"novo"'];
      return { getResponseCode: () => status, getContentText: () => texto };
    },
  };
  globalThis.console = { ...console, log: () => {}, error: () => {} };
});

test('busca só as conversas da etiqueta ainda não enviadas', () => {
  script.enviarAlertas();
  assert.deepEqual(buscas, [['label:radar-vagas -label:radar-vagas-enviado', 0, 30]]);
});

test('envia cada mensagem e marca a conversa', () => {
  conversas = [conversa('a', 'b'), conversa('c')];
  respostas.b = [200, '"repetido"'];
  const resumo = script.enviarAlertas();

  assert.deepEqual(resumo, { conversas: 2, novos: 2, repetidos: 1, erros: 0 });
  assert.deepEqual(conversas[0].etiquetas, ['radar-vagas/enviado']);
  const [primeiro] = enviados;
  assert.equal(primeiro.url, 'https://ref.supabase.co/rest/v1/rpc/receber_alerta');
  assert.deepEqual(primeiro.opcoes.headers, { apikey: 'sb_publishable_abc' });
  assert.equal(primeiro.opcoes.muteHttpExceptions, true);
  assert.deepEqual(primeiro.corpo, {
    segredo: 's3gr3do',
    mensagem_id: 'a',
    remetente: 'LinkedIn Job Alerts <jobalerts-noreply@linkedin.com>',
    assunto: 'Alerta a',
    recebido_em: '2026-12-08T12:00:00.000Z',
    html: '<p>a</p>',
  });
});

test('com erro, não marca a conversa (tenta de novo na próxima hora)', () => {
  conversas = [conversa('a', 'b'), conversa('c')];
  respostas.b = [401, '{"message":"segredo inválido"}'];
  const resumo = script.enviarAlertas();

  assert.deepEqual(resumo, { conversas: 2, novos: 2, repetidos: 0, erros: 1 });
  assert.deepEqual(conversas[0].etiquetas, []);
  assert.deepEqual(conversas[1].etiquetas, ['radar-vagas/enviado']);
});

test('usa a etiqueta "enviado" que já existe', () => {
  const existente = { nome: 'radar-vagas/enviado', existente: true };
  GmailApp.getUserLabelByName = () => existente;
  GmailApp.createLabel = () => assert.fail('não deveria criar');
  conversas = [conversa('a')];
  script.enviarAlertas();
  assert.deepEqual(conversas[0].etiquetas, ['radar-vagas/enviado']);
});

test('propriedade faltando para com mensagem clara', () => {
  PropertiesService.getScriptProperties = () => ({ getProperty: () => '  ' });
  assert.throws(() => script.enviarAlertas(), /Falta a propriedade do script SUPABASE_URL/);
});

test('anon key antiga (JWT) vai também no Authorization', () => {
  assert.deepEqual(script.cabecalhos_('eyJhbGci'), {
    apikey: 'eyJhbGci',
    Authorization: 'Bearer eyJhbGci',
  });
});

test('instalarGatilho troca o gatilho antigo por um de hora em hora', () => {
  const apagados = [];
  const criados = [];
  const construtor = {
    timeBased: () => construtor,
    everyHours: (horas) => {
      criados.push(horas);
      return construtor;
    },
    create: () => {},
  };
  globalThis.ScriptApp = {
    getProjectTriggers: () => [
      { getHandlerFunction: () => 'enviarAlertas' },
      { getHandlerFunction: () => 'outra' },
    ],
    deleteTrigger: (g) => apagados.push(g.getHandlerFunction()),
    newTrigger: (nome) => {
      assert.equal(nome, 'enviarAlertas');
      return construtor;
    },
  };
  script.instalarGatilho();
  assert.deepEqual(apagados, ['enviarAlertas']);
  assert.deepEqual(criados, [1]);
});
