"""BSV-67 PAR-01..07, TEL-01/02, FIX-01: vinculo pelo codigo sem WhatsApp real.

A pagina e um falso de estados (QR -> numero -> codigo -> logado); o codigo vem da fixture real redigida
(tools/tests/fixtures/whatsapp/codigo_pt.html). Relogio, Telegram e batimento sao falsos ou em tmp.
Os seletores contra o DOM real ficam em test_pareamento_pagina.py.
"""
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from wa import batimento as batimento_mod
from wa import pareamento as p

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "whatsapp"
NUMERO = "5511987650000"
# 12:00 em Brasilia (15:00 UTC); minuto 0 de proposito: as contas por hora cheia ficam faceis de ler
T0 = datetime(2026, 11, 27, 15, 0, 0, tzinfo=UTC)


def codigo_da_fixture() -> str:
    html = (FIXTURES / "codigo_pt.html").read_text(encoding="utf-8")
    return re.search(r'data-testid="link-with-phone-number-code-cells" data-link-code="([^"]+)"', html).group(1)


class Relogio:
    def __init__(self, t=T0):
        self.t = t

    def __call__(self):
        return self.t

    def dormir(self, s):
        self.t += timedelta(seconds=s)


class TelaFalsa:
    """Estados da pagina real. `vincula_em`: instante em que o celular conclui o vinculo (estado vira logado)."""

    def __init__(self, relogio, estado=p.QR, valor=None, codigos=None, vincula_em=None, modal=False,
                 modal_ao_avancar=0, timeouts=0, codigo_sob_modal=False, releituras=None):
        self.relogio = relogio
        # BSV-67b: o que a pagina mostra a cada releitura (`codigo_atual`); excecao na lista e levantada.
        # Acabou a lista -> repete o ultimo item (ou o codigo lido, sem lista). Ou uma funcao (tela -> valor).
        self.releituras = releituras if releituras is None or callable(releituras) else list(releituras)
        self.leituras = 0
        self.ultimo_lido = None
        self.passo = None
        self._estado = estado
        self.modal = modal                      # "Muitas tentativas incorretas" na tela
        self.modal_ao_avancar = modal_ao_avancar  # quantos Avancar seguintes abrem o modal (o codigo nao vem)
        self.timeouts = timeouts                # quantas leituras do codigo estouram o tempo
        self.codigo_sob_modal = codigo_sob_modal  # o codigo chega a ser lido e o modal aparece por cima
        self.valor = valor          # o que o campo mostra depois de digitar (None = mascara do WhatsApp)
        self.codigos = list(codigos) if codigos is not None else None
        self.vincula_em = vincula_em
        self.acoes: list[str] = []
        self.digitado = []

    def estado(self):
        if self.vincula_em is not None and self.relogio() >= self.vincula_em:
            return p.LOGADO
        return self._estado

    def abrir_numero(self):
        self.acoes.append("abrir_numero")
        self._estado = p.NUMERO

    def informar_numero(self, digitos):
        self.acoes.append("informar_numero")
        self.digitado.append(digitos)
        if self.valor is not None:
            return self.valor
        return f"+{digitos[:2]} {digitos[2:4]} {digitos[4:9]}-{digitos[9:]}"

    def avancar(self):
        self.acoes.append("avancar")
        if self.modal_ao_avancar:
            self.modal_ao_avancar -= 1
            self.modal = True

    def bloqueio(self):
        return self.modal

    def fechar_bloqueio(self):
        self.acoes.append("ok")
        self.modal = False

    def ler_codigo(self):
        self.acoes.append("ler_codigo")
        self.passo = "tela do codigo"
        if self.timeouts:                       # a pagina nao mostrou o codigo a tempo
            self.timeouts -= 1
            raise TimeoutError("WhatsApp Web sem tela conhecida em 30 s")
        if self.modal and not self.codigo_sob_modal:  # a tela fica atras do modal: a espera pelo codigo estoura
            raise TimeoutError("WhatsApp Web sem tela conhecida em 30 s")
        self._estado = p.CODIGO
        self.ultimo_lido = self.codigos.pop(0) if self.codigos else codigo_da_fixture()
        return self.ultimo_lido

    def codigo_atual(self):
        self.leituras += 1
        if callable(self.releituras):
            return self.releituras(self)
        if not self.releituras:
            return self.ultimo_lido
        item = self.releituras.pop(0) if len(self.releituras) > 1 else self.releituras[0]
        if isinstance(item, Exception):
            raise item
        return item


def pedidos_as(enviados):
    """Horario de cada mensagem de codigo, na ordem."""
    return [re.search(r"\(pedido as (\d\d:\d\d), Brasilia;", m).group(1) for m in enviados if "(pedido as" in m]


class Cenario:
    def __init__(self, tmp_path, numero=NUMERO, validade=10, bloqueio=60, **tela):
        self.relogio = Relogio()
        self.enviados: list[str] = []
        self.batidas: list[datetime] = []
        self.teto = p.Teto(tmp_path / "pedidos.json")
        self.tela = TelaFalsa(self.relogio, **tela)
        self.vinculo = p.Vinculo(self.tela, numero, validade, self.teto, self.enviados.append,
                                 lambda: self.batidas.append(self.relogio()), relogio=self.relogio,
                                 dormir=self.relogio.dormir, bloqueio_min=bloqueio)

    def rodar(self):
        self.vinculo.aguardar()


# --- PAR-01, PAR-07: codigo lido da fixture, mensagem inteira, numero mascarado ---------------------------


def test_fixture_do_codigo_e_redigida():  # FIX-01
    assert codigo_da_fixture() == "T,E,S,T,E,1,2,3"
    for arq in FIXTURES.glob("*.html"):
        texto = arq.read_text(encoding="utf-8")
        assert "<script" not in texto and "kpm" not in texto and "class=" not in texto, arq.name
        assert not re.search(r"\d{8,}", texto), arq.name       # nenhum numero de telefone


def test_codigo_da_fixture_vai_ao_telegram_com_a_mensagem_inteira(tmp_path, capsys):  # PAR-01, PAR-07
    c = Cenario(tmp_path, vincula_em=T0 + timedelta(minutes=3))
    c.rodar()
    assert c.enviados == [
        ("WhatsApp desconectado. No celular: WhatsApp > Aparelhos conectados > Conectar aparelho > "
         "Conectar com numero de telefone e digite TEST-E123 (pedido as 12:00, Brasilia; vale ate 12:10; "
         "use so este, os anteriores nao valem mais)."),
        "WhatsApp: vinculado de novo; captura retomada.",
    ]
    assert c.tela.acoes == ["abrir_numero", "informar_numero", "avancar", "ler_codigo"]
    assert c.tela.digitado == [NUMERO]
    log = capsys.readouterr().out
    assert "***0000" in log
    assert NUMERO not in log and "TESTE123" not in log and "TEST-E123" not in log
    assert "[sessao] vinculado\n" in log
    assert all(NUMERO not in m for m in c.enviados)


def test_codigo_fora_do_formato_nao_vai_ao_telegram_e_pede_de_novo(tmp_path, capsys):  # PAR-01
    c = Cenario(tmp_path, codigos=["T,E,S,T", "A,B,C,D,E,F,G,H"], vincula_em=T0 + timedelta(minutes=2))
    c.rodar()
    assert c.enviados[0].endswith("digite ABCD-EFGH (pedido as 12:00, Brasilia; vale ate 12:10; "
                                  "use so este, os anteriores nao valem mais).")
    assert len([m for m in c.enviados if "digite" in m]) == 1
    assert c.tela.acoes.count("avancar") == 2
    assert "ERRO: codigo da pagina" in capsys.readouterr().out


@pytest.mark.parametrize("bruto, esperado", [
    ("R,H,S,D,E,V,N,N", "RHSDEVNN"), ("T,E,S,T,E,1,2,3", "TESTE123"),
    ("R,H,S,D,E,V,N", None), ("r,h,s,d,e,v,n,n", None), ("R,H,S,D,E,V,N,*", None), ("", None), (None, None),
])
def test_codigo_valido(bruto, esperado):  # PAR-01: 8 [A-Z0-9]; fora disso -> erro
    assert p.codigo_valido(bruto) == esperado


def test_mascara_mostra_so_os_4_ultimos():  # PAR-07
    assert p.mascarar("5511987654321") == "***4321"


# --- PAR-02: numero divergente na mascara ------------------------------------------------------------------


def test_campo_com_ddi_duplicado_nao_avanca_e_manda_o_vnc(tmp_path, capsys):  # PAR-02
    c = Cenario(tmp_path, valor="+55 +55 11 98765-0000", vincula_em=T0 + timedelta(minutes=5))
    c.rodar()
    assert "avancar" not in c.tela.acoes
    assert c.enviados == [("WhatsApp desconectado: o campo nao aceitou o numero do config (***0000); "
                          "ler o QR pela tela VNC :2."), "WhatsApp: vinculado de novo; captura retomada."]
    assert c.tela.acoes.count("informar_numero") == 1       # nao insiste nesta partida
    log = capsys.readouterr().out
    assert NUMERO not in log and "***0000" in log
    assert not (tmp_path / "pedidos.json").exists()          # nao pediu codigo: nao conta no teto


# --- PAR-03: espera viva e batimento -----------------------------------------------------------------------


def test_espera_viva_bate_a_cada_volta_com_fase_pareamento(tmp_path, monkeypatch):  # PAR-03
    relogio = Relogio()
    caminho = tmp_path / "batimento.json"
    bat = batimento_mod.Batimento(caminho=caminho, relogio=relogio, pid=42)
    lidos = []

    def bater():
        bat.bater("pareamento", dorme_s=(p.PRAZO_PAREAMENTO - batimento_mod.PRAZO).total_seconds())
        lidos.append(json.loads(caminho.read_text(encoding="utf-8")))

    tela = TelaFalsa(relogio, vincula_em=T0 + timedelta(minutes=12))
    v = p.Vinculo(tela, NUMERO, 10, p.Teto(tmp_path / "pedidos.json"), lambda m: None, bater,
                  relogio=relogio, dormir=relogio.dormir)
    v.aguardar()                                            # voltou: nao saiu do processo nem levantou
    assert len(lidos) == 12 * 60 // p.INTERVALO_S          # uma batida por volta de 5 s ate vincular
    for d in lidos:
        em = datetime.strptime(d["em"], "%Y-%m-%dT%H:%M:%SZ")
        prazo = datetime.strptime(d["prazo"], "%Y-%m-%dT%H:%M:%SZ")
        assert d["fase"] == "pareamento" and prazo - em == timedelta(minutes=15)


# --- PAR-04: codigo expirado -------------------------------------------------------------------------------


def test_validade_passou_pede_outro(tmp_path):  # PAR-04
    c = Cenario(tmp_path, validade=10, vincula_em=T0 + timedelta(minutes=25))
    c.rodar()
    assert pedidos_as(c.enviados) == ["12:00", "12:10",
                                          "12:20"]


@pytest.mark.parametrize("volta", [p.QR, p.NUMERO])
def test_pagina_voltou_ao_qr_ou_ao_numero_pede_outro_antes_da_validade(tmp_path, volta):  # PAR-04
    c = Cenario(tmp_path, validade=10, vincula_em=T0 + timedelta(minutes=6))
    orig = c.tela.estado

    def estado():
        if c.relogio() == T0 + timedelta(minutes=2):
            c.tela._estado = volta          # o WhatsApp tirou o codigo vencido da tela
        return orig()

    c.tela.estado = estado
    c.rodar()
    assert pedidos_as(c.enviados) == ["12:00", "12:02"]


# --- PAR-05: teto ------------------------------------------------------------------------------------------


def test_quarto_pedido_na_mesma_hora_nao_sai_e_virou_a_hora_sai(tmp_path):  # PAR-05
    c = Cenario(tmp_path, validade=10, vincula_em=T0 + timedelta(minutes=65))
    c.rodar()
    assert pedidos_as(c.enviados) == ["12:00", "12:10",
                                          "12:20", "13:00"]
    assert c.enviados.count(
        "WhatsApp desconectado: limite de codigos atingido; proximo pedido as 13:00 (Brasilia).") == 1
    pedidos = [m for m in c.enviados if "digite" in m]
    assert c.enviados.index(pedidos[2]) < c.enviados.index(
        "WhatsApp desconectado: limite de codigos atingido; proximo pedido as 13:00 (Brasilia).") < c.enviados.index(pedidos[3])


def test_teto_por_hora_e_por_dia(tmp_path):  # PAR-05
    teto = p.Teto(tmp_path / "pedidos.json")
    for h in range(4):                                       # 3 por hora em 4 horas = 12 no dia
        for m in (0, 10, 20):
            t = T0 + timedelta(hours=h, minutes=m)
            assert teto.proximo(t) is None
            teto.registrar(t)
        if h < 3:                                            # 4o na hora nao sai; na hora cheia seguinte sai
            assert teto.proximo(T0 + timedelta(hours=h, minutes=30)) == T0 + timedelta(hours=h + 1)
    # 13o no dia nao sai, nem na hora seguinte; so a 00:00 de Brasilia (03:00 UTC)
    assert teto.proximo(T0 + timedelta(hours=4)) == datetime(2026, 11, 28, 3, 0, tzinfo=UTC)
    assert teto.proximo(datetime(2026, 11, 28, 2, 59, tzinfo=UTC)) == datetime(2026, 11, 28, 3, 0, tzinfo=UTC)
    assert teto.proximo(datetime(2026, 11, 28, 3, 0, tzinfo=UTC)) is None


def test_decimo_terceiro_no_dia_nao_sai_e_avisa_a_meia_noite(tmp_path):  # PAR-05
    c = Cenario(tmp_path, validade=10, vincula_em=datetime(2026, 11, 28, 3, 5, tzinfo=UTC))
    for h in range(4):                      # 12 pedidos ja feitos hoje: 3 por hora das 08 as 11 (Brasilia)
        for m in (0, 10, 20):
            c.teto.registrar(T0 - timedelta(hours=4 - h) + timedelta(minutes=m))
    c.rodar()
    assert c.enviados[0] == "WhatsApp desconectado: limite de codigos atingido; proximo pedido as 00:00 (Brasilia)."
    assert pedidos_as(c.enviados) == ["00:00"]
    pedidos = [m for m in c.enviados if "digite" in m]
    assert c.enviados == [c.enviados[0], pedidos[0], p.MSG_VINCULADO]


def test_teto_sobrevive_a_partida_nova(tmp_path):  # PAR-05: o arquivo guarda a conta
    for m in (0, 10, 20):
        p.Teto(tmp_path / "pedidos.json").registrar(T0 + timedelta(minutes=m))
    assert p.Teto(tmp_path / "pedidos.json").proximo(T0 + timedelta(minutes=30)) == T0 + timedelta(hours=1)


# --- PAR-06: sem numero -----------------------------------------------------------------------------------


def test_sem_numero_manda_o_vnc_uma_vez_sem_clicar_e_espera_viva(tmp_path):  # PAR-06
    c = Cenario(tmp_path, numero="", vincula_em=T0 + timedelta(hours=3))
    c.rodar()
    assert c.enviados == ["WhatsApp desconectado e sem pareamento.numero no config: ler o QR pela tela VNC :2.",
                          "WhatsApp: vinculado de novo; captura retomada."]     # QR do VNC: mensagem neutra
    assert c.tela.acoes == []
    assert len(c.batidas) == 3 * 3600 // p.INTERVALO_S


@pytest.mark.parametrize("cfg, esperado", [
    ({}, ("", 10, 60)), ({"pareamento": {"numero": "", "validade_min": 10}}, ("", 10, 60)),
    ({"pareamento": {"numero": "+55 (11) 98765-0000", "validade_min": 7, "bloqueio_min": 30}}, (NUMERO, 7, 30)),
    ({"pareamento": {"bloqueio_min": 0}}, ("", 10, 60)),
])
def test_ler_config(cfg, esperado):
    assert p.ler_config(cfg) == esperado


# --- TEL-01/02: espera pela primeira tela ------------------------------------------------------------------


class PaginaContador:
    """Page minima: `locator(sel).count()` responde pelos seletores presentes em `presentes`."""

    def __init__(self):
        self.presentes: set[str] = set()

    def locator(self, sel):
        pag = self

        class L:
            def count(self):
                return 1 if sel in pag.presentes else 0

        return L()


@pytest.mark.parametrize("sel, esperado", [
    (p.SEL_LOGADO, p.LOGADO), (p.SEL_QR, p.QR), (p.SEL_LINK_NUMERO, p.QR), (p.SEL_CAMPO, p.NUMERO),
    (p.SEL_CODIGO, p.CODIGO),
])
def test_esperar_devolve_a_primeira_tela_que_aparece(sel, esperado):  # TEL-01
    pag = PaginaContador()
    passos = []

    def dormir(s):
        passos.append(s)
        if len(passos) == 3:
            pag.presentes.add(sel)

    tela = p.TelaWhatsApp(pag, dormir=dormir, relogio=lambda: len(passos))
    assert tela.esperar(300) == esperado


def test_nenhuma_tela_em_5_min_levanta_timeout():  # TEL-02
    pag = PaginaContador()
    t = [0.0]
    tela = p.TelaWhatsApp(pag, dormir=lambda s: t.__setitem__(0, t[0] + s), relogio=lambda: t[0])
    with pytest.raises(TimeoutError):
        tela.esperar()
    assert t[0] == 300


# --- BLQ-01..03 (teste real, 29/11): modal "Muitas tentativas incorretas" ------------------------------------

MSG_BLOQUEIO_1300 = ("WhatsApp bloqueou novos codigos (muitas tentativas incorretas); proximo pedido as 13:00 "
                     "(Brasilia). Para voltar ja: ler o QR pela tela VNC :2.")


def test_modal_depois_do_pedido_clica_ok_e_para_de_pedir_por_60_min(tmp_path, capsys):  # BLQ-01, BLQ-02
    c = Cenario(tmp_path, modal_ao_avancar=1, vincula_em=T0 + timedelta(minutes=65))
    c.rodar()
    assert c.enviados[0] == MSG_BLOQUEIO_1300                 # uma vez por bloqueio, mensagem inteira
    assert c.enviados.count(MSG_BLOQUEIO_1300) == 1
    assert c.tela.acoes[:5] == ["abrir_numero", "informar_numero", "avancar", "ler_codigo", "ok"]
    assert pedidos_as(c.enviados) == ["13:00"]                # nenhum pedido antes de 60 min
    assert c.tela.acoes.count("avancar") == 2
    assert c.enviados[-1] == "WhatsApp: vinculado de novo; captura retomada."
    # espera viva durante o bloqueio: batimento a cada volta, sem sair do processo
    assert len(c.batidas) == 65 * 60 // p.INTERVALO_S
    assert "TimeoutError" not in capsys.readouterr().out


def test_modal_ja_na_tela_antes_do_pedido_nao_pede(tmp_path):  # BLQ-01: antes de cada pedido
    c = Cenario(tmp_path, estado=p.NUMERO, modal=True, vincula_em=T0 + timedelta(minutes=10))
    c.rodar()
    assert c.tela.acoes == ["ok"]
    assert c.enviados == [MSG_BLOQUEIO_1300, "WhatsApp: vinculado de novo; captura retomada."]
    assert not (tmp_path / "pedidos.json").exists()


def test_bloqueio_vem_do_config(tmp_path):  # BLQ-02: pareamento.bloqueio_min
    c = Cenario(tmp_path, bloqueio=20, modal_ao_avancar=1, vincula_em=T0 + timedelta(minutes=25))
    c.rodar()
    assert c.enviados[0] == ("WhatsApp bloqueou novos codigos (muitas tentativas incorretas); proximo pedido as "
                             "12:20 (Brasilia). Para voltar ja: ler o QR pela tela VNC :2.")
    assert pedidos_as(c.enviados) == ["12:20"]


def test_novo_bloqueio_avisa_de_novo(tmp_path):  # BLQ-02: uma mensagem POR bloqueio
    c = Cenario(tmp_path, bloqueio=20, modal_ao_avancar=2, vincula_em=T0 + timedelta(minutes=45))
    c.rodar()
    bloqueios = [m for m in c.enviados if m.startswith("WhatsApp bloqueou")]
    assert [m.split("proximo pedido as ")[1][:5] for m in bloqueios] == ["12:20", "12:40"]


def test_qr_lido_durante_o_bloqueio_vincula(tmp_path):  # BLQ-03
    c = Cenario(tmp_path, modal_ao_avancar=1, vincula_em=T0 + timedelta(minutes=7))
    c.rodar()
    assert c.enviados == [MSG_BLOQUEIO_1300, "WhatsApp: vinculado de novo; captura retomada."]
    assert c.tela.acoes.count("avancar") == 1


def _teto_gravado(tmp_path):
    caminho = tmp_path / "pedidos.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else []


def test_pedido_com_modal_nao_conta_no_teto(tmp_path):  # BLQ-02: pedido que falha (modal) fora do teto
    c = Cenario(tmp_path, modal_ao_avancar=1, vincula_em=T0 + timedelta(minutes=65))
    c.rodar()
    assert _teto_gravado(tmp_path) == ["2026-11-27T16:00:00Z"]       # so o pedido das 13:00 (Brasilia)


def test_pedido_com_timeout_nao_conta_no_teto_e_tenta_em_60_s(tmp_path, capsys):  # PAR-05: pedido falho fora
    c = Cenario(tmp_path, timeouts=4, vincula_em=T0 + timedelta(minutes=6))
    c.rodar()
    assert pedidos_as(c.enviados) == ["12:04"]                        # 4 falhas, uma por minuto, depois o codigo
    assert _teto_gravado(tmp_path) == ["2026-11-27T15:04:00Z"]
    assert capsys.readouterr().out.count("tento de novo em 60 s") == 4


@pytest.mark.parametrize("bloqueado", [False, True])
def test_vinculo_pelo_qr_loga_e_manda_a_mensagem_neutra(tmp_path, capsys, bloqueado):  # PAR-03, BLQ-03
    # sem numero (so o QR do VNC) ou com o bloqueio ativo: o QR lido no VNC vincula do mesmo jeito
    if bloqueado:
        c = Cenario(tmp_path, estado=p.NUMERO, modal=True, vincula_em=T0 + timedelta(minutes=20))
    else:
        c = Cenario(tmp_path, numero="", vincula_em=T0 + timedelta(minutes=20))
    c.rodar()
    assert c.enviados[-1] == "WhatsApp: vinculado de novo; captura retomada."
    assert c.enviados.count("WhatsApp: vinculado de novo; captura retomada.") == 1
    assert pedidos_as(c.enviados) == []                               # vinculou sem codigo
    assert capsys.readouterr().out.splitlines()[-1] == "[sessao] vinculado"


def test_modal_depois_de_um_codigo_lido_nao_manda_o_codigo(tmp_path):  # BLQ-01: conferido DEPOIS do pedido
    c = Cenario(tmp_path, modal_ao_avancar=1, codigo_sob_modal=True, vincula_em=T0 + timedelta(minutes=30))
    c.rodar()
    assert c.tela.acoes[:5] == ["abrir_numero", "informar_numero", "avancar", "ler_codigo", "ok"]
    assert c.enviados == [MSG_BLOQUEIO_1300, "WhatsApp: vinculado de novo; captura retomada."]   # nenhum codigo
    assert _teto_gravado(tmp_path) == []                                # o pedido com modal nao conta


# --- BSV-67b SWP-01..04: o WhatsApp Web troca o codigo enquanto espera ---------------------------------------

def msg_troca(codigo, hhmm):
    return ("WhatsApp trocou o codigo. No celular: WhatsApp > Aparelhos conectados > Conectar aparelho > "
            f"Conectar com numero de telefone e digite {codigo} (mostrado as {hhmm}, Brasilia; use so este, "
            "os anteriores nao valem mais).")


MSG_CODIGO_1200 = ("WhatsApp desconectado. No celular: WhatsApp > Aparelhos conectados > Conectar aparelho > "
                   "Conectar com numero de telefone e digite TEST-E123 (pedido as 12:00, Brasilia; vale ate 12:10; "
                   "use so este, os anteriores nao valem mais).")
MSG_VINCULADO = "WhatsApp: vinculado de novo; captura retomada."
LINHA_LIMITE = "[sessao] codigo trocado 6 vezes neste pedido; sem novos envios ate o proximo pedido."


def trocas(enviados):
    return [re.search(r"digite (\S+) \(mostrado as", m).group(1) for m in enviados if "(mostrado as" in m]


def test_codigo_trocado_na_terceira_volta_vai_ao_telegram_inteiro(tmp_path, capsys):  # SWP-01, SWP-02
    # volta 1 (12:00:00) pede; voltas 2 e 3 releem; na 3a (12:00:10) a pagina mostra outro codigo
    c = Cenario(tmp_path, releituras=["T,E,S,T,E,1,2,3", "N,O,V,O,1,2,3,4"], vincula_em=T0 + timedelta(minutes=1))
    c.rodar()
    assert c.enviados == [MSG_CODIGO_1200, msg_troca("NOVO-1234", "12:00"), MSG_VINCULADO]
    assert _teto_gravado(tmp_path) == ["2026-11-27T15:00:00Z"]       # a troca nao conta no teto
    linhas = capsys.readouterr().out.splitlines()
    assert "[sessao] o WhatsApp trocou o codigo (o anterior durou 10 s); enviado ao Telegram." in linhas
    assert sum("trocou o codigo" in x for x in linhas) == 1
    assert not any("NOVO1234" in x or "NOVO-1234" in x or NUMERO in x for x in linhas)


def test_troca_nao_reinicia_o_prazo_nem_conta_no_teto(tmp_path, capsys):  # SWP-02
    def pagina(tela):       # troca aos 5 min do 1o pedido; o codigo do 2o pedido (BBBBBBBB) nao muda
        if tela.ultimo_lido == "AAAAAAAA" and tela.relogio() >= T0 + timedelta(minutes=5):
            return "CCCCCCCC"
        return tela.ultimo_lido

    c = Cenario(tmp_path, codigos=["AAAAAAAA", "BBBBBBBB"], releituras=pagina,
                vincula_em=T0 + timedelta(minutes=17))
    c.rodar()
    assert pedidos_as(c.enviados) == ["12:00", "12:10"]               # prazo de 10 min contado do pedido
    assert trocas(c.enviados) == ["CCCC-CCCC"]
    assert msg_troca("CCCC-CCCC", "12:05") in c.enviados
    assert _teto_gravado(tmp_path) == ["2026-11-27T15:00:00Z", "2026-11-27T15:10:00Z"]
    assert "(o anterior durou 300 s)" in capsys.readouterr().out


def test_mesmo_codigo_em_varias_voltas_nao_envia(tmp_path, capsys):  # SWP-03
    c = Cenario(tmp_path, vincula_em=T0 + timedelta(minutes=9))
    c.rodar()
    assert c.enviados == [MSG_CODIGO_1200, MSG_VINCULADO]
    assert c.tela.leituras >= 100                                     # releu em todas as voltas
    assert len(capsys.readouterr().out.splitlines()) == 2            # pedido e vinculado


def test_leitura_com_excecao_ou_fora_do_formato_nao_envia_nem_loga(tmp_path, capsys):  # SWP-03
    c = Cenario(tmp_path, releituras=[RuntimeError("locator"), "ABC", None, "t,e,s,t,e,1,2,9", "TESTE12!",
                                      TimeoutError("lento")], vincula_em=T0 + timedelta(minutes=2))
    c.rodar()
    assert c.enviados == [MSG_CODIGO_1200, MSG_VINCULADO]
    assert c.tela.leituras >= 20
    linhas = capsys.readouterr().out.splitlines()
    assert linhas == ["[sessao] codigo pedido para ***0000 as 12:00 (Brasilia); enviado ao Telegram.",
                      "[sessao] vinculado"]


def test_setima_troca_nao_envia_e_o_proximo_pedido_volta_a_enviar(tmp_path, capsys):  # SWP-04
    # uma troca por volta: 6 vao ao Telegram, a 7a so loga e para; o pedido seguinte (validade 1 min) reenvia
    novos = [f"TROCA{i:03d}" for i in range(1, 10)]
    c = Cenario(tmp_path, validade=1, releituras=novos, vincula_em=T0 + timedelta(seconds=72))
    c.rodar()
    assert trocas(c.enviados) == ["TROC-A001", "TROC-A002", "TROC-A003", "TROC-A004", "TROC-A005", "TROC-A006",
                                  "TROC-A008", "TROC-A009"]
    assert pedidos_as(c.enviados) == ["12:00", "12:01"]
    assert c.enviados.index(msg_troca("TROC-A008", "12:01")) > 7      # depois do 2o pedido
    linhas = capsys.readouterr().out.splitlines()
    assert linhas.count(LINHA_LIMITE) == 1
    # uma troca a cada volta (5 s): a duracao conta do ultimo envio (pedido ou troca), nao do pedido
    assert [x for x in linhas if "trocou o codigo" in x] == [
        "[sessao] o WhatsApp trocou o codigo (o anterior durou 5 s); enviado ao Telegram."] * 8


# --- BSV-67b PAS-01: o passo do pedido que falhou, com a TelaWhatsApp de verdade sobre uma pagina falsa ---------

SELS_PASSO = {"vazia": set(), "qr": {p.SEL_QR, p.SEL_LINK_NUMERO}, "numero": {p.SEL_CAMPO, p.SEL_TELA_NUMERO},
              "codigo": {p.SEL_CODIGO}, "logado": {p.SEL_LOGADO}}
TIMEOUT_CLIQUE = "Locator.click: Timeout 30000ms exceeded."


class PaginaPasso:
    """Page minima da tela de login. `falha` = o passo em que a pagina nao responde: clique com TimeoutError
    (como o Playwright) ou tela seguinte que nao chega (TimeoutError de `esperar`)."""

    def __init__(self, falha, inicio="qr", campo_some=False):
        self.falha, self.tela, self.valor = falha, inicio, ""
        self.campo_some = campo_some        # o clique no link nao leva ao campo

    def goto(self, url, wait_until=None):
        self.tela = "vazia" if self.falha == "tela do QR" else "qr"

    def locator(self, sel):
        return LocPasso(self, sel)

    def get_by_text(self, texto, exact=False):
        return LocPasso(self, ("texto", texto))


class LocPasso:
    def __init__(self, pag, alvo):
        self.pag, self.alvo = pag, alvo

    @property
    def first(self):
        return self

    def count(self):
        if isinstance(self.alvo, tuple):
            return 1 if self.pag.tela == "numero" and self.alvo[1] == "Avançar" else 0
        return 1 if self.alvo in SELS_PASSO[self.pag.tela] else 0

    def get_by_text(self, texto, exact=False):
        return LocPasso(self.pag, ("texto", texto))

    def click(self):
        pag = self.pag
        if self.alvo == p.SEL_LINK_NUMERO:
            if pag.falha == "link do numero":
                raise TimeoutError(TIMEOUT_CLIQUE)
            if not pag.campo_some:
                pag.tela = "numero"
        elif self.alvo == p.SEL_CAMPO and pag.falha == "campo do numero":
            raise TimeoutError(TIMEOUT_CLIQUE)
        elif self.alvo == ("texto", "Avançar"):
            if pag.falha == "avancar":
                raise TimeoutError(TIMEOUT_CLIQUE)
            if pag.falha != "tela do codigo":
                pag.tela = "codigo"

    def fill(self, valor):
        self.pag.valor = valor

    def press_sequentially(self, valor, delay=0):
        self.pag.valor += valor

    def input_value(self):
        return self.pag.valor

    def get_attribute(self, nome):
        return "T,E,S,T,E,1,2,3"


def _vinculo_sobre(pag, tmp_path):
    """Vinculo + TelaWhatsApp reais sobre `pag`; o celular vincula aos 30 s (antes da 2a tentativa)."""
    t_tela = [0.0]
    tela = p.TelaWhatsApp(pag, dormir=lambda s: t_tela.__setitem__(0, t_tela[0] + s), relogio=lambda: t_tela[0])
    relogio, enviados = Relogio(), []

    def dormir(s):
        relogio.dormir(s)
        if relogio() >= T0 + timedelta(seconds=30):
            pag.tela = "logado"

    p.Vinculo(tela, NUMERO, 10, p.Teto(tmp_path / "pedidos.json"), enviados.append, lambda: None,
              relogio=relogio, dormir=dormir).aguardar()
    return enviados


def _linha_falha(passo, tela="qr"):
    return (f"[sessao] falha ao pedir o codigo para ***0000 ({passo}: TimeoutError; tela: {tela}); "
            "tento de novo em 60 s.")


@pytest.mark.parametrize("passo, inicio, tela_falha", [
    ("tela do QR", "vazia", "desconhecida"),
    ("link do numero", "qr", "qr"),
    ("campo do numero", "qr", "numero"),
    ("avancar", "qr", "numero"),
    ("tela do codigo", "qr", "numero"),
    ("campo do numero", "numero", "numero"),
])
def test_timeout_em_cada_passo_sai_no_log_com_o_passo(tmp_path, capsys, passo, inicio, tela_falha):  # PAS-01
    assert _vinculo_sobre(PaginaPasso(passo, inicio), tmp_path) == [MSG_VINCULADO]
    assert capsys.readouterr().out.splitlines() == [_linha_falha(passo, tela_falha), "[sessao] vinculado"]


def test_campo_que_nao_aparece_depois_do_link_e_campo_do_numero(tmp_path, capsys):  # PAS-01, CRE-02
    # campo_some=True: o clique no link nao transita para o numero (pag fica no QR); 3 tentativas, todas falham.
    assert _vinculo_sobre(PaginaPasso(None, campo_some=True), tmp_path) == [MSG_VINCULADO]
    assert capsys.readouterr().out.splitlines() == [
        "[sessao] o link do numero nao respondeu em 10 s; clico de novo (2/3).",
        "[sessao] o link do numero nao respondeu em 10 s; clico de novo (3/3).",
        _linha_falha("campo do numero"),   # tela: qr (pag ficou no qr)
        "[sessao] vinculado",
    ]


def test_pagina_falsa_sem_falha_chega_ao_codigo(tmp_path):  # PAS-01: controle da pagina falsa
    assert _vinculo_sobre(PaginaPasso(None), tmp_path) == [MSG_CODIGO_1200, MSG_VINCULADO]


# --- BSV-69 CRE-01..05: clique repetido no link do numero quando o 1.o e ignorado pela pagina --------


class PaginaReclique:
    """Page minima que transita ao numero so depois de `ignorar` cliques no link.
    Se `destino_outro` for fornecido, o 1.o clique leva a essa tela em vez de ficar no QR."""

    def __init__(self, ignorar=0, destino_outro=None):
        self.tela = "qr"
        self.ignorar = ignorar
        self.destino_outro = destino_outro
        self.cliques_link = 0

    def locator(self, sel):
        return _LocReclique(self, sel)

    def get_by_text(self, texto, exact=False):
        return _LocReclique(self, ("texto", texto))


class _LocReclique:
    def __init__(self, pag, alvo):
        self.pag, self.alvo = pag, alvo

    @property
    def first(self):
        return self

    def count(self):
        if isinstance(self.alvo, tuple):
            return 0
        return 1 if self.alvo in SELS_PASSO[self.pag.tela] else 0

    def click(self):
        if self.alvo == p.SEL_LINK_NUMERO:
            self.pag.cliques_link += 1
            if self.pag.destino_outro is not None:
                self.pag.tela = self.pag.destino_outro
            elif self.pag.cliques_link > self.pag.ignorar:
                self.pag.tela = "numero"

    def get_attribute(self, nome):
        return "T,E,S,T,E,1,2,3"


def _tela_sobre(pag):
    """TelaWhatsApp real sobre `pag`, com relogio de ticks inteiros para esperar()."""
    t = [0.0]
    return p.TelaWhatsApp(pag, dormir=lambda s: t.__setitem__(0, t[0] + s), relogio=lambda: t[0])


def test_segundo_clique_leva_ao_numero_sem_linha_de_falha(capsys):  # CRE-01
    pag = PaginaReclique(ignorar=1)
    tela = _tela_sobre(pag)
    tela.abrir_numero()
    assert pag.tela == "numero"
    assert pag.cliques_link == 2
    assert capsys.readouterr().out.splitlines() == \
        ["[sessao] o link do numero nao respondeu em 10 s; clico de novo (2/3)."]


def test_tres_cliques_ignorados_passo_campo_do_numero(capsys):  # CRE-02
    pag = PaginaReclique(ignorar=10)
    tela = _tela_sobre(pag)
    with pytest.raises(TimeoutError):
        tela.abrir_numero()
    assert pag.cliques_link == 3
    assert tela.passo == "campo do numero"
    assert capsys.readouterr().out.splitlines() == [
        "[sessao] o link do numero nao respondeu em 10 s; clico de novo (2/3).",
        "[sessao] o link do numero nao respondeu em 10 s; clico de novo (3/3).",
    ]


def test_tres_cliques_ignorados_linha_de_falha_tem_tela_qr(tmp_path, capsys):  # CRE-02, CRE-05
    pag = PaginaReclique(ignorar=10)
    t_tela = [0.0]
    tela = p.TelaWhatsApp(pag, dormir=lambda s: t_tela.__setitem__(0, t_tela[0] + s), relogio=lambda: t_tela[0])
    relogio, enviados = Relogio(), []

    def dormir(s):
        relogio.dormir(s)
        if relogio() >= T0 + timedelta(seconds=61):
            pag.tela = "logado"

    p.Vinculo(tela, NUMERO, 10, p.Teto(tmp_path / "p.json"), enviados.append, lambda: None,
              relogio=relogio, dormir=dormir).aguardar()

    linhas = capsys.readouterr().out.splitlines()
    assert "[sessao] o link do numero nao respondeu em 10 s; clico de novo (2/3)." in linhas
    assert "[sessao] o link do numero nao respondeu em 10 s; clico de novo (3/3)." in linhas
    assert _linha_falha("campo do numero", "qr") in linhas
    assert enviados == [p.MSG_VINCULADO]        # nenhum codigo: todos os pedidos falharam


def test_clique_que_leva_a_outra_tela_nao_clica_de_novo(capsys):  # CRE-03
    # Pagina saiu do QR para "logado" (ou codigo/modal): sem 2.o clique.
    pag = PaginaReclique(destino_outro="logado")
    tela = _tela_sobre(pag)
    with pytest.raises(TimeoutError):
        tela.abrir_numero()
    assert pag.cliques_link == 1
    assert "(2/3)" not in capsys.readouterr().out


def test_primeiro_clique_funciona_sem_linha_de_retry(capsys):  # CRE-04
    pag = PaginaReclique(ignorar=0)
    tela = _tela_sobre(pag)
    tela.abrir_numero()
    assert pag.cliques_link == 1
    assert capsys.readouterr().out == ""
