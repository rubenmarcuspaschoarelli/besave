# BSV-73 — Robô das lojas: pausa não atrasa a fila, MANUAL na frente e aviso de fila atrasada

## Objetivo
Corrigir o bug onde linhas de loja em pausa (via encurtadores) são reprocessadas a cada varredura
desperdiçando ~42 min/h (6689 tentativas de redirect em 08/12). Adicionar prioridade MANUAL,
aviso de fila atrasada e ritmo horário no log.

## Escopo
`tools/capture-store-pages/` (main.py, core/estado.py, core/oracle_db.py, conf/config.example.json)
e `tools/vps/README.md`.

## Requisitos (EARS)

### S1 — Cache de loja resolvida
- **REQ-S1a** WHEN `_sem_lojas_em_pausa` processa uma linha com `ID_OFERTA` presente no `cache_lojas`,
  THEN usa a loja do cache sem chamar `_chave_pausa` nem redirect.
- **REQ-S1b** WHEN `_sem_lojas_em_pausa` retorna, THEN o retorno é `(ficam: list, retidas: dict[str, int])`
  com contagem por loja.
- **REQ-S1c** WHEN `_processar_lote` resolve um redirect e `registry.resolver_loja` retorna uma loja,
  THEN registra `cache_lojas[id_oferta] = loja`.

### S2 — MANUAL na frente
- **REQ-S2** WHEN `ler_fila` constrói o SQL, THEN o ORDER BY ordena
  `CASE WHEN DS_TIPO_ORIGEM = 'MANUAL' THEN 0 ELSE 1 END, ID_OFERTA`.

### S3 — Aviso de fila atrasada
- **REQ-S3a** WHEN `monitor.atraso_alerta_min` está presente e > 0 no config.json,
  THEN `ler_atraso_alerta_min` retorna esse valor como float.
- **REQ-S3b** WHEN a chave está ausente ou inválida, THEN retorna o padrão 60 (com WARN no log se inválida).
- **REQ-S3c** WHEN `monitor.atraso_lembrete_min` está presente e > 0,
  THEN `ler_atraso_lembrete_min` retorna esse valor.
- **REQ-S3d** WHEN a chave está ausente ou inválida, THEN retorna o padrão 120 (com WARN se inválida).
- **REQ-S3e** WHEN a oferta mais antiga em `rows` tem idade ≥ `alerta_min` e fora da janela noturna,
  THEN `avisador_atraso.avisar(texto)` é chamado.
- **REQ-S3f** WHEN a fila normaliza (idade < alerta_min ou rows vazia), THEN aviso de "fila em dia" é enviado.

### S4 — Ritmo horário
- **REQ-S4a** WHEN `_idade_mais_antiga([])` é chamado, THEN retorna 0.0.
- **REQ-S4b** WHEN linhas não têm `DT_CAPTACAO`, THEN `_idade_mais_antiga` retorna 0.0.
- **REQ-S4c** WHEN linhas têm `DT_CAPTACAO`, THEN `_idade_mais_antiga` retorna o max em minutos.
- **REQ-S4d** WHEN `_imprimir_ritmo` é chamado, THEN imprime linha com prefixo `[ritmo]`,
  contagens P/ok/erro/duplicadas/retidas/pendentes, `mais antiga M min` e média por loja quando disponível.

## Critério de aceite
- `python -m pytest tools/tests/test_bsv73_lojas.py` → 18 passed
- Nenhum teste existente quebrado nos arquivos relacionados (pausa, redirecionamento, lote, reconexão)
- Ruff: apenas erros pré-existentes; nenhum novo introduzido

## Fora de escopo
- Aviso de fila atrasada no modo batch (`--processar`): sem `--monitorar` não há loop contínuo
- Persistência do `cache_lojas` entre reinícios do processo
- Limpeza do cache ao expirar a pausa (o cache cresce monotonicamente; o reinício limpa)
