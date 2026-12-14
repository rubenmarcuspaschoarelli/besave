"""BSV-75: pausa do redirect (promos.link) termina quando a porta do proxy vira de fechada para aberta.

Laco real do --monitorar com _processar_lote e PausaLojas reais; `curl`, conexao TCP e relogio falsos.
Links redigidos (regra 11).
"""
import argparse
import subprocess
from datetime import datetime

import pytest
from test_redirecionamento_lote import PROXY, Db, Pagina, amb, amz, curto  # noqa: F401

LINHA_VIRADA = ("[bloqueio] promos.link: tunel de volta (proxy aceita conexao); "
                "pausa encerrada antes do prazo.\n")
DIA = datetime(2026, 12, 11)


def h(hora, minuto):
    return DIA.replace(hour=hora, minute=minuto)


class Porta:
    """create_connection falso: `aberta(agora)` decide; guarda (endereco, timeout) de cada tentativa."""

    def __init__(self, rel, aberta):
        self.rel = rel
        self.aberta = aberta
        self.tentativas = []

    def __call__(self, endereco, timeout=None, *a, **k):
        self.tentativas.append((endereco, timeout))
        if not self.aberta(self.rel.t):
            raise ConnectionRefusedError(111, "Connection refused")
        return self

    def close(self):
        pass


@pytest.fixture
def mon(amb, lojas, monkeypatch):  # noqa: F811
    avisos_atraso = []

    class Avisador:
        def __init__(self, cfg): pass
        def avisar(self, texto): avisos_atraso.append(texto)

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

    def porta(aberta):
        p = Porta(amb.rel, aberta)
        monkeypatch.setattr(lojas.redirecionamento.socket, "create_connection", p)
        return p

    def rodar(passos, db=None):
        """passos = [(instante, [(id, url)])]: uma varredura por passo, com o relogio no instante."""
        fila = list(passos)
        db = db or Db()
        pagina = Pagina(amb.destinos)

        def ler(*a, **k):
            if not fila:
                raise KeyboardInterrupt
            amb.rel.t, linhas = fila.pop(0)
            return [{"ID_OFERTA": i, "url": u, "numero_da_captura": str(i), "DS_ORIGEM": "g",
                     "DT_CAPTACAO": amb.rel.t} for i, u in linhas]
        monkeypatch.setattr(lojas, "_ler_pendentes_resiliente", ler)
        lojas._monitorar(None, pagina, db, argparse.Namespace(desde=None, limite=0), [], "img", 3, None)
        return db, pagina

    def tunel(aberto):
        """Tunel que cai e volta: a porta e o curl pelo proxy seguem `aberto(agora)`."""
        p = porta(aberto)
        curl = amb.curl

        def run(cmd, **k):
            curl.padrao = (0, f"302 {amz(4)}") if aberto(amb.rel.t) else (7, "000 ")
            return curl(cmd, **k)
        monkeypatch.setattr(subprocess, "run", run)
        return p

    return argparse.Namespace(porta=porta, rodar=rodar, tunel=tunel)


def pausar(amb, quando, curl=(7, "000 ")):  # noqa: F811
    """Tres falhas seguidas do redirect pausam promos.link no instante `quando`."""
    amb.rel.t = quando
    amb.curl.padrao = curl
    amb.rodar([(1, curto(1)), (2, curto(2)), (3, curto(3))])
    assert amb.pausa.em_pausa("promos.link") and len(amb.enviados) == 1


def voltou(amb):  # noqa: F811
    return [m for m in amb.enviados if "voltou" in m]


# --- o caso de 11/12 -------------------------------------------------------------------------------

def test_caso_1112_tunel_volta_as_0922_e_a_pausa_acaba_na_varredura_seguinte(amb, mon, capsys):  # noqa: F811
    """Pausa as 06:03; cada pausa vencida com o tunel fora faz a sonda falhar e pausa de novo (a ultima
    iria ate 10:07). O tunel volta as 09:22: a varredura das 09:24 encerra a pausa e a 4 sai."""
    pausar(amb, h(6, 3))
    porta = mon.tunel(lambda t: t >= h(9, 22))
    capsys.readouterr()
    fila = [(4, curto(4))]
    passos = [h(6, 6), h(7, 5), h(8, 6), h(9, 7), h(9, 21), h(9, 24)]
    db, pagina = mon.rodar([(t, fila) for t in passos])
    out = capsys.readouterr().out
    # 07:05, 08:06 e 09:07: sondas de sempre que falharam (tunel fora); 09:24: a sonda antecipada.
    assert len(amb.curl.comandos) == 7
    ainda = "[bloqueio] promos.link: ainda bloqueada (redirecionamento); nova pausa de 60 min.\n"
    assert out.count(ainda) == 3
    assert out.count(LINHA_VIRADA) == 1
    assert out.index(LINHA_VIRADA) > out.rindex(ainda)
    # A linha da virada sai antes da sonda da 4 (o redirect pelo proxy), na varredura das 09:24.
    assert out.index(LINHA_VIRADA) < out.index("redirect (proxy) -> amazon")
    assert db.capturas == [4] and pagina.visitas == [amz(4)]
    assert voltou(amb) == [
        ("Robo das lojas: promos.link voltou (ficou em pausa ~201 min, "
         "4 linha(s) retida(s) voltam a ser processadas).")]
    assert not amb.pausa.ocorrencia_aberta("promos.link")
    assert len(porta.tentativas) == 6
    assert all(t == 2 for _, t in porta.tentativas)
    assert all(e == ("127.0.0.1", 1080) for e, _ in porta.tentativas)


def test_primeira_medida_aberta_so_registra(amb, mon, capsys):  # noqa: F811
    """A primeira medida da ocorrencia nao antecipa, mesmo aberta: a pausa dura pausa_minutos."""
    pausar(amb, h(6, 3))
    mon.porta(lambda t: True)
    amb.curl.padrao = (0, f"302 {amz(4)}")
    capsys.readouterr()
    fila = [(4, curto(4))]
    db, _ = mon.rodar([(h(6, 6), fila), (h(6, 30), fila), (h(7, 2), fila)])
    assert LINHA_VIRADA not in capsys.readouterr().out
    assert db.capturas == [] and voltou(amb) == [] and len(amb.curl.comandos) == 3
    db, _ = mon.rodar([(h(7, 4), fila)])            # 61 min: a pausa venceu pelo prazo
    assert db.capturas == [4] and len(voltou(amb)) == 1


# --- virada com sonda que falha --------------------------------------------------------------------

def test_virada_com_sonda_que_falha_pausa_de_novo_e_so_antecipa_em_nova_virada(amb, mon, capsys):  # noqa: F811
    pausar(amb, h(6, 3))
    estado = {"aberta": False}
    mon.porta(lambda t: estado["aberta"])
    fila = [(4, curto(4))]
    mon.rodar([(h(6, 6), fila)])                     # fechada
    estado["aberta"] = True
    capsys.readouterr()
    db, _ = mon.rodar([(h(6, 9), fila)])             # virada -> sonda falha (curl ainda 7)
    out = capsys.readouterr().out
    assert out.count(LINHA_VIRADA) == 1
    assert len(amb.curl.comandos) == 4 and db.capturas == []
    assert "[bloqueio] promos.link: ainda bloqueada (redirecionamento); nova pausa de 60 min.\n" in out
    assert amb.pausa.em_pausa("promos.link")
    # Porta segue aberta: nenhuma antecipacao nas varreduras seguintes.
    amb.curl.padrao = (0, f"302 {amz(4)}")
    db, _ = mon.rodar([(h(6, 12), fila), (h(6, 40), fila), (h(7, 0), fila)])
    assert LINHA_VIRADA not in capsys.readouterr().out
    assert len(amb.curl.comandos) == 4 and db.capturas == [] and voltou(amb) == []
    # Fecha e abre de novo: antecipa outra vez.
    estado["aberta"] = False
    mon.rodar([(h(7, 2), fila)])
    estado["aberta"] = True
    db, _ = mon.rodar([(h(7, 4), fila)])             # antes das 07:09 (fim da nova pausa)
    assert capsys.readouterr().out.count(LINHA_VIRADA) == 1
    assert db.capturas == [4] and len(voltou(amb)) == 1


# --- porta sempre aberta numa pausa de `bloqueado` -------------------------------------------------

def test_bloqueado_com_porta_sempre_aberta_nao_antecipa(amb, mon, capsys):  # noqa: F811
    pausar(amb, h(10, 0), curl=(0, "403 "))
    porta = mon.porta(lambda t: True)
    capsys.readouterr()
    fila = [(4, curto(4))]
    db, _ = mon.rodar([(h(10, 3), fila), (h(10, 30), fila), (h(10, 59), fila)])
    assert LINHA_VIRADA not in capsys.readouterr().out
    assert len(amb.curl.comandos) == 3 and db.capturas == [] and len(porta.tentativas) == 3
    amb.curl.padrao = (0, f"302 {amz(4)}")
    db, _ = mon.rodar([(h(11, 1), fila)])
    assert db.capturas == [4] and len(voltou(amb)) == 1


# --- estado por ocorrencia ------------------------------------------------------------------------

def test_pausa_nova_nao_herda_fechada_da_anterior(amb, mon, capsys):  # noqa: F811
    """Ocorrencia 1 mediu `fechada` e voltou pelo prazo; a 2 (bloqueado, porta aberta) nao antecipa."""
    pausar(amb, h(6, 3))
    estado = {"aberta": False}
    mon.porta(lambda t: estado["aberta"])
    fila = [(4, curto(4))]
    mon.rodar([(h(6, 6), fila)])                     # fechada
    amb.curl.padrao = (0, f"302 {amz(4)}")
    db, _ = mon.rodar([(h(7, 4), fila)])             # vence pelo prazo, sem medida aberta antes
    assert db.capturas == [4] and len(voltou(amb)) == 1
    estado["aberta"] = True
    amb.rel.t = h(7, 10)
    amb.curl.padrao = (0, "403 ")
    amb.rodar([(5, curto(5)), (6, curto(6)), (7, curto(7))])
    assert amb.pausa.em_pausa("promos.link")
    capsys.readouterr()
    db, _ = mon.rodar([(h(7, 13), [(8, curto(8))]), (h(7, 40), [(8, curto(8))])])
    assert LINHA_VIRADA not in capsys.readouterr().out
    assert db.capturas == [] and amb.pausa.em_pausa("promos.link")


# --- nenhuma conexao tentada -----------------------------------------------------------------------

@pytest.mark.parametrize("proxy", ["", "socks5h://127.0.0.1", "socks5h://127.0.0.1:porta"])
def test_sem_proxy_ou_sem_porta_nao_conecta_e_vale_o_prazo(amb, mon, capsys, proxy):  # noqa: F811
    pausar(amb, h(6, 3))
    amb.cfg["redirecionamento"]["proxy"] = proxy
    porta = mon.porta(lambda t: t >= h(6, 10))
    fila = [(4, curto(4))]
    db, _ = mon.rodar([(h(6, 6), fila), (h(6, 12), fila), (h(6, 40), fila)])
    assert porta.tentativas == [] and db.capturas == []
    assert LINHA_VIRADA not in capsys.readouterr().out


def test_pausa_de_outro_motivo_nao_conecta(amb, lojas, mon, capsys):  # noqa: F811
    """Amazon em pausa por PAGINA (captcha): sem pausa do redirect, nenhuma conexao."""
    porta = mon.porta(lambda t: t >= h(6, 10))
    amb.rel.t = h(6, 3)
    for _ in range(3):
        amb.pausa.registrar_bloqueio("amazon", lojas.bloqueio.PAGINA, None)
    assert amb.pausa.em_pausa("amazon")
    fila = [(4, amz(4))]
    db, _ = mon.rodar([(h(6, 6), fila), (h(6, 12), fila), (h(6, 40), fila)])
    assert porta.tentativas == [] and db.capturas == [] and amb.pausa.em_pausa("amazon")
    assert LINHA_VIRADA not in capsys.readouterr().out


def test_cloudflare_fora_da_lista_nao_conecta(amb, mon):  # noqa: F811
    """Pausa CLOUDFLARE (dominio fora da lista) tambem e de outro motivo."""
    desc = "https://achadinhos.exemplo.com.br/oferta/{}"
    html = "<html><head><title>Attention Required! | Cloudflare</title></head></html>"
    for i in (1, 2, 3):
        amb.destinos[desc.format(i)] = (desc.format(i), html)
    amb.rel.t = h(6, 3)
    amb.rodar([(i, desc.format(i)) for i in (1, 2, 3)])
    assert amb.pausa.em_pausa("achadinhos.exemplo.com.br")
    porta = mon.porta(lambda t: t >= h(6, 10))
    mon.rodar([(h(6, 6), [(4, desc.format(4))]), (h(6, 12), [(4, desc.format(4))])])
    assert porta.tentativas == []


# --- o proxy nunca vai para o log ------------------------------------------------------------------

def test_proxy_nunca_aparece_no_log(amb, mon, capsys):  # noqa: F811
    pausar(amb, h(6, 3))
    mon.porta(lambda t: t >= h(9, 22))
    amb.curl.padrao = (0, f"302 {amz(4)}")
    mon.rodar([(h(6, 6), [(4, curto(4))]), (h(9, 24), [(4, curto(4))])])
    saida = capsys.readouterr()
    texto = saida.out + saida.err + "\n".join(amb.enviados)
    assert LINHA_VIRADA in texto
    assert PROXY not in texto and "1080" not in texto and "127.0.0.1" not in texto


# --- unidade da sonda (stdlib, sem rede) -----------------------------------------------------------

def test_sondar_porta_timeout_e_resultado(lojas):
    r = lojas.redirecionamento
    cfg = r.ler_config({"redirecionamento": {"proxy": PROXY, "dominios": ["promos.link"]}})
    chamadas = []

    class Conexao:
        fechada = False

        def close(self):
            Conexao.fechada = True

    def ok(endereco, timeout=None):
        chamadas.append((endereco, timeout))
        return Conexao()

    def recusa(endereco, timeout=None):
        raise TimeoutError("timed out")

    assert r.sondar_porta(cfg, ok) == "aberta" and Conexao.fechada
    assert chamadas == [(("127.0.0.1", 1080), 2)]
    assert r.sondar_porta(cfg, recusa) == "fechada"
    assert r.sondar_porta(None, ok) is None and len(chamadas) == 1
