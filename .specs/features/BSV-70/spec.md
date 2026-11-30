# BSV-70 — Promobit: ritmo lento e pausa depois de bloqueio

## Requisitos (EARS)

**R1** WHEN o teto de um site está definido e o número de ofertas gravadas daquele site na rodada atingiu o teto, THE SYSTEM SHALL parar de fazer requisições àquele site e deixar os outros sites continuarem até `teto_rodada`.

**R2** WHEN o teto de um site não está definido na config, THE SYSTEM SHALL manter o comportamento atual (sem teto próprio).

**R3** WHEN o Promobit vai fazer uma chamada ao redirect e o tempo decorrido desde o início da chamada anterior é menor que `intervalo_redirect_s`, THE SYSTEM SHALL dormir o tempo restante usando o mesmo `dormir` do `Http`.

**R4** WHEN o Promobit vai fazer uma chamada ao redirect e o tempo decorrido desde o início da chamada anterior é maior ou igual a `intervalo_redirect_s`, THE SYSTEM SHALL prosseguir sem dormir extra.

**R5** WHEN o Promobit faz uma chamada ao redirect, THE SYSTEM SHALL logar `[promobit] redirect <id_origem> (n/<redirect_max>)` e incrementar o contador de chamadas.

**R6** WHEN o contador de chamadas ao redirect do Promobit atingiu `redirect_max` (contando descartes), THE SYSTEM SHALL parar o Promobit na rodada e colocar as ofertas lidas não avaliadas em `nao_avaliadas`.

**R7** WHEN um site recebe HTTP 403 ou 429, THE SYSTEM SHALL (além de parar o site na rodada) gravar `estado/pausas.json` com `{"<SITE>": "<ISO UTC>"}` onde o valor = agora + `pausa_bloqueio_horas`, exceto em `--simular`.

**R8** WHEN no início de um turno o site tem pausa vigente (data até > agora), THE SYSTEM SHALL pular o site sem nenhuma requisição e logar `<Nome> em pausa ate <DD/MM HH:MM> (Brasilia) por bloqueio; site pulado.`

**R9** WHEN a pausa de um site está vencida, THE SYSTEM SHALL remover a entrada do arquivo `pausas.json` na rodada seguinte.

**R10** WHEN `pausas.json` está ausente, THE SYSTEM SHALL tratar como sem pausa.

**R11** WHEN `pausas.json` está ilegível, THE SYSTEM SHALL tratar como sem pausa e logar WARN.

**R12** WHEN `--simular` está ativo e um site tem pausa vigente, THE SYSTEM SHALL pular o site e NÃO gravar nem limpar `pausas.json`.

**R13** WHEN `--simular` está ativo e um site recebe 403/429, THE SYSTEM SHALL parar o site na rodada mas NÃO gravar `pausas.json`.

**R14** WHEN um valor de `teto`, `intervalo_redirect_s`, `redirect_max` ou `pausa_bloqueio_horas` é inválido (não inteiro ou ≤ 0), THE SYSTEM SHALL usar o padrão com WARN.

**R15** WHEN `--simular` está ativo, THE SYSTEM SHALL obedecer ao mesmo `intervalo_redirect_s` e `redirect_max` do Promobit.

## Critérios de aceite derivados da spec

**AC-1** teto=4 com 12 candidatas válidas do Promobit → 4 gravadas, outros sites seguem, nenhuma requisição ao Promobit depois da 4ª gravada.

**AC-2** Site sem `teto` → comportamento igual ao atual (nenhuma requisição a mais).

**AC-3** `intervalo_redirect_s=60`, outros sites levam 20 s → `dormir(40)` antes do 2º redirect. Com 70 s → sem dormir extra.

**AC-4** `redirect_max=6`, com descartes (`vista_fila`) → 6 chamadas ao redirect e não 7; `nao_avaliadas` fecha a conta no `[resumo]`.

**AC-5** Linha `[promobit] redirect <id> (n/6)` comparada inteira.

**AC-6** 429 → `pausas.json` gravado com `até = agora + 12 h`.

**AC-7** Rodada dentro da pausa → zero requisições ao site, linha de pausa inteira no log, sem mensagem ao Telegram.

**AC-8** Rodada depois da pausa → site volta e entrada some do arquivo.

**AC-9** Arquivo ilegível → sem pausa, WARN.

**AC-10** `--simular` com pausa vigente → site pulado, arquivo intacto.

**AC-11** Pelando e Pechinchou não têm teto do Promobit nem intervalo/max de redirect.

## Arquivos em escopo

- `tools/capture-web-apoio/webapoio/config.py`
- `tools/capture-web-apoio/webapoio/estado.py`
- `tools/capture-web-apoio/webapoio/rodada.py`
- `tools/capture-web-apoio/webapoio/cli.py`
- `tools/capture-web-apoio/conf/config.example.json`
- `tools/capture-web-apoio/README.md`
- `tools/tests/test_web_config.py`
- `tools/tests/test_web_rodada.py`
