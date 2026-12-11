# BSV-74 · Robô das lojas: linha de loja não implementada não dispara o aviso de fila atrasada (+ emenda de 10/12: loja em pausa)

**Papel:** Python · **Pasta:** `tools/capture-store-pages/` (+ `tools/tests/test_*_lojas.py`) ·
**Roda em:** inst1 (`besave-captura-lojas`) · **Depende de:** BSV-73 (em `develop`), BSV-60. Lições 14, 29

## Contexto
No teste real da BSV-73 (09/12, 17:50), o robô reiniciado em `develop` mandou, na primeira varredura:

`Robo das lojas: fila atrasada: 2 pendente(s), a mais antiga ha 743 h 04 min. Ritmo da ultima hora: 0 processada(s). Retidas por pausa: 0.`

e, um minuto depois, `Robo das lojas: fila em dia (ficou atrasada ~1 min).` Os dois avisos são falsos.

- A linha 47869 é da Magazine Luiza: `loja_nao_implementada`, que fica `ST_CAPTURA = '0'` de propósito
  (`STATUS_MANTER_PENDENTE`, `main.py`) para ser reprocessada quando a loja for suportada.
- O monitor tira essas linhas da leitura pelo conjunto `adiados`, que vive **só em memória**. Na partida ele está
  vazio: a linha volta ao lote, entra na medida do atraso (`_idade_mais_antiga`) e dispara o aviso. Depois da primeira
  passada ela está em `adiados`, a fila "zera" e sai o `fila em dia`.
- Efeito: **cada reinício** (manual, deploy, queda) gera um par de avisos falsos. Aviso que mente na partida ensina o
  dono a ignorar o aviso verdadeiro.

## Saídas
1. **Lista persistida.** O id que termina em `loja_nao_implementada` entra em `controle.loja_nao_implementada`
   (`conf/config.json`, lista de ids em ordem crescente, sem repetição), gravada por `_gravar_controle`, como
   `controle.publicacao_pendente`: preserva o resto do arquivo e a permissão (BSV-60). Só grava quando a lista muda.
2. **Fora da medida do atraso desde a partida.** O monitor carrega a lista ao ligar. Os ids dela não contam em
   nenhuma medida da BSV-73: idade da mais antiga, `N pendente(s)` do aviso, `pendentes` e `mais antiga` do `[ritmo]`.
   2b. **Fora da média por loja do `[ritmo]`.** A tentativa que termina em `loja_nao_implementada` não entra na
   `media por loja` (hoje entra: `magazineluiza 1s` no `[ritmo] 17:00-17:59` de 09/12, que é só o redirect, não uma
   captura). Já não entra em `processadas`; isso não muda.
3. **Comportamento da fila não muda.** O id da lista continua sendo lido e tentado uma vez por execução (hoje é assim:
   é o que reprocessa a linha quando a loja passa a ser suportada) e continua `ST_CAPTURA = '0'`. A lista só tira o id
   das medidas, não da fila.
4. **Saída da lista.**
   - O id processado com qualquer outro resultado (ok, erro, duplicada, retida, pausada) sai da lista.
   - Na primeira leitura de cada execução do monitor sem `--limite` (lê a fila pendente inteira), o id da lista que não
     veio entre as pendentes sai da lista (linha resolvida à mão ou apagada).
5. **Log.** Ao ligar, se a lista não estiver vazia, uma linha com o texto inteiro:
   `[monitor] N linha(s) de loja nao implementada fora do aviso de atraso: [47869, ...]`
6. **README:** a lista, o que ela faz e como limpá-la (apagar a chave com o robô parado).

## Regras
1. Nenhuma linha muda de `ST_CAPTURA` por causa desta spec; nada novo é gravado no banco.
2. Sem dependência nova; sem arquivo de estado novo (a lista fica em `controle`, no `config.json`).
3. Os textos do aviso, do `fila em dia` e do `[ritmo]` da BSV-73 não mudam.
4. Teste de linha e de mensagem compara o texto inteiro (lição 14). Testes sem rede, sem banco e com relógio simulado.

## Fora de escopo
- Implementar a Magazine Luiza ou mudar o tratamento de `loja_nao_implementada`.
- Outras causas de linha velha na fila (`STATUS_RETER`, retida pelo navegador): elas são atraso de verdade e devem avisar.
- Robô do WhatsApp, captura web, worker.

## Critério de aceite
- Testes, derivados das Saídas:
  - **partida (o defeito de hoje):** `config.json` com `controle.loja_nao_implementada: [47869]`; fila com 47869
    (`DT_CAPTACAO` há 743 h) e uma linha nova (há 2 min); `atraso_alerta_min` 60 → nenhum aviso de atraso e nenhum
    `fila em dia` na primeira nem na segunda varredura; 47869 é tentada uma vez na execução; linha de log da Saída 5
    inteira;
  - mesmo cenário com a lista vazia e 47869 terminando em `loja_nao_implementada` → 47869 entra na lista, gravada
    uma vez; segunda execução simulada (novo monitor, mesmo `config.json`) → sem aviso;
  - uma linha não listada de 61 min continua disparando o aviso inteiro, com `N` sem contar os ids da lista;
  - `[ritmo]` com um id da lista pendente → `pendentes` e `mais antiga` sem ele;
  - `[ritmo]` de uma hora com 2 capturas `amazon` (36 s e 38 s) e 1 `loja_nao_implementada` (`magazineluiza`, 1 s) →
    linha inteira com `media por loja: amazon 37s.` e `processadas 2`;
  - saída da lista: id listado processado com sucesso → sai; id listado ausente da primeira leitura sem `--limite` →
    sai; com `--limite` → fica;
  - gravação preserva as outras chaves e a permissão do `config.json` (POSIX, como os testes da BSV-60);
  - mutantes: lista não carregada na partida; lista não gravada; id da lista tirado da fila (deixa de ser tentado);
    id não sai da lista depois de sucesso; poda com `--limite`; tempo de `loja_nao_implementada` somado na média.
- `pytest` (suíte inteira do job `tools`, não um subconjunto) e `ruff check` verdes.
- **Real (inst1; bloqueia a promoção para `main`)**:
  1. Conferir antes a permissão do `config.json` e guardar uma cópia.
  2. Robô reiniciado na branch com 47869 pendente: na primeira execução o par falso ainda pode sair (a lista começa
     vazia); depois da primeira passada, `controle.loja_nao_implementada` contém 47869 e a permissão é a mesma.
  3. Segundo reinício: nenhum aviso de atraso nem `fila em dia` na partida; a linha da Saída 5 aparece.
  4. O `[ritmo]` da hora seguinte não traz `magazineluiza` na média por loja.
  5. Evidência redigida (regra 11): sem URL de afiliado, IP, caminho com usuário, token ou chat_id.

## Emenda de 10/12 — aviso de atraso com loja em pausa (teste real da BSV-73)
Entra na mesma branch e na mesma PR da BSV-74 (o commit `4cbad62` fica; a emenda vem em commits seguintes).

### Contexto
Na manhã de 10/12 o túnel residencial ficou fora (00:02–09:03, PC dormindo) e `promos.link` passou a noite em pausa
(`redirecionamento_indisponivel`, 40–47 linhas retidas). O log mostrou, a cada hora:

- `08:59:40` `[ritmo] 08:00-08:59: processadas 24 ...` e, no mesmo segundo,
  `Robo das lojas: fila atrasada: 42 pendente(s), a mais antiga ha 3 h 25 min. Ritmo da ultima hora: 0 processada(s). Retidas por pausa: 0.`
- `09:02:42` `Robo das lojas: fila em dia (ficou atrasada ~0 min).` — com as 42 ainda paradas.

Três defeitos da BSV-73:
1. **Pausa vencida conta como fila normal.** Quando a pausa vence (`PausaLojas.em_pausa` → `False`), as retidas
   voltam ao lote e entram na medida do atraso até a sonda falhar e a pausa recomeçar. Resultado: um par falso
   `fila atrasada` / `fila em dia` por hora enquanto a pausa durar, e o `fila em dia` mente.
2. **`Ritmo da ultima hora` zera na virada.** O texto usa o acumulador da hora corrente, que acabou de ser zerado:
   `0 processada(s)` logo depois de uma hora com 24.
3. **`Retidas por pausa: 0`** no mesmo instante, com 40 retidas: mesma causa do item 1.

### Saídas
7. **Ocorrência de pausa aberta fica fora da medida.** Linha de loja com ocorrência de pausa aberta (em pausa **ou**
   com a pausa vencida e ainda sem sucesso que a feche, `registrar_sucesso`) não conta na idade, no `N pendente(s)`
   nem nos `pendentes`/`mais antiga` do `[ritmo]`, e conta em `Retidas por pausa`. A loja é a resolvida (cache
   id → loja da BSV-73) ou, sem ela, a chave da URL original (`promos.link`). A sonda continua como hoje (Saída 1 da
   BSV-73); só a medida muda.
   - Loja que volta (`voltou`): as linhas dela passam a contar no ato. Se estão velhas, o `fila atrasada` que sai é
     verdadeiro (a fila está recuperando) e é esperado.
8. **Ritmo da última hora = últimos 60 minutos corridos.** `Ritmo da ultima hora: P processada(s)` conta as
   processadas (ok + erro + duplicadas, como o `processadas` do `[ritmo]`) nos 60 minutos antes do aviso, sem zerar na
   virada da hora. O `[ritmo]` por hora cheia não muda.
9. **Textos não mudam.** Os três textos da BSV-73 (`fila atrasada`, `fila em dia`, `[ritmo]`) seguem iguais; muda só o
   que entra nos números.

### Critério de aceite (emenda)
- Testes com relógio simulado, exercitando o laço do monitor com fakes (não inspeção de código):
  - **o caso de 10/12:** 42 linhas `promos.link` de 3 h, pausa vencendo às 09:02, sonda falhando → nenhum
    `fila atrasada` nem `fila em dia` em 3 horas simuladas; uma linha de outra loja com 61 min no meio → aviso inteiro
    com `N` = 1 e `Retidas por pausa: 42`;
  - sonda com sucesso (`voltou`) e linhas de 3 h → `fila atrasada` inteiro no ato; processadas → `fila em dia` inteiro;
  - virada da hora: 24 processadas entre 08:00 e 08:59, aviso às 08:59:40 → `Ritmo da ultima hora: 24 processada(s)`;
    aviso às 09:30 com 5 processadas depois das 09:00 e 10 entre 08:30 e 08:59 → `15`;
  - mutantes: pausa vencida volta a contar (o defeito de hoje); ritmo pelo acumulador da hora; retidas contadas só com
    `em_pausa`; duplicadas fora do ritmo.
- Suíte inteira do job `tools` e `ruff` verdes.
- **Real (inst1; junto com o real da BSV-74, bloqueia a promoção para `main`):** na próxima pausa natural com mais de
  1 hora (túnel ou Mercado Livre), nenhum par `fila atrasada`/`fila em dia` por hora no log enquanto ela dura, e o
  `Retidas por pausa` do aviso que sair bate com a linha de resumo das retidas. Sem pausa natural em 3 dias, o dono
  decide se promove só com os testes.

## Definition of done
PR para `develop` com código, testes, README, `validation.md` do Verifier independente (sensor de discriminação) e
evidência redigida. O resumo da PR propõe para `docs/DECISOES.md`: estado que decide um aviso precisa sobreviver ao
reinício; aviso medido sobre estado só em memória mente na partida.
