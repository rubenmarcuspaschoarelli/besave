# BSV-70 · Captura web: Promobit em ritmo lento e pausa depois de bloqueio

**Papel:** Python (só stdlib) · **Pasta:** `tools/capture-web-apoio/` (+ `tools/tests/test_web_*.py`) ·
**Roda em:** PC do dono · **Depende de:** BSV-66 (em `main`). Lições 14, 28

## Contexto
Em 30/11, o redirect do Promobit (`/Redirect/to/{id}/`, o mesmo do botão "Ir à loja") passou a responder
HTTP 429 depois de ~30 chamadas em ~10 min (`--simular` e a 1ª rodada real). Continuou bloqueado nas rodadas de
10:13, 11:29, 12:03 e 14:17. Às 14:48 o dono clicou em "Ir à loja" no navegador, na mesma rede, e recebeu a página
"Você atingiu o limite de acessos … será reestabelecido assim que sua taxa de acessos se normalizar". O limite é por
IP e vale também para o navegador. Cada rodada que tenta o redirect com o bloqueio ativo mantém a taxa alta.

Hoje o Promobit entra no rodízio como os outros sites: até `por_menu` (5) por menu, sem teto próprio, e o redirect
só espera a `pausa_s` comum (3–6 s). Decisão do dono: **menos da metade das ofertas** do Promobit por rodada e
**no máximo um redirect por minuto**. O Promobit está desligado (`habilitado: false`) no PC até esta PR entrar.

## Saídas
1. **Teto do site.** Novo `teto` opcional por site em `sites.<SITE>` = máximo de gravadas daquele site na
   rodada. No exemplo e no padrão do Promobit, **4**: hoje ele leva ~10 de 30. Atingido o teto, o site sai do
   rodízio sem nenhuma requisição a mais, e os outros seguem até `teto_rodada`. Ausente = sem teto próprio, como
   hoje. Pelando e Pechinchou não mudam.
2. **Redirect espaçado e contado.** Novas chaves no bloco `PROMOBIT`:
   - `intervalo_redirect_s`, padrão **60**: tempo mínimo entre o início de duas chamadas ao redirect do Promobit na
     rodada, medido do início da anterior. O tempo gasto com os outros sites conta. Se a vez chegar antes, o
     programa dorme o que falta, pelo mesmo `dormir` do `Http`, para o teste usar relógio simulado.
   - `redirect_max`, padrão **6**: chamadas ao redirect por rodada, contando as que terminam em descarte. Atingido o
     máximo, o Promobit sai do rodízio; as ofertas lidas e não avaliadas entram em `nao_avaliadas` (BSV-66,
     Saída 7).
   - Cada chamada loga `[promobit] redirect <id_origem> (n/6)`, só com o id da oferta, sem URL.
   - Com os padrões, o Promobit soma no máximo ~6 min à rodada. O limite da tarefa (30 min) não muda.
3. **Pausa depois de bloqueio** (vale para os três sites). 403 ou 429 → além do que a BSV-66 já faz (parar o site
   na rodada e avisar uma vez), grava `estado/pausas.json` com `{"<SITE>": "<ISO UTC até>"}` =
   agora + `pausa_bloqueio_horas` (chave global, padrão **12**).
   - Nas rodadas seguintes, site com pausa vigente é pulado sem nenhuma requisição: as linhas `[resumo]` dele saem
     com `lidas=0` e o log diz `Promobit em pausa ate 01/12 02:48 (Brasilia) por bloqueio; site pulado.` Não há novo
     aviso no Telegram, porque o aviso saiu na rodada do bloqueio.
   - Pausa vencida sai do arquivo na rodada seguinte. Arquivo ausente ou ilegível = sem pausa, com WARN se ilegível.
   - Gravação atômica, como a de `vistas.json`. `--simular` respeita a pausa, mas não grava nem limpa.
4. **`--simular` mais leve no Promobit.** No `--simular`, o redirect obedece ao mesmo `intervalo_redirect_s` e ao
   mesmo `redirect_max`: ele gasta a mesma cota do site que uma rodada real.
5. **Config e README.**
   - `config.example.json` traz o bloco `PROMOBIT` com `teto: 4`, `intervalo_redirect_s: 60`, `redirect_max: 6`, e
     `pausa_bloqueio_horas: 12` global.
   - Valor inválido (não inteiro, ≤ 0) = padrão com WARN, como as outras chaves.
   - README: o motivo (limite por IP no redirect, 30/11), como ler a linha `[promobit] redirect`, o que fazer com a
     pausa. Para reativar antes da hora, apagar a entrada em `estado/pausas.json`. Não rodar `--simular` e uma
     rodada real em seguida.

## Regras
1. Sem retry, sem troca de `user_agent` e sem rotação de IP. O ritmo é o único controle (decisão do dono).
2. Nenhuma requisição a mais que hoje fora do Promobit. Pelando e Pechinchou só mudam pela pausa da Saída 3.
3. Sem dependência nova. Teste de mensagem e de linha compara o texto inteiro (lição 14).
4. Testes sem rede, sem banco e com relógio simulado; nenhum teste dorme de verdade.

## Fora de escopo
- Mudar a lista de menus do Promobit, `por_menu`, `teto_rodada` ou os horários do agendamento.
- Trocar o redirect por outra fonte do link da loja: `/api/*` continua proibido (BSV-66, regra 2).
- Telegram configurado no PC: é decisão do dono, só no `config.json`.

## Critério de aceite
- Testes, derivados das Saídas:
  - teto do site 4 com 12 candidatas válidas → 4 gravadas do Promobit, os outros sites seguem até `teto_rodada`,
    nenhuma requisição ao Promobit depois da 4ª gravada; site sem `teto` → comportamento de hoje (ordem das gravações
    comparada inteira);
  - intervalo: duas chamadas ao redirect com 20 s de outros sites entre elas → `dormir(40)` antes da 2ª;
    com 70 s entre elas → sem `dormir` extra (só a `pausa_s` de hoje);
  - `redirect_max` 6 com descartes depois do redirect (`vista_fila`, por exemplo) → 6 chamadas e não 7; a linha
    `[resumo]` inteira com `nao_avaliadas` fechando a conta;
  - linha `[promobit] redirect <id> (n/6)` comparada inteira;
  - 429 → `pausas.json` com até = agora + 12 h; rodada seguinte dentro da pausa → zero requisições ao site e a linha de
    pausa inteira, sem mensagem ao Telegram; rodada depois da pausa → o site volta e a entrada sai do arquivo;
    arquivo ilegível → sem pausa, com WARN;
  - `--simular` com pausa vigente → site pulado e o arquivo intacto;
  - mutantes: sem teto do site; intervalo medido do fim, e não do início; `redirect_max` com `>` no lugar de `>=`;
    pausa ignorada; pausa gravada no `--simular`; Pelando com o teto do Promobit.
- `pytest` e `ruff check` do job `tools` verdes.
- **Real (dono, PC, branch da PR; bloqueia o merge)**, depois de o Promobit voltar a responder no navegador:
  1. `habilitado: true` no `config.json` do clone e uma rodada pela branch: até 6 linhas `[promobit] redirect`, com ≥ 60 s
     entre elas, e até 4 gravadas do Promobit, sem 429;
  2. se vier 429: `pausas.json` criado, e a rodada seguinte mostra a linha de pausa sem requisição ao Promobit;
  3. evidência redigida (regra 11): sem caminho com usuário, sem IP, sem o ID de requisição da página de bloqueio.

## Definition of done
PR para `develop` com código, testes, README, `config.example.json`, `validation.md` do Verifier independente
(sensor de discriminação) e evidência redigida; decisão proposta para `docs/DECISOES.md` no resumo da PR
(ritmo do Promobit: teto 4, 1 redirect por minuto, pausa de 12 h depois de bloqueio).
