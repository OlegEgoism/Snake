"""Графика игры. Она рисуется кодом, а не загружается из файлов.

Здесь основной стиль — вышивка: поле — канва, рамка и заголовки — крестик,
змейка — вязаный шнурок. Остальные стили лежат в styles.py. Размеры и
координаты задаются в стежках, а класс Art переводит их в пиксели. При изменении окна создаётся новый Art с другим
размером стежка, поэтому картинка остаётся чёткой в любом масштабе.
"""
import math
from functools import wraps
from random import Random

import pygame

from game.graphics.solid import solid

CELL = 4  # клетка поля — 4×4 стежка
TRACE = 2.2  # длина шлейфа за хвостом, в клетках
DARK = 10, 10, 18  # темнота на уровнях

def shade(color, amount):
    """Осветляет цвет при amount > 0 и затемняет при amount < 0."""
    goal = 255 if amount > 0 else 0
    return tuple(round(c + (goal - c) * abs(amount)) for c in color)


def mix(a, b, t):
    """Цвет между a (t = 0) и b (t = 1)."""
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def ease(t):
    """Плавный разгон и торможение для t от 0 до 1."""
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


class Palette:
    """Цвета стиля «Вышивка». Другие стили наследуют и заменяют их (styles.py)."""

    # Фон вокруг поля и клетки поля
    CLOTH_DARK = (27, 31, 68)
    CLOTH = (37, 43, 92)
    CLOTH_ALT = (46, 53, 109)
    CARD = (240, 233, 217)  # окна: пауза, настройки, итог игры
    SHADE = (12, 14, 40)  # затемнение под окнами и по краям
    SHADOW = (8, 10, 34)

    # Надписи: на фоне, на окне и второстепенные
    ON_CLOTH = (246, 242, 232)
    ON_CLOTH_SOFT = (172, 184, 226)
    ON_CARD = (30, 34, 76)
    ON_CARD_SOFT = (112, 106, 126)
    ACCENT = (252, 186, 58)  # золотые цифры и заполненные шкалы на фоне
    CARD_ACCENT = (224, 56, 54)  # заголовки и значения на окне
    EMPTY = (58, 68, 128)  # пустая часть шкалы на фоне
    CARD_EMPTY = (206, 198, 186)  # пустая часть шкалы на окне

    # Узоры и предметы
    INK = (30, 34, 76)
    WHITE = (246, 242, 232)
    BLUE = (110, 136, 206)
    GOLD = (252, 186, 58)
    LOGO_SHADOW = (166, 32, 46)
    RED = (224, 56, 54)
    RED_DARK = (166, 32, 46)
    PINK = (255, 150, 138)
    GREEN = (112, 186, 98)
    GREEN_DARK = (58, 136, 88)
    BROWN = (176, 116, 68)

    # Кнопки: ткань, нижний край, строчка, надпись
    BUTTONS = {
        'gold': (GOLD, (192, 120, 22), (164, 98, 16), INK),
        'blue': ((72, 85, 158), (39, 46, 100), (146, 164, 228), WHITE),
        'key': (WHITE, (172, 168, 176), (196, 190, 196), INK),
        'wait': (RED, RED_DARK, WHITE, WHITE),
    }


class Skin:
    """Раскраска змейки. bands — цвета петель от головы к хвосту, по кругу."""

    def __init__(self, head, mark, edge, bands, extra=None, tongue=(224, 56, 54)):
        self.head = head
        self.mark = mark  # узор на затылке
        self.edge = edge  # контур головы
        self.bands = bands
        self.extra = extra  # hood, blush, crown, skull, slit
        self.tongue = tongue


BONE, SOOT = (244, 240, 226), (58, 56, 78)
INK_EYE = (30, 34, 76)
SNAKES = {
    'coral': Skin(
        (252, 186, 58), (228, 118, 40), (148, 77, 26),
        [(252, 186, 58)] * 7 + [BONE] + [(228, 118, 40)] * 3 + [BONE] + [(252, 186, 58)] * 2,
    ),
    'python': Skin(
        (176, 222, 74), (70, 140, 58), (40, 84, 40),
        ([(176, 222, 74)] * 4 + [(70, 140, 58)] * 2 + [(240, 232, 130)] + [(70, 140, 58)] * 2),
        extra='slit',
    ),
    'cobra': Skin(
        (86, 206, 238), (242, 246, 250), (24, 84, 128),
        [(86, 206, 238)] * 5 + [(242, 246, 250)] + [(44, 132, 196)] * 2 + [(242, 246, 250)],
        extra='hood',
    ),
    'candy': Skin(
        (255, 156, 196), (255, 244, 248), (156, 52, 104),
        [(255, 156, 196)] * 3 + [(255, 244, 248)] * 3 + [(150, 226, 206)] * 3
        + [(255, 244, 248)] * 3,
        extra='blush',
    ),
    'skeleton': Skin(
        BONE, SOOT, (70, 68, 92), [BONE] * 3 + [(128, 126, 150)], extra='skull',
        tongue=(150, 226, 206),
    ),
    'rainbow': Skin(
        (190, 140, 250), (255, 214, 72), (86, 48, 140),
        [color for color in (
            (190, 140, 250), (104, 178, 255), (92, 220, 200), (150, 226, 92),
            (255, 222, 80), (255, 164, 70), (255, 122, 150),
        ) for _ in range(3)],
        extra='crown',
    ),
}


# --- Схемы вышивки: словари {(x, y): цвет} ---

LETTERS = {
    ' ': '..',
    'A': '.###. #...# #...# ##### #...# #...# #...#',
    'B': '####. #...# #...# ####. #...# #...# ####.',
    'C': '.###. #...# #.... #.... #.... #...# .###.',
    'D': '####. #...# #...# #...# #...# #...# ####.',
    'E': '##### #.... #.... ####. #.... #.... #####',
    'F': '##### #.... #.... ####. #.... #.... #....',
    'G': '.###. #...# #.... #.### #...# #...# .###.',
    'H': '#...# #...# #...# ##### #...# #...# #...#',
    'I': '### .#. .#. .#. .#. .#. ###',
    'J': '..### ...#. ...#. ...#. ...#. #..#. .##..',
    'K': '#...# #..#. #.#.. ##... #.#.. #..#. #...#',
    'L': '#.... #.... #.... #.... #.... #.... #####',
    'M': '#...# ##.## #.#.# #.#.# #...# #...# #...#',
    'N': '#...# ##..# ##..# #.#.# #..## #..## #...#',
    'O': '.###. #...# #...# #...# #...# #...# .###.',
    'P': '####. #...# #...# ####. #.... #.... #....',
    'Q': '.###. #...# #...# #...# #.#.# #..#. .##.#',
    'R': '####. #...# #...# ####. #.#.. #..#. #...#',
    'S': '.#### #.... #.... .###. ....# ....# ####.',
    'T': '##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..',
    'U': '#...# #...# #...# #...# #...# #...# .###.',
    'V': '#...# #...# #...# #...# #...# .#.#. ..#..',
    'W': '#...# #...# #...# #.#.# #.#.# ##.## #...#',
    'X': '#...# #...# .#.#. ..#.. .#.#. #...# #...#',
    'Y': '#...# #...# .#.#. ..#.. ..#.. ..#.. ..#..',
    'Z': '##### ....# ...#. ..#.. .#... #.... #####',
    'Б': '##### #.... #.... ####. #...# #...# ####.',
    'Г': '##### #.... #.... #.... #.... #.... #....',
    'Д': '.###. .#.#. .#.#. .#.#. .#.#. ##### #...#',
    'З': '.###. #...# ....# ..##. ....# #...# .###.',
    'Ж': '#.#.# #.#.# #.#.# .###. #.#.# #.#.# #.#.#',
    'И': '#...# #...# #..## #.#.# ##..# #...# #...#',
    'П': '##### #...# #...# #...# #...# #...# #...#',
    'У': '#...# #...# #...# .#### ....# #...# .###.',
    'Л': '..### .#..# .#..# .#..# .#..# .#..# #...#',
    'Ф': '..#.. .###. #.#.# #.#.# #.#.# .###. ..#..',
    'Я': '.#### #...# #...# .#### ..#.# .#..# #...#',
    'Ь': '#.... #.... #.... ####. #...# #...# ####.',
    'Ы': '#...# #...# #...# ##..# #.#.# #.#.# ##..#',
    'Ч': '#...# #...# #...# .#### ....# ....# ....#',
    '0': '.###. #...# #...# #...# #...# #...# .###.',
    '1': '..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.',
    '2': '.###. #...# ....# ...#. ..#.. .#... #####',
    '3': '.###. #...# ....# ..##. ....# #...# .###.',
    '4': '...#. ..##. .#.#. #..#. ##### ...#. ...#.',
    '5': '##### #.... ####. ....# ....# #...# .###.',
    '6': '.###. #.... #.... ####. #...# #...# .###.',
    '7': '##### ....# ...#. ..#.. ..#.. .#... .#...',
    '8': '.###. #...# #...# .###. #...# #...# .###.',
    '9': '.###. #...# #...# .#### ....# ....# .###.',
}
# Знаки над буквами и русские буквы, совпадающие с латинскими
LETTERS['Й'] = '.#.#. ..#.. ..... ' + LETTERS['И']
LETTERS['Ё'] = '.#.#. ..... ' + LETTERS['E']
LETTERS['É'] = '...#. ..#.. ..... ' + LETTERS['E']
LETTERS['Ó'] = '...#. ..#.. ..... ' + LETTERS['O']
LETTERS.update({ru: LETTERS[en] for ru, en in zip('АВЕКМНОРСТХ', 'ABEKMHOPCTX')})

TITLE_LETTERS = {
    'A': '''...###... ..#####.. ..##.##.. .##...##. .##...##. .##...##.
            ##.....## ######### ######### ##.....## ##.....## ##.....##''',
    'B': '''######. ####### ##...## ##...## ##...## ######.
            ######. ##...## ##...## ##...## ####### ######.''',
    'C': '''.#####. ####### ##...## ##..... ##..... ##.....
            ##..... ##..... ##..... ##...## ####### .#####.''',
    'E': '''####### ####### ##..... ##..... ##..... ######.
            ######. ##..... ##..... ##..... ####### #######''',
    'G': '''.######. ######## ##....## ##...... ##...... ##..####
            ##..#### ##....## ##....## ##....## ######## .######.''',
    'H': '''##...## ##...## ##...## ##...## ##...## #######
            ####### ##...## ##...## ##...## ##...## ##...##''',
    'I': '## ## ## ## ## ## ## ## ## ## ## ##',
    'K': '''##....## ##....## ##...##. ##..##.. ##.##... ####....
            ####.... ##.##... ##..##.. ##...##. ##....## ##....##''',
    'L': '''##.... ##.... ##.... ##.... ##.... ##....
            ##.... ##.... ##.... ##.... ###### ######''',
    'N': '''##...## ##...## ###..## ###..## ####.## ##.#.##
            ##.#.## ##.#### ##..### ##..### ##...## ##...##''',
    'O': '''.######. ######## ##....## ##....## ##....## ##....##
            ##....## ##....## ##....## ##....## ######## .######.''',
    'P': '''######. ####### ##...## ##...## ##...## #######
            ######. ##..... ##..... ##..... ##..... ##.....''',
    'R': '''######. ####### ##...## ##...## ##...## #######
            ######. ##.##.. ##.###. ##..##. ##...## ##...##''',
    'S': '''.#####. ####### ##...## ##..... ##..... ######.
            .###### .....## .....## ##...## ####### .#####.''',
    'T': '''######## ######## ...##... ...##... ...##... ...##...
            ...##... ...##... ...##... ...##... ...##... ...##...''',
    'З': '''.######. ######## ##....## ......## ......## ..#####.
            ..#####. ......## ......## ##....## ######## .######.''',
    'М': '''##......## ###....### ####..#### ##.####.## ##..##..## ##..##..##
            ##......## ##......## ##......## ##......## ##......## ##......##''',
    'Й': '''.##...##. ..#####.. .........
            ##.....## ##.....## ##....### ##...#### ##..##.## ##..##.##
            ##.##..## ##.##..## ####...## ###....## ##.....## ##.....##''',
}
TITLE_LETTERS.update({ru: TITLE_LETTERS[en] for ru, en in zip('АЕК', 'AEK')})

ARROW_TURNS = {'up': 0, 'right': 1, 'down': 2, 'left': 3}  # повороты на 90°

APPLE = '...BG.. .RRBRR. RPRRRRR RPRRRRR RRRRRRD .RRRRD. ..R.D..'


def apple_pattern(c, left=0, top=0):
    colors = {'R': c.RED, 'D': c.RED_DARK, 'P': c.PINK, 'G': c.GREEN, 'B': c.BROWN}
    return picture(APPLE, colors, left, top)


def picture(drawing, colors, left=0, top=0):
    """Переводит рисунок из символов (строки через пробел) в схему."""
    return {
        (left + x, top + y): colors[symbol]
        for y, row in enumerate(drawing.split())
        for x, symbol in enumerate(row)
        if symbol in colors
    }


def lettering(text, color, letters=LETTERS, gap=1, scale=1):
    """Схема надписи. Буквы стоят на одной линии, знак над «Й» выступает вверх."""
    glyphs = [letters[symbol].split() for symbol in text]
    height = max(map(len, glyphs))
    pattern, left = {}, 0
    for glyph in glyphs:
        top = height - len(glyph)
        for x, y in picture(' '.join(glyph), {'#': color}, left, top):
            for i in range(scale * scale):
                pattern[x * scale + i % scale, y * scale + i // scale] = color
        left += len(glyph[0]) + gap
    return pattern


def with_shadow(pattern, color):
    """Добавляет под схему такую же, сдвинутую на стежок вправо и вниз."""
    return {**{(x + 1, y + 1): color for x, y in pattern}, **pattern}


def frame_pattern(width, height, c):
    """Узорная рамка толщиной 4 стежка вокруг поля width×height.

    Узор повторяется через 5 стежков, поэтому стороны должны делиться на 5.
    """
    pattern = {}
    right, bottom = width + 7, height + 7

    def put(x, y, color):
        for a, b in ((x, y), (right - x, y), (x, bottom - y), (right - x, bottom - y)):
            pattern[a, b] = color

    def side(length, place):
        for i in range(length):
            place(i, 3, c.WHITE)
            if i % 5 == 2:
                place(i, 0, c.BLUE)
                place(i, 1, c.WHITE)
                place(i, 2, c.BLUE)
            elif i % 5 in (1, 3):
                place(i, 1, c.BLUE)

    side(width, lambda i, depth, color: put(4 + i, depth, color))
    side(height, lambda i, depth, color: put(depth, 4 + i, color))
    put(3, 3, c.WHITE)
    for x, y in ((0, 1), (1, 0), (2, 1), (1, 2)):
        put(x, y, c.GOLD)
    put(1, 1, c.WHITE)
    return pattern


def ribbon_pattern(width, color):
    """Лента из ромбов высотой 7 стежков; ширина должна делиться на 6."""
    pattern = {}
    for x in range(width):
        wave = (2, 1, 0, 0, 1, 2)[x % 6]
        for y in (wave, 4 - wave):
            pattern[x, y] = color
        if x % 6 in (2, 3):
            pattern[x, 2] = color
        pattern[x, 6] = color
    return pattern


def tree_pattern(c):
    """Яблоня для главного меню: половина рисуется, вторая — отражение."""
    middle = 23
    pattern = {}

    def put(x, y, color):
        pattern[middle + x, y] = pattern[middle - x, y] = color

    def leaf(x, y, dx, dy):
        for a, b, color in (
            (0, 0, c.GREEN), (1, 0, c.GREEN_DARK), (0, 1, c.GREEN), (1, 1, c.GREEN),
            (2, 1, c.GREEN_DARK), (1, 2, c.GREEN), (2, 2, c.GREEN),
        ):
            put(x + a * dx, y + b * dy, color)

    bark = shade(c.BROWN, -0.25)
    for y in range(7, 38):
        put(0, y, c.BROWN)
        if y > 21:
            put(1, y, bark)
        if y > 34:
            put(2, y, bark)
    # Верхние ветви идут по диагонали, нижние — вдвое положе; у ствола толще
    for i in range(1, 11):
        put(i, 25 - i, c.BROWN)
        if i < 6:
            put(i, 26 - i, bark)
    for i in range(1, 21):
        put(i, 32 - i // 2, c.BROWN)
        if i < 10:
            put(i, 33 - i // 2, bark)
    leaf(1, 16, 1, -1)
    leaf(4, 20, -1, -1)
    leaf(8, 16, -1, -1)
    leaf(7, 20, 1, -1)
    leaf(6, 28, 1, -1)
    leaf(12, 25, 1, -1)
    leaf(8, 30, 1, 1)
    leaf(14, 26, 1, 1)
    leaf(19, 24, 1, 1)
    for x in range(20):
        put(x, 38 if x % 4 < 2 else 39, c.BLUE)
        put(x, 39 if x % 4 < 2 else 38, c.WHITE)

    for x, y in ((10, 8), (20, 15)):
        for (a, b), color in apple_pattern(c, x - 3, y).items():
            put(a, b, color)
    pattern.update(apple_pattern(c, middle - 3))
    return pattern


# --- Рисование ---

def strand(surface, color, start, end, width):
    """Кусочек нити: толстая линия с круглыми концами."""
    (x1, y1), (x2, y2) = start, end
    length = math.hypot(x2 - x1, y2 - y1) or 1
    nx = (y1 - y2) / length * width / 2
    ny = (x2 - x1) / length * width / 2
    pygame.draw.polygon(surface, color, [
        (x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny),
    ])
    for point in (start, end):
        pygame.draw.circle(surface, color, point, width / 2)


def outline_point(rect, radius, distance):
    """Точка на контуре скруглённого прямоугольника на расстоянии distance."""
    x, y, w, h = rect
    corner = math.pi * radius / 2
    parts = (
        (w - 2 * radius, (x + radius, y), (1, 0), (x + w - radius, y + radius), -90),
        (h - 2 * radius, (x + w, y + radius), (0, 1), (x + w - radius, y + h - radius), 0),
        (w - 2 * radius, (x + w - radius, y + h), (-1, 0), (x + radius, y + h - radius), 90),
        (h - 2 * radius, (x, y + h - radius), (0, -1), (x + radius, y + radius), 180),
    )
    distance %= sum(part[0] + corner for part in parts)
    for side, start, step, center, angle in parts:
        if distance <= side:
            return start[0] + step[0] * distance, start[1] + step[1] * distance
        distance -= side
        if distance <= corner:
            turn = math.radians(angle + 90 * distance / corner)
            return (
                center[0] + math.cos(turn) * radius,
                center[1] + math.sin(turn) * radius,
            )
        distance -= corner
    return rect[0] + radius, rect[1]


def cached(method):
    """Запоминает готовые картинки, чтобы не рисовать их каждый кадр."""
    @wraps(method)
    def wrapper(self, *args):
        key = (method.__name__, *args)
        if key not in self.cache:
            self.cache[key] = method(self, *args)
        return self.cache[key]

    return wrapper


class Art:
    """Стиль «Вышивка» и основа остальных стилей."""

    c = Palette

    def __init__(self, unit):
        self.unit = unit  # размер стежка в пикселях
        # Во сколько раз крупнее рисуются фигуры перед сглаживанием
        self.smooth = 4 if unit < 12 else 2
        self.cache = {}

    def px(self, value):
        return round(value * self.unit)

    def render(self, width, height, tint, paint):
        """Рисует фигуру крупно и уменьшает, чтобы края были гладкими."""
        size = max(1, self.px(width)), max(1, self.px(height))
        big = pygame.Surface(
            (size[0] * self.smooth, size[1] * self.smooth), pygame.SRCALPHA
        )
        big.fill((*tint, 0))
        paint(big, self.unit * self.smooth)
        return self.finish(big, size)

    def finish(self, big, size):
        """Уменьшает крупный рисунок до нужного размера."""
        return pygame.transform.smoothscale(big, size)

    # --- Ткань ---

    @cached
    def weave(self, color):
        """Один квадратик канвы с отверстиями по углам."""
        gap = -0.1 if color == self.c.CARD else -0.2

        def paint(s, u):
            s.fill(shade(color, gap))
            block = s.get_rect().inflate(-u * 0.14, -u * 0.14)
            pygame.draw.rect(s, color, block, border_radius=round(u * 0.3))
            top = (block.x + u * 0.2, block.y, block.width - u * 0.4, u * 0.14)
            pygame.draw.rect(s, shade(color, 0.05), top)

        tile = self.render(1, 1, color, paint)
        return tile.convert(solid(tile.get_size()))

    def cover(self, surface, rect, color, origin=(0, 0)):
        """Застилает прямоугольник канвой; origin — начало сетки стежков."""
        u = self.unit
        tile = self.weave(color)
        old_clip = surface.get_clip()
        surface.set_clip(pygame.Rect(rect).clip(old_clip))
        x0 = rect[0] - (rect[0] - origin[0]) % u
        y0 = rect[1] - (rect[1] - origin[1]) % u
        surface.blits([
            (tile, (x, y))
            for x in range(x0, rect[0] + rect[2], u)
            for y in range(y0, rect[1] + rect[3], u)
        ], False)
        surface.set_clip(old_clip)

    def uneven(self, surface, strength):
        """Чуть меняет яркость отдельных нитей — ткань выглядит живой."""
        rng = Random(5)
        w, h = surface.get_size()
        for length, size, horizontal in ((h, (w, self.unit), 1), (w, (self.unit, h), 0)):
            strip = solid(size)
            for offset in range(0, length, self.unit):
                strip.fill(rng.choice(((0, 0, 0), (255, 255, 255))))
                strip.set_alpha(rng.randrange(strength))
                surface.blit(strip, (0, offset) if horizontal else (offset, 0))

    def vignette(self, size, strength):
        """Мягкое затемнение к краям."""
        side = 24
        small = pygame.Surface((side, side), pygame.SRCALPHA)
        half = (side - 1) / 2
        for x in range(side):
            for y in range(side):
                far = math.hypot((x - half) / half, (y - half) / half) / math.sqrt(2)
                small.set_at((x, y), (*self.c.SHADE, round(strength * ease(far * 1.3 - 0.3))))
        return pygame.transform.smoothscale(small, size)

    def field(self, cols, rows, image=None):
        """Игровое поле: ткань стиля или картинка image, переведённая в стиль."""
        cell = CELL * self.unit
        surface = solid((cols * cell, rows * cell))
        if image:
            self.draw_picture(surface, image, cols * CELL, rows * CELL)
            self.checker(surface, cols, rows)
        else:
            self.plain_field(surface, cols, rows)
        surface.blit(self.vignette(surface.get_size(), 60), (0, 0))
        return surface

    def plain_field(self, surface, cols, rows):
        """Канва с едва заметной шахматной сеткой клеток."""
        cell = CELL * self.unit
        for col in range(cols):
            for row in range(rows):
                color = self.c.CLOTH_ALT if (col + row) % 2 else self.c.CLOTH
                self.cover(surface, (col * cell, row * cell, cell, cell), color)
        self.uneven(surface, 6)

    def checker(self, surface, cols, rows, strength=16):
        """Сетка клеток поверх картинки: по ней видно, где повернуть."""
        cell = CELL * self.unit
        tile = solid((cell, cell))
        tile.fill((255, 255, 255))
        tile.set_alpha(strength)
        for col in range(cols):
            for row in range((col + 1) % 2, rows, 2):
                surface.blit(tile, (col * cell, row * cell))

    def draw_picture(self, surface, image, width, height):
        """Картинка, вышитая крестиком: один стежок — одна точка."""
        surface.blit(pygame.transform.smoothscale(image, surface.get_size()), (0, 0))
        points = pygame.transform.smoothscale(image, (width, height))
        threads = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        threads.blits([
            (self.stitch(tuple(v // 12 * 12 for v in points.get_at((x, y))[:3])),
             (x * self.unit, y * self.unit))
            for x in range(width) for y in range(height)
        ], False)
        threads.set_alpha(150)
        surface.blit(threads, (0, 0))

    @cached
    def shadow(self, width, height, blur, alpha):
        """Мягкая тень предмета width×height; центр совпадает с его центром."""
        scale = 4  # размытой тени хватает 4 пикселей на стежок
        margin = 2 * blur
        small = pygame.Surface(
            (round((width + 2 * margin) * scale), round((height + 2 * margin) * scale)),
            pygame.SRCALPHA,
        )
        small.fill((*self.c.SHADOW, 0))
        pygame.draw.rect(
            small, (*self.c.SHADOW, alpha),
            (margin * scale, margin * scale, width * scale, height * scale),
            border_radius=round(min(2.4, height * 0.3) * scale),
        )
        small = pygame.transform.gaussian_blur(small, round(blur * scale))
        return pygame.transform.smoothscale(
            small, (self.px(width + 2 * margin), self.px(height + 2 * margin))
        )

    # --- Вышивка ---

    @cached
    def stitch(self, color):
        return self.render(
            1, 1, shade(color, -0.3), lambda s, u: self.draw_stitch(s, u, color)
        )

    def draw_stitch(self, s, u, color):
        a, b, width = u * 0.2, u * 0.8, u * 0.34
        s.fill((*shade(color, -0.4), 130))
        strand(s, shade(color, -0.22), (a, a), (b, b), width)
        strand(s, shade(color, -0.42), (a, b), (b, a), width * 1.4)
        strand(s, color, (a, b), (b, a), width)
        strand(s, shade(color, 0.3), (a, b - u * 0.06), (b - u * 0.06, a), width * 0.3)

    def embroider(self, pattern):
        width = max(x for x, _ in pattern) + 1
        height = max(y for _, y in pattern) + 1
        u = self.unit
        surface = pygame.Surface((width * u, height * u), pygame.SRCALPHA)
        surface.blits([
            (self.stitch(color), (x * u, y * u)) for (x, y), color in pattern.items()
        ], False)
        return surface

    @cached
    def sign(self, text, color, scale=1):
        return self.embroider(lettering(text, color, scale=scale))

    @cached
    def logo(self, text):
        pattern = lettering(text, self.c.GOLD, TITLE_LETTERS, gap=2)
        return self.embroider(with_shadow(pattern, self.c.LOGO_SHADOW))

    @cached
    def icon(self, name, color):
        """Значки: pause, play, sound, muted, space и стрелки up, down, left, right."""
        def paint(s, u):
            def line(width, *points):
                points = [(x * u, y * u) for x, y in points]
                for start, end in zip(points, points[1:]):
                    strand(s, color, start, end, width * u)

            if name == 'pause':
                line(1.3, (2, 1.4), (2, 4.6))
                line(1.3, (4, 1.4), (4, 4.6))
            elif name == 'play':
                corners = (1.9, 1.3), (1.9, 4.7), (4.7, 3)
                pygame.draw.polygon(s, color, [(x * u, y * u) for x, y in corners])
                line(0.8, *corners, corners[0])
            elif name == 'space':
                line(0.6, (0.9, 2.7), (0.9, 4.1), (5.1, 4.1), (5.1, 2.7))
            elif name in ARROW_TURNS:
                def turned(x, y):
                    for _ in range(ARROW_TURNS[name]):
                        x, y = 6 - y, x
                    return x, y

                line(0.75, turned(3, 5), turned(3, 1.1))
                line(0.75, turned(1.3, 2.8), turned(3, 1.1), turned(4.7, 2.8))
            else:
                speaker = (0.7, 2.3), (1.5, 2.3), (2.7, 1.2), (2.7, 4.8), (1.5, 3.7), (0.7, 3.7)
                pygame.draw.polygon(s, color, [(x * u, y * u) for x, y in speaker])
                line(0.5, *speaker, speaker[0])
                if name == 'muted':
                    line(0.55, (3.9, 2.3), (5.3, 3.7))
                    line(0.55, (3.9, 3.7), (5.3, 2.3))
                    return
                for radius in (1.1, 2.3):
                    line(0.5, *(
                        (3 + radius * math.cos(i / 6), 3 + radius * math.sin(i / 6))
                        for i in range(-5, 6)
                    ))

        return self.render(6, 6, color, paint)

    @cached
    def towel(self, width, height):
        """Основа всех окон: в «Вышивке» это льняное полотенце с бахромой."""
        u = self.unit
        fringe = 3
        surface = pygame.Surface((width * u, (height + fringe) * u), pygame.SRCALPHA)
        self.draw_towel_edge(surface, width, height, fringe)
        cloth = solid((width * u, height * u))
        self.draw_towel_cloth(cloth, width, height)
        band = self.embroider(ribbon_pattern(width - 6, self.c.CARD_ACCENT))
        cloth.blit(band, (3 * u, 3 * u))
        cloth.blit(pygame.transform.flip(band, False, True), (3 * u, (height - 10) * u))
        self.draw_towel_rim(cloth)
        surface.blit(cloth, (0, 0))
        return surface

    def draw_towel_cloth(self, cloth, width, height):
        self.cover(cloth, cloth.get_rect(), self.c.CARD)
        self.uneven(cloth, 10)

    def draw_towel_rim(self, cloth):
        line = max(1, self.unit // 5)
        pygame.draw.rect(cloth, shade(self.c.CARD, -0.16), cloth.get_rect(), line)

    def draw_towel_edge(self, surface, width, height, fringe):
        """Бахрома по нижнему краю."""
        rng = Random(3)

        def paint(s, big):
            x = 0.4
            while x < width - 0.2:
                length = rng.uniform(1.9, 2.7)
                end = (x + rng.uniform(-0.25, 0.25)) * big, length * big
                for thickness, color in ((0.62, shade(self.c.CARD, -0.3)), (0.42, self.c.CARD)):
                    strand(s, color, (x * big, 0), end, thickness * big)
                x += 0.9

        threads = self.render(width, fringe, shade(self.c.CARD, -0.2), paint)
        surface.blit(threads, (0, height * self.unit))

    # --- Кнопки и надписи ---

    @cached
    def text(self, text, size, color):
        # Встроенный в pygame шрифт одинаков на всех системах
        return self.font(size).render(text, True, color)

    @cached
    def can_show(self, symbol):
        """Есть ли символ в шрифте; вместо незнакомых рисуется пустой квадратик."""
        if symbol.isspace():
            return symbol == ' '
        if not symbol.isprintable() or ord(symbol) > 0xFFFF:
            return False

        def look(text):
            return pygame.image.tobytes(self.font(6).render(text, True, (0, 0, 0)), 'RGBA')

        return look(symbol) != look('\uffff')

    @cached
    def font(self, size):
        return pygame.font.Font(None, max(8, self.px(size)))

    @cached
    def patch(self, width, height, style, lit=False, phase=0, plain=False):
        """Кнопка. phase (0–7) сдвигает строчку, plain — без строчки."""
        button = self.c.BUTTONS[style]
        radius = min(2.4, height * 0.3)
        return self.render(width, height, button[1], lambda s, u: self.draw_patch(
            s, u, width, height, button, radius, lit, phase, plain
        ))

    def draw_patch(self, s, u, width, height, button, radius, lit, phase, plain):
        fabric, edge, thread, _ = button
        if lit:
            fabric, thread = shade(fabric, 0.12), self.c.WHITE
        lip = 0.8
        corner = round(radius * u)
        rect = pygame.Rect(0, 0, round(width * u), round(height * u))
        pygame.draw.rect(s, edge, rect, border_radius=corner)
        rect.height -= round(lip * u)
        pygame.draw.rect(s, shade(fabric, 0.35), rect, border_radius=corner)
        rect.y += round(0.22 * u)
        rect.height -= round(0.22 * u)
        pygame.draw.rect(s, fabric, rect, border_radius=corner)
        if plain:
            return
        inset = 0.95
        line = inset, inset + 0.1, width - 2 * inset, height - lip - 2 * inset
        bend = max(0.5, radius - inset * 0.7)
        perimeter = 2 * (line[2] + line[3]) - (8 - 2 * math.pi) * bend
        count = round(perimeter / 2.1)
        for i in range(count):
            start = (i + phase / 8) * perimeter / count
            points = [
                tuple(v * u for v in outline_point(line, bend, start + shift))
                for shift in (0, 0.55, 1.1)
            ]
            strand(s, thread, points[0], points[1], u * 0.3)
            strand(s, thread, points[1], points[2], u * 0.3)

    @cached
    def plate(self, width, height, color):
        """Ровная скруглённая плашка."""
        return self.render(width, height, color, lambda s, u: pygame.draw.rect(
            s, color, s.get_rect(), border_radius=round(1.6 * u)
        ))

    @cached
    def sewing_button(self, lit):
        """Пуговица — ручка регулятора громкости."""
        size = 5.4 if lit else 4.8

        def paint(s, u):
            middle = size * u / 2
            center = (middle, middle)
            for radius, color in (
                (0.5, shade(self.c.GOLD, -0.4)), (0.46, self.c.GOLD), (0.36, shade(self.c.GOLD, -0.22)),
                (0.33, shade(self.c.GOLD, 0.16)),
            ):
                pygame.draw.circle(s, color, center, size * u * radius)
            gap = 0.6 * u
            for dx in (-gap, gap):
                for dy in (-gap, gap):
                    pygame.draw.circle(s, self.c.INK, (middle + dx, middle + dy), u * 0.36)
            for sign in (-1, 1):
                strand(
                    s, self.c.RED, (middle - gap, middle - gap * sign),
                    (middle + gap, middle + gap * sign), u * 0.32,
                )

        return self.render(size, size, shade(self.c.GOLD, -0.4), paint)

    # --- Яблоко ---

    @cached
    def apple(self, percent=100, gold=False):
        """Яблоко, смотанное из красной или золотой пряжи; percent — размер в процентах."""
        size = 5.4 * percent / 100
        skin, dark, light = self.c.RED, self.c.RED_DARK, self.c.PINK
        if gold:
            skin, dark, light = (255, 206, 64), (176, 112, 16), (255, 250, 214)

        def paint(s, _):
            u = s.get_width() / 5.4

            def at(x, y):
                return x * u, y * u

            strand(s, shade(self.c.BROWN, -0.3), at(2.75, 1.7), at(2.95, 0.5), u * 0.42)
            leaf = [at(*p) for p in ((2.9, 1.2), (3.4, 0.45), (4.6, 0.3), (4.0, 1.15))]
            pygame.draw.polygon(s, self.c.GREEN, leaf)
            pygame.draw.line(s, self.c.GREEN_DARK, at(2.95, 1.15), at(4.3, 0.5), round(u * 0.14))
            for grow, color in ((0.18, dark), (0, skin)):
                for x in (1.95, 3.45):
                    pygame.draw.circle(s, color, at(x, 2.85), (1.45 + grow) * u)
                pygame.draw.circle(s, color, at(2.7, 3.35), (1.62 + grow) * u)
            strands = (
                ((0.9, 2.5), (2.0, 3.6), (3.6, 4.4)), ((1.5, 1.9), (2.7, 3.1), (4.3, 3.8)),
                ((2.6, 2.0), (3.5, 2.8), (4.7, 3.1)), ((0.8, 3.5), (1.5, 4.2), (2.4, 4.7)),
            )
            for points in strands:
                line = [at(*p) for p in points]
                pygame.draw.lines(s, dark, False, line, round(u * 0.16))
            strand(s, light, at(1.3, 2.75), at(1.65, 2.15), u * 0.42)

        return self.render(size, size, dark, paint)

    # --- Путешествие ---

    @cached
    def star(self, percent=100, lit=True):
        """Звезда за уровень; lit=False — ещё не получена."""
        size = 6 * percent / 100
        skin, edge = (self.c.GOLD, (176, 112, 16)) if lit else (self.c.CARD_EMPTY, self.c.EMPTY)

        def paint(s, _):
            u = s.get_width() / 6
            for radius, color in ((2.95, edge), (2.3, skin)):
                points = []
                for i in range(10):
                    r = radius * (1 if i % 2 == 0 else 0.5) * u
                    angle = math.pi * (i / 5 - 0.5)
                    points.append((3 * u + r * math.cos(angle), 3.15 * u + r * math.sin(angle)))
                pygame.draw.polygon(s, color, points)

        return self.render(size, size, edge, paint)

    @cached
    def lock(self, color):
        def paint(s, u):
            pygame.draw.circle(s, color, (2.5 * u, 2.1 * u), 1.5 * u, round(0.6 * u))
            pygame.draw.rect(
                s, color, (0.6 * u, 2.2 * u, 3.8 * u, 2.6 * u), border_radius=round(0.5 * u)
            )

        return self.render(5, 5, color, paint)

    @cached
    def wall(self):
        """Камень на уровне путешествия."""
        def paint(s, u):
            whole = s.get_rect()
            pygame.draw.rect(s, (52, 44, 58), whole)
            stone = pygame.Rect(0.2 * u, 0.15 * u, 3.6 * u, 3.4 * u)
            pygame.draw.rect(s, (150, 138, 146), stone, border_radius=round(0.7 * u))
            pygame.draw.rect(
                s, (184, 173, 178), (0.5 * u, 0.4 * u, 3 * u, 1.5 * u),
                border_radius=round(0.6 * u),
            )
            strand(s, (112, 100, 112), (0.9 * u, 2.7 * u), (2.2 * u, 2.9 * u), 0.3 * u)

        return self.render(CELL, CELL, (52, 44, 58), paint)

    @cached
    def mover(self, picture, turn):
        """Препятствие, которое катается: мяч, снежок, ёж, огненный шар, машина, колесо."""
        def paint(s, u):
            center, spin = 2.3 * u, turn * math.tau / 8

            def spot(radius, angle):
                angle += spin
                return center + radius * u * math.cos(angle), center + radius * u * math.sin(angle)

            if picture == 'city':
                body = pygame.Rect(0.3 * u, 0.9 * u, 4 * u, 2.8 * u)
                pygame.draw.rect(s, (92, 66, 14), body, border_radius=round(0.7 * u))
                body = body.inflate(-0.5 * u, -0.5 * u)
                pygame.draw.rect(s, (250, 200, 62), body, border_radius=round(0.6 * u))
                pygame.draw.rect(
                    s, (60, 84, 116), (1.3 * u, 1.35 * u, 2 * u, 1.9 * u),
                    border_radius=round(0.4 * u),
                )
                for x in (0.75, 3.85):
                    for y in (1.5, 3.1):
                        pygame.draw.circle(s, (255, 246, 206), (x * u, y * u), 0.28 * u)
            elif picture in ('castle', 'swamp'):
                pygame.draw.circle(s, (54, 40, 34), (center, center), 2.1 * u)
                pygame.draw.circle(s, (170, 128, 84), (center, center), 1.8 * u)
                for i in range(4):
                    strand(s, (92, 64, 44), spot(1.8, i * math.tau / 4), (center, center), 0.45 * u)
                pygame.draw.circle(s, (54, 40, 34), (center, center), 0.55 * u)
            elif picture == 'forest':
                for i in range(12):
                    strand(s, (196, 160, 122), (center, center), spot(2.1, i * math.tau / 12), 0.5 * u)
                pygame.draw.circle(s, (134, 100, 78), (center, center), 1.45 * u)
                pygame.draw.circle(s, (226, 200, 168), spot(0.9, 0), 0.75 * u)
                pygame.draw.circle(s, (30, 26, 30), spot(1.5, 0), 0.32 * u)
            elif picture == 'volcano':
                for i in range(8):
                    strand(s, (222, 104, 36), (center, center), spot(2.1, i * math.tau / 8), 0.9 * u)
                pygame.draw.circle(s, (248, 172, 60), (center, center), 1.5 * u)
                pygame.draw.circle(s, (255, 236, 160), (center, center), 0.8 * u)
            elif picture == 'snow':
                pygame.draw.circle(s, (108, 132, 172), (center, center), 2 * u)
                pygame.draw.circle(s, (240, 246, 252), (center, center), 1.75 * u)
                for i in range(3):
                    pygame.draw.circle(s, (190, 208, 230), spot(0.95, i * math.tau / 3), 0.4 * u)
            else:
                pygame.draw.circle(s, (34, 36, 48), (center, center), 2 * u)
                pygame.draw.circle(s, (246, 246, 242), (center, center), 1.75 * u)
                pygame.draw.circle(s, (34, 36, 48), (center, center), 0.6 * u)
                for i in range(5):
                    pygame.draw.circle(s, (34, 36, 48), spot(1.45, i * math.tau / 5), 0.36 * u)

        return self.render(4.6, 4.6, (60, 50, 56), paint)

    @cached
    def mud(self):
        """Клетка грязи: по ней змейка ползёт медленнее."""
        def paint(s, u):
            s.fill((74, 54, 42, 235))
            for x, y, radius in ((1.1, 1.2, 0.7), (2.9, 2.5, 0.9), (0.9, 3.1, 0.5)):
                pygame.draw.circle(s, (104, 78, 58), (x * u, y * u), radius * u)
                pygame.draw.circle(s, (60, 44, 36), (x * u, y * u), radius * 0.6 * u)

        return self.render(CELL, CELL, (74, 54, 42), paint)

    @cached
    def glow(self, radius):
        """Круг света в темноте: прозрачный в середине, тёмный по краям."""
        size = 2 * radius * CELL
        small = pygame.Surface((96, 96), pygame.SRCALPHA)
        for x in range(96):
            for y in range(96):
                far = math.hypot(x - 47.5, y - 47.5) / 47.5
                small.set_at((x, y), (*DARK, round(255 * ease(max(0.0, min(1.0, far * 1.9 - 0.9))))))
        return pygame.transform.smoothscale(small, (self.px(size), self.px(size)))

    @cached
    def gate(self, shut):
        """Клетка шлюза: закрытая перегорожена, открытая только отмечена."""
        color = self.c.BLUE

        def paint(s, u):
            if not shut:
                for x, y in ((0, 0), (3, 0), (0, 3), (3, 3)):
                    pygame.draw.rect(s, color, (x * u, y * u, u, u))
                return
            pygame.draw.rect(s, shade(color, -0.45), s.get_rect(), border_radius=round(0.5 * u))
            for y in (1, 3):
                strand(s, color, (0.7 * u, y * u), (3.3 * u, y * u), 1.1 * u)

        return self.render(CELL, CELL, color, paint)

    # --- Реакции ---

    @cached
    def reaction(self, number):
        """Смайлик: 0 — смех, 1 — удивление, 2 — слёзы, 3 — сердце."""
        skin, edge, tear = (255, 214, 72), (160, 96, 20), (92, 178, 246)

        def paint(s, u):
            def at(x, y):
                return x * u, y * u

            def arc(color, width, x, y, radius, start, end):
                points = [
                    at(x + radius * math.cos(a), y + radius * math.sin(a))
                    for a in (start + (end - start) * i / 10 for i in range(11))
                ]
                for a, b in zip(points, points[1:]):
                    strand(s, color, a, b, width * u)

            if number == 3:
                for grow, color in ((0.3, (150, 24, 48)), (0, (238, 64, 84))):
                    for x in (2.25, 3.95):
                        pygame.draw.circle(s, color, at(x, 2.5), (1.15 + grow) * u)
                    body = (1.2, 3.0), (3.1, 5.1), (5.0, 3.0), (3.1, 2.0)
                    pygame.draw.polygon(s, color, [at(*p) for p in body])
                    for a, b in zip(body, body[1:3]):
                        strand(s, color, at(*a), at(*b), (0.3 + 2 * grow) * u)
                strand(s, (255, 190, 196), at(1.75, 2.3), at(2.2, 1.9), 0.4 * u)
                return
            pygame.draw.circle(s, edge, at(3.1, 3.1), 2.9 * u)
            pygame.draw.circle(s, skin, at(3.1, 3.1), 2.6 * u)
            ink = (62, 40, 20)
            if number == 0:
                for x in (2.1, 4.1):
                    arc(ink, 0.36, x, 2.6, 0.55, math.pi, math.tau)
                pygame.draw.circle(
                    s, ink, at(3.1, 3.4), 1.5 * u,
                    draw_bottom_left=True, draw_bottom_right=True,
                )
                pygame.draw.circle(s, (238, 92, 92), at(3.1, 4.35), 0.5 * u)
            elif number == 1:
                for x in (2.1, 4.1):
                    pygame.draw.circle(s, (255, 255, 255), at(x, 2.4), 0.72 * u)
                    pygame.draw.circle(s, ink, at(x, 2.4), 0.36 * u)
                pygame.draw.ellipse(s, ink, (2.4 * u, 3.5 * u, 1.4 * u, 1.7 * u))
            else:
                for x in (2.1, 4.1):
                    arc(ink, 0.36, x, 2.2, 0.5, 0, math.pi)
                    strand(s, tear, at(x, 3.0), at(x, 4.8), 0.62 * u)
                arc(ink, 0.36, 3.1, 4.9, 0.85, math.pi * 1.15, math.pi * 1.85)

        return self.render(6.2, 6.2, edge, paint)

    # --- Бонусы ---

    @cached
    def bonus(self, kind, percent=100):
        """Банан, мина, лимон, золотое яблоко, какашка или хвост; percent — размер в процентах."""
        if kind == 'gold':
            return self.apple(percent, True)
        size = 5.4 * percent / 100
        edge = {
            'banana': (150, 96, 20), 'mine': (24, 26, 38), 'lemon': (128, 128, 20),
            'poop': (70, 38, 18), 'tail': (148, 77, 26),
        }[kind]

        def paint(s, _):
            u = s.get_width() / 5.4

            def at(x, y):
                return x * u, y * u

            {
                'banana': self.draw_banana, 'mine': self.draw_mine,
                'lemon': self.draw_lemon, 'poop': self.draw_poop, 'tail': self.draw_tail,
            }[kind](s, u, at, edge)

        return self.render(size, size, edge, paint)

    @staticmethod
    def draw_banana(s, u, at, edge):
        # Дуга из кружков: толстая посередине и тонкая на концах
        arc = [
            (2.0 + 2.2 * math.cos(a / 10), 1.4 + 2.5 * math.sin(a / 10), a)
            for a in range(-1, 24)
        ]
        for grow, color in ((0.24, edge), (0, (255, 220, 70))):
            for x, y, a in arc:
                thick = 0.42 + 0.55 * math.sin(math.pi * (a + 1) / 24)
                pygame.draw.circle(s, color, at(x + 0.3, y + 0.5), (thick + grow) * u)
        for x, y, a in arc[7:18]:
            pygame.draw.circle(s, (255, 242, 160), at(x + 0.02, y + 0.12), 0.18 * u)
        for x, y, _ in (arc[0], arc[-1]):
            pygame.draw.circle(s, (110, 72, 24), at(x + 0.3, y + 0.5), 0.42 * u)

    @staticmethod
    def draw_mine(s, u, at, edge):
        steel, rim = (92, 98, 122), (214, 220, 236)
        # Светлый контур: чёрную мину видно и на тёмном поле
        for grow, color in ((0.26, rim), (0, edge)):
            for i in range(8):
                angle = i * math.tau / 8
                tip = 2.7 + 2.2 * math.cos(angle), 2.7 + 2.2 * math.sin(angle)
                strand(s, color, at(2.7, 2.7), at(*tip), (0.5 + 2 * grow) * u)
            pygame.draw.circle(s, color, at(2.7, 2.7), (1.6 + grow) * u)
        pygame.draw.circle(s, steel, at(2.45, 2.45), 1.05 * u)
        pygame.draw.circle(s, edge, at(2.65, 2.65), 0.95 * u)
        pygame.draw.circle(s, (255, 150, 60), at(2.7, 2.7), 0.5 * u)

    @staticmethod
    def draw_tail(s, u, at, edge):
        """Кончик хвоста и звёздочки кражи."""
        colors = [(252, 186, 58)] * 2 + [(244, 240, 226)] + [(228, 118, 40)] * 2
        points = [(0.9 + i * 0.62, 4.3 - i * 0.62, 1.05 - i * 0.17) for i in range(5)]
        for grow in (0.24, 0):
            for (x, y, radius), color in zip(points, colors):
                pygame.draw.circle(s, color if not grow else edge, at(x, y), (radius + grow) * u)
        for start, end in (((3.9, 0.9), (4.3, 0.3)), ((4.3, 1.6), (5.0, 1.3)),
                           ((3.2, 0.9), (3.1, 0.3)), ((4.3, 2.4), (4.95, 2.6))):
            strand(s, (255, 236, 130), at(*start), at(*end), 0.3 * u)

    @staticmethod
    def draw_poop(s, u, at, edge):
        tiers = ((4.15, 1.55, 0.8), (3.05, 1.05, 0.72), (2.05, 0.5, 0.62))
        for grow, color in ((0.24, edge), (0, (150, 92, 48))):
            for y, reach, thick in tiers:
                strand(s, color, at(2.7 - reach, y), at(2.7 + reach, y), 2 * (thick + grow) * u)
            strand(s, color, at(2.8, 1.6), at(3.2, 0.75), (0.5 + 2 * grow) * u)
        for y, reach, _ in tiers[:2]:
            strand(s, (188, 128, 76), at(2.6 - reach, y - 0.3), at(2.9, y - 0.38), 0.24 * u)
        for x in (2.0, 3.4):
            pygame.draw.circle(s, (255, 255, 255), at(x, 3.3), 0.5 * u)
            pygame.draw.circle(s, (40, 24, 14), at(x + 0.08, 3.36), 0.26 * u)
        strand(s, (40, 24, 14), at(2.2, 4.3), at(3.2, 4.3), 0.26 * u)

    @staticmethod
    def draw_lemon(s, u, at, edge):
        for grow, color in ((0.22, edge), (0, (238, 240, 76))):
            strand(s, color, at(0.75, 3.5), at(4.65, 1.9), (0.8 + 2 * grow) * u)
            for x, y, r in ((2.05, 3.0, 1.35), (2.7, 2.7, 1.55), (3.35, 2.4, 1.35)):
                pygame.draw.circle(s, color, at(x, y), (r + grow) * u)
        strand(s, (252, 253, 190), at(1.75, 2.45), at(2.55, 1.9), 0.36 * u)
        leaf = [at(*p) for p in ((4.2, 1.7), (4.1, 0.7), (5.1, 0.35), (5.05, 1.3))]
        pygame.draw.polygon(s, (112, 186, 98), leaf)

    # --- Змейка ---

    ANGLES = 64

    @cached
    def segment(self, color, percent, angle):
        """Одно звено тела, повёрнутое по ходу движения."""
        u = self.unit * self.smooth
        side = round(4.4 * u)
        big = pygame.Surface((side, side), pygame.SRCALPHA)
        big.fill((*shade(color, -0.4), 0))
        self.draw_segment(big, u, color)
        if angle:
            big = pygame.transform.rotate(big, -angle * 360 / self.ANGLES)
        scale = percent / 100 / self.smooth
        size = max(1, round(big.get_width() * scale)), max(1, round(big.get_height() * scale))
        return self.finish(big, size)

    @cached
    def trace(self, color, percent, angle, alpha):
        """Полупрозрачная петля шлейфа, который тянется за хвостом."""
        loop = self.segment(color, percent, angle).copy()
        loop.set_alpha(alpha)
        return loop

    def draw_segment(self, big, u, color):
        """Вязаная петля шнурка."""
        c = big.get_width() / 2
        for sign in (-1, 1):
            back = (c - 0.75 * u, c + 0.42 * u * sign)
            front = (c + 0.55 * u, c + 1.05 * u * sign)
            strand(big, shade(color, -0.42), back, front, u * 1.42)
            strand(big, color, back, front, u * 1.12)
            lift = (0, -0.18 * u * sign)
            strand(
                big, shade(color, 0.32), (back[0] + 0.3 * u, back[1] + lift[1]),
                (front[0], front[1] + lift[1]), u * 0.24,
            )

    def segment_angle(self, angle):
        return angle

    def head_angle(self, angle):
        return angle

    @cached
    def blob(self, radius):
        """Тень под одной петлёй."""
        color = shade(self.c.CLOTH_DARK, -0.45)

        def paint(s, u):
            pygame.draw.circle(s, (*color, 150), (radius * u, radius * u), radius * u)

        return self.render(radius * 2, radius * 2, color, paint)

    @cached
    def head(self, angle, mood, tongue, snake='coral'):
        """Голова змейки. mood: open — глаза открыты, blink — моргает, dead."""
        skin = SNAKES[snake]
        u = self.unit * self.smooth
        side = round(9 * u)
        big = pygame.Surface((side, side), pygame.SRCALPHA)
        edge = skin.edge
        big.fill((*edge, 0))

        def at(x, y):
            return side / 2 + x * u, side / 2 + y * u

        def disc(color, x, y, radius):
            pygame.draw.circle(big, color, at(x, y), radius * u)

        if tongue:
            strand(big, skin.tongue, at(1.8, 0), at(3.4, 0), u * 0.36)
            for y in (-0.5, 0.5):
                strand(big, skin.tongue, at(3.4, 0), at(4.1, y), u * 0.32)
        if skin.extra == 'hood':
            for grow, color in ((0.2, edge), (0, skin.bands[6])):
                for y in (-1, 1):
                    disc(color, -1.7, 1.35 * y, 1.6 + grow)
            for y in (-1, 1):
                disc(skin.mark, -1.9, 1.75 * y, 0.5)
        for grow, color in ((0.2, edge), (0, skin.head)):
            disc(color, -0.35, 0, 2.15 + grow)
            disc(color, 1.05, 0, 1.55 + grow)
            for y in (-1, 1):
                disc(color, 0.35, 0.62 * y, 1.6 + grow)
        self.draw_head_mark(big, skin, at, disc, u)
        for y in (-1, 1):
            if mood == 'dead':
                for sign in (-1, 1):
                    strand(
                        big, self.c.INK, at(0.3, 1.25 * y - 0.45 * sign),
                        at(1.2, 1.25 * y + 0.45 * sign), u * 0.34,
                    )
            elif mood == 'blink':
                strand(big, self.c.INK, at(0.75, 0.8 * y), at(0.75, 1.7 * y), u * 0.3)
            elif skin.extra == 'skull':
                disc(SOOT, 0.75, 1.2 * y, 0.92)
                disc((150, 226, 206), 0.95, 1.2 * y, 0.36)
            else:
                disc(edge, 0.75, 1.25 * y, 0.95)
                disc((250, 248, 240), 0.75, 1.25 * y, 0.82)
                if skin.extra == 'slit':
                    strand(big, INK_EYE, at(0.55, 1.22 * y), at(1.35, 1.22 * y), u * 0.42)
                else:
                    disc(INK_EYE, 1.0, 1.2 * y, 0.5)
                    disc((250, 248, 240), 1.15, 1.2 * y - 0.18, 0.16)
            disc(edge, 2.1, 0.42 * y, 0.15)
        big = pygame.transform.rotate(big, -angle * 5)
        size = big.get_width() // self.smooth, big.get_height() // self.smooth
        return self.finish(big, size)

    @staticmethod
    def draw_head_mark(big, skin, at, disc, u):
        """Узор на затылке или украшение."""
        if skin.extra == 'crown':
            gold, dark = skin.mark, shade(skin.mark, -0.4)
            for color, width in ((dark, 0.62), (gold, 0.36)):
                points = [
                    (-0.7, -1.3), (-2.0, -1.2), (-1.3, -0.6), (-2.3, 0),
                    (-1.3, 0.6), (-2.0, 1.2), (-0.7, 1.3), (-0.7, -1.3),
                ]
                pygame.draw.polygon(big, gold, [at(*p) for p in points])
                for start, end in zip(points, points[1:]):
                    strand(big, color, at(*start), at(*end), width * u)
            disc((255, 122, 150), -1.1, 0, 0.32)
        elif skin.extra == 'skull':
            for y in (-0.5, 0, 0.5):
                strand(big, skin.mark, at(2.0, y), at(2.5, y), 0.16 * u)
            strand(big, skin.mark, at(-1.9, 0), at(-0.9, 0.25), 0.2 * u)
        else:
            for x, y, color in (
                (-1.5, 0, (250, 248, 240)), (-0.9, -0.6, skin.mark), (-0.9, 0.6, skin.mark),
                (-0.9, 0, (250, 248, 240)),
            ):
                disc(color, x, y, 0.3)
            if skin.extra == 'blush':
                for y in (-1, 1):
                    disc((255, 104, 150), 1.95, 1.05 * y, 0.34)

    def draw_snake(
        self, target, origin, trail, progress, length, time, bulges=(), dead=False,
        snake='coral',
    ):
        """Рисует змейку.

        trail — клетки, по которым прошла голова, от старых к новым (хотя бы две).
        progress — какую часть пути до последней клетки голова уже прошла.
        length — длина в клетках, может быть дробной, пока змейка растёт.
        """
        cell = CELL * self.unit
        last = len(trail) - 1
        settled = ease(progress)

        def locate(s):
            """Точка и направление на пути; s = i — центр клетки trail[i]."""
            i = min(last, max(0, math.floor(s + 0.5)))
            offset = s - i
            x, y = trail[i]
            before = after = None
            if i > 0:
                before = x - trail[i - 1][0], y - trail[i - 1][1]
            if i < last:
                after = trail[i + 1][0] - x, trail[i + 1][1] - y
            before, after = before or after, after or before
            dx, dy = after if offset >= 0 else before
            px, py = x + dx * offset, y + dy * offset
            if before == after:
                return px, py, dx, dy
            # Поворот скругляется по дуге. Голова проходит его через центр
            # клетки, а дуга выпрямляет тело, пока голова удаляется.
            weight = settled if i == last - 1 else 1
            turn = (offset + 0.5) * math.pi / 2
            sin, cos = math.sin(turn), math.cos(turn)
            ax = x + (after[0] - before[0] - after[0] * cos + before[0] * sin) / 2
            ay = y + (after[1] - before[1] - after[1] * cos + before[1] * sin) / 2
            tx, ty = after[0] * sin + before[0] * cos, after[1] * sin + before[1] * cos
            return (
                px + (ax - px) * weight, py + (ay - py) * weight,
                dx + (tx - dx) * weight, dy + (ty - dy) * weight,
            )

        def to_pixels(x, y):
            return origin[0] + (x + 0.5) * cell, origin[1] + (y + 0.5) * cell

        front = last - 1 + progress
        # Кончик хвоста доходит до края своей клетки, а у совсем короткой
        # змейки — чуть дальше, чтобы его не закрывала голова
        end = length - 1 + 0.55 + max(0, 0.65 - 0.2 * (length - 1))
        bands = SNAKES[snake].bands
        shadows, loops = [], []
        drop = self.unit * 0.55
        # Шлейф за хвостом: только для красоты, змейка его не занимает
        for i in range(math.floor((end + TRACE) * CELL), math.floor(end * CELL), -1):
            distance = i / CELL
            if distance > front:
                continue  # там змейка ещё не ползла
            x, y, dx, dy = locate(front - distance)
            x, y = to_pixels(x, y)
            left = 1 - (distance - end) / TRACE
            angle = round(math.atan2(dy, dx) / math.tau * self.ANGLES) % self.ANGLES
            loop = self.trace(
                bands[i % len(bands)], 20 + round(left * 4) * 5, self.segment_angle(angle),
                round(left * 8) * 25,
            )
            loops.append((loop, (x - loop.get_width() / 2, y - loop.get_height() / 2)))
        for i in range(math.ceil(end * CELL), 0, -1):
            distance = i / CELL
            if distance > end:
                continue
            x, y, dx, dy = locate(front - distance)
            x, y = to_pixels(x, y)
            size = min(1.0, 0.42 + (end - distance) * 0.55)
            for bulge in bulges:
                size += 0.32 * math.exp(-((distance - bulge) / 0.55) ** 2)
            percent = round(size * 20) * 5
            color = bands[i % len(bands)]
            angle = round(math.atan2(dy, dx) / math.tau * self.ANGLES) % self.ANGLES
            loop = self.segment(color, percent, self.segment_angle(angle))
            loops.append((loop, (x - loop.get_width() / 2, y - loop.get_height() / 2)))
            blob = self.blob(round(1.85 * percent / 100, 2))
            half = blob.get_width() / 2
            shadows.append((blob, (x - half + drop / 2, y - half + drop)))
        x, y, dx, dy = locate(front)
        x, y = to_pixels(x, y)
        blob = self.blob(2.2)
        half = blob.get_width() / 2
        shadows.append((blob, (x - half + drop / 2, y - half + drop)))
        target.blits(shadows, False)
        target.blits(loops, False)

        # На повороте голова доворачивается плавно, а не рывком
        if last > 1:
            before = (
                trail[-2][0] - trail[-3][0], trail[-2][1] - trail[-3][1]
            )
            weight = ease(progress * 1.6)
            dx = before[0] + (dx - before[0]) * weight
            dy = before[1] + (dy - before[1]) * weight
        angle = self.head_angle(round(math.degrees(math.atan2(dy, dx)) / 5) % 72)
        mood = 'dead' if dead else 'blink' if time % 3.7 < 0.13 else 'open'
        head = self.head(angle, mood, not dead and time % 2.3 < 0.35, snake)
        target.blit(head, (x - head.get_width() / 2, y - head.get_height() / 2))
