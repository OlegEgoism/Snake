"""Запуск игры: python Snake.py"""
import sys

if __name__ == '__main__':
    if sys.argv[1:2] == ['--check']:
        from game.check import check

        sys.exit(check(*sys.argv[2:4]))
    from game.app import main

    main()
