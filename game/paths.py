"""Где лежат картинки, звуки и сохранённые данные."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
SETTINGS_FILE = os.path.join(DATA, 'settings.json')
RECORDS_FILE = os.path.join(DATA, 'records.json')


def sound(name):
    return os.path.join(ROOT, 'assets', 'sounds', name)


def image(name):
    return os.path.join(ROOT, 'assets', 'images', name)
