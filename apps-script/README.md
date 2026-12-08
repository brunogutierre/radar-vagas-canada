# Alertas de vaga por e-mail (Google Apps Script)

O LinkedIn, o Indeed, o Jobillico, o Talent.com e o Eluta mandam alertas de vagas por e-mail. Este script leva esses alertas do Gmail para o Supabase, sem acessar os sites. O coletor extrai as vagas dos alertas na rodada noturna.

```
Site de vagas ──e-mail──▶ Gmail ──filtro──▶ etiqueta "radar-vagas"
                                              │ Apps Script, de hora em hora
                                              ▼
                         Supabase: receber_alerta() ──▶ tabela alerta_email
                                                              │ coletor (noite)
                                                              ▼
                                                    vagas avaliadas no radar
```

## Por que assim

- **Sem raspar os sites:** o LinkedIn e o Indeed proíbem coleta automática. Os alertas que eles mesmos enviam são o caminho permitido.
- **No próprio Gmail:** não precisa de e-mail novo nem de senha de app. O script roda na conta Google do dono e só abre as conversas com a etiqueta `radar-vagas`.
- **O script só entrega:** ele envia o e-mail inteiro, e a extração fica no coletor, em Python, com testes. Assim, quando um site mudar o layout do alerta, o conserto é no repositório e o script não muda.
- **Entrada fechada:** o script usa a chave pública com um segredo próprio, que o banco guarda só como hash. A função `receber_alerta` só insere: ela recusa remetentes que não sejam dos sites e ignora repetidos. Ninguém lê os alertas pela API.

## Instalação (uma vez)

1. **Migração:** no Supabase, abra *SQL Editor → New query*. Cole `supabase/migrations/20261210000000_alerta_email.sql` e clique em **Run**.
2. **Segredo:** em outra query, rode:
   ```sql
   select privado.gerar_segredo_alertas();
   ```
   Copie o valor retornado; ele só aparece uma vez. Se perder, rode de novo, e o valor antigo deixa de valer.
3. **Etiqueta no Gmail:** na barra lateral, clique em *Etiquetas → +* e crie `radar-vagas`.
4. **Script:**
   1. Abra https://script.google.com e clique em **Novo projeto**. Renomeie para "Radar de Vagas: alertas".
   2. Apague o conteúdo de `Código.gs`, cole o de [`alertas.js`](alertas.js) e salve (Ctrl+S).
   3. Abra *Configurações do projeto* (engrenagem) e, em **Propriedades do script**, adicione:

      | Propriedade | Valor |
      |---|---|
      | `SUPABASE_URL` | Project URL (`https://<ref>.supabase.co`) |
      | `SUPABASE_CHAVE` | Publishable key (`sb_publishable_…`) ou anon key |
      | `SEGREDO_ALERTAS` | o valor do passo 2 |

   4. Volte ao *Editor*, escolha a função **`instalarGatilho`** e clique em **Executar**.
   5. **Autorize:** o Google avisa que o app não foi verificado, porque o script é seu e não foi publicado. Clique em *Avançado → Acessar Radar de Vagas (não seguro) → Permitir*.
      - A permissão pedida cobre o Gmail inteiro, mas o código só busca `label:radar-vagas`. Confira em `consultaPendentes_()`.
5. **Filtros (um por site):** quando chegar o primeiro alerta de cada site:
   1. abra o e-mail e clique em *⋮ → Filtrar mensagens como esta*;
   2. deixe só o campo **De** preenchido e clique em **Criar filtro**;
   3. marque **Aplicar a etiqueta: radar-vagas** e **Também aplicar o filtro às conversas correspondentes**;
   4. opcional: marque **Pular a Caixa de entrada**.
   - Filtre pelo endereço exato do alerta (ex.: `jobalerts-noreply@linkedin.com`), **não** pelo domínio inteiro. Assim, mensagens e convites do LinkedIn não entram.
6. **Teste:** escolha **`enviarAlertas`** e clique em **Executar**. O log mostra algo como `{"conversas":2,"novos":5,"repetidos":0,"erros":0}`.
   - No Supabase, os alertas aparecem em *Table Editor → alerta_email*.
   - As conversas enviadas ganham a etiqueta `radar-vagas/enviado`.

## Se algo der errado

O log fica em *Execuções*, no menu à esquerda do Apps Script.

| Mensagem | Causa | O que fazer |
|---|---|---|
| `Falta a propriedade do script …` | propriedade não criada ou com nome diferente | Confira o passo 4.3. |
| `Supabase respondeu 404` | migração não aplicada | Faça o passo 1. |
| `Supabase respondeu 401 … segredo inválido` | segredo errado ou trocado | Repita o passo 2 e atualize `SEGREDO_ALERTAS`. |
| `Supabase respondeu 400 … remetente não aceito` | filtro pegou e-mail de outro remetente | Corrija o filtro. Se for um site novo, ele precisa entrar em `privado.remetente_aceito`. |

Conversas com erro ficam sem a etiqueta `enviado`, e o script tenta de novo na hora seguinte.

## Testes

O script roda no Node com o Gmail e o Supabase falsos:

```bash
node --test "apps-script/*.test.js"
```
