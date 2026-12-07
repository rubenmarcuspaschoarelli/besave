# Tasks BSV-72

## TASK-01 · Config: novas chaves e validação cruzada

**Files:** `webapoio/config.py`, `conf/config.example.json`

Adicionar chaves `prazo_rodada_min` (padrão 25), `http_total_s` (padrão 60), `log_debug` (padrão False).
Dentro de `db`: leitura de `call_timeout_s` (padrão 30) e `conectar_timeout_s` (padrão 20) como inteiros positivos.
Validação cruzada: se `prazo_rodada_min + http_total_s/60 >= 30` → WARN e padrão em ambas.
Atualizar `config.example.json` com as novas chaves.

**Tests:** `test_web_config.py`
- Padrões corretos para as 5 novas chaves.
- Chave inválida cai no padrão com WARN (para cada nova chave de topo e db).
- Soma acima de 30 → WARN, ambas no padrão.
- `config.example.json` sem WARN com as novas chaves.

**Gate:** `pytest tools/tests/test_web_config.py`
**Status:** [x]

---

## TASK-02 · Oracle: `call_timeout` e timeout de conexão

**Files:** `webapoio/banco.py`

- Adicionar `BancoTimeout` exception.
- Adicionar códigos DPY-4024 e DPI-1067 à detecção de timeout (separada de `_ERROS_CONEXAO`).
- Após abrir conexão: `conn.call_timeout = cfg.get('db', {}).get('call_timeout_s', 30) * 1000`.
- Para thin: passar `tcp_connect_timeout=conectar_timeout_s` ao `oracledb.connect()`.
- `_executar`: novo parâmetro `nao_repetir_timeout=False`; quando timeout: fechar e, se `nao_repetir_timeout`, levantar `BancoTimeout`; senão tratar como conexão perdida (reconecta e repete).
- `gravar` chama `_executar` com `nao_repetir_timeout=True`.

**Tests:** `test_web_banco.py`
- `call_timeout` aplicado em ms (valor da config); não aplicado quando config ausente usa padrão 30.
- `ja_vista` com estouro DPY-4024 → reconecta e repete; segundo estouro → `BancoFora`.
- `gravar` com estouro DPI-1067 → `BancoTimeout` levantado; `execute` chamado só uma vez.

**Gate:** `pytest tools/tests/test_web_banco.py`
**Status:** [x]

---

## TASK-03 · Rodada: `banco_timeout` em `gravar`

**Files:** `webapoio/rodada.py`

- Importar `BancoTimeout` de banco.
- Adicionar `_banco_timeout_count = 0` em `Rodada.__init__`.
- Em `_avaliar`: capturar `BancoTimeout` em `gravar`; incrementar `_banco_timeout_count`; se >= 2 → `raise BancoFora(...)`; senão return `('banco_timeout', None)`.
- `banco_timeout` não entra em `PERMANENTES` (não-permanente: não grava no estado local).

**Tests:** `test_web_rodada.py` ou `test_web_banco.py`
- `banco_timeout` não entra nas `novas_vistas`.
- Dois seguidos → `BancoFora` levantado pela rodada.

**Gate:** `pytest tools/tests/test_web_rodada.py tools/tests/test_web_banco.py`
**Status:** [x]

---

## TASK-04 · HTTP: prazo total por requisição

**Files:** `webapoio/http.py`

- `Http.__init__` ganha `http_total_s=60`.
- `abrir_urllib`: aceita `deadline` (timestamp float) opcional; lê o corpo em blocos de 8 KB; para ao passar do deadline; retorna `(status, headers, corpo_parcial_ou_vazio)` — o chamador (`_pedir`) testa se o prazo passou e levanta `TimeoutError`.
- `_uma`: calcula `deadline = time.monotonic() + http_total_s` antes de chamar `self.abrir(req, self.timeout, seguir, deadline)`.
- Manter compatibilidade: `abrir_urllib(req, timeout, seguir, deadline=None)`.

**Tests:** `test_web_http.py`
- Corpo que chega devagar (via `abrir` falso que respeita deadline) além de `http_total_s` → `SemResposta`.
- Corpo que chega rápido → retorno inteiro.
- Sem deadline (default) não quebra requisições existentes.

**Gate:** `pytest tools/tests/test_web_http.py`
**Status:** [x]

---

## TASK-05 · Rodada: prazo da rodada

**Files:** `webapoio/rodada.py`

- `Rodada.__init__`: recebe `prazo_rodada_min` (da config); calcula `self._prazo_dt` = `agora() + timedelta(minutes=prazo_rodada_min)`.
- Adicionar `self._ultimo_passo` (string ou None) para o último passo da rodada.
- `executar`: antes de cada iteração do `for site` verificar `agora() >= _prazo_dt` → parar.
- `_turno`: antes de processar cada oferta, verificar `agora() >= _prazo_dt` → preencher `nao_avaliadas` e retornar False.
- `mensagem()`: aceita `prazo_min=None` e `ultimo_passo=None`; se prazo → retornar texto da Saída 3 antes dos outros problemas.
- `Resultado`: adicionar campo `prazo_atingido=False`.
- `Rodada.executar()`: ao sair pelo prazo, setar `resultado.prazo_atingido=True` e `resultado.ultimo_passo`.

**Tests:** `test_web_rodada.py`
- Relógio simulado em 24m59s → segue.
- Relógio simulado em 25m0s → para; nenhuma req/gravação depois; `nao_avaliadas` correto.
- Mensagem texto exato.
- `vistas.json` gravado (via `cli`).

**Gate:** `pytest tools/tests/test_web_rodada.py`
**Status:** [x]

---

## TASK-06 · `estado/rodada.em_curso` e aviso de rodada interrompida

**Files:** `webapoio/estado.py`, `webapoio/cli.py`, `webapoio/rodada.py`

`estado.py`:
- `criar_em_curso(caminho, agora_brt)`: cria `{"inicio": "<iso-brt>"}`.
- `atualizar_em_curso(caminho, passo, agora_brt)`: regrava com `{"inicio": ..., "passo": passo, "hora": "<iso-brt>"}`.
- `apagar_em_curso(caminho)`: apaga silenciosamente (FileNotFoundError ignorado).
- `ler_em_curso(caminho)` → `(inicio_str, passo_str, hora_str)` ou `(None, None, None)` se ausente/ilegível + WARN.

`rodada.py`:
- `Rodada.__init__`: recebe `em_curso_path=None`.
- Antes de cada HTTP e cada chamada ao banco: chamar `atualizar_em_curso` e logar DEBUG com o passo.
- Passo format: `"{tipo} {site} {rotulo}"` onde tipo = `http`/`banco`, site = chave lowercase, rotulo = rótulo do menu ou `sitemap`.
- `executar()`: ao terminar (normal, prazo, BancoFora), guardar `ultimo_passo` no resultado.

`cli.py`:
- `_rodar`: antes de tudo, ler `em_curso`; se existir → avisar no Telegram.
- Criar `em_curso` ao início (apenas não-simular).
- Passar `em_curso_path` para `Rodada`.
- Após `rodada.executar()` + gravação de estado: apagar `em_curso` (apenas não-simular).

**Tests:** `test_web_estado.py` (novo) + `test_web_rodada.py`
- Criar/atualizar/apagar: arquivo tem conteúdo esperado.
- Nenhum segredo (URL, id, slug) no conteúdo.
- `ler_em_curso` com arquivo ilegível retorna None + WARN.
- `cli`: `--simular` não toca o arquivo.
- `cli`: arquivo existente → aviso texto exato (texto completo).
- `cli`: arquivo ilegível → `último passo desconhecido`.
- `cli`: apagado no fim normal, fim por prazo e `BancoFora`.

**Gate:** `pytest tools/tests/test_web_estado.py tools/tests/test_web_rodada.py`
**Status:** [x]

---

## TASK-07 · log_debug e README

**Files:** `webapoio/cli.py`, `tools/capture-web-apoio/README.md`

`cli.py`:
- Se `cfg.get('log_debug')`: setar `log.setLevel(logging.DEBUG)` após `configurar_log`.

README:
- Seção "Limites e prazo": os 4 limites (`prazo_rodada_min`, `http_total_s`, `db.call_timeout_s`, `db.conectar_timeout_s`) com padrões e validação cruzada.
- As 2 novas mensagens (texto completo).
- `estado/rodada.em_curso` (não apagar manualmente com rodada em curso).
- Descarte `banco_timeout` (não-permanente; próxima rodada descarta como `vista_fila`/`vista_oferta` se o COMMIT tinha acontecido).
- `log_debug`: quando usar.
- Thick: `conectar_timeout_s` não tem efeito em código; config via `SQLNET.OUTBOUND_CONNECT_TIMEOUT` em `sqlnet.ora`.

**Tests:** `test_web_config.py` (já cobre log_debug via padrões)
- `log_debug` inválido (string) cai no padrão com WARN.
- `log_debug: true` → `log.level == DEBUG`.

**Gate:** `pytest tools/tests/test_web_config.py`
**Status:** [x]
