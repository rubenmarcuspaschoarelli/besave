# BSV-80 — execução real (inst1 + Oracle, 22–23/12/2026)

Executada pelo arquiteto com o código da branch `rubenmarcus/rub-69-bsv-80` (feab62c), antes do merge.
O clone da inst1 continuou em `develop` (6d0cf92); o script da branch rodou como cópia temporária
em `programas_ajuste/`, apagada em seguida. Redigido (regra 11): nome do serviço do banco → REDACTED.

## 1. `--sem-publico --dry-run`, antes do SQL (23/12 00:53, Brasília)

```
167 produto(s) sem PRODUTO_PUBLICO; 0 gravado(s); 0 com publico recalculado diferente do gravado.
```

- Os 167 têm `DS_PUBLICO = 'Infantil'`; nenhum sem `DS_PUBLICO`; 0 divergentes.
- Comunidades recalculadas: todas incluem `Família & filhos` (93 só ela; 46 com `Meu Lar`,
  11 com `Esporte & vida`, 6 com `Tech`, 6 com `Cultura`, o resto em combinações menores).
- Nada gravado; sem traceback.

## 2. SQL do dono

`sql/ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql` rodado pelo dono em 23/12 (madrugada). O SELECT depois
mostrou a `CK_PRODUTO_PUBLICO` com os 7 valores.

## 3. `--sem-publico` (23/12 00:57, Brasília)

```
[oracle] Conectado (thick) em REDACTED.
167 produto(s) sem PRODUTO_PUBLICO; 0 gravado(s); 0 com publico recalculado diferente do gravado.
```

Nenhuma linha `falha ao gravar` na execução. Conferência no banco logo depois:

| consulta | antes | depois |
|---|---|---|
| `Infantil` sem `PRODUTO_PUBLICO` | 167 | **0** |
| `Infantil` sem `PRODUTO_COMUNIDADE` | 95 | **0** |
| linhas `Infantil` em `PRODUTO_PUBLICO` | 0 | **167** |
| `--sem-publico --dry-run` de novo | 167 | **0 produto(s)** |

**"0 gravado(s)" não é defeito da branch:** só o script veio da branch; `core/produtos.py` era o de
`develop`, em que `gravar_classificacao` ainda devolve `None`, então nada foi contado. A gravação
aconteceu (tabela acima). Com a branch inteira a contagem sai certa
(`test_sem_publico_com_o_alter_grava_todos`).

## 4. Capturas novas de produto `Infantil` (23/12, conferido às 13:4x)

Ofertas capturadas pelo robô depois do SQL, com produto `Infantil`:

| oferta | produto | captação | linha `Infantil` em `PRODUTO_PUBLICO` | linhas em `PRODUTO_COMUNIDADE` |
|---|---|---|---|---|
| 83358 | 27086 | 23/12 12:01 | 1 | 2 |
| 83366 | 27093 | 23/12 12:02 | 1 | 2 |
| 83416 | 27131 | 23/12 12:34 | 1 | 2 |

- `main_monitorar.log`: 31 linhas `falha ao gravar PRODUTO_COMUNIDADE/PRODUTO_PUBLICO`, a última em
  22/12 20:16:34, antes do SQL; nenhuma depois (log até 23/12 13:39).
- Banco: 0 produtos com `DS_PUBLICO` preenchido e sem `PRODUTO_PUBLICO` (qualquer público);
  170 linhas `Infantil` em `PRODUTO_PUBLICO` (167 recuperadas + 3 novas).

## Veredito

Os 4 passos da execução real passaram. Nada fica pendente para o merge.
