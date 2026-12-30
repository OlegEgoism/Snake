"""Запуск игры: python Snake.py"""
import os
import sys

if sys.platform == 'win32':
    # Иначе при крупном масштабе экрана Windows растянет готовую картинку, и она размоется
    os.environ.setdefault('SDL_WINDOWS_DPI_AWARENESS', 'permonitorv2')

if __name__ == '__main__':
    if sys.argv[1:2] == ['--check']:
        from game.check import check

        sys.exit(check(*sys.argv[2:4]))
    from game.app import main

    main()
