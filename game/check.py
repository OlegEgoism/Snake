"""Самопроверка собранной игры: Snake.py --check отчёт.txt снимок.png

Запускает игру без окна и звука, рисует кадр матча и обращается к серверу.
Код возврата 0 — всё в порядке. Данные игрока не трогает.
"""
import os
import sys
import tempfile
import traceback


def check(report, picture):
    os.environ.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')
    lines, code = [], 0
    try:
        import pygame

        from game import paths
        from game.about import VERSION
        from game.app import SnakeGame
        from game.network.relay import Api
        from game.settings import DEFAULT_SERVER

        folder = tempfile.mkdtemp()
        paths.SETTINGS_FILE = os.path.join(folder, 'settings.json')
        paths.RECORDS_FILE = os.path.join(folder, 'records.json')
        game = SnakeGame()
        for style, field in (('paper', 'pitch'), ('neon', 'space'), ('stitch', 'plain')):
            game.set_look('style', style)
            game.set_look('picture', field)
            game.start_game()
            game.update(1 / 60)
            game.draw()
        game.go_to_menu()
        game.draw()
        pygame.image.save(game.window, picture)
        game.save()
        lines.append(f'игра {VERSION}: ок, Python {sys.version.split()[0]}, pygame-ce {pygame.ver}')
        api = Api(DEFAULT_SERVER)
        room = api.post('create', {})
        api.post('leave', {'code': room['code'], 'token': room['token']})
        lines.append('сервер: ок')
    except Exception:  # любая ошибка должна попасть в отчёт
        lines.append(traceback.format_exc())
        code = 1
    with open(report, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return code
