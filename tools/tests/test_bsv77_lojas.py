"""BSV-77: retida pela pausa do tunel (promos.link) ha mais de N h e descartada sozinha.

Laco real do --monitorar com _processar_lote e PausaLojas reais; banco, `curl`, porta do proxy, relogio e
DT_CAPTACAO falsos. Links redigidos (regra 11).
"""
import argparse
from datetime import datetime, timedelta

import pytest
from test_redirecionamento_lote import Db, Pagina, amb, amz, curto  # noqa: F401

T = datetime(2026, 12, 14, 8, 0)          # pausa do promos.link abre aqui
S = T + timedelta(minutes=3)              # varredura seguinte, pausa em vigor
MIN = timedelta(minutes=1)


def hs(n):
    return timedelta(hours=n)


def linha(i, url, dt, tipo="GRUPO"):
    return {"ID_OFERTA": i, "url": url, "numero_da_captura": str(i), "DS_ORIGEM": "g",
            "DS_TIPO_ORIGEM": tipo, "DT_CAPTACAO": dt}


def texto_descarte(descartadas, seguem, n=24, chave="promos.link"):
    return (f"[descarte] {chave}: {descartadas} linha(s) retida(s) ha mais de {n} h descartada(s) "
            f"(ST_CAPTURA=9, DS_CAPTURA=descartada_tunel_{n}h); {seguem} seguem retidas.\n")


class DbFila(Db):
    """Db falso que tambem e a fila: linha marcada ('9') ou capturada ('1') sai das pendentes."""

    def __init__(self):
        super().__init__()
        self.falhar = {}

    def marcar_erro(self, id_oferta, status, url_final, ativo=False):
        if id_oferta in self.falhar:
            return False, self.falhar[id_oferta]
        return super().marcar_erro(id_oferta, status, url_final, ativo)

    def descartadas(self):
        return [(i, s) for i, s in self.erros if s.startswith("descartada_tunel_")]

    def pendentes(self, linhas):
        fora = {i for i, _ in self.erros} | set(self.capturas)
        return [dict(r) for r in linhas if r["ID_OFERTA"] not in fora]


@pytest.fixture
def mon(amb, lojas, monkeypatch):  # noqa: F811
    class Avisador:
        def __init__(self, cfg): pass
        def avisar(self, texto): pass

    class Rel(datetime):
        @classmethod
        def now(cls, tz=None):
            return amb.rel.t

    monkeypatch.setattr(lojas, "datetime", Rel)
    monkeypatch.setattr(lojas, "_pausa_padrao", lambda: amb.pausa)
    for nome in ("_gravar_csv", "_resumo_oracle", "_varrer_validade", "_recuperar_publicacoes"):
        monkeypatch.setattr(lojas, nome, lambda *a, **k: None)
    monkeypatch.setattr(lojas, "_esperar", lambda s: None)
    monkeypatch.setattr(lojas.alerta, "Avisador", Avisador)
    monkeypatch.setattr(lojas.estado, "ler_atraso_alerta_min", lambda *a, **k: 10_000.0)
    monkeypatch.setattr(lojas.estado, "ler_atraso_lembrete_min", lambda *a, **k: 10_000.0)

    def fechada(endereco, timeout=None, *a, **k):
        raise ConnectionRefusedError(111, "Connection refused")
    monkeypatch.setattr(lojas.redirecionamento.socket, "create_connection", fechada)
    db = DbFila()

    def rodar(passos):
        """passos = [(instante, [linhas], antes=None)]: uma varredura por passo; a fila e as linhas ainda
        pendentes. `antes()` roda no instante do passo, antes da leitura."""
        fila = list(passos)

        def ler(*a, **k):
            if not fila:
                raise KeyboardInterrupt
            amb.rel.t, linhas, *antes = fila.pop(0)
            for fn in antes:
                fn()
            return db.pendentes(linhas)
        monkeypatch.setattr(lojas, "_ler_pendentes_resiliente", ler)
        lojas._monitorar(None, Pagina(amb.destinos), db, argparse.Namespace(desde=None, limite=0),
                         [], "img", 3, None)
        return db

    return argparse.Namespace(rodar=rodar, db=db)


def pausar(amb, quando=T, ids=(1, 2, 3)):  # noqa: F811
    """Tres falhas seguidas do redirect (tunel fora, proxy_indisponivel) pausam promos.link em `quando`."""
    amb.rel.t = quando
    amb.curl.padrao = (7, "000 ")
    amb.rodar([(i, curto(i)) for i in ids])
    assert amb.pausa.em_pausa("promos.link") and len(amb.enviados) == 1


def voltou(amb):  # noqa: F811
    return [m for m in amb.enviados if "voltou" in m]


def lembretes(amb):  # noqa: F811
    return [m for m in amb.enviados if "continua em pausa" in m]


# --- o caso de 14/12 -------------------------------------------------------------------------------

def test_caso_1412_so_as_tres_de_25h_sao_descartadas(amb, lojas, mon, capsys):  # noqa: F811
    pausar(amb)
    lojas.nao_impl_gravada[:] = [17]
    fila = ([linha(i, curto(i), S - hs(25)) for i in (11, 12, 13)]
            + [linha(i, curto(i), S - hs(23)) for i in (14, 15)]
            + [linha(16, curto(16), S - hs(30), tipo="MANUAL"), linha(17, curto(17), S - hs(30))])
    capsys.readouterr()
    db = mon.rodar([(S, fila)])
    out = capsys.readouterr().out
    assert db.erros == [(i, "descartada_tunel_24h") for i in (11, 12, 13)]
    assert out.count("[descarte] ") == 1
    assert texto_descarte(3, 4) in out
    assert db.capturas == [] and len(amb.curl.comandos) == 3     # nada processado: a pausa segue
    db = mon.rodar([(S + 3 * MIN, fila)])
    assert "[descarte]" not in capsys.readouterr().out
    assert len(db.erros) == 3


# --- fronteira ---------------------------------------------------------------------------------------

def test_fronteira_exatamente_n_horas_nao_descarta(amb, mon, capsys):  # noqa: F811
    pausar(amb)
    db = mon.rodar([(S, [linha(11, curto(11), S - hs(24)), linha(12, curto(12), S - hs(24) - MIN)])])
    assert db.descartadas() == [(12, "descartada_tunel_24h")]
    assert texto_descarte(1, 1) in capsys.readouterr().out


# --- mesma idade, sem pausa do tunel ----------------------------------------------------------------

def test_tunel_no_ar_sem_pausa_linha_de_25h_e_processada(amb, mon):  # noqa: F811
    amb.curl.padrao = (0, f"302 {amz(11)}")
    db = mon.rodar([(S, [linha(11, curto(11), S - hs(25))])])
    assert db.erros == [] and db.capturas == [11]


def test_amazon_direta_de_25h_com_pausa_do_promos_link_nao_e_descartada(amb, mon, capsys):  # noqa: F811
    pausar(amb)
    db = mon.rodar([(S, [linha(11, amz(11), S - hs(25)), linha(12, curto(12), S - hs(25))])])
    assert db.descartadas() == [(12, "descartada_tunel_24h")]
    assert db.capturas == [11]
    assert texto_descarte(1, 0) in capsys.readouterr().out


# --- pausa de outro motivo ---------------------------------------------------------------------------

def test_pausa_afiliado_nao_descarta(amb, lojas, mon, capsys):  # noqa: F811
    amb.rel.t = T
    for _ in range(3):
        amb.pausa.registrar_bloqueio("amazon", lojas.bloqueio.AFILIADO, None)
    assert amb.pausa.em_pausa("amazon")
    db = mon.rodar([(S, [linha(11, amz(11), S - hs(25)), linha(12, amz(12), S - hs(30))])])
    assert db.erros == [] and db.capturas == []
    assert "[descarte]" not in capsys.readouterr().out


def test_pausa_cloudflare_nao_descarta(amb, lojas, mon, capsys):  # noqa: F811
    desc = "https://achadinhos.exemplo.com.br/oferta/{}"
    amb.rel.t = T
    for _ in range(3):
        amb.pausa.registrar_bloqueio("achadinhos.exemplo.com.br", lojas.bloqueio.CLOUDFLARE, None)
    assert amb.pausa.em_pausa("achadinhos.exemplo.com.br")
    db = mon.rodar([(S, [linha(11, desc.format(11), S - hs(25))])])
    assert db.erros == [] and db.capturas == []
    assert "[descarte]" not in capsys.readouterr().out


# --- chave pela URL de origem, nao pelo cache id -> loja ---------------------------------------------

def test_linha_resolvida_no_cache_como_amazon_e_descartada_pela_chave_da_url(amb, lojas, mon):  # noqa: F811
    amb.rel.t = T
    for _ in range(3):
        amb.pausa.registrar_bloqueio("amazon", lojas.bloqueio.PAGINA, None)
    amb.curl.padrao = (0, f"302 {amz(11)}")
    velha = linha(11, curto(11), T - hs(24) + 2 * MIN)       # 24 h - 2 min na primeira varredura
    registro = {}

    def pausa_do_tunel():
        registro["cache_antes"] = mon.db.erros == [] and mon.db.capturas == [] and len(amb.curl.comandos) == 1
        for _ in range(3):
            amb.pausa.registrar_bloqueio("promos.link", lojas.bloqueio.REDIRECIONAMENTO, None)
    # Mesma execucao do monitor: o cache id -> amazon da 1a varredura vale na do descarte.
    db = mon.rodar([(T + MIN, [velha]),                         # resolve -> amazon (em pausa): retida
                    (T + 5 * MIN, [velha], pausa_do_tunel)])    # 24 h + 3 min, pausa do tunel aberta
    assert registro["cache_antes"]
    assert db.descartadas() == [(11, "descartada_tunel_24h")]
    assert len(amb.curl.comandos) == 1 and db.capturas == []


# --- pausa vencida com sonda que falhou --------------------------------------------------------------

def test_pausa_vencida_ocorrencia_aberta_descarta(amb, mon, capsys):  # noqa: F811
    pausar(amb)
    agora = T + 61 * MIN
    amb.rel.t = agora
    assert not amb.pausa.em_pausa("promos.link") and amb.pausa.ocorrencia_aberta("promos.link")
    db = mon.rodar([(agora, [linha(11, curto(11), agora - hs(25)), linha(12, curto(12), agora - hs(2))])])
    assert db.descartadas() == [(11, "descartada_tunel_24h")]
    out = capsys.readouterr().out
    assert texto_descarte(1, 1) in out
    # A 12 foi a sonda (tunel ainda fora) e pausou de novo.
    assert "[bloqueio] promos.link: ainda bloqueada (redirecionamento); nova pausa de 60 min.\n" in out
    assert amb.pausa.em_pausa("promos.link")


# --- config --------------------------------------------------------------------------------------------

def test_zero_desliga(amb, mon, capsys):  # noqa: F811
    amb.cfg["redirecionamento"]["descartar_retidas_horas"] = 0
    pausar(amb)
    db = mon.rodar([(S, [linha(11, curto(11), S - hs(300))])])
    assert db.erros == []
    assert "[descarte]" not in capsys.readouterr().out


def test_seis_horas(amb, mon, capsys):  # noqa: F811
    amb.cfg["redirecionamento"]["descartar_retidas_horas"] = 6
    pausar(amb)
    db = mon.rodar([(S, [linha(11, curto(11), S - hs(6) - MIN), linha(12, curto(12), S - hs(6)),
                         linha(13, curto(13), S - hs(5))])])
    assert db.erros == [(11, "descartada_tunel_6h")]
    assert texto_descarte(1, 2, n=6) in capsys.readouterr().out


@pytest.mark.parametrize("valor, repr_", [(-1, "-1"), ("x", "'x'")])
def test_invalido_vira_24_com_warn(amb, mon, capsys, valor, repr_):  # noqa: F811
    amb.cfg["redirecionamento"]["descartar_retidas_horas"] = valor
    pausar(amb)
    capsys.readouterr()
    db = mon.rodar([(S, [linha(11, curto(11), S - hs(25)), linha(12, curto(12), S - hs(23))])])
    assert db.erros == [(11, "descartada_tunel_24h")]
    out = capsys.readouterr().out
    assert (f"[WARN] redirecionamento.descartar_retidas_horas invalido ({repr_}); usando 24 h.\n") in out
    assert texto_descarte(1, 1) in out


def test_valor_relido_a_cada_varredura(amb, mon, capsys):  # noqa: F811
    """O dono baixa o valor sem reiniciar o robo: a varredura seguinte ja usa o novo."""
    pausar(amb)
    fila = [linha(11, curto(11), S - hs(7))]

    def baixar():
        amb.cfg["redirecionamento"]["descartar_retidas_horas"] = 6
    db = mon.rodar([(S, fila), (S + 3 * MIN, fila, baixar)])
    assert db.erros == [(11, "descartada_tunel_6h")]
    assert texto_descarte(1, 0, n=6) in capsys.readouterr().out


def test_dt_captacao_nula_nao_e_descartada(amb, mon, capsys):  # noqa: F811
    pausar(amb)
    db = mon.rodar([(S, [linha(11, curto(11), None), linha(12, curto(12), S - hs(25))])])
    assert db.erros == [(12, "descartada_tunel_24h")]
    assert texto_descarte(1, 1) in capsys.readouterr().out


def test_ler_descartar_horas_unidade(lojas):
    ler = lojas.redirecionamento.ler_descartar_horas
    assert ler({}) == (24, None)
    assert ler({"redirecionamento": {"dominios": ["promos.link"]}}) == (24, None)
    assert ler({"redirecionamento": {"descartar_retidas_horas": 0}}) == (0, None)
    assert ler({"redirecionamento": {"descartar_retidas_horas": 6}}) == (6, None)
    for ruim in (-1, "x", "6", True, None, float("nan")):
        horas, aviso = ler({"redirecionamento": {"descartar_retidas_horas": ruim}})
        assert horas == 24 and aviso.startswith("[WARN] redirecionamento.descartar_retidas_horas invalido")


# --- falha ao gravar -----------------------------------------------------------------------------------

def test_falha_ao_gravar_uma_linha_warn_e_volta_na_seguinte(amb, mon, capsys):  # noqa: F811
    pausar(amb)
    mon.db.falhar[12] = "ORA-03113 REDACTED"
    fila = [linha(i, curto(i), S - hs(25)) for i in (11, 12, 13)]
    db = mon.rodar([(S, fila)])
    out = capsys.readouterr().out
    assert db.descartadas() == [(11, "descartada_tunel_24h"), (13, "descartada_tunel_24h")]
    assert ("[WARN] [descarte] linha 12: falha ao gravar ST_CAPTURA=9 (ORA-03113 REDACTED); "
            "segue retida.\n") in out
    assert texto_descarte(2, 1) in out
    db.falhar.clear()
    db = mon.rodar([(S + 3 * MIN, fila)])
    assert db.descartadas()[-1] == (12, "descartada_tunel_24h")
    assert texto_descarte(1, 0) in capsys.readouterr().out


# --- voltou e lembrete ---------------------------------------------------------------------------------

def _tres_descartadas_e_duas_retidas(amb, mon):  # noqa: F811
    """Pausa com 1, 2, 3 retidas; na varredura elas tem 25 h (descartadas) e 4, 5 tem 2 h."""
    pausar(amb)
    fila = [linha(i, curto(i), S - hs(25)) for i in (1, 2, 3)] + [linha(i, curto(i), S - hs(2)) for i in (4, 5)]
    mon.rodar([(S, fila)])
    return fila


def test_voltou_com_tres_descartadas(amb, mon):  # noqa: F811
    fila = _tres_descartadas_e_duas_retidas(amb, mon)
    assert len(mon.db.descartadas()) == 3
    amb.curl.padrao = (0, f"302 {amz(4)}")
    mon.rodar([(T + 61 * MIN, fila)])
    assert voltou(amb) == [
        ("Robo das lojas: promos.link voltou (ficou em pausa ~61 min, 2 linha(s) retida(s) voltam a ser "
        "processadas). 3 descartada(s) por ter(em) mais de 24 h.")]


def test_voltou_sem_descarte_igual_ao_de_hoje(amb, mon):  # noqa: F811
    pausar(amb)
    fila = [linha(i, curto(i), S - hs(2)) for i in (1, 2, 3, 4, 5)]
    mon.rodar([(S, fila)])
    amb.curl.padrao = (0, f"302 {amz(4)}")
    mon.rodar([(T + 61 * MIN, fila)])
    assert voltou(amb) == [
        ("Robo das lojas: promos.link voltou (ficou em pausa ~61 min, 5 linha(s) retida(s) voltam a ser "
        "processadas).")]


def test_lembrete_com_tres_descartadas(amb, mon):  # noqa: F811
    fila = _tres_descartadas_e_duas_retidas(amb, mon)
    mon.rodar([(T + hs(6), fila)])
    assert lembretes(amb) == [
        ("Robo das lojas: promos.link continua em pausa ha 6 h (túnel residencial fora?, 2 linha(s) "
        "retida(s)). Conferir o tunel_residencial.ps1 no PC. 3 descartada(s) por ter(em) mais de 24 h.")]


def test_lembrete_sem_descarte_igual_ao_de_hoje(amb, mon):  # noqa: F811
    pausar(amb)
    fila = [linha(i, curto(i), S - hs(2)) for i in (1, 2, 3, 4, 5)]
    mon.rodar([(S, fila), (T + hs(6), fila)])
    assert lembretes(amb) == [
        ("Robo das lojas: promos.link continua em pausa ha 6 h (túnel residencial fora?, 5 linha(s) "
        "retida(s)). Conferir o tunel_residencial.ps1 no PC.")]


# --- nada de URL nem proxy na linha do log ---------------------------------------------------------

def test_linha_do_descarte_sem_url_nem_proxy(amb, mon, capsys):  # noqa: F811
    pausar(amb)
    capsys.readouterr()
    mon.rodar([(S, [linha(11, curto(11), S - hs(25))])])
    linhas = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("[descarte]")]
    assert len(linhas) == 1
    assert "REDACTED" not in linhas[0] and "127.0.0.1" not in linhas[0] and "1080" not in linhas[0]
