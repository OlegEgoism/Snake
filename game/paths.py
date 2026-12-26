"""Где лежат картинки, звуки и сохранённые данные."""
import os
import shutil
import sys

APP = 'zmeika'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def user_folder():
    """Папка пользователя: туда можно писать, даже если игра установлена в систему."""
    home = os.path.expanduser('~')
    if sys.platform == 'win32':
        base = os.environ.get('APPDATA') or os.path.join(home, 'AppData', 'Roaming')
    elif sys.platform == 'darwin':
        base = os.path.join(home, 'Library', 'Application Support')
    else:
        base = os.environ.get('XDG_DATA_HOME') or os.path.join(home, '.local', 'share')
    return os.path.join(base, APP)


DATA = user_folder()
SETTINGS_FILE = os.path.join(DATA, 'settings.json')
RECORDS_FILE = os.path.join(DATA, 'records.json')
LOG_FILE = os.path.join(DATA, 'zmeika.log')  # последняя ошибка связи


def prepare():
    """Создаёт папку для данных. Раньше они лежали рядом с игрой, в data: копирует их."""
    try:
        os.makedirs(DATA, exist_ok=True)
        if os.path.exists(SETTINGS_FILE) or os.path.exists(RECORDS_FILE):
            return
        for new in (SETTINGS_FILE, RECORDS_FILE):
            old = os.path.join(ROOT, 'data', os.path.basename(new))
            if os.path.exists(old):
                shutil.copyfile(old, new)
    except OSError:
        pass  # сохранить не получится, но играть можно


def sound(name):
    return os.path.join(ROOT, 'assets', 'sounds', name)


def image(name):
    return os.path.join(ROOT, 'assets', 'images', name)
