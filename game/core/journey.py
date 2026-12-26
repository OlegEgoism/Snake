"""Путешествие: уровни для одного игрока.

Модуль, как и arena.py, не знает о графике. На карте помещается четыре мира
по LEVELS_IN_WORLD уровней: уровень можно изменить или заменить другим.
"""
from game.core.arena import Arena, Gate, Rules

LEVELS_IN_WORLD = 5
STARS = 3
GOLD_SOON = 8.0  # когда на уровне появляется золотое яблоко
SPREAD = (4, 5), (15, 5), (9, 9), (2, 12), (17, 12), (6, 16), (13, 16), (2, 20), (17, 20), (9, 22)


class Level:
    """walls — прямоугольники стен (x, y, ширина, высота); times — за сколько
    секунд нужно управиться на две и на три звезды."""

    def __init__(self, goal, times, walls=(), gates=(), start=(9, 27), kinds=(), pace=2):
        self.goal, self.times = goal, times
        self.start, self.kinds, self.pace = start, kinds, pace
        self.walls = frozenset(cell for block in walls for cell in cells_of(*block))
        self.gates = [
            Gate(cells_of(*block), period, opened, shift)
            for block, period, opened, shift in gates
        ]
        self.number = self.picture = None  # заполняется ниже

    def arena(self):
        arena = Arena(
            [self.start], 1, Rules('apples', self.goal), bonuses=self.kinds, pace=self.pace,
            walls=self.walls, gates=self.gates,
        )
        arena.next_gold = GOLD_SOON  # уровень короче обычной игры
        return arena

    def stars(self, seconds):
        """Сколько звёзд дают за такое время."""
        two, three = self.times
        seconds = int(seconds)  # как на экране, без долей
        return 1 + (seconds <= two) + (seconds <= three)


def cells_of(x, y, width=1, height=1):
    return [(x + i, y + j) for i in range(width) for j in range(height)]


# Мир — картинка поля и его уровни
WORLDS = (
    ('meadow', (
        Level(5, (60, 35)),
        Level(6, (70, 45), [(4, 9, 12, 1), (4, 19, 12, 1)]),
        Level(7, (80, 50), [(4, 6, 3, 3), (13, 6, 3, 3), (4, 18, 3, 3), (13, 18, 3, 3)]),
        Level(8, (85, 55), [(9, 3, 2, 8), (9, 15, 2, 8), (2, 12, 5, 2), (13, 12, 5, 2)]),
        Level(10, (50, 30), [(5, 4, 1, 20), (14, 4, 1, 20)], kinds=('banana', 'gold')),
    )),
    ('desert', (
        Level(8, (70, 45), SPREAD, kinds=('mine',), pace=3),
        Level(8, (100, 65), [(0, 6, 13, 1), (7, 12, 13, 1), (0, 18, 13, 1), (7, 24, 13, 1)],
              start=(3, 28), kinds=('lemon',), pace=3),
        Level(9, (80, 50), [
            (4, 7, 4, 1), (12, 7, 4, 1), (4, 21, 4, 1), (12, 21, 4, 1),
            (4, 8, 1, 4), (4, 17, 1, 4), (15, 8, 1, 4), (15, 17, 1, 4), (8, 13, 4, 3),
        ], kinds=('mine', 'lemon'), pace=3),
        Level(10, (55, 35), [
            (3, 4, 1, 8), (3, 7, 6, 1), (8, 4, 1, 8), (11, 15, 1, 8), (11, 18, 6, 1),
            (16, 15, 1, 8), (12, 4, 5, 1), (3, 22, 5, 1),
        ], kinds=('mine', 'banana'), pace=3),
        Level(12, (115, 75), [
            (0, 5, 4, 1), (7, 5, 6, 1), (16, 5, 4, 1), (2, 11, 7, 1), (11, 11, 7, 1),
            (0, 17, 4, 1), (7, 17, 6, 1), (16, 17, 4, 1), (2, 23, 7, 1), (11, 23, 7, 1),
        ], kinds=('mine', 'lemon', 'gold'), pace=3),
    )),
    ('ocean', (
        Level(8, (70, 45), [(0, 14, 8, 1), (12, 14, 8, 1)], [((8, 14, 4, 1), 6, 3.6, 0)], pace=3),
        Level(9, (95, 60), [(3, 9, 14, 1), (3, 19, 14, 1)],
              [((0, 9, 3, 1), 6, 3.6, 0), ((17, 9, 3, 1), 6, 3.6, 3),
               ((0, 19, 3, 1), 6, 3.6, 3), ((17, 19, 3, 1), 6, 3.6, 0)], pace=3),
        Level(10, (40, 25), [(6, 3, 1, 9), (6, 16, 1, 9), (13, 3, 1, 9), (13, 16, 1, 9)],
              [((6, 12, 1, 4), 5, 3, 0), ((13, 12, 1, 4), 5, 3, 2.5)],
              kinds=('banana',), pace=3),
        Level(10, (55, 35), [
            (4, 6, 5, 1), (11, 6, 5, 1), (4, 21, 5, 1), (11, 21, 5, 1),
            (4, 7, 1, 14), (15, 7, 1, 14),
        ], [((9, 6, 2, 1), 7, 4.2, 0), ((9, 21, 2, 1), 7, 4.2, 3.5)],
              kinds=('lemon', 'banana'), pace=3),
        Level(12, (50, 30), [
            (0, 7, 5, 1), (8, 7, 4, 1), (15, 7, 5, 1), (0, 15, 9, 1), (11, 15, 9, 1),
            (0, 22, 5, 1), (8, 22, 4, 1), (15, 22, 5, 1),
        ], [((5, 7, 3, 1), 6, 3.8, 0), ((12, 7, 3, 1), 6, 3.8, 3), ((9, 15, 2, 1), 5, 3.4, 0),
            ((5, 22, 3, 1), 6, 3.8, 3), ((12, 22, 3, 1), 6, 3.8, 0)],
              kinds=('banana', 'gold'), pace=3),
    )),
    ('space', (
        Level(10, (40, 25), [
            (3, 3, 2, 2), (15, 3, 2, 2), (9, 6, 2, 2), (5, 10, 2, 2), (13, 10, 2, 2),
            (9, 14, 2, 2), (5, 18, 2, 2), (13, 18, 2, 2), (2, 23, 2, 2), (16, 23, 2, 2),
        ], kinds=('mine', 'banana'), pace=4),
        Level(11, (95, 60), [
            (2, 4, 16, 1), (2, 5, 1, 15), (17, 5, 1, 9), (5, 8, 1, 15), (6, 22, 12, 1),
            (8, 8, 7, 1), (14, 9, 1, 10),
        ], kinds=('lemon',), pace=4),
        Level(12, (50, 35), [
            (9, 2, 2, 7), (9, 18, 2, 6), (0, 12, 6, 2), (14, 12, 6, 2),
        ], [((6, 12, 3, 2), 5, 3, 0), ((11, 12, 3, 2), 5, 3, 2.5)],
              kinds=('mine', 'banana'), pace=4),
        Level(13, (60, 40), [
            (4, 4, 1, 6), (15, 4, 1, 6), (4, 9, 4, 1), (12, 9, 4, 1), (8, 12, 1, 5),
            (11, 12, 1, 5), (4, 19, 4, 1), (12, 19, 4, 1), (4, 19, 1, 5), (15, 19, 1, 5),
        ], kinds=('mine', 'lemon', 'banana'), pace=4),
        Level(15, (80, 50), [
            (0, 6, 6, 1), (9, 6, 2, 1), (14, 6, 6, 1), (3, 12, 1, 6), (16, 12, 1, 6),
            (8, 11, 4, 1), (8, 18, 4, 1), (0, 23, 6, 1), (9, 23, 2, 1), (14, 23, 6, 1),
        ], [((6, 6, 3, 1), 5, 3.2, 0), ((11, 6, 3, 1), 5, 3.2, 2.5),
            ((6, 23, 3, 1), 5, 3.2, 2.5), ((11, 23, 3, 1), 5, 3.2, 0)],
              kinds=('mine', 'lemon', 'banana', 'gold'), pace=4),
    )),
)
LEVELS = [level for _, levels in WORLDS for level in levels]
for world, (picture, levels) in enumerate(WORLDS):
    for place, level in enumerate(levels):
        level.number = world * LEVELS_IN_WORLD + place + 1
        level.picture = picture
