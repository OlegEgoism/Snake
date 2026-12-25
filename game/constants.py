"""Размеры экрана и длительности."""
from game.core.arena import COLS, ROWS
from game.graphics.art import CELL

# Все размеры и координаты ниже заданы в стежках: клетка поля — 4×4 стежка.
# Сколько пикселей в стежке, зависит от размера окна (см. SnakeGame.layout).
FIELD_X, FIELD_Y = 6, 18
WIDTH = COLS * CELL + 2 * FIELD_X
HEIGHT = FIELD_Y + ROWS * CELL + 6
CENTER = WIDTH // 2

HOLD_TIME = 0.25  # сколько держать клавишу, чтобы змейка ускорилась
DOUBLE_TAP = 0.3  # секунд между двумя нажатиями: тогда ускорение сразу
VOLUME_STEP = 0.05
CRASH_PAUSE = 0.7  # сколько секунд видно место столкновения
COUNTDOWN_STEP = 0.5  # отсчёт 3-2-1 после паузы
DUEL_COUNTDOWN_STEP = 1.0  # перед матчем: успеть найти свою змейку и клавиши

# Игра вдвоём
DUEL_STARTS = ((5, 20), (14, 20))
DUEL_APPLES_ON_FIELD = 3
