"""Настройки игрока: что можно выбрать, чтение и запись settings.json."""
import json
import os

import pygame

from game import paths
from game.core.arena import BONUSES, NORMAL_PACE, PACES
from game.graphics.art import SNAKES
from game.graphics.pictures import JOURNEY_ONLY, PAINTERS
from game.graphics.styles import ARTS
from game.network.relay import clean_server
from game.translations import TEXTS

ACTIONS = ('up', 'down', 'left', 'right')
CONTROLS = (*ACTIONS, 'drop')  # drop — отложить какашку в матче
DEFAULT_KEYS = {
    'up': pygame.K_w,
    'down': pygame.K_s,
    'left': pygame.K_a,
    'right': pygame.K_d,
    'drop': pygame.K_e,
}
ARROW_KEYS = {
    pygame.K_UP: 'up',
    pygame.K_DOWN: 'down',
    pygame.K_LEFT: 'left',
    pygame.K_RIGHT: 'right',
}
# Условия игры, которые выбирают из нескольких готовых
DUEL_OPTIONS = {
    'speed': tuple(PACES),
    'duel_mode': ('time', 'apples'),
    'duel_time': (1, 2, 3, 5),  # минут
    'duel_apples': (10, 15, 25, 50),
    'net_mode': ('home', 'internet'),
}
DUEL_DEFAULTS = {
    'speed': NORMAL_PACE, 'duel_mode': 'time', 'duel_time': 2, 'duel_apples': 15, 'net_mode': 'home',
}
# Адрес сервера для игры через интернет, например https://имя.eu.pythonanywhere.com.
# С ним игра запускается сразу; другой адрес можно указать на экране «Игра по сети».
DEFAULT_SERVER = 'https://olegegoism.pythonanywhere.com'
VOLUMES = ('music', 'sound')
# Оформление: что можно выбрать
LOOKS = {
    'style': tuple(ARTS),
    'picture': tuple(name for name in PAINTERS if name not in JOURNEY_ONLY),
    'snake': tuple(SNAKES),
    'snake2': tuple(SNAKES),  # змейка второго игрока
}
LOOK_DEFAULTS = {
    'style': 'stitch', 'picture': 'plain', 'snake': 'coral', 'snake2': 'cobra',
}


def system_language():
    for item in pygame.system.get_pref_locales():
        if item.get('language') in TEXTS:
            return item['language']
    return 'en'


def free_keys(keys):
    """Клавиши второго игрока: стрелки, а если они заняты — WASD, IJKL или любая буква."""
    arrows = {action: code for code, action in ARROW_KEYS.items()}
    arrows['drop'] = pygame.K_RETURN
    letters = {
        'up': pygame.K_i, 'down': pygame.K_k, 'left': pygame.K_j, 'right': pygame.K_l,
        'drop': pygame.K_o,
    }
    result = {}
    for action in CONTROLS:
        busy = {*keys.values(), *result.values()}
        options = (
            arrows[action], DEFAULT_KEYS[action], letters[action],
            *range(pygame.K_a, pygame.K_z + 1),
        )
        result[action] = next(code for code in options if code not in busy)
    return result


def read_keys(saved, keys):
    for action in CONTROLS:
        value = saved.get(action)
        if isinstance(value, int) and value >= 0:
            keys[action] = value
    return keys


def spare_drop_keys(key_sets):
    """В старых настройках клавиши для какашки нет, а E могла быть занята движением."""
    busy = {keys[action] for keys in key_sets for action in ACTIONS}
    for keys in key_sets:
        options = keys['drop'], pygame.K_q, *range(pygame.K_a, pygame.K_z + 1)
        keys['drop'] = next(code for code in options if code not in busy)
        busy.add(keys['drop'])


def load_settings():
    settings = {
        'keys': dict(DEFAULT_KEYS),
        'keys2': free_keys(DEFAULT_KEYS),
        **{kind: 0.3 for kind in VOLUMES},
        'unmuted': None,  # громкость, которую вернёт M, если звук выключен
        'bonuses': list(BONUSES),
        'server': DEFAULT_SERVER,
        'language': system_language(),
        **LOOK_DEFAULTS,
        **DUEL_DEFAULTS,
    }
    if not os.path.exists(paths.SETTINGS_FILE):
        return settings
    try:
        with open(paths.SETTINGS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError, RecursionError):
        return settings
    if not isinstance(data, dict):
        return settings
    # Одно испорченное значение не должно сбрасывать остальные
    try:
        keys = read_keys(data.get('keys', {}), dict(DEFAULT_KEYS))
        keys2 = read_keys(data.get('keys2', {}), free_keys(keys))
        if {keys[a] for a in ACTIONS} & {keys2[a] for a in ACTIONS}:
            keys2 = free_keys(keys)
        spare_drop_keys((keys, keys2))
        settings['keys'], settings['keys2'] = keys, keys2
    except (TypeError, AttributeError):
        pass
    for kind in VOLUMES:
        try:
            # Раньше громкость была одна на всё
            value = float(data.get(kind, data.get('volume', 0.3)))
        except (TypeError, ValueError):
            continue
        settings[kind] = min(1.0, max(0.0, value))
    unmuted = data.get('unmuted')
    if isinstance(unmuted, dict) and all(
        isinstance(unmuted.get(kind), (int, float)) and 0 <= unmuted[kind] <= 1
        for kind in VOLUMES
    ):
        settings['unmuted'] = {kind: unmuted[kind] for kind in VOLUMES}
    # Сохраняются выключенные: новый бонус в обновлении будет включён.
    off = data.get('bonuses_off')
    if isinstance(off, list):
        settings['bonuses'] = [kind for kind in BONUSES if kind not in off]
    settings['server'] = clean_server(str(data.get('server'))) or DEFAULT_SERVER
    # В самых старых настройках языка нет: тогда игра была только на русском
    language = data.get('language', 'ru')
    if isinstance(language, str) and language in TEXTS:
        settings['language'] = language
    for kind, options in {**LOOKS, **DUEL_OPTIONS}.items():
        if data.get(kind) in options:
            settings[kind] = data[kind]
    if settings['snake2'] == settings['snake']:
        settings['snake2'] = next(s for s in SNAKES if s != settings['snake'])
    return settings


def save_settings(settings):
    try:
        # Сначала в черновик: если запись сорвётся, прежние настройки уцелеют
        draft = paths.SETTINGS_FILE + '.tmp'
        with open(draft, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
        os.replace(draft, paths.SETTINGS_FILE)
    except OSError:
        pass
