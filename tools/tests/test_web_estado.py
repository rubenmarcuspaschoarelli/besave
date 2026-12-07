"""BSV-72: testes para as funções de estado/rodada.em_curso."""

import json
import logging
import os

from webapoio.estado import (
    apagar_em_curso,
    atualizar_em_curso,
    criar_em_curso,
    ler_em_curso,
)

HORA_BRT = '2026-12-04T23:00:00-03:00'
HORA_BRT2 = '2026-12-04T23:05:00-03:00'


def test_criar_em_curso_cria_arquivo(tmp_path):
    caminho = str(tmp_path / 'estado' / 'rodada.em_curso')
    criar_em_curso(caminho, HORA_BRT)
    assert os.path.exists(caminho)
    with open(caminho, encoding='utf-8') as f:
        dado = json.loads(f.read())
    assert dado == {'inicio': HORA_BRT}


def test_criar_em_curso_cria_diretorio(tmp_path):
    caminho = str(tmp_path / 'sub' / 'dir' / 'rodada.em_curso')
    criar_em_curso(caminho, HORA_BRT)
    assert os.path.exists(caminho)


def test_atualizar_em_curso_regrava_com_passo(tmp_path):
    caminho = str(tmp_path / 'rodada.em_curso')
    criar_em_curso(caminho, HORA_BRT)
    atualizar_em_curso(caminho, 'http pelando /recentes', HORA_BRT2)
    with open(caminho, encoding='utf-8') as f:
        dado = json.loads(f.read())
    assert dado == {'inicio': HORA_BRT, 'passo': 'http pelando /recentes', 'hora': HORA_BRT2}


def test_atualizar_em_curso_preserva_inicio(tmp_path):
    caminho = str(tmp_path / 'rodada.em_curso')
    criar_em_curso(caminho, HORA_BRT)
    atualizar_em_curso(caminho, 'banco pelando /recentes', HORA_BRT2)
    atualizar_em_curso(caminho, 'http promobit /recentes', '2026-12-04T23:10:00-03:00')
    with open(caminho, encoding='utf-8') as f:
        dado = json.loads(f.read())
    assert dado['inicio'] == HORA_BRT


def test_apagar_em_curso_remove_arquivo(tmp_path):
    caminho = str(tmp_path / 'rodada.em_curso')
    criar_em_curso(caminho, HORA_BRT)
    assert os.path.exists(caminho)
    apagar_em_curso(caminho)
    assert not os.path.exists(caminho)


def test_apagar_em_curso_silencioso_sem_arquivo(tmp_path):
    caminho = str(tmp_path / 'rodada.em_curso')
    apagar_em_curso(caminho)  # não deve levantar


def test_ler_em_curso_retorna_tupla(tmp_path):
    caminho = str(tmp_path / 'rodada.em_curso')
    criar_em_curso(caminho, HORA_BRT)
    atualizar_em_curso(caminho, 'http pelando /recentes', HORA_BRT2)
    inicio, passo, hora = ler_em_curso(caminho)
    assert inicio == HORA_BRT
    assert passo == 'http pelando /recentes'
    assert hora == HORA_BRT2


def test_ler_em_curso_ausente_retorna_nulos(tmp_path):
    caminho = str(tmp_path / 'rodada.em_curso')
    assert ler_em_curso(caminho) == (None, None, None)


def test_ler_em_curso_ilegivel_retorna_nulos_com_warn(tmp_path, caplog):
    caminho = str(tmp_path / 'rodada.em_curso')
    with open(caminho, 'w', encoding='utf-8') as f:
        f.write('{ INVALIDO }')
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        resultado = ler_em_curso(caminho)
    assert resultado == (None, None, None)
    assert any('ilegivel' in r.getMessage() for r in caplog.records)


def test_conteudo_sem_segredo(tmp_path):
    """Nenhum segredo (URL completa, id numérico de oferta, SQL) no conteúdo."""
    caminho = str(tmp_path / 'rodada.em_curso')
    criar_em_curso(caminho, HORA_BRT)
    atualizar_em_curso(caminho, 'http pelando /recentes', HORA_BRT2)
    with open(caminho, encoding='utf-8') as f:
        conteudo = f.read()
    assert 'https://' not in conteudo
    assert 'SELECT' not in conteudo
    # o passo tem site e rótulo do menu, não a URL completa
    dado = json.loads(conteudo)
    if 'passo' in dado:
        # passo = "tipo site /rotulo" — sem URL completa
        assert dado['passo'].count('/') <= 1


# -- fix BSV-72: ler_em_curso robusto (TypeError) -----------------------------------------------

def test_ler_em_curso_lista_retorna_nulos_com_warn(tmp_path, caplog):
    """JSON de lista (não dict) → (None, None, None) + WARN."""
    caminho = str(tmp_path / 'rodada.em_curso')
    with open(caminho, 'w', encoding='utf-8') as f:
        f.write('[]')
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        resultado = ler_em_curso(caminho)
    assert resultado == (None, None, None)
    assert any('ilegivel' in r.getMessage() for r in caplog.records)


def test_ler_em_curso_string_retorna_nulos_com_warn(tmp_path, caplog):
    """JSON de string (não dict) → (None, None, None) + WARN."""
    caminho = str(tmp_path / 'rodada.em_curso')
    with open(caminho, 'w', encoding='utf-8') as f:
        f.write('"x"')
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        resultado = ler_em_curso(caminho)
    assert resultado == (None, None, None)
    assert any('ilegivel' in r.getMessage() for r in caplog.records)


def test_ler_em_curso_inicio_numero_retorna_nulos_sem_warn(tmp_path, caplog):
    """`inicio` numérico → sanitizado para None; sem WARN (dict válido)."""
    caminho = str(tmp_path / 'rodada.em_curso')
    with open(caminho, 'w', encoding='utf-8') as f:
        f.write('{"inicio": 123}')
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        inicio, passo, hora = ler_em_curso(caminho)
    assert inicio is None
    assert passo is None
    assert hora is None
    # dict válido: não emite WARN
    assert not any('ilegivel' in r.getMessage() for r in caplog.records)
