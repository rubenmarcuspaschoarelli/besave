"""BSV-73: pausa nao atrasa a fila, MANUAL na frente, aviso de atraso, ritmo por hora."""
import inspect
import json
from datetime import datetime, timedelta

import pytest

import falsos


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
