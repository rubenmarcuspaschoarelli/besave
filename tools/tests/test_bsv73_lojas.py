"""BSV-73: pausa nao atrasa a fila, MANUAL na frente, aviso de atraso, ritmo por hora."""
import argparse
import inspect
import json
from datetime import datetime, timedelta
from datetime import time as hora_tipo

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class _PausaFalsa:
    """PausaLojas minimal sem Telegram."""
    def __init__(self, pausadas=()):
        self._pausadas = set(pausadas)
        self.retidas = {}

    def em_pausa(self, loja):
        return loja in self._pausadas

    def reter(self, loja, id_oferta):
        self.retidas.setdefault(loja, []).append(id_oferta)

    def nome(self, loja):
        return loja.title()

    def registrar_sucesso(self, loja): pass

    def registrar_bloqueio(self, loja, motivo, id_oferta, restantes, detalhe=None): pass

    def lembrar(self): pass

    def chaves_redirecionamento(self):
        return []  # sem pausa do redirect (BSV-75)


def _row(id_oferta, url="https://amazon.com.br/p/1", dt_captacao=None, tipo_origem=None):
    r = {"ID_OFERTA": id_oferta, "url": url}
    if dt_captacao is not None:
        r["DT_CAPTACAO"] = dt_captacao
    if tipo_origem is not None:
        r["DS_TIPO_ORIGEM"] = tipo_origem
    return r


# ---------------------------------------------------------------------------
# BSV-73 S1 — _sem_lojas_em_pausa usa cache; retorno é (ficam, {loja: count})
# ---------------------------------------------------------------------------

def test_bsv73_s1_cache_hit_loja_pausada_retida(lojas):
    """Cache com loja em pausa → linha retida antes de _processar_lote."""
    rows = [_row(10, url="https://meli.la/abc")]   # URL encurtadora
    cache = {10: "mercadolivre"}
    pausa = _PausaFalsa(pausadas={"mercadolivre"})

    ficam, retidas = lojas._sem_lojas_em_pausa(rows, pausa, redir=None, cache_lojas=cache)

    assert ficam == []
    assert retidas == {"mercadolivre": 1}
    assert pausa.retidas.get("mercadolivre") == [10]


def test_bsv73_s1_cache_miss_loja_sem_pausa_passa(lojas):
    """Cache vazio; _chave_pausa retorna loja livre → linha passa."""
    rows = [_row(20, url="https://amazon.com.br/p/20")]
    cache = {}
    pausa = _PausaFalsa(pausadas=set())

    ficam, retidas = lojas._sem_lojas_em_pausa(rows, pausa, redir=None, cache_lojas=cache)

    assert len(ficam) == 1 and ficam[0]["ID_OFERTA"] == 20
    assert retidas == {}


def test_bsv73_s1_retorno_e_dict_por_loja(lojas):
    """Retorno é (list, dict[str, int]) — não mais int."""
    rows = [_row(1, url="https://shopee.com.br/p/1"),
            _row(2, url="https://shopee.com.br/p/2"),
            _row(3, url="https://amazon.com.br/p/3")]
    cache = {1: "shopee", 2: "shopee", 3: "amazon"}
    pausa = _PausaFalsa(pausadas={"shopee"})

    ficam, retidas = lojas._sem_lojas_em_pausa(rows, pausa, redir=None, cache_lojas=cache)

    assert len(ficam) == 1 and ficam[0]["ID_OFERTA"] == 3
    assert retidas == {"shopee": 2}


def test_bsv73_s1_sem_cache_fallback_para_chave_pausa(lojas):
    """Sem cache_lojas usa _chave_pausa; conftest patcha resolver_loja -> 'AMAZON'."""
    rows = [_row(5, url="https://amazon.com.br/p/5")]
    # registry.resolver_loja patched to return "AMAZON" in conftest lojas fixture
    pausa = _PausaFalsa(pausadas={"AMAZON"})

    ficam, retidas = lojas._sem_lojas_em_pausa(rows, pausa, redir=None, cache_lojas=None)

    assert ficam == []
    assert "AMAZON" in retidas


def test_bsv73_s1_duas_lojas_pausadas_contadas_separadas(lojas):
    """Duas lojas diferentes em pausa aparecem separadas no dict."""
    rows = [
        _row(1, url="https://shopee.com.br/p/1"),
        _row(2, url="https://mercadolivre.com.br/p/2"),
        _row(3, url="https://shopee.com.br/p/3"),
    ]
    cache = {1: "shopee", 2: "mercadolivre", 3: "shopee"}
    pausa = _PausaFalsa(pausadas={"shopee", "mercadolivre"})

    ficam, retidas = lojas._sem_lojas_em_pausa(rows, pausa, redir=None, cache_lojas=cache)

    assert ficam == []
    assert retidas == {"shopee": 2, "mercadolivre": 1}


# ---------------------------------------------------------------------------
# BSV-73 S2 — SQL de ler_fila tem MANUAL na frente
# ---------------------------------------------------------------------------

def test_bsv73_s2_sql_manual_primeiro():
    """ler_fila usa CASE WHEN DS_TIPO_ORIGEM = 'MANUAL' THEN 0 ELSE 1 END, ID_OFERTA."""
    import sys
    from pathlib import Path
    lojas_path = Path(__file__).resolve().parent.parent / "capture-store-pages"
    if str(lojas_path) not in sys.path:
        sys.path.insert(0, str(lojas_path))
    from core import oracle_db
    src = inspect.getsource(oracle_db.OracleDB.ler_fila)
    assert "DS_TIPO_ORIGEM = 'MANUAL' THEN 0" in src, (
        "SQL de ler_fila deve ordenar linhas MANUAL primeiro (BSV-73 S2)")
    assert "ID_OFERTA" in src.split("DS_TIPO_ORIGEM = 'MANUAL' THEN 0")[1], (
        "ORDER BY deve incluir ID_OFERTA como desempate")


# ---------------------------------------------------------------------------
# BSV-73 S3 — estado.ler_atraso_alerta_min / ler_atraso_lembrete_min
# ---------------------------------------------------------------------------

@pytest.fixture
def cfg_path(tmp_path):
    p = tmp_path / "conf" / "config.json"
    p.parent.mkdir()
    return p


def _gravar_cfg(p, monitor_extra=None):
    dados = {"monitor": {"intervalo_minutos": 3, **(monitor_extra or {})}}
    p.write_text(json.dumps(dados), encoding="utf-8")
    return p


def test_bsv73_s3_ler_alerta_min_lido_do_config(cfg_path):
    p = _gravar_cfg(cfg_path, {"atraso_alerta_min": 45})
    from core import estado
    assert estado.ler_atraso_alerta_min(caminho=p) == 45.0


def test_bsv73_s3_ler_alerta_min_padrao_quando_ausente(cfg_path):
    p = _gravar_cfg(cfg_path, {})  # sem a chave
    from core import estado
    assert estado.ler_atraso_alerta_min(caminho=p) == 60


def test_bsv73_s3_ler_alerta_min_invalido_usa_padrao(cfg_path, capsys):
    p = _gravar_cfg(cfg_path, {"atraso_alerta_min": -5})
    from core import estado
    result = estado.ler_atraso_alerta_min(caminho=p)
    assert result == 60
    assert "WARN" in capsys.readouterr().out


def test_bsv73_s3_ler_lembrete_min_lido_do_config(cfg_path):
    p = _gravar_cfg(cfg_path, {"atraso_lembrete_min": 90})
    from core import estado
    assert estado.ler_atraso_lembrete_min(caminho=p) == 90.0


def test_bsv73_s3_ler_lembrete_min_padrao_quando_ausente(cfg_path):
    p = _gravar_cfg(cfg_path, {})
    from core import estado
    assert estado.ler_atraso_lembrete_min(caminho=p) == 120


def test_bsv73_s3_ler_lembrete_min_bool_invalido(cfg_path, capsys):
    p = _gravar_cfg(cfg_path, {"atraso_lembrete_min": True})
    from core import estado
    result = estado.ler_atraso_lembrete_min(caminho=p)
    assert result == 120
    assert "WARN" in capsys.readouterr().out


def test_bsv73_s3_ler_alerta_min_zero_invalido(cfg_path, capsys):
    """valor=0 e considerado invalido (spec: deve ser > 0)."""
    p = _gravar_cfg(cfg_path, {"atraso_alerta_min": 0})
    from core import estado
    result = estado.ler_atraso_alerta_min(caminho=p)
    assert result == 60
    assert "WARN" in capsys.readouterr().out


def test_bsv73_s3_ler_lembrete_min_zero_invalido(cfg_path, capsys):
    """valor=0 e considerado invalido (spec: deve ser > 0)."""
    p = _gravar_cfg(cfg_path, {"atraso_lembrete_min": 0})
    from core import estado
    result = estado.ler_atraso_lembrete_min(caminho=p)
    assert result == 120
    assert "WARN" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# BSV-73 S4 — _idade_mais_antiga
# ---------------------------------------------------------------------------

def test_bsv73_s4_idade_rows_vazio(lojas):
    assert lojas._idade_mais_antiga([]) == 0.0


def test_bsv73_s4_idade_sem_dt_captacao(lojas):
    rows = [{"ID_OFERTA": 1, "url": "x"}]
    assert lojas._idade_mais_antiga(rows, agora=datetime(2026, 12, 9, 10, 0)) == 0.0


def test_bsv73_s4_idade_calcula_minutos(lojas):
    agora = datetime(2026, 12, 9, 10, 0, 0)
    mais_nova = agora - timedelta(minutes=30)
    mais_velha = agora - timedelta(minutes=90)
    rows = [
        {"ID_OFERTA": 1, "DT_CAPTACAO": mais_nova},
        {"ID_OFERTA": 2, "DT_CAPTACAO": mais_velha},
    ]
    result = lojas._idade_mais_antiga(rows, agora=agora)
    assert abs(result - 90.0) < 0.01


def test_bsv73_s4_idade_ignora_dt_none_e_usa_max(lojas):
    agora = datetime(2026, 12, 9, 10, 0, 0)
    rows = [
        {"ID_OFERTA": 1, "DT_CAPTACAO": None},
        {"ID_OFERTA": 2, "DT_CAPTACAO": agora - timedelta(minutes=45)},
    ]
    result = lojas._idade_mais_antiga(rows, agora=agora)
    assert abs(result - 45.0) < 0.01


# ---------------------------------------------------------------------------
# BSV-73 S4 — _imprimir_ritmo
# ---------------------------------------------------------------------------

class _Cron:
    """Cronômetro falso: total em segundos."""
    def __init__(self, total_s):
        self.total = total_s


def test_bsv73_s4_ritmo_formata_linha(lojas, capsys):
    ritmo = {
        "hora": 14,
        "gravadas": 10,
        "duplicadas": 2,
        "erro": 1,
        "retidas": 3,
        "pendentes_snapshot": 5,
        "mais_antiga_min_snapshot": 25.0,
        "tempos": {"amazon": [_Cron(30), _Cron(50)]},
    }
    lojas._imprimir_ritmo(ritmo)
    saida = capsys.readouterr().out
    assert "[ritmo] 14:00-14:59:" in saida
    assert "processadas 11" in saida   # P = gravadas + erro = 10 + 1
    assert "ok 8" in saida             # A = gravadas - duplicadas = 10 - 2
    assert "erro 1" in saida
    assert "duplicadas 2" in saida
    assert "retidas 3" in saida
    assert "pendentes 5" in saida
    assert "mais antiga 25 min" in saida
    assert "amazon 40s" in saida       # media(30, 50) = 40


def test_bsv73_s4_ritmo_sem_lojas_sem_media(lojas, capsys):
    ritmo = {
        "hora": 8,
        "gravadas": 5,
        "duplicadas": 0,
        "erro": 0,
        "retidas": 0,
        "pendentes_snapshot": 2,
        "mais_antiga_min_snapshot": 0.0,
        "tempos": {},
    }
    lojas._imprimir_ritmo(ritmo)
    saida = capsys.readouterr().out
    assert "[ritmo] 08:00-08:59:" in saida
    assert "media por loja" not in saida


# ---------------------------------------------------------------------------
# Helpers para testes de integração (_processar_lote e _monitorar)
# ---------------------------------------------------------------------------

class _Pagina:
    """Página mínima para chamar _monitorar sem Playwright."""
    url = ""

    def wait_for_timeout(self, ms):
        pass

    def is_closed(self):
        return False


class _DbFalso:
    """DB mínimo para chamar _processar_lote sem Oracle."""
    sem_conexao = False

    def atualizar_captura(self, id_oferta, out, ativo=False):
        return True, None

    def marcar_erro(self, *a, **k):
        return True, None

    def buscar_para_produto(self, i):
        return None

    def buscar_para_cupom(self, i):
        return None


# ---------------------------------------------------------------------------
# BSV-73 S4 — linha [ritmo] comparada inteira (lição 14)
# ---------------------------------------------------------------------------

def test_bsv73_s4_ritmo_linha_inteira(lojas, capsys):
    """Linha [ritmo] comparada com texto completo (lição 14)."""
    ritmo = {
        "hora": 14,
        "gravadas": 10,
        "duplicadas": 2,
        "erro": 1,
        "retidas": 3,
        "pendentes_snapshot": 5,
        "mais_antiga_min_snapshot": 25.0,
        "tempos": {"amazon": [_Cron(30), _Cron(50)]},
    }
    lojas._imprimir_ritmo(ritmo)
    saida = capsys.readouterr().out.rstrip("\n")
    esperado = (
        "[ritmo] 14:00-14:59: processadas 11 (ok 8, erro 1, duplicadas 2), "
        "retidas 3, pendentes 5, mais antiga 25 min, media por loja: amazon 40s."
    )
    assert saida == esperado


def test_bsv73_s4_hora_sem_trabalho_linha_processadas_0(lojas, capsys):
    """Hora sem iterações do laço (lote longo, janela noturna) → processadas 0."""
    ritmo = {
        "hora": 3,
        "gravadas": 0,
        "duplicadas": 0,
        "erro": 0,
        "retidas": 0,
        "pendentes_snapshot": 0,
        "mais_antiga_min_snapshot": 0.0,
        "tempos": {},
    }
    lojas._imprimir_ritmo(ritmo)
    saida = capsys.readouterr().out.rstrip("\n")
    esperado = (
        "[ritmo] 03:00-03:59: processadas 0 (ok 0, erro 0, duplicadas 0), "
        "retidas 0, pendentes 0, mais antiga 0 min."
    )
    assert saida == esperado


# ---------------------------------------------------------------------------
# BSV-73 S1 — _processar_lote popula cache (REQ-S1c)
# ---------------------------------------------------------------------------

def test_bsv73_s1c_lote_popula_cache_apos_redirect(lojas, monkeypatch):
    """_processar_lote registra cache_lojas[id] = loja após resolver redirect."""
    redir_calls = []

    def resolver_loja_falso(url):
        if "meli.la" in url:
            return None
        if "mercadolivre" in url:
            return "mercadolivre"
        return None

    def redirecionar_falso(url, redir, pausa, row, rest, captura):
        redir_calls.append(url)
        return "https://mercadolivre.com.br/p/1", None

    monkeypatch.setattr(lojas.registry, "resolver_loja", resolver_loja_falso)
    monkeypatch.setattr(lojas, "_redirecionar", redirecionar_falso)

    rows = [{"ID_OFERTA": 10, "url": "https://meli.la/abc",
             "numero_da_captura": "10", "DS_ORIGEM": "g"}]
    cache_lojas = {}
    pausa = _PausaFalsa(pausadas=set())

    lojas._processar_lote(_Pagina(), rows, _DbFalso(), False, "/img",
                          set(), pausa, None, cache_lojas=cache_lojas)

    assert len(redir_calls) == 1
    assert cache_lojas == {10: "mercadolivre"}


def test_bsv73_s1_50_meli_la_1a_redir_1_por_linha_2a_zero(lojas, monkeypatch):
    """50 meli.la: 1ª varredura faz 1 redirect/linha; 2ª usa cache, 0 redirects."""
    N = 50
    redir_calls = []

    def resolver_loja_falso(url):
        if "meli.la" in url:
            return None
        if "mercadolivre" in url:
            return "mercadolivre"
        return None

    def redirecionar_falso(url, redir, pausa, row, rest, captura):
        redir_calls.append(url)
        return "https://mercadolivre.com.br/p/1", None

    monkeypatch.setattr(lojas.registry, "resolver_loja", resolver_loja_falso)
    monkeypatch.setattr(lojas, "_redirecionar", redirecionar_falso)

    rows = [{"ID_OFERTA": i, "url": "https://meli.la/x",
             "numero_da_captura": str(i), "DS_ORIGEM": "g"}
            for i in range(1, N + 1)]
    cache_lojas = {}
    pausa = _PausaFalsa(pausadas=set())

    # 1ª varredura: mercadolivre não em pausa → 50 redirects → cache populado
    lojas._processar_lote(_Pagina(), rows, _DbFalso(), False, "/img",
                          set(), pausa, None, cache_lojas=cache_lojas)
    assert len(redir_calls) == N
    assert len(cache_lojas) == N

    # 2ª varredura: mercadolivre em pausa + cache → 0 redirects (tudo retido antes)
    redir_calls.clear()
    pausa2 = _PausaFalsa(pausadas={"mercadolivre"})
    ficam, retidas = lojas._sem_lojas_em_pausa(rows, pausa2, None, cache_lojas)
    assert ficam == [], "todas as 50 linhas devem ser retidas pelo cache"
    assert sum(retidas.values()) == N
    assert len(redir_calls) == 0, "_processar_lote nao deve ser chamado (cache filtra)"


def test_bsv73_s1_lote_misto_processa_so_novas(lojas, monkeypatch):
    """Lote misto (50 retidas + 3 novas) → _sem_lojas_em_pausa filtra, só 3 passam."""
    N = 50
    cache_lojas = {i: "mercadolivre" for i in range(1, N + 1)}
    pausa = _PausaFalsa(pausadas={"mercadolivre"})

    rows_retidas = [{"ID_OFERTA": i, "url": "https://meli.la/x"} for i in range(1, N + 1)]
    rows_novas = [{"ID_OFERTA": N + j, "url": "https://amazon.com.br/p"} for j in range(1, 4)]
    # conftest: resolver_loja returns "AMAZON" for amazon → não é "mercadolivre" → não em pausa

    ficam, retidas = lojas._sem_lojas_em_pausa(
        rows_retidas + rows_novas, pausa, None, cache_lojas)

    assert len(ficam) == 3
    assert all(r["ID_OFERTA"] > N for r in ficam)
    assert sum(retidas.values()) == N


# ---------------------------------------------------------------------------
# BSV-73 S2 — SQL de ler_fila comparado inteiro (lição 14, não inspect.getsource)
# ---------------------------------------------------------------------------

def _capturar_sql(manual_primeiro):
    """Instancia OracleDB com conexão falsa e captura o SQL gerado por ler_fila."""
    import sys
    from pathlib import Path
    lojas_path = Path(__file__).resolve().parent.parent / "capture-store-pages"
    if str(lojas_path) not in sys.path:
        sys.path.insert(0, str(lojas_path))
    from core.oracle_db import COLUNAS_FILA, ST_PENDENTE, OracleDB

    sqls = []

    class _Cur:
        description = [("ID_OFERTA",)]  # noqa: RUF012
        def execute(self, sql, binds=None): sqls.append(sql)
        def __iter__(self): return iter([])
        def close(self): pass

    class _Conn:
        def cursor(self): return _Cur()

    db = OracleDB(cfg={})
    db._conn = _Conn()
    db.ler_fila(manual_primeiro=manual_primeiro)
    return sqls[0], COLUNAS_FILA, ST_PENDENTE


def test_bsv73_s2_sql_manual_primeiro_full():
    """ler_fila(manual_primeiro=True): SQL completo com CASE WHEN MANUAL (lição 14)."""
    sql, COLUNAS_FILA, ST_PENDENTE = _capturar_sql(True)
    cols = ", ".join(COLUNAS_FILA)
    esperado = (
        f"SELECT {cols} FROM OFERTA_FILA_CAPTURA "
        f"WHERE ST_CAPTURA = '{ST_PENDENTE}' AND ID_OFERTA > :ultimo_id "
        f"ORDER BY CASE WHEN DS_TIPO_ORIGEM = 'MANUAL' THEN 0 ELSE 1 END, ID_OFERTA"
    )
    assert sql == esperado, f"SQL com manual_primeiro=True deve ser:\n{esperado}\nObtido:\n{sql}"


def test_bsv73_s2_sql_id_oferta_so_sem_manual():
    """ler_fila(manual_primeiro=False): SQL usa apenas ORDER BY ID_OFERTA."""
    sql, COLUNAS_FILA, ST_PENDENTE = _capturar_sql(False)
    cols = ", ".join(COLUNAS_FILA)
    esperado = (
        f"SELECT {cols} FROM OFERTA_FILA_CAPTURA "
        f"WHERE ST_CAPTURA = '{ST_PENDENTE}' AND ID_OFERTA > :ultimo_id "
        f"ORDER BY ID_OFERTA"
    )
    assert sql == esperado, f"SQL com manual_primeiro=False deve ser:\n{esperado}\nObtido:\n{sql}"


def test_bsv73_s2_monitorar_passa_manual_primeiro(lojas, monkeypatch):
    """_monitorar chama _ler_pendentes_resiliente com manual_primeiro=True."""
    chamadas = []

    def fake_resiliente(db, ultimo_id, limite, adiados, manual_primeiro=False):
        chamadas.append(manual_primeiro)
        raise KeyboardInterrupt

    class Rel(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 9, 10, 0)

    monkeypatch.setattr(lojas, "datetime", Rel)
    monkeypatch.setattr(lojas, "_ler_pendentes_resiliente", fake_resiliente)
    monkeypatch.setattr(lojas, "_varrer_validade", lambda *a: None)
    monkeypatch.setattr(lojas, "_esperar", lambda s: None)
    monkeypatch.setattr(lojas, "_recuperar_publicacoes", lambda *a: None)

    lojas._monitorar(None, _Pagina(), None,
                     argparse.Namespace(desde=None, limite=0),
                     [], None, 3, None)

    assert chamadas == [True], "_monitorar deve passar manual_primeiro=True"


def test_bsv73_s2_lote_usa_id_oferta_so(lojas, monkeypatch):
    """No modo lote _ler_pendentes passa manual_primeiro=False para db.ler_fila."""
    kwargs_capturados = {}

    class DbFalso:
        habilitado = True
        sem_conexao = False

        def ler_fila(self, ultimo_id=0, limite=0, manual_primeiro=False):
            kwargs_capturados["manual_primeiro"] = manual_primeiro
            return []

    monkeypatch.setattr(lojas, "_adaptar_linhas", lambda linhas: linhas)
    lojas._ler_pendentes(DbFalso(), 0, 0)
    assert kwargs_capturados.get("manual_primeiro") is False


# ---------------------------------------------------------------------------
# BSV-73 S3 — alerta de atraso no laço com relógio simulado
# ---------------------------------------------------------------------------

def _monitorar_s3(lojas, monkeypatch, passos, alerta_min=60.0, lembrete_min=120.0,
                  janela=None):
    """
    Executa _monitorar com passos simulados.
    passos: list of (agora, rows, retidas_dict?).
      agora: datetime do momento da varredura.
      rows: linhas retornadas por _ler_pendentes_resiliente (com DT_CAPTACAO).
      retidas_dict: dict retornado por _sem_lojas_em_pausa (opcional; default {}).
    Retorna list de textos enviados via avisador_atraso.avisar().
    """
    avisos = []
    idx = [0]
    agora_atual = [passos[0][0]]

    class AvisadorFalso:
        def __init__(self, cfg): pass
        def avisar(self, texto): avisos.append(texto)

    class Rel(datetime):
        @classmethod
        def now(cls, tz=None):
            return agora_atual[0]

    def ler_pendentes_falso(*a, **k):
        i = idx[0]
        if i >= len(passos):
            raise KeyboardInterrupt
        passo = passos[i]
        idx[0] += 1
        agora_atual[0] = passo[0]
        return passo[1]

    def sem_lojas_falso(rows, pausa, redir, cache_lojas=None):
        passo = passos[idx[0] - 1]
        retidas_dict = passo[2] if len(passo) > 2 else {}
        ficam = [] if retidas_dict else rows
        return ficam, retidas_dict

    monkeypatch.setattr(lojas, "datetime", Rel)
    monkeypatch.setattr(lojas, "_ler_pendentes_resiliente", ler_pendentes_falso)
    monkeypatch.setattr(lojas, "_sem_lojas_em_pausa", sem_lojas_falso)
    monkeypatch.setattr(lojas, "_processar_lote", lambda *a, **k: ([], 0, 0))
    monkeypatch.setattr(lojas, "_gravar_csv", lambda *a, **k: None)
    monkeypatch.setattr(lojas, "_resumo_oracle", lambda *a, **k: None)
    monkeypatch.setattr(lojas, "_varrer_validade", lambda *a: None)
    monkeypatch.setattr(lojas, "_esperar", lambda s: None)
    monkeypatch.setattr(lojas, "_recuperar_publicacoes", lambda *a: None)
    monkeypatch.setattr(lojas.alerta, "Avisador", AvisadorFalso)
    monkeypatch.setattr(lojas.estado, "ler_atraso_alerta_min", lambda *a, **k: alerta_min)
    monkeypatch.setattr(lojas.estado, "ler_atraso_lembrete_min", lambda *a, **k: lembrete_min)

    lojas._monitorar(None, _Pagina(), None,
                     argparse.Namespace(desde=None, limite=0),
                     [], None, 3, janela)
    return avisos


def _row_com_dt(id_oferta, agora, minutos_atras):
    return {"ID_OFERTA": id_oferta,
            "url": "https://amazon.com.br/p/1",
            "DT_CAPTACAO": agora - timedelta(minutes=minutos_atras)}


def test_bsv73_s3_59min_sem_aviso(lojas, monkeypatch):
    """Fila com 59 min de atraso (< alerta_min=60) → nenhum aviso enviado."""
    agora = datetime(2026, 12, 9, 10, 0)
    rows = [_row_com_dt(1, agora, 59)]
    avisos = _monitorar_s3(lojas, monkeypatch, [(agora, rows)])
    assert avisos == []


def test_bsv73_s3_60min_aviso_completo(lojas, monkeypatch):
    """Fila com 60 min de atraso (>= alerta_min=60) → aviso com texto completo."""
    agora = datetime(2026, 12, 9, 10, 0)
    rows = [_row_com_dt(1, agora, 60)]
    avisos = _monitorar_s3(lojas, monkeypatch, [(agora, rows)])
    esperado = (
        "Robo das lojas: fila atrasada: 1 pendente(s), "
        "a mais antiga ha 1 h 00 min. "
        "Ritmo da ultima hora: 0 processada(s). "
        "Retidas por pausa: 0."
    )
    assert avisos == [esperado]


def test_bsv73_s3_119min_sem_lembrete(lojas, monkeypatch):
    """Alerta enviado; após 119 min (< lembrete_min=120) → sem lembrete."""
    t0 = datetime(2026, 12, 9, 10, 0)
    t1 = datetime(2026, 12, 9, 11, 59)
    rows0 = [_row_com_dt(1, t0, 60)]
    rows1 = [_row_com_dt(1, t1, 180)]  # oferta ainda na fila, mais velha agora
    avisos = _monitorar_s3(lojas, monkeypatch, [(t0, rows0), (t1, rows1)])
    # Deve ter exatamente 1 aviso (o inicial), sem lembrete
    assert len(avisos) == 1


def test_bsv73_s3_120min_lembrete(lojas, monkeypatch):
    """Após 120 min (>= lembrete_min=120) → lembrete enviado com texto completo."""
    t0 = datetime(2026, 12, 9, 10, 0)
    t1 = datetime(2026, 12, 9, 12, 0)
    rows0 = [_row_com_dt(1, t0, 60)]
    rows1 = [_row_com_dt(1, t1, 240)]
    avisos = _monitorar_s3(lojas, monkeypatch, [(t0, rows0), (t1, rows1)])
    assert len(avisos) == 2
    # Aviso inicial
    esperado_1 = (
        "Robo das lojas: fila atrasada: 1 pendente(s), "
        "a mais antiga ha 1 h 00 min. "
        "Ritmo da ultima hora: 0 processada(s). "
        "Retidas por pausa: 0."
    )
    assert avisos[0] == esperado_1
    # Lembrete (mesma fila, 4h depois: h=4, m=00)
    esperado_2 = (
        "Robo das lojas: fila atrasada: 1 pendente(s), "
        "a mais antiga ha 4 h 00 min. "
        "Ritmo da ultima hora: 0 processada(s). "
        "Retidas por pausa: 0."
    )
    assert avisos[1] == esperado_2


def test_bsv73_s3_normaliza_fila_em_dia(lojas, monkeypatch):
    """Fila normaliza → aviso 'fila em dia' com texto completo."""
    t0 = datetime(2026, 12, 9, 10, 0)
    t1 = datetime(2026, 12, 9, 10, 10)
    rows0 = [_row_com_dt(1, t0, 60)]
    avisos = _monitorar_s3(lojas, monkeypatch,
                           [(t0, rows0), (t1, [])])  # 2ª varredura: fila vazia
    assert len(avisos) == 2
    esperado_normalizou = "Robo das lojas: fila em dia (ficou atrasada ~10 min)."
    assert avisos[1] == esperado_normalizou


def test_bsv73_s3_retidas_nao_disparam_alerta(lojas, monkeypatch):
    """Linhas retidas (loja em pausa) não contam como pendentes para o alerta."""
    agora = datetime(2026, 12, 9, 10, 0)
    rows = [_row_com_dt(1, agora, 90)]
    # Todas as linhas retidas: sem_lojas_em_pausa devolve ficam=[], retidas={...}
    avisos = _monitorar_s3(lojas, monkeypatch,
                           [(agora, rows, {"mercadolivre": 1})])
    assert avisos == [], "retidas não devem disparar alerta de fila atrasada"


def test_bsv73_s3_janela_noturna_sem_aviso(lojas, monkeypatch):
    """Dentro da janela noturna → alerta de atraso não é enviado."""
    # Janela 02:00–08:00; teste em 03:00
    janela = (hora_tipo(2, 0), hora_tipo(8, 0), 7200)
    agora = datetime(2026, 12, 9, 3, 0)
    rows = [_row_com_dt(1, agora, 90)]
    avisos = _monitorar_s3(lojas, monkeypatch, [(agora, rows)], janela=janela)
    assert avisos == [], "dentro da janela noturna não deve enviar alerta de atraso"


# ---------------------------------------------------------------------------
# BSV-73 M6 — ritmo_atual['retidas'] é snapshot, não soma acumulada
# ---------------------------------------------------------------------------

def test_bsv73_m6_retidas_snapshot_nao_acumulada(lojas, monkeypatch):
    """2 varreduras na mesma hora com 2 retidas cada: [ritmo] mostra retidas 2, não 4."""
    ritmos_impressos = []

    # Captura o ritmo passado para _imprimir_ritmo na virada de hora
    monkeypatch.setattr(lojas, "_imprimir_ritmo",
                        lambda r: ritmos_impressos.append(dict(r)))

    idx = [0]
    # hora 10: 2 varreduras com 2 retidas cada; hora 11: encerra
    agoras = [
        datetime(2026, 12, 9, 10, 0),
        datetime(2026, 12, 9, 10, 30),
        datetime(2026, 12, 9, 11, 0),  # virada de hora → imprime ritmo hora 10
    ]

    class Rel(datetime):
        @classmethod
        def now(cls, tz=None):
            i = min(idx[0], len(agoras) - 1)
            return agoras[i]

    def ler_pendentes_falso(*a, **k):
        i = idx[0]
        idx[0] += 1
        if i >= len(agoras) - 1:
            raise KeyboardInterrupt
        return []

    def sem_lojas_falso(rows, pausa, redir, cache_lojas=None):
        # horas 10: todas retidas (2 por varredura)
        return [], {"mercadolivre": 2}

    monkeypatch.setattr(lojas, "datetime", Rel)
    monkeypatch.setattr(lojas, "_ler_pendentes_resiliente", ler_pendentes_falso)
    monkeypatch.setattr(lojas, "_sem_lojas_em_pausa", sem_lojas_falso)
    monkeypatch.setattr(lojas, "_processar_lote", lambda *a, **k: ([], 0, 0))
    monkeypatch.setattr(lojas, "_gravar_csv", lambda *a, **k: None)
    monkeypatch.setattr(lojas, "_resumo_oracle", lambda *a, **k: None)
    monkeypatch.setattr(lojas, "_varrer_validade", lambda *a: None)
    monkeypatch.setattr(lojas, "_esperar", lambda s: None)
    monkeypatch.setattr(lojas, "_recuperar_publicacoes", lambda *a: None)
    monkeypatch.setattr(lojas.alerta, "Avisador", lambda cfg: type(
        "A", (), {"avisar": lambda self, t: None})())
    monkeypatch.setattr(lojas.estado, "ler_atraso_alerta_min", lambda *a, **k: 60.0)
    monkeypatch.setattr(lojas.estado, "ler_atraso_lembrete_min", lambda *a, **k: 120.0)

    lojas._monitorar(None, _Pagina(), None,
                     argparse.Namespace(desde=None, limite=0),
                     [], None, 3, None)

    assert ritmos_impressos, "deve haver pelo menos um ritmo impresso na virada de hora"
    assert ritmos_impressos[0]["retidas"] == 2, (
        f"retidas deve ser snapshot (2), não acumulada. Obtido: {ritmos_impressos[0]['retidas']}"
    )
