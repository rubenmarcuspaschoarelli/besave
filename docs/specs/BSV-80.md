# BSV-80 · Robô das lojas: público `Infantil` aceito em `PRODUTO_PUBLICO`

**Papel:** Python + SQL · **Pasta:** `tools/capture-store-pages/` · **Depende de:** classificador com `Infantil`
(14/10/2026). Lições 14, 29

## Contexto
`core/classificador.py` devolve um de `PUBLICOS_VALIDOS = ('Masculino', 'Feminino', 'Unisex', 'Menino', 'Menina',
'Bebes', 'Infantil')`. `Infantil` entrou em 14/10 (produto infantil sem sinal de bebê, menina ou menino). A
constraint do banco não acompanhou:

```
CK_PRODUTO_PUBLICO: DS_PUBLICO IN ('Masculino', 'Feminino', 'Unisex', 'Menino', 'Menina', 'Bebes')
```

`core/produtos.gravar_classificacao` grava `PRODUTO_COMUNIDADE` e `PRODUTO_PUBLICO` numa transação só. Com
`Infantil`, o INSERT em `PRODUTO_PUBLICO` falha com `ORA-02290`, a transação volta inteira e o log mostra
`[produtos] falha ao gravar PRODUTO_COMUNIDADE/PRODUTO_PUBLICO (<id>)`. A captura segue (é best-effort).

Levantamento de 22/12, só leitura:
- `PRODUTO.DS_PUBLICO = 'Infantil'`: 167 produtos, **nenhum** com linha em `PRODUTO_PUBLICO`. É exatamente a
  diferença entre `PRODUTO` e `PRODUTO_PUBLICO`.
- 95 deles também sem `PRODUTO_COMUNIDADE`, apagada pelo rollback.
- 111 ofertas ativas são desses produtos. **O site não é afetado:** worker e site não leem as tabelas N:N. Só
  `programas_ajuste/reclassificar_produtos.py` lê `PRODUTO_COMUNIDADE`.

## Saídas
1. **SQL para o dono** em `tools/capture-store-pages/sql/ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql`:
   - um `SELECT` de conferência antes (a condição atual da constraint e a contagem de `Infantil` sem N:N);
   - `ALTER TABLE BESAVE.PRODUTO_PUBLICO DROP CONSTRAINT CK_PRODUTO_PUBLICO;` e o `ADD CONSTRAINT` com os 7
     valores, na ordem de `PUBLICOS_VALIDOS`;
   - o `SELECT` depois e o rollback comentado (voltar aos 6 valores só funciona sem linha `Infantil`; dizer isso).
   - O agente **não** roda o SQL.
2. **DDL de referência.** `sql/CREATE_TABLE_PRODUTO_PUBLICO.sql` passa a ter os 7 valores, com uma linha de
   comentário apontando a BSV-80.
3. **Teste de deriva.** Um teste lê `sql/CREATE_TABLE_PRODUTO_PUBLICO.sql`, extrai a lista do `CHECK` e compara
   com `PUBLICOS_VALIDOS`: mesmo conjunto. Ele pega a próxima vez que o classificador ganhar um valor sem o banco.
   O teste lê o arquivo; não acessa o banco.
4. **Recuperar os 167.** `programas_ajuste/classificar_produtos.py` ganha `--sem-publico`:
   - seleciona os produtos sem nenhuma linha em `PRODUTO_PUBLICO`
     (`NOT EXISTS (SELECT 1 FROM BESAVE.PRODUTO_PUBLICO x WHERE x.ID_PRODUTO = p.ID_PRODUTO)`);
   - recalcula com `classificar(...)` e chama só `gravar_classificacao` com as comunidades recalculadas e o
     **`PRODUTO.DS_PUBLICO` gravado** (o valor que o resto do sistema já usa);
   - **não** faz o `UPDATE` de `PRODUTO.DS_COMUNIDADE/DS_PUBLICO`;
   - quando o público recalculado for diferente do gravado, conta e mostra o id, sem mudar nada;
   - aceita `--dry-run` e `--limite`; o modo de hoje (sem a opção) não muda;
   - resumo final numa linha:
     `N produto(s) sem PRODUTO_PUBLICO; G gravado(s); D com publico recalculado diferente do gravado.`
5. **README** de `capture-store-pages`: o roteiro (rodar o SQL, depois `--sem-publico --dry-run`, depois
   `--sem-publico`) e a regra: valor novo em `PUBLICOS_VALIDOS` exige o `ALTER` da constraint na mesma PR.

## Regras
1. `gravar_classificacao` continua numa transação só e best-effort; o classificador não muda.
2. Sem dependência nova. O robô do WhatsApp não muda.
3. Ordem real: o SQL entra antes do `--sem-publico`. Sem o SQL, o script falha nos 167 do mesmo jeito; o teste real
   prova isso com o resumo `G = 0`, não com leitura de código (lição 29).

## Fora de escopo
- Exibir ou usar `Infantil` no site (o contrato já mapeia `Infantil` para `INFANTIL`, CONTRATO §2.2).
- Trocar o `CHECK` por tabela de domínio.
- Separar `PRODUTO_COMUNIDADE` de `PRODUTO_PUBLICO` em transações diferentes.

## Critério de aceite
- Testes (`tools/tests/`), sem banco:
  - deriva: o conjunto do `CHECK` em `CREATE_TABLE_PRODUTO_PUBLICO.sql` é igual a `set(PUBLICOS_VALIDOS)`;
  - o `ADD CONSTRAINT` do `ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql` tem o mesmo conjunto;
  - `--sem-publico` com um banco falso:
    - grava a N:N com o `DS_PUBLICO` lido, não com o recalculado;
    - não executa `UPDATE BESAVE.PRODUTO`;
    - conta o divergente;
    - o resumo é comparado inteiro (lição 14);
  - `--sem-publico --dry-run` não chama `gravar_classificacao`;
  - o modo sem a opção continua lendo `DS_COMUNIDADE IS NULL` e fazendo o `UPDATE` (regressão).
- Mutantes mínimos para o Verifier:
  - `Infantil` fora do `CREATE TABLE`;
  - `--sem-publico` usando o público recalculado;
  - `--sem-publico` fazendo o `UPDATE`;
  - `--dry-run` gravando;
  - o `SELECT` sem o `NOT EXISTS`.
- `cd tools && python -m pytest` e `python -m ruff check vps/ tests/ capture-web-apoio/` verdes.
- **Real (dono e arquiteto, cada passo com ordem):**
  1. `--sem-publico --dry-run` na inst1 antes do SQL: 167 produtos (ou o número do dia);
  2. dono roda o SQL; o `SELECT` depois mostra os 7 valores;
  3. `--sem-publico` na inst1: `G` igual a `N`; nova contagem de `Infantil` sem `PRODUTO_PUBLICO` = 0;
  4. a próxima captura de produto `Infantil` não loga `falha ao gravar PRODUTO_COMUNIDADE/PRODUTO_PUBLICO`;
  5. evidência redigida (regra 11).

## Definition of done
PR para `develop` com código, SQL, testes, README e `validation.md` do Verifier independente (sensor de
discriminação). A PR diz que o SQL é do dono e a ordem SQL → `--sem-publico`.
