"""BSV-74: linha de loja nao implementada (ST_CAPTURA='0' de proposito) fica fora das medidas de
atraso desde a partida; a lista sobrevive ao reinicio em controle.loja_nao_implementada."""
import argparse
import json
import os
import stat
import sys
from datetime import datetime, timedelta

import pytest
from conftest import Loja
from core import estado
from test_bsv73_lojas import _DbFalso, _Pagina, _PausaFalsa

so_posix = pytest.mark.skipif(sys.platform == "win32", reason="modo POSIX nao existe no Windows")

AGORA = datetime(2026, 12, 9, 17, 50)
URL_ML = "https://magazineluiza.com.br/p/1"
URL_AMZ = "https://amazon.com.br/p/1"


def _linha(id_oferta, minutos_atras, url=None):
    return {"ID_OFERTA": id_oferta, "numero_da_captura": str(id_oferta), "DS_ORIGEM": "g",
            "url": url or (URL_ML if id_oferta == 47869 else URL_AMZ),
            "DT_CAPTACAO": AGORA - timedelta(minutes=minutos_atras)}


class _PausaSemOcorrencia(_PausaFalsa):
    def ocorrencia_aberta(self, loja):
        return False


class _Cron:
    def __init__(self, total):
        self.total = total


@pytest.fixture
def lote_real(lojas, monkeypatch):
    """Lojas: a Magazine Luiza nao tem implementacao; a Amazon captura sem produto (erro)."""
    monkeypatch.setattr(lojas.registry, "resolver_loja",
                        lambda url: "magazineluiza" if "magazineluiza" in url else "amazon")
    monkeypatch.setattr(lojas.registry, "get_store",
                        lambda loja: None if loja == "magazineluiza" else Loja())
    return lojas


def _monitor(lojas, monkeypatch, passos, limite=0, alerta_min=60.0, filtra=True, avisos=None,
             pausa=None, lote=None, relogio=None, pausa_real=False):
    """Roda _monitorar com relogio simulado. `passos` = [(agora, linhas_da_fila)]; a leitura
    tira os adiados como a real. Devolve (avisos, tentativas[id]->n)."""
    avisos = [] if avisos is None else avisos
    tentativas = {}
    idx = [0]
    relogio = relogio if relogio is not None else [passos[0][0]]

    class Avisador:
        def __init__(self, cfg): pass
        def avisar(self, texto): avisos.append(texto)

    class Rel(datetime):
        @classmethod
        def now(cls, tz=None):
            return relogio[0]

    def ler(db, ultimo_id, lim, adiados, manual_primeiro=False):
        if idx[0] >= len(passos):
            raise KeyboardInterrupt
        relogio[0], fila = passos[idx[0]]
        idx[0] += 1
        return [r for r in fila if not filtra or r["ID_OFERTA"] not in adiados]

    processar = lojas._processar_lote

    def lote_envolto(page, rows, db, atualiza, img, *a, **k):
        for r in rows:
            tentativas[r["ID_OFERTA"]] = tentativas.get(r["ID_OFERTA"], 0) + 1
        return (lote or processar)(page, rows, db, atualiza, img, *a, **k)

    monkeypatch.setattr(lojas, "datetime", Rel)
    monkeypatch.setattr(lojas, "_ler_pendentes_resiliente", ler)
    if not pausa_real:
        monkeypatch.setattr(lojas, "_sem_lojas_em_pausa", lambda rows, p, r, c=None: (rows, {}))
    monkeypatch.setattr(lojas, "_pausa_padrao", lambda: pausa or _PausaSemOcorrencia())
    monkeypatch.setattr(lojas, "_processar_lote", lote_envolto)
    monkeypatch.setattr(lojas, "_gravar_csv", lambda *a, **k: None)
    monkeypatch.setattr(lojas, "_resumo_oracle", lambda *a, **k: None)
    monkeypatch.setattr(lojas, "_varrer_validade", lambda *a: None)
    monkeypatch.setattr(lojas, "_esperar", lambda s: None)
    monkeypatch.setattr(lojas, "_recuperar_publicacoes", lambda *a: None)
    monkeypatch.setattr(lojas.alerta, "Avisador", Avisador)
    monkeypatch.setattr(lojas.estado, "ler_atraso_alerta_min", lambda *a, **k: alerta_min)
    monkeypatch.setattr(lojas.estado, "ler_atraso_lembrete_min", lambda *a, **k: 120.0)
    lojas._monitorar(None, _Pagina(), _DbFalso(), argparse.Namespace(desde=None, limite=limite),
                     [], "/img", 3, None)
    return avisos, tentativas


FILA = [_linha(47869, 743 * 60 + 4), _linha(50000, 2)]


def test_partida_com_lista_nao_avisa_e_tenta_uma_vez(lote_real, monkeypatch, capsys):
    """O defeito de hoje: lista persistida + fila velha -> nem aviso nem 'fila em dia'."""
    lote_real.nao_impl_gravada[:] = [47869]
    passos = [(AGORA, FILA), (AGORA + timedelta(minutes=1), FILA)]
    avisos, tentativas = _monitor(lote_real, monkeypatch, passos)
    assert avisos == []
    assert tentativas[47869] == 1
    saida = capsys.readouterr().out
    assert ("[monitor] 1 linha(s) de loja nao implementada fora do aviso de atraso: [47869]\n"
            in saida)


def test_sem_lista_nao_loga_a_linha(lote_real, monkeypatch, capsys):
    _monitor(lote_real, monkeypatch, [(AGORA, [_linha(50000, 2)])])
    assert "fora do aviso de atraso" not in capsys.readouterr().out


def test_lista_vazia_aprende_e_proxima_execucao_nao_avisa(lote_real, monkeypatch):
    avisos, _ = _monitor(lote_real, monkeypatch, [(AGORA, FILA)])
    assert lote_real.nao_impl_gravada == [47869]
    assert lote_real.nao_impl_gravacoes == [[47869]]  # gravada uma vez
    # 1a execucao: o par falso ainda sai (a lista comecava vazia)
    assert len(avisos) == 1 and "2 pendente(s)" in avisos[0]
    # 2a execucao: novo monitor, mesmo config
    avisos2, tentativas = _monitor(lote_real, monkeypatch,
                                   [(AGORA, FILA), (AGORA + timedelta(minutes=1), FILA)])
    assert avisos2 == []
    assert tentativas[47869] == 1
    assert lote_real.nao_impl_gravacoes == [[47869]]  # sem regravar


def test_linha_nao_listada_avisa_inteiro_com_n_sem_a_lista(lote_real, monkeypatch):
    lote_real.nao_impl_gravada[:] = [47869]
    fila = [_linha(47869, 743 * 60), _linha(50000, 61), _linha(50001, 5)]
    avisos, _ = _monitor(lote_real, monkeypatch, [(AGORA, fila)])
    assert avisos == [
        ("Robo das lojas: fila atrasada: 2 pendente(s), a mais antiga ha 1 h 01 min. "
         "Ritmo da ultima hora: 0 processada(s). Retidas por pausa: 0.")]


def test_ritmo_pendentes_e_mais_antiga_sem_o_id_da_lista(lote_real, monkeypatch):
    lote_real.nao_impl_gravada[:] = [47869]
    fila = [_linha(47869, 743 * 60), _linha(50000, 47)]
    vistos = []
    monkeypatch.setattr(lote_real, "_imprimir_ritmo", lambda r: vistos.append(dict(r)))
    passos = [(AGORA, fila), (AGORA.replace(hour=18, minute=0), fila)]
    _monitor(lote_real, monkeypatch, passos, filtra=False)  # a lista, nao os adiados, tira o id
    assert vistos
    assert vistos[0]["pendentes_snapshot"] == 1
    assert vistos[0]["mais_antiga_min_snapshot"] < 60  # 47869 (743 h) fora da medida


def test_ritmo_media_por_loja_sem_loja_nao_implementada(lojas, capsys):
    ritmo = {"hora": 17, "gravadas": 2, "duplicadas": 0, "erro": 0, "retidas": 0,
             "pendentes_snapshot": 0, "mais_antiga_min_snapshot": 0.0,
             "tempos": {"amazon": [_Cron(36), _Cron(38)]}}
    lojas._imprimir_ritmo(ritmo)
    assert capsys.readouterr().out.rstrip("\n") == (
        "[ritmo] 17:00-17:59: processadas 2 (ok 2, erro 0, duplicadas 0), retidas 0, "
        "pendentes 0, mais antiga 0 min, media por loja: amazon 37s.")


def test_lote_nao_soma_tempo_de_loja_nao_implementada_no_ritmo(lote_real):
    ritmo = {"tempos": {}}
    rows = [_linha(47869, 5), _linha(50000, 5)]
    lote_real._processar_lote(_Pagina(), rows, _DbFalso(), True, "/img", set(), _PausaFalsa(),
                              None, _ritmo=ritmo)
    assert "magazineluiza" not in ritmo["tempos"]
    assert len(ritmo["tempos"]["amazon"]) == 1


def test_lote_lista_entra_e_sai_conforme_o_resultado(lote_real):
    nao_impl = {50000}
    rows = [_linha(47869, 5), _linha(50000, 5)]
    lote_real._processar_lote(_Pagina(), rows, _DbFalso(), True, "/img", set(), _PausaFalsa(),
                              None, nao_impl=nao_impl)
    assert nao_impl == {47869}  # 47869 entrou; 50000 (outro resultado) saiu


def test_lote_id_listado_com_sucesso_sai(lote_real, monkeypatch):
    monkeypatch.setattr(lote_real.registry, "get_store", lambda loja: Loja())
    nao_impl = {47869}
    lote_real._processar_lote(_Pagina(), [_linha(47869, 5)], _DbFalso(), True, "/img", set(),
                              _PausaFalsa(), None, nao_impl=nao_impl)
    assert nao_impl == set()


def test_lote_id_listado_pausado_sai(lote_real):
    nao_impl = {47869}
    pausa = _PausaFalsa(pausadas={"magazineluiza"})
    lote_real.registry.get_store = lambda loja: Loja()
    lote_real._processar_lote(_Pagina(), [_linha(47869, 5)], _DbFalso(), True, "/img", set(),
                              pausa, None, nao_impl=nao_impl)
    assert nao_impl == set()


def test_poda_id_ausente_da_primeira_leitura_sai(lote_real, monkeypatch):
    lote_real.nao_impl_gravada[:] = [47869, 40000]
    _monitor(lote_real, monkeypatch, [(AGORA, FILA)])
    assert lote_real.nao_impl_gravada == [47869]


def test_poda_nao_roda_com_limite(lote_real, monkeypatch):
    lote_real.nao_impl_gravada[:] = [47869, 40000]
    _monitor(lote_real, monkeypatch, [(AGORA, FILA)], limite=5)
    assert sorted(lote_real.nao_impl_gravada) == [40000, 47869]


def test_poda_so_na_primeira_leitura(lote_real, monkeypatch):
    """Id da lista que reaparece depois de uma leitura sem ele nao e podado de novo: a poda
    olha so a primeira leitura. Aqui 40000 sumiu na 1a e segue podado; 47869 fica."""
    lote_real.nao_impl_gravada[:] = [47869]
    passos = [(AGORA, [_linha(50000, 2)]), (AGORA + timedelta(minutes=3), FILA)]
    _monitor(lote_real, monkeypatch, passos)
    assert 47869 in lote_real.nao_impl_gravada  # reaprendida na 2a leitura, nao perdida


# ---- persistencia real (estado.py) ----

def _config(tmp_path, modo=None):
    caminho = tmp_path / "config.json"
    caminho.write_text(json.dumps({"db": {"senha": "s"}, "controle": {"ultimo_id_processado": 1}}),
                       encoding="utf-8")
    if modo is not None:
        os.chmod(caminho, modo)
    return str(caminho)


def test_estado_ordena_sem_repetir_e_preserva_o_resto(tmp_path):
    caminho = _config(tmp_path)
    estado.gravar_loja_nao_implementada([5, 3, 5], caminho)
    assert estado.ler_loja_nao_implementada(caminho) == [3, 5]
    cfg = json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))
    assert cfg["controle"] == {"ultimo_id_processado": 1, "loja_nao_implementada": [3, 5]}
    assert cfg["db"] == {"senha": "s"}


def test_estado_ausente_ou_invalido_le_vazio(tmp_path):
    caminho = _config(tmp_path)
    assert estado.ler_loja_nao_implementada(caminho) == []
    estado._gravar_controle("loja_nao_implementada", ["x"], caminho)
    assert estado.ler_loja_nao_implementada(caminho) == []


@so_posix
@pytest.mark.parametrize("original", [0o600, 0o640])
def test_estado_preserva_a_permissao(tmp_path, original):
    caminho = _config(tmp_path, original)
    estado.gravar_loja_nao_implementada([47869], caminho)
    assert stat.S_IMODE(os.stat(caminho).st_mode) == original


def test_poda_grava_na_hora_mesmo_com_primeira_leitura_vazia(lote_real, monkeypatch):
    lote_real.nao_impl_gravada[:] = [40000]
    _monitor(lote_real, monkeypatch, [(AGORA, [])])
    assert lote_real.nao_impl_gravada == []
