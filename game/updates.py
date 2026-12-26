"""Обновление игры: ищет новую версию на странице загрузки и ставит её.

Вся работа идёт в фоновом потоке, а экран читает state и progress. Игра только
спрашивает номер последней версии; скачивает и ставит её лишь по нажатию.
"""
import hashlib
import http.client
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request

from game.about import AUTHOR, VERSION

PAGE = f'https://github.com/{AUTHOR}/Snake'
LATEST = f'https://api.github.com/repos/{AUTHOR}/Snake/releases/latest'
TIMEOUT = 15
MAX_SIZE = 300 * 1024 * 1024
FILES = {
    'windows': '-windows-setup.exe', 'mac': '-mac.dmg', 'deb': '_amd64.deb',
    'folder': '-linux.tar.gz',
}
SYSTEM_FOLDER = '/opt/zmeika'  # сюда игру ставит пакет .deb
OWN_FILES = {'zmeika', '_internal'}  # из чего состоит распакованная игра
FREE_SPACE = 300 * 1024 * 1024  # столько места нужно для установки в Windows
PREFIX = 'zmeika-update-'  # временные папки обновления
DAY = 24 * 3600


def parse(version):
    """'v1.2.0' → (1, 2, 0); пробные выпуски вида 1.2.0-rc1 не подходят."""
    return tuple(int(part) for part in version.removeprefix('v').split('.'))


def install_kind():
    """Как обновлять эту игру; None — только вручную со страницы загрузки."""
    if not getattr(sys, 'frozen', False):
        return None
    if sys.platform == 'win32':
        return 'windows'
    if sys.platform == 'darwin':
        return 'mac'
    folder = os.path.dirname(os.path.realpath(sys.executable))
    if folder == SYSTEM_FOLDER:
        return 'deb' if shutil.which('pkexec') and shutil.which('dpkg') else None
    writable = os.access(folder, os.W_OK) and os.access(os.path.dirname(folder), os.W_OK)
    return 'folder' if writable and only_game(folder) else None


def only_game(folder):
    """Папку меняем целиком, поэтому чужих файлов в ней быть не должно."""
    return set(os.listdir(folder)) <= OWN_FILES


def remove_leftovers(places):
    """Убирает папки прошлых обновлений старше суток."""
    for place, prefix in places:
        for name in os.listdir(place):
            path = os.path.join(place, name)
            if name.startswith(prefix) and time.time() - os.path.getmtime(path) > DAY:
                shutil.rmtree(path, ignore_errors=True)


def clean_environment():
    """Собранная игра подставляет свои библиотеки, а чужим программам нужны системные."""
    environment = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT='1')
    original = environment.pop('LD_LIBRARY_PATH_ORIG', None)
    environment.pop('LD_LIBRARY_PATH', None)
    environment.pop('SSL_CERT_FILE', None)
    if original:
        environment['LD_LIBRARY_PATH'] = original
    return environment


class Updates:
    def __init__(self):
        # None — нового нет, found — есть, loading, installing, restart — пора
        # закрыться и запустить command, failed — не вышло
        self.state = None
        self.version = None
        self.kind = install_kind()
        self.progress = 0.0
        self.command = None  # что запустить после закрытия игры
        self.asset = None
        self.job = None  # текущее скачивание; после отмены старое себя узнаёт по нему
        self.lock = threading.Lock()

    # --- Поиск ---

    def check(self):
        threading.Thread(target=self.look, daemon=True).start()

    def look(self):
        try:
            places = [(tempfile.gettempdir(), PREFIX)]
            if self.kind == 'folder':
                game = os.path.dirname(os.path.realpath(sys.executable))
                places.append((os.path.dirname(game), '.' + PREFIX))
            remove_leftovers(places)
        except OSError:
            pass
        try:
            with self.open(LATEST) as answer:
                release = json.loads(answer.read(2 ** 20))
            version = release['tag_name'].removeprefix('v')
            if parse(version) <= parse(VERSION):
                return
            if self.kind:
                self.asset = next(
                    (a for a in release['assets'] if a['name'].endswith(FILES[self.kind])), None,
                )
                if self.asset is None:
                    self.kind = None
            self.version, self.state = version, 'found'
        except (
            OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException,
        ):
            pass  # нет связи — узнаем в следующий раз

    @staticmethod
    def open(url):
        request = urllib.request.Request(url, headers={'User-Agent': 'zmeika'})
        return urllib.request.urlopen(request, timeout=TIMEOUT)

    # --- Установка ---

    def start(self):
        self.state, self.progress, self.job = 'loading', 0.0, object()
        threading.Thread(target=self.run, args=(self.job,), daemon=True).start()

    def cancel(self):
        """False — поздно: файл скачан, идёт установка."""
        with self.lock:
            if self.state != 'loading':
                return False
            self.job, self.state = None, 'found'
            return True

    def run(self, job):
        folder = None
        try:
            folder = tempfile.mkdtemp(prefix=PREFIX)
            path = self.download(folder, job)
            with self.lock:
                if self.job is job:
                    self.state = 'installing'
                else:
                    path = None
            if path is None:
                shutil.rmtree(folder, ignore_errors=True)
                return
            self.command = getattr(self, f'install_{self.kind}')(path)
            if self.kind in ('deb', 'folder'):
                # А установщик Windows и образ для Mac ещё понадобятся
                shutil.rmtree(folder, ignore_errors=True)
            self.state = 'restart'
        except (
            OSError, ValueError, KeyError, TypeError, AttributeError, tarfile.TarError,
            subprocess.SubprocessError, http.client.HTTPException,
        ):
            if folder:
                shutil.rmtree(folder, ignore_errors=True)
            with self.lock:
                if self.job is job:
                    self.state = 'failed'

    def download(self, folder, job):
        """Скачивает файл и сверяет его с контрольной суммой со страницы загрузки.

        Возвращает None, если скачивание отменили.
        """
        asset = self.asset
        url, (method, digest) = asset['browser_download_url'], asset['digest'].split(':')
        if not url.startswith(f'{PAGE}/releases/download/') or method != 'sha256':
            raise ValueError('неизвестный источник')
        path = os.path.join(folder, os.path.basename(asset['name']))
        total, done, check = int(asset['size']), 0, hashlib.sha256()
        with self.open(url) as answer, open(path, 'wb') as file:
            while chunk := answer.read1(2 ** 16):
                if self.job is not job:
                    return None
                done += len(chunk)
                if done > min(total, MAX_SIZE):
                    raise ValueError('файл больше, чем обещано')
                file.write(chunk)
                check.update(chunk)
                self.progress = done / total
        if check.hexdigest() != digest:
            raise ValueError('файл повреждён')
        return path

    @staticmethod
    def install_windows(path):
        # Установщик дождётся закрытия игры и сам запустит новую: см. windows.iss.
        # Об ошибках он сообщит окном, поэтому сообщения не отключаем
        if shutil.disk_usage(os.path.dirname(sys.executable)).free < FREE_SPACE:
            raise OSError('мало места')
        return [path, '/SILENT', '/NORESTART', '/relaunch=1']

    @staticmethod
    def install_mac(path):
        return ['open', path]  # дальше игрок перетаскивает игру в «Программы»

    @staticmethod
    def install_deb(path):
        # Пароль спрашивает сама система, игра его не видит
        subprocess.run(['pkexec', 'dpkg', '-i', path], check=True, env=clean_environment())
        return [os.path.join(SYSTEM_FOLDER, 'zmeika')]

    @staticmethod
    def install_folder(path):
        """Распаковывает новую папку рядом и меняет местами со старой."""
        folder = os.path.dirname(os.path.realpath(sys.executable))
        parent = os.path.dirname(folder)
        fresh = tempfile.mkdtemp(prefix='.' + PREFIX, dir=parent)
        old = os.path.join(fresh, 'old')
        try:
            with tarfile.open(path) as archive:
                archive.extractall(fresh, filter='data')
            new = os.path.join(fresh, 'zmeika')
            if not os.access(os.path.join(new, 'zmeika'), os.X_OK):
                raise ValueError('в архиве нет игры')
            if not only_game(folder):
                raise ValueError('рядом с игрой чужие файлы')
            os.rename(folder, old)
            try:
                os.rename(new, folder)
            except OSError:
                os.rename(old, folder)
                raise
        finally:
            shutil.rmtree(fresh, ignore_errors=True)
        return [os.path.join(folder, 'zmeika')]

    def launch(self):
        """Запускает новую версию или установщик. Игра к этому времени уже закрыта."""
        subprocess.Popen(self.command, env=clean_environment(), start_new_session=True)
