"""Версия игры, автор и страница проекта."""
import os
import sys
import threading
import webbrowser

VERSION = '1.0.2'  # с ней должна совпадать метка выпуска, например v1.0.2
AUTHOR = 'OlegEgoism'
PAGE = 'https://github.com/OlegEgoism/Snake'


def open_page():
    """Открывает страницу проекта в браузере, не останавливая игру."""
    threading.Thread(target=launch, daemon=True).start()


def launch():
    # Собранная игра подставляет свои библиотеки, а браузеру нужны системные
    packed = getattr(sys, 'frozen', False) and sys.platform.startswith('linux')
    if packed:
        original = os.environ.get('LD_LIBRARY_PATH_ORIG')
        if original:
            os.environ['LD_LIBRARY_PATH'] = original
        else:
            os.environ.pop('LD_LIBRARY_PATH', None)
    try:
        webbrowser.open(PAGE)
    except (OSError, webbrowser.Error):
        pass  # браузера нет, но адрес виден в меню
