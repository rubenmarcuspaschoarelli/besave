"""BSV-74, emenda de 10/12: ocorrencia de pausa aberta fica fora da medida do atraso e o ritmo do
aviso e dos ultimos 60 min. O laco do monitor roda com fakes e relogio simulado."""
from datetime import datetime, timedelta

import pytest
from conftest import Loja
from core import bloqueio, duplicidade
from test_bsv74_lojas import _monitor

URL_PL = "https://promos.link/abc"
URL_AMZ = "https://amazon.com.br/p/1"


def _t(h, m, s=0):
    return datetime(2026, 12, 10, h, m, s)


def _row(id_oferta, t, minutos_atras, url=URL_PL):
    return {"ID_OFERTA": id_oferta, "numero_da_captura": str(id_oferta), "DS_ORIGEM": "g", "url": url,
            "DT_CAPTACAO": t - timedelta(minutes=minutos_atras)}


@pytest.fixture
def ambiente(lojas, monkeypatch):
    """PausaLojas real com o relogio simulado; promos.link e um dominio de redirect (sem loja)."""
    relogio = [_t(8, 3)]
    avisos_pausa = []
    pausa = bloqueio.PausaLojas(None, avisar=avisos_pausa.append, agora=lambda: relogio[0])
    monkeypatch.setattr(lojas, "_chave_pausa", lambda url, redir: "promos.link" if "promos.link" in url
                        else "amazon")
    monkeypatch.setattr(lojas, "_redir_padrao", lambda: None)
    monkeypatch.setattr(lojas.registry, "resolver_loja", lambda url: "amazon" if "amazon" in url else None)
    monkeypatch.setattr(lojas.registry, "get_store", lambda loja: Loja())

    class Amb:
        pass
    a = Amb()
    a.lojas, a.relogio, a.pausa, a.avisos_pausa = lojas, relogio, pausa, avisos_pausa
    a.tunel_ok = False
    a.sondas = 0

    def abrir_pausa(id_oferta=1):
        for _ in range(bloqueio.SEGUIDOS):
            pausa.registrar_bloqueio("promos.link", bloqueio.REDIRECIONAMENTO, id_oferta)
    a.abrir_pausa = abrir_pausa

    def lote(page, rows, db, atualiza, img, adiados=None, pausa_=None, redir=None, cache_lojas=None,
             _ritmo=None, nao_impl=None, sem_foto=None):
        """Mesmo contrato de _redirecionar: em pausa retem; vencida, a 1a linha e a sonda."""
        for r in rows:
            if "promos.link" in r["url"]:
                if pausa.em_pausa("promos.link"):
                    pausa.reter("promos.link", r["ID_OFERTA"])
                    continue
                a.sondas += 1
                if not a.tunel_ok:
                    pausa.registrar_bloqueio("promos.link", bloqueio.REDIRECIONAMENTO, r["ID_OFERTA"])
                    continue
                pausa.registrar_sucesso("promos.link")
                _ritmo["gravadas"] += 1
                lojas._marcar_processada(_ritmo)
                return [], 1, 0   # so a sonda neste lote; o resto volta na proxima leitura
            else:
                _ritmo["gravadas"] += 1
                lojas._marcar_processada(_ritmo)
        return [], 0, 0
    a.lote = lote
    a.monitorar = lambda passos, **k: _monitor(lojas, monkeypatch, passos, pausa=pausa, lote=lote,
                                                relogio=relogio, pausa_real=True, **k)
    return a


def test_caso_de_10_12_pausa_vencida_sem_par_falso_e_aviso_verdadeiro(ambiente):
    """42 linhas promos.link de 3 h; pausa vence as 09:02 e a sonda falha; 3 h simuladas."""
    amb = ambiente
    amb.abrir_pausa()                       # 08:03 -> ate 09:03 (nova pausa a cada sonda falha)
    passos = []
    t = _t(8, 3)
    while t < _t(11, 3):
        t += timedelta(minutes=3)
        fila = [_row(100 + i, t, 200) for i in range(42)]
        if t == _t(10, 0):                  # uma linha de outra loja com 61 min no meio
            fila.append(_row(900, t, 61, URL_AMZ))
        passos.append((t, fila))
    avisos, _ = amb.monitorar(passos)
    assert avisos == [
        ("Robo das lojas: fila atrasada: 1 pendente(s), a mais antiga ha 1 h 01 min. "
        "Ritmo da ultima hora: 0 processada(s). Retidas por pausa: 42."),
        "Robo das lojas: fila em dia (ficou atrasada ~3 min).",
    ]
    assert amb.sondas >= 2                  # a sonda continua como hoje


def test_pausa_vencida_sem_sucesso_nao_conta_como_fila_normal(ambiente):
    amb = ambiente
    amb.abrir_pausa()
    t = _t(9, 10)                           # pausa (ate 09:03) vencida: a sonda falha neste lote
    avisos, _ = amb.monitorar([(t, [_row(100 + i, t, 200) for i in range(3)])])
    assert avisos == []
    assert amb.sondas == 1


def test_sonda_com_sucesso_conta_no_ato_e_depois_fila_em_dia(ambiente):
    amb = ambiente
    amb.abrir_pausa()
    amb.tunel_ok = True
    t1, t2, t3 = _t(9, 10), _t(9, 13), _t(9, 16)
    fila = [_row(100 + i, t1, 180) for i in range(3)]
    passos = [(t1, fila), (t2, fila[1:]), (t3, [])]
    avisos, _ = amb.monitorar(passos)
    assert avisos == [
        ("Robo das lojas: fila atrasada: 2 pendente(s), a mais antiga ha 3 h 03 min. "
        "Ritmo da ultima hora: 1 processada(s). Retidas por pausa: 0."),
        "Robo das lojas: fila em dia (ficou atrasada ~3 min).",
    ]


def _fila_velha_amazon(t, id_oferta=900):
    return [_row(id_oferta, t, 61, URL_AMZ)]


def test_ritmo_na_virada_da_hora_conta_24_processadas(ambiente):
    amb = ambiente
    lote_24 = [_row(100 + i, _t(8, 30), 5, URL_AMZ) for i in range(24)]
    passos = [(_t(8, 30), lote_24), (_t(8, 59, 40), _fila_velha_amazon(_t(8, 59, 40)))]
    avisos, _ = amb.monitorar(passos)
    assert avisos[0].endswith("Ritmo da ultima hora: 24 processada(s). Retidas por pausa: 0.")


def test_ritmo_apos_a_virada_nao_zera(ambiente):
    amb = ambiente
    lote_24 = [_row(100 + i, _t(8, 30), 5, URL_AMZ) for i in range(24)]
    passos = [(_t(8, 30), lote_24), (_t(9, 0, 10), _fila_velha_amazon(_t(9, 0, 10)))]
    avisos, _ = amb.monitorar(passos)
    assert avisos == [
        ("Robo das lojas: fila atrasada: 1 pendente(s), a mais antiga ha 1 h 01 min. "
         "Ritmo da ultima hora: 24 processada(s). Retidas por pausa: 0.")]


def test_ritmo_60_min_corridos_15(ambiente):
    amb = ambiente
    dez = [_row(100 + i, _t(8, 45), 5, URL_AMZ) for i in range(10)]
    cinco = [_row(200 + i, _t(9, 10), 5, URL_AMZ) for i in range(5)]
    velha = _fila_velha_amazon(_t(9, 30))
    # 09:05 sem trabalho: a virada da hora e vista antes do lote das 09:10
    avisos, _ = amb.monitorar([(_t(8, 45), dez), (_t(9, 5), []), (_t(9, 10), cinco), (_t(9, 30), velha)])
    assert avisos == [
        ("Robo das lojas: fila atrasada: 1 pendente(s), a mais antiga ha 1 h 01 min. "
         "Ritmo da ultima hora: 15 processada(s). Retidas por pausa: 0.")]


def test_ritmo_60_min_descarta_as_de_mais_de_uma_hora(ambiente):
    amb = ambiente
    dez = [_row(100 + i, _t(8, 0), 5, URL_AMZ) for i in range(10)]
    avisos, _ = amb.monitorar([(_t(8, 0), dez), (_t(9, 30), _fila_velha_amazon(_t(9, 30)))])
    assert avisos[0].endswith("Ritmo da ultima hora: 0 processada(s). Retidas por pausa: 0.")


def test_ritmo_conta_duplicadas_com_o_lote_real(lojas, monkeypatch):
    """ok + erro + duplicadas, como o `processadas` do [ritmo]; lote real, banco falso."""
    from test_bsv73_lojas import _DbFalso, _Pagina, _PausaFalsa
    monkeypatch.setattr(lojas.registry, "resolver_loja", lambda url: "amazon")
    monkeypatch.setattr(lojas.registry, "get_store", lambda loja: Loja())
    monkeypatch.setattr(lojas.produtos, "cadastrar_produto", lambda db, i, linha: (7, None, None))
    monkeypatch.setattr(lojas.imagens_produto, "publicar_imagens_produto", lambda *a: 0)
    monkeypatch.setattr(lojas.afiliados, "garantir_carregado", lambda db: True)
    monkeypatch.setattr(lojas.afiliados, "loja_ativa", lambda loja: True)
    monkeypatch.setattr(lojas.ofertas, "publicar_oferta",
                        lambda *a: (False, duplicidade.PREFIXO + " repostagem"))

    class Db(_DbFalso):
        def buscar_para_produto(self, i):
            return {"x": 1}

        def buscar_para_oferta(self, i):
            return {"x": 1}

    class Rel(datetime):
        @classmethod
        def now(cls, tz=None):
            return _t(9, 0)

    monkeypatch.setattr(lojas, "datetime", Rel)
    ritmo = {"tempos": {}, "gravadas": 0, "duplicadas": 0, "erro": 0, "marcas": []}
    rows = [_row(1, _t(9, 0), 1, URL_AMZ), _row(2, _t(9, 0), 1, URL_AMZ)]
    lojas._processar_lote(_Pagina(), rows, Db(), True, "/img", set(), _PausaFalsa(), None, _ritmo=ritmo)
    assert ritmo["duplicadas"] == 2
    assert lojas._processadas_60min(ritmo["marcas"], _t(9, 30)) == 2


def test_retidas_por_pausa_conta_a_ocorrencia_aberta_no_resumo(ambiente, capsys):
    amb = ambiente
    amb.abrir_pausa()
    t = _t(9, 10)
    amb.monitorar([(t, [_row(100 + i, t, 200) for i in range(3)])])
    assert "[monitor] 3 linha(s) retida(s) de loja em pausa (promos.link: 3).\n" in capsys.readouterr().out


def test_ritmo_60_min_fronteira_inclusiva(ambiente):
    amb = ambiente
    tres = [_row(100 + i, _t(8, 30), 5, URL_AMZ) for i in range(3)]
    avisos, _ = amb.monitorar([(_t(8, 30), tres), (_t(9, 30), _fila_velha_amazon(_t(9, 30)))])
    assert avisos[0].endswith("Ritmo da ultima hora: 3 processada(s). Retidas por pausa: 0.")


def test_ritmo_conta_erro(lojas, monkeypatch):
    from test_bsv73_lojas import _DbFalso, _Pagina, _PausaFalsa
    monkeypatch.setattr(lojas.registry, "resolver_loja", lambda url: "amazon")
    monkeypatch.setattr(lojas.registry, "get_store", lambda loja: Loja())

    class Rel(datetime):
        @classmethod
        def now(cls, tz=None):
            return _t(9, 0)

    monkeypatch.setattr(lojas, "datetime", Rel)
    ritmo = {"tempos": {}, "gravadas": 0, "duplicadas": 0, "erro": 0, "marcas": []}
    lojas._processar_lote(None, [_row(1, _t(9, 0), 1, URL_AMZ)], _DbFalso(), True, "/img", set(),
                          _PausaFalsa(), None, _ritmo=ritmo)          # sem pagina: erro
    lojas._processar_lote(_Pagina(), [_row(2, _t(9, 0), 1, URL_AMZ)], _DbFalso(), True, "/img", set(),
                          _PausaFalsa(), None, _ritmo=ritmo)          # ok
    assert (ritmo["erro"], ritmo["gravadas"]) == (1, 1)
    assert lojas._processadas_60min(ritmo["marcas"], _t(9, 30)) == 2


def test_retidas_do_aviso_somam_em_pausa_e_vencida(ambiente):
    """_sem_lojas_em_pausa real: 4 em pausa (promos.link) + 1 amazon antiga -> Retidas por pausa: 4."""
    amb = ambiente
    amb.abrir_pausa()
    t = _t(8, 30)                                   # pausa ate 09:03: em pausa
    fila = [_row(100 + i, t, 200) for i in range(4)] + _fila_velha_amazon(t)
    avisos, _ = amb.monitorar([(t, fila)])
    assert avisos == [
        ("Robo das lojas: fila atrasada: 1 pendente(s), a mais antiga ha 1 h 01 min. "
         "Ritmo da ultima hora: 0 processada(s). Retidas por pausa: 4.")]


def test_loja_da_linha_usa_o_cache_antes_da_url(ambiente):
    amb = ambiente
    for _ in range(bloqueio.SEGUIDOS):
        amb.pausa.registrar_bloqueio("amazon", bloqueio.REDIRECIONAMENTO, 1)
    rows = [_row(1, _t(9, 0), 200)]
    contam, abertas = amb.lojas._sem_ocorrencia_de_pausa(rows, amb.pausa, None, {1: "amazon"})
    assert contam == [] and abertas == {"amazon": 1}
    contam, abertas = amb.lojas._sem_ocorrencia_de_pausa(rows, amb.pausa, None, {})
    assert contam == rows and abertas == {}         # sem cache: chave da URL (promos.link), livre
