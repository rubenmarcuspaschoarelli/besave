-- =============================================================================
-- BSV-80 (22/12/2026): CK_PRODUTO_PUBLICO aceita 'Infantil'.
-- core/classificador.PUBLICOS_VALIDOS ganhou 'Infantil' em 14/10/2026; o CHECK
-- nao acompanhou e o INSERT em PRODUTO_PUBLICO falhava com ORA-02290 (a
-- transacao de gravar_classificacao voltava inteira, PRODUTO_COMUNIDADE junto).
-- Roda o DONO. Depois dele: classificar_produtos.py --sem-publico (README).
-- =============================================================================

-- 1) Antes: a condicao atual e quantos 'Infantil' estao sem PRODUTO_PUBLICO.
SELECT CONSTRAINT_NAME, SEARCH_CONDITION
  FROM ALL_CONSTRAINTS
 WHERE OWNER = 'BESAVE' AND TABLE_NAME = 'PRODUTO_PUBLICO' AND CONSTRAINT_NAME = 'CK_PRODUTO_PUBLICO';

SELECT COUNT(*) AS INFANTIL_SEM_PUBLICO
  FROM BESAVE.PRODUTO p
 WHERE p.DS_PUBLICO = 'Infantil'
   AND NOT EXISTS (SELECT 1 FROM BESAVE.PRODUTO_PUBLICO x WHERE x.ID_PRODUTO = p.ID_PRODUTO);

-- 2) Troca do CHECK (mesma ordem de PUBLICOS_VALIDOS). DDL faz commit implicito.
ALTER TABLE BESAVE.PRODUTO_PUBLICO DROP CONSTRAINT CK_PRODUTO_PUBLICO;
ALTER TABLE BESAVE.PRODUTO_PUBLICO ADD CONSTRAINT CK_PRODUTO_PUBLICO CHECK (DS_PUBLICO IN
  ('Masculino', 'Feminino', 'Unisex', 'Menino', 'Menina', 'Bebes', 'Infantil'));

-- 3) Depois: a condicao tem de mostrar os 7 valores.
SELECT CONSTRAINT_NAME, SEARCH_CONDITION, STATUS, VALIDATED
  FROM ALL_CONSTRAINTS
 WHERE OWNER = 'BESAVE' AND TABLE_NAME = 'PRODUTO_PUBLICO' AND CONSTRAINT_NAME = 'CK_PRODUTO_PUBLICO';

-- Rollback (voltar aos 6 valores). So funciona SEM nenhuma linha 'Infantil' em
-- PRODUTO_PUBLICO: com elas o ADD falha (ORA-02293). Depois do --sem-publico,
-- apagar essas linhas antes perde a recuperacao dos produtos.
-- SELECT COUNT(*) FROM BESAVE.PRODUTO_PUBLICO WHERE DS_PUBLICO = 'Infantil';   -- tem de ser 0
-- ALTER TABLE BESAVE.PRODUTO_PUBLICO DROP CONSTRAINT CK_PRODUTO_PUBLICO;
-- ALTER TABLE BESAVE.PRODUTO_PUBLICO ADD CONSTRAINT CK_PRODUTO_PUBLICO CHECK (DS_PUBLICO IN
--   ('Masculino', 'Feminino', 'Unisex', 'Menino', 'Menina', 'Bebes'));
