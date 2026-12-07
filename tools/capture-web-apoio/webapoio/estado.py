"""Estado local (`estado/vistas.json`, `estado/pausas.json`, `estado/rodada.em_curso`) e trava (BSV-66/BSV-70/BSV-72)."""

import json
import logging
import os
from datetime import datetime, timedelta

log = logging.getLogger('captura_web')

DIAS_VISTA = 7


def ler_vistas(caminho, agora):
    """{`site:id`: ISO UTC} dos últimos 7 dias; arquivo ausente ou inválido -> {} (com WARN se inválido)."""
    try:
        with open(caminho, encoding='utf-8') as f:
            dado = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        log.warning('estado local ilegivel (%s); comecando vazio', type(e).__name__)
        return {}
    if not isinstance(dado, dict):
        log.warning('estado local fora do formato; comecando vazio')
        return {}
    limite = agora - timedelta(days=DIAS_VISTA)
    vistas = {}
    for chave, quando in dado.items():
        try:
            dt = datetime.fromisoformat(str(quando))
        except ValueError:
            continue
        if dt.tzinfo is not None and dt >= limite:
            vistas[str(chave)] = dt.isoformat().replace('+00:00', 'Z')
    return vistas


def gravar_vistas(caminho, vistas):
    os.makedirs(os.path.dirname(caminho) or '.', exist_ok=True)
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(vistas, f, ensure_ascii=False, indent=0, sort_keys=True)
    os.replace(tmp, caminho)


def ler_pausas(caminho, agora):
    """{SITE: datetime UTC vigente}; ausente -> {}; ilegível -> {} com WARN."""
    try:
        with open(caminho, encoding='utf-8') as f:
            dado = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        log.warning('pausas ilegivel (%s); sem pausa', type(e).__name__)
        return {}
    if not isinstance(dado, dict):
        log.warning('pausas fora do formato; sem pausa')
        return {}
    pausas = {}
    for site, quando in dado.items():
        try:
            dt = datetime.fromisoformat(str(quando))
        except ValueError:
            continue
        if dt.tzinfo is not None and dt > agora:
            pausas[str(site)] = dt
    return pausas


def gravar_pausas(caminho, pausas):
    """Grava {SITE: ISO_UTC}; gravação atômica."""
    os.makedirs(os.path.dirname(caminho) or '.', exist_ok=True)
    dado = {site: dt.isoformat().replace('+00:00', 'Z') for site, dt in pausas.items()}
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(dado, f, ensure_ascii=False, indent=0, sort_keys=True)
    os.replace(tmp, caminho)


def criar_em_curso(caminho, agora_brt):
    """Cria `rodada.em_curso` com `{"inicio": "<iso-brt>"}` (gravação atômica)."""
    os.makedirs(os.path.dirname(caminho) or '.', exist_ok=True)
    dado = {'inicio': agora_brt}
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(dado, f, ensure_ascii=False)
    os.replace(tmp, caminho)


def atualizar_em_curso(caminho, passo, agora_brt):
    """Regrava `rodada.em_curso` com `inicio`, `passo` e `hora` (gravação atômica)."""
    try:
        with open(caminho, encoding='utf-8') as f:
            dado = json.load(f)
        inicio = dado.get('inicio', agora_brt)
    except (OSError, ValueError):
        inicio = agora_brt
    novo = {'inicio': inicio, 'passo': passo, 'hora': agora_brt}
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(novo, f, ensure_ascii=False)
    os.replace(tmp, caminho)


def apagar_em_curso(caminho):
    """Apaga `rodada.em_curso`; ignora FileNotFoundError."""
    try:
        os.remove(caminho)
    except FileNotFoundError:
        pass


def ler_em_curso(caminho):
    """Lê `rodada.em_curso`; retorna (inicio, passo, hora) ou (None, None, None) se ausente/ilegível + WARN."""
    try:
        with open(caminho, encoding='utf-8') as f:
            dado = json.load(f)
        if not isinstance(dado, dict):
            raise TypeError('nao e dict')
        def _s(v):
            return v if isinstance(v, str) else None
        return _s(dado.get('inicio')), _s(dado.get('passo')), _s(dado.get('hora'))
    except FileNotFoundError:
        return None, None, None
    except (OSError, ValueError, TypeError) as e:
        log.warning('rodada.em_curso ilegivel (%s); ignorado', type(e).__name__)
        return None, None, None


class TravaOcupada(Exception):
    pass


class Trava:
    """Lock do SO num arquivo: liberado sozinho se o processo morrer."""

    def __init__(self, caminho):
        self.caminho = caminho
        self._f = None

    def __enter__(self):
        os.makedirs(os.path.dirname(self.caminho) or '.', exist_ok=True)
        f = open(self.caminho, 'a+')
        try:
            _travar(f)
        except OSError as e:
            f.close()
            raise TravaOcupada(self.caminho) from e
        self._f = f
        return self

    def __exit__(self, *exc):
        if self._f is not None:
            try:
                _destravar(self._f)
            finally:
                self._f.close()
                self._f = None
        return False


if os.name == 'nt':
    import msvcrt

    def _travar(f):
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)

    def _destravar(f):
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _travar(f):
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _destravar(f):
        fcntl.flock(f.fileno(), fcntl.LOCK_UN)
