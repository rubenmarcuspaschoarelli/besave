"""BSV-67 RLG-01, RLG-02 (teste real, 29/11): logout no meio do rodizio.

Em 29/11 (15:07-15:16) o robo falhou em todos os grupos no `wait_for_selector("#side")` ate o batimento vencer e o
vigia reiniciar. Agora, com a tela de login na pagina, ele sai do rodizio e entra no fluxo da partida na hora.
Playwright, Oracle e Telegram falsos; a pagina falsa responde pelos seletores reais de wa/pareamento.py.
"""
import sys
import time

import falsos
import pytest

# Mensagem do Playwright no timeout do abrir_grupo (wa/browser.py: page.wait_for_selector("#side"))
TIMEOUT_SIDE = ('Page.wait_for_selector: Timeout 30000ms exceeded.\nCall log:\n'
                '  - waiting for locator("#side") to be visible')


@pytest.fixture
def zap(monkeypatch):
    antes = set(sys.modules)
    falsos.instalar(monkeypatch)
    from wa import monitor
    yield monitor
    for nome in set(sys.modules) - antes:
        if nome not in ("wa.janela",):
            sys.modules.pop(nome, None)


class Pagina:
    """Pagina falsa: `locator(sel).count()` > 0 so para os seletores da tela atual."""

    def __init__(self, nome, login=False):
        self.nome = nome
        self.login = login

    def locator(self, sel):
        from wa import pareamento as p
        presente = (sel == p.SEL_QR) if self.login else (sel == p.SEL_LOGADO)

        class L:
            def count(self_):
                return 1 if presente else 0

        return L()

    def wait_for_timeout(self, ms):
        pass

    def is_closed(self):
        return False

    def evaluate(self, js, arg=None):
        return {"dialogos": [], "tem_lista": True}


def _rodar(zap, monkeypatch, cai_no_login: bool):
    eventos, recebidos = [], {}
    estado = {"grupos": {}, "controle": {"ultimo_id_processado": 0}, "pareamento": {"numero": "5511987650000"}}
    p1, p2 = Pagina("p1"), Pagina("p2")
    gravados = []

    class Ctx:
        def close(self):
            pass

    class Banco:
        configurado = True
        espera_segundos = 60

        def conectar(self):
            return True

        def desconectar(self):
            pass

    class PW:
        def __enter__(self):
            return "pw"

        def __exit__(self, *a):
            return False

    def abrir(page, nome):
        eventos.append(f"abrir:{nome}@{page.nome}")
        if page is p2 or len(eventos) > 30:   # fim do teste (e trava de seguranca: o rodizio nao gira para sempre)
            raise KeyboardInterrupt           # depois de reentrar, encerra o teste
        if nome == "g2" and eventos.count("abrir:g2@p1") == 2:     # 1a volta do rodizio (o arranque passa)
            page.login = cai_no_login         # a sessao caiu: a pagina virou a tela do QR
            raise RuntimeError(TIMEOUT_SIDE)

    def reentrar(pw, context, page, headless=False, cfg=None, bater=None):
        eventos.append(f"reentrar@{page.nome}")
        recebidos.update(cfg=cfg, pw=pw)
        bater()
        return Ctx(), p2

    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr(zap.batimento_mod, "gravar_atomico", lambda caminho, dados: gravados.append(dict(dados)) or True)
    monkeypatch.setattr(zap, "sync_playwright", lambda: PW())
    monkeypatch.setattr(zap.browser, "abrir_whatsapp", lambda pw, headless=False, **k: (Ctx(), p1))
    monkeypatch.setattr(zap.browser, "abrir_grupo", abrir)
    monkeypatch.setattr(zap.browser, "reentrar", reentrar)
    monkeypatch.setattr(zap.storage, "novo_csv", lambda: "csv")
    monkeypatch.setattr(zap.estado_mod, "carregar", lambda: estado)
    monkeypatch.setattr(zap.estado_mod, "salvar", lambda e: None)
    monkeypatch.setattr(zap.oracle_db, "OracleDB", Banco)
    monkeypatch.setattr(zap, "_marcar_baseline", lambda *a, **k: None)
    monkeypatch.setattr(zap, "_ids_baloes", lambda page: [])
    monkeypatch.setattr(zap, "_ler_novas_do_grupo", lambda page, nome, vistos, numero, *a, **k: (numero, 0))
    monkeypatch.setattr(zap, "_recuperar_lacuna", lambda page, nomes, csv, numero, *a, **k: (numero, True))
    monkeypatch.setattr(zap, "_relatar_bloqueio", lambda page: None)
    monkeypatch.setattr(zap.janela_mod, "carregar", lambda caminho: None)
    zap.captura_msg_whatsapp(["g1", "g2", "g3"], seg_grupo=0)
    return eventos, recebidos, gravados, estado


def test_tela_do_qr_no_meio_do_rodizio_entra_no_fluxo_na_hora(zap, monkeypatch, capsys):  # RLG-01
    eventos, recebidos, gravados, estado = _rodar(zap, monkeypatch, cai_no_login=True)
    rodizio = eventos[3:]                     # depois do arranque (g1, g2, g3)
    # g1 abre; no g2 a pagina vira a tela do QR: entra no fluxo na mesma volta, sem tentar g3
    assert rodizio[:3] == ["abrir:g1@p1", "abrir:g2@p1", "reentrar@p1"]
    assert rodizio[3].endswith("@p2")         # o rodizio segue na pagina nova
    assert recebidos == {"cfg": estado, "pw": "pw"}
    fases = [g["fase"] for g in gravados]
    assert "pareamento" in fases                           # a espera do fluxo bate na fase pareamento
    assert fases[fases.index("pareamento") + 1] == "resgate"   # depois do vinculo, o resgate pelo marcador
    assert "[sessao] tela de login durante o rodizio" in capsys.readouterr().out


def test_timeout_do_side_com_a_sessao_aberta_segue_como_hoje(zap, monkeypatch, capsys):  # RLG-02
    eventos, _, _, _ = _rodar(zap, monkeypatch, cai_no_login=False)
    assert not any(e.startswith("reentrar") for e in eventos)
    rodizio = eventos[3:]
    assert rodizio[:3] == ["abrir:g1@p1", "abrir:g2@p1", "abrir:g3@p1"]
    assert "tela de login durante o rodizio" not in capsys.readouterr().out
