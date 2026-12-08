/**
 * Radar de Vagas: envia os alertas de vaga do Gmail para o Supabase.
 *
 * Roda no Google Apps Script (script.google.com) da conta do Gmail, a cada hora.
 * Só abre as conversas com a etiqueta "radar-vagas" (posta por um filtro do Gmail) e,
 * depois de enviá-las, marca com "radar-vagas/enviado". Passo a passo em README.md.
 *
 * Propriedades do script (Configurações do projeto → Propriedades do script):
 *   SUPABASE_URL     https://<ref>.supabase.co
 *   SUPABASE_CHAVE   chave pública (sb_publishable_… ou a anon key)
 *   SEGREDO_ALERTAS  resultado de: select privado.gerar_segredo_alertas();
 */

const ETIQUETA = 'radar-vagas';
const ETIQUETA_ENVIADO = 'radar-vagas/enviado';
/** Conversas por execução: folga para o limite de 6 min do Apps Script. */
const LOTE = 30;

/** Ponto de entrada do gatilho de hora em hora. */
function enviarAlertas() {
  const config = lerConfig_(PropertiesService.getScriptProperties());
  const enviado =
    GmailApp.getUserLabelByName(ETIQUETA_ENVIADO) || GmailApp.createLabel(ETIQUETA_ENVIADO);
  const resumo = { conversas: 0, novos: 0, repetidos: 0, erros: 0 };

  for (const conversa of GmailApp.search(consultaPendentes_(), 0, LOTE)) {
    resumo.conversas++;
    let tudoCerto = true;
    // Uma conversa pode ganhar mensagens novas depois de marcada: ela volta para a busca e
    // é reenviada inteira. O banco ignora as repetidas, então reenviar não duplica nada.
    for (const mensagem of conversa.getMessages()) {
      try {
        resumo[enviar_(config, mensagem) === 'novo' ? 'novos' : 'repetidos']++;
      } catch (erro) {
        tudoCerto = false;
        resumo.erros++;
        console.error(`Mensagem ${mensagem.getId()}: ${erro.message}`);
      }
    }
    if (tudoCerto) conversa.addLabel(enviado);
  }

  console.log(JSON.stringify(resumo));
  return resumo;
}

/** Rode uma vez à mão: autoriza o script e cria o gatilho de hora em hora (sem duplicar). */
function instalarGatilho() {
  for (const gatilho of ScriptApp.getProjectTriggers()) {
    if (gatilho.getHandlerFunction() === 'enviarAlertas') ScriptApp.deleteTrigger(gatilho);
  }
  ScriptApp.newTrigger('enviarAlertas').timeBased().everyHours(1).create();
  console.log('Gatilho criado: enviarAlertas de hora em hora.');
}

/** Na busca do Gmail, a barra das etiquetas aninhadas vira hífen. */
function consultaPendentes_() {
  return `label:${ETIQUETA} -label:${ETIQUETA_ENVIADO.replace('/', '-')}`;
}

function lerConfig_(propriedades) {
  const ler = (nome) => {
    const valor = (propriedades.getProperty(nome) || '').trim();
    if (!valor) throw new Error(`Falta a propriedade do script ${nome} (ver README).`);
    return valor;
  };
  return {
    url: ler('SUPABASE_URL').replace(/\/+$/, ''),
    chave: ler('SUPABASE_CHAVE'),
    segredo: ler('SEGREDO_ALERTAS'),
  };
}

/** Chave nova (sb_publishable_) vai só no apikey; a anon key antiga (JWT) também no Bearer. */
function cabecalhos_(chave) {
  const cabecalhos = { apikey: chave };
  if (chave.startsWith('eyJ')) cabecalhos.Authorization = `Bearer ${chave}`;
  return cabecalhos;
}

/** Envia uma mensagem; devolve "novo" ou "repetido" (resposta de receber_alerta). */
function enviar_(config, mensagem) {
  const resposta = UrlFetchApp.fetch(`${config.url}/rest/v1/rpc/receber_alerta`, {
    method: 'post',
    contentType: 'application/json',
    headers: cabecalhos_(config.chave),
    payload: JSON.stringify({
      segredo: config.segredo,
      mensagem_id: mensagem.getId(),
      remetente: mensagem.getFrom(),
      assunto: mensagem.getSubject(),
      recebido_em: mensagem.getDate().toISOString(),
      html: mensagem.getBody(),
    }),
    muteHttpExceptions: true,
  });
  const status = resposta.getResponseCode();
  const texto = resposta.getContentText();
  if (status !== 200) throw new Error(`Supabase respondeu ${status}: ${texto.slice(0, 300)}`);
  return JSON.parse(texto);
}

// Só para os testes no Node (no Apps Script, `module` não existe).
if (typeof module !== 'undefined') {
  module.exports = { enviarAlertas, instalarGatilho, consultaPendentes_, lerConfig_, cabecalhos_ };
}
