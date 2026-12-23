"""BSV-80: CK_PRODUTO_PUBLICO com 'Infantil' e `classificar_produtos.py --sem-publico`.

Deriva: os SQL sao lidos do disco e comparados com PUBLICOS_VALIDOS. Script: `main()` real com um
banco falso (cursor que grava os SQL), sem Oracle. Resumo comparado inteiro (licao 14).
"""
import re
import sys
from pathlib import Path

import falsos
import pytest

LOJAS = Path(__file__).resolve().parent.parent / "capture-store-pages"
SQL = LOJAS / "sql"
AJUSTE = LOJAS / "programas_ajuste"


def _sem_comentarios(texto):
    return "\n".join(linha.split("--", 1)[0] for linha in texto.splitlines())


def _valores(trecho):
    return re.findall(r"'([^']*)'", trecho)


def _publicos_validos():
    from core.classificador import PUBLICOS_VALIDOS
    return PUBLICOS_VALIDOS


# --- deriva entre o classificador e o banco --------------------------------------------------------------


def test_create_table_tem_o_mesmo_conjunto_do_classificador():
    texto = _sem_comentarios((SQL / "CREATE_TABLE_PRODUTO_PUBLICO.sql").read_text(encoding="utf-8"))
    m = re.findall(r"CONSTRAINT\s+CK_PRODUTO_PUBLICO\s+CHECK\s*\(\s*DS_PUBLICO\s+IN\s*\(([^)]*)\)", texto)
    assert len(m) == 1
    assert set(_valores(m[0])) == set(_publicos_validos())


def test_alter_troca_o_check_pelo_mesmo_conjunto_do_classificador():
    bruto = (SQL / "ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql").read_text(encoding="utf-8")
    texto = _sem_comentarios(bruto)
    drop = re.search(r"ALTER\s+TABLE\s+BESAVE\.PRODUTO_PUBLICO\s+DROP\s+CONSTRAINT\s+CK_PRODUTO_PUBLICO\s*;", texto)
    add = re.findall(r"ALTER\s+TABLE\s+BESAVE\.PRODUTO_PUBLICO\s+ADD\s+CONSTRAINT\s+CK_PRODUTO_PUBLICO\s+CHECK"
                     r"\s*\(\s*DS_PUBLICO\s+IN\s*\(([^)]*)\)\s*\)\s*;", texto)
    assert drop and len(add) == 1
    assert _valores(add[0]) == list(_publicos_validos())          # mesma ordem de PUBLICOS_VALIDOS
    assert drop.start() < texto.index("ADD CONSTRAINT")
    # SELECT de conferencia antes e depois da troca; rollback so comentado
    antes, depois = texto[:drop.start()], texto[drop.end():]
    assert "SELECT" in antes and "NOT EXISTS" in antes and "SELECT" in depois
    assert re.search(r"--\s*ALTER\s+TABLE\s+BESAVE\.PRODUTO_PUBLICO\s+ADD\s+CONSTRAINT", bruto)


# --- classificar_produtos.py com banco falso ---------------------------------------------------------------


class _Cursor:
    def __init__(self, db):
        self.db = db
        self._linhas = []

    def execute(self, sql, params=None):
        self.db.sqls.append((sql, params or {}))
        if "FROM BESAVE.COMUNIDADE" in sql:
            self._linhas = [("Família & filhos", 7), ("Elas", 4)]
        elif sql.lstrip().upper().startswith("SELECT"):
            self._linhas = list(self.db.linhas)
        elif "INSERT INTO BESAVE.PRODUTO_PUBLICO" in sql and params["publico"] in self.db.recusa:
            raise RuntimeError("ORA-02290: check constraint (BESAVE.CK_PRODUTO_PUBLICO) violated")

    def fetchall(self):
        return list(self._linhas)

    def __iter__(self):
        return iter(self._linhas)

    def close(self):
        pass


class _Conn:
    def __init__(self, db):
        self.db = db

    def cursor(self):
        return _Cursor(self.db)

    def commit(self):
        self.db.commits += 1

    def rollback(self):
        self.db.rollbacks += 1


class _Banco:
    def __init__(self, linhas, recusa=()):
        self.linhas = linhas
        self.recusa = set(recusa)
        self.sqls = []
        self.commits = 0
        self.rollbacks = 0
        self._conn = _Conn(self)

    def conectar(self):
        return True

    def desconectar(self):
        pass

    def transacao(self, funcao, commit=True):
        cur = self._conn.cursor()
        try:
            r = funcao(cur)
            if commit:
                self._conn.commit()
            return r
        except Exception:
            self._conn.rollback()
            raise

    def executados(self, trecho):
        return [s for s, _ in self.sqls if trecho in s]


@pytest.fixture
def script(monkeypatch, tmp_path):
    """(rodar(banco, *args) -> linhas impressas, chamadas de gravar_classificacao, modulo)."""
    antes = set(sys.modules)
    falsos.instalar(monkeypatch)
    monkeypatch.chdir(tmp_path)                          # _raiz faz chdir; o monkeypatch desfaz
    monkeypatch.syspath_prepend(str(AJUSTE))
    mod = falsos.importar(monkeypatch, "classificar_produtos_bsv80", AJUSTE / "classificar_produtos.py")
    produtos = sys.modules[mod.gravar_classificacao.__module__]
    monkeypatch.setattr(produtos, "_comunidades_cache", None)
    recalculo = {}
    monkeypatch.setattr(mod, "classificar", lambda ls, titulo, ranking: recalculo[titulo])
    chamadas = []

    def espiao(db, id_produto, comunidades, publico):
        chamadas.append((id_produto, comunidades, publico))
        return True

    def rodar(banco, *args, real=False, capsys=None):
        monkeypatch.setattr(mod, "OracleDB", lambda: banco)
        monkeypatch.setattr(mod, "gravar_classificacao", produtos.gravar_classificacao if real else espiao)
        monkeypatch.setattr(sys, "argv", ["classificar_produtos.py", *args])
        mod.main()
        return capsys.readouterr().out.splitlines()
    yield rodar, chamadas, recalculo
    for nome in set(sys.modules) - antes:
        sys.modules.pop(nome, None)


COM_1 = [("Família & filhos", 5)]
COM_2 = [("Elas", 3), ("Família & filhos", 1)]


def _linhas_sem_publico():
    # id, titulo, LS_CATEGORIA, DS_CATEGORIA_RANKING, DS_PUBLICO gravado
    return [(11, "Massinha", "Brinquedos", None, "Infantil"),
            (12, "Mochila", "Bolsas", None, "Infantil"),
            (13, "Kit bebe", "Bebes", None, "Infantil")]


def test_sem_publico_grava_com_o_publico_lido_sem_update_e_conta_divergente(script, capsys):
    rodar, chamadas, recalculo = script
    recalculo.update({"Massinha": (COM_1, "Infantil"), "Mochila": (COM_2, "Feminino"),
                      "Kit bebe": (COM_1, "Infantil")})
    banco = _Banco(_linhas_sem_publico())
    saida = rodar(banco, "--sem-publico", capsys=capsys)

    assert chamadas == [(11, COM_1, "Infantil"), (12, COM_2, "Infantil"), (13, COM_1, "Infantil")]
    assert banco.executados("UPDATE") == []
    sel = banco.executados("FROM BESAVE.PRODUTO p")
    assert len(sel) == 1
    assert re.search(r"NOT EXISTS \(SELECT 1 FROM BESAVE\.PRODUTO_PUBLICO x WHERE x\.ID_PRODUTO = p\.ID_PRODUTO\)",
                     sel[0])
    assert "DS_COMUNIDADE IS NULL" not in sel[0]
    assert any("12" in linha and "'Feminino'" in linha for linha in saida[:-1])
    assert saida[-1] == ("3 produto(s) sem PRODUTO_PUBLICO; 3 gravado(s); "
                         "1 com publico recalculado diferente do gravado.")


def test_sem_publico_dry_run_nao_grava(script, capsys):
    rodar, chamadas, recalculo = script
    recalculo.update({"Massinha": (COM_1, "Infantil"), "Mochila": (COM_2, "Feminino"),
                      "Kit bebe": (COM_1, "Bebes")})
    banco = _Banco(_linhas_sem_publico())
    saida = rodar(banco, "--sem-publico", "--dry-run", capsys=capsys)

    assert chamadas == []
    assert banco.executados("INSERT") == [] and banco.executados("DELETE") == []
    assert banco.executados("UPDATE") == [] and banco.commits == 0
    assert saida[-1] == ("3 produto(s) sem PRODUTO_PUBLICO; 0 gravado(s); "
                         "2 com publico recalculado diferente do gravado.")


def test_sem_publico_limite_vai_para_o_select(script, capsys):
    rodar, _, recalculo = script
    recalculo.update({"Massinha": (COM_1, "Infantil")})
    banco = _Banco(_linhas_sem_publico()[:1])
    rodar(banco, "--sem-publico", "--limite", "1", capsys=capsys)
    sql, params = next((s, p) for s, p in banco.sqls if "FROM BESAVE.PRODUTO p" in s)
    assert "ROWNUM <= :limite" in sql and params == {"limite": 1}


def test_sem_publico_sem_o_alter_conta_zero_gravados(script, capsys):
    """Gravacao real (`gravar_classificacao`) contra um banco que ainda recusa 'Infantil' (CHECK antigo)."""
    rodar, _, recalculo = script
    recalculo.update({"Massinha": (COM_1, "Infantil"), "Mochila": (COM_1, "Infantil"),
                      "Kit bebe": (COM_1, "Infantil")})
    banco = _Banco(_linhas_sem_publico(), recusa={"Infantil"})
    saida = rodar(banco, "--sem-publico", real=True, capsys=capsys)

    assert banco.rollbacks == 3
    assert saida[-1] == ("3 produto(s) sem PRODUTO_PUBLICO; 0 gravado(s); "
                         "0 com publico recalculado diferente do gravado.")


def test_sem_publico_com_o_alter_grava_todos(script, capsys):
    rodar, _, recalculo = script
    recalculo.update({"Massinha": (COM_1, "Infantil"), "Mochila": (COM_2, "Infantil"),
                      "Kit bebe": (COM_1, "Infantil")})
    banco = _Banco(_linhas_sem_publico())
    saida = rodar(banco, "--sem-publico", real=True, capsys=capsys)

    inserts = [p for s, p in banco.sqls if "INSERT INTO BESAVE.PRODUTO_PUBLICO" in s]
    assert [(p["id_produto"], p["publico"]) for p in inserts] == [(11, "Infantil"), (12, "Infantil"),
                                                                   (13, "Infantil")]
    assert saida[-1] == ("3 produto(s) sem PRODUTO_PUBLICO; 3 gravado(s); "
                         "0 com publico recalculado diferente do gravado.")


def test_sem_publico_com_ds_publico_nulo_nao_grava_nem_conta_divergente(script, capsys):
    rodar, chamadas, recalculo = script
    recalculo.update({"Massinha": (COM_1, "Infantil"), "Sem classe": (COM_2, "Feminino")})
    banco = _Banco([(11, "Massinha", "Brinquedos", None, "Infantil"), (14, "Sem classe", "X", None, None)])
    saida = rodar(banco, "--sem-publico", capsys=capsys)

    assert chamadas == [(11, COM_1, "Infantil")]
    assert "[produto 14] sem DS_PUBLICO gravado; nada feito (use o modo sem --sem-publico)" in saida
    assert saida[-1] == ("2 produto(s) sem PRODUTO_PUBLICO; 1 gravado(s); "
                         "0 com publico recalculado diferente do gravado.")


def test_modo_sem_opcao_continua_lendo_ds_comunidade_nula_e_fazendo_update(script, capsys):
    rodar, chamadas, recalculo = script
    recalculo.update({"Massinha": (COM_1, "Infantil")})
    banco = _Banco([(11, "Massinha", "Brinquedos", None)])
    rodar(banco, capsys=capsys)

    sel = [s for s in banco.executados("FROM BESAVE.PRODUTO") if "COMUNIDADE" in s and "SELECT" in s]
    assert len(sel) == 1 and "WHERE DS_COMUNIDADE IS NULL" in sel[0] and "NOT EXISTS" not in sel[0]
    upd = [(s, p) for s, p in banco.sqls if s.startswith("UPDATE BESAVE.PRODUTO")]
    assert upd == [("UPDATE BESAVE.PRODUTO SET DS_COMUNIDADE = :c, DS_PUBLICO = :p WHERE ID_PRODUTO = :id",
                    {"c": "Família & filhos", "p": "Infantil", "id": 11})]
    assert chamadas == [(11, COM_1, "Infantil")]
