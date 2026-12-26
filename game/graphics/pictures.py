"""Картинки для игрового поля.

Картинка рисуется один раз в обычном виде, а стиль игры сам переводит её
в вышивку, пиксели, неон или бумагу (Art.draw_picture). Координаты заданы
в стежках: поле — 80×120. Красного здесь нет: красное на поле — только яблоко.
"""
import math
from random import Random

import pygame

from game import paths
from game.graphics.art import mix, strand
from game.graphics.solid import solid

SCALE = 4  # пикселей на стежок в исходной картинке
WIDTH, HEIGHT = 80, 120


class Canvas:
    def __init__(self):
        self.surface = solid((WIDTH * SCALE, HEIGHT * SCALE))

    def gradient(self, *colors):
        """Вертикальный переход через несколько цветов."""
        height = self.surface.get_height()
        for y in range(height):
            position = y / height * (len(colors) - 1)
            i = min(int(position), len(colors) - 2)
            color = mix(colors[i], colors[i + 1], position - i)
            self.surface.fill(color, (0, y, self.surface.get_width(), 1))

    def circle(self, color, x, y, radius):
        pygame.draw.circle(self.surface, color, (x * SCALE, y * SCALE), radius * SCALE)

    def ellipse(self, color, x, y, width, height):
        """Эллипс с центром в точке x, y."""
        rect = pygame.Rect(0, 0, round(width * SCALE), round(height * SCALE))
        rect.center = x * SCALE, y * SCALE
        pygame.draw.ellipse(self.surface, color, rect)

    def polygon(self, color, *points):
        pygame.draw.polygon(self.surface, color, [(x * SCALE, y * SCALE) for x, y in points])

    def line(self, color, width, *points):
        points = [(x * SCALE, y * SCALE) for x, y in points]
        for start, end in zip(points, points[1:]):
            strand(self.surface, color, start, end, width * SCALE)

    def hill(self, color, top, height, length, shift):
        """Волнистая полоса от линии top до низа картинки."""
        crest = [
            (x, top + height * math.sin(x / length + shift)) for x in range(-1, WIDTH + 2)
        ]
        self.polygon(color, *crest, (WIDTH + 1, HEIGHT + 1), (-1, HEIGHT + 1))


def pitch(canvas):
    """Футбольное поле из первой версии игры."""
    image = pygame.image.load(paths.image('pitch.jpg'))
    pygame.transform.smoothscale(
        image.convert(canvas.surface), canvas.surface.get_size(), canvas.surface
    )


def meadow(canvas):
    rng = Random(4)
    canvas.gradient((58, 112, 62), (44, 94, 56))
    for i in range(6):
        color = (52, 106, 58) if i % 2 else (64, 120, 64)
        canvas.hill(color, 8 + i * 20, 3, 11 + i, i * 1.7)
    # Тропинка
    path = [(16 + 30 * math.sin(y / 26), y) for y in range(-4, 126, 2)]
    canvas.line((112, 104, 74), 7, *path)
    canvas.line((128, 120, 86), 5, *path)
    for _ in range(90):
        x, y = rng.uniform(1, 79), rng.uniform(2, 118)
        for lean in (-0.8, 0, 0.8):
            canvas.line((84, 142, 76), 0.35, (x, y), (x + lean, y - 1.8))
    for _ in range(34):
        x, y = rng.uniform(3, 77), rng.uniform(3, 117)
        color = rng.choice(((214, 214, 200), (206, 184, 96), (156, 150, 206)))
        for i in range(5):
            angle = i * math.tau / 5
            canvas.circle(color, x + math.cos(angle), y + math.sin(angle), 0.8)
        canvas.circle((170, 130, 60), x, y, 0.6)


def ocean(canvas):
    rng = Random(8)
    canvas.gradient((44, 120, 150), (26, 84, 128), (16, 50, 96), (14, 38, 78))
    # Лучи света
    for x, width in ((8, 9), (30, 6), (52, 11)):
        canvas.polygon(
            (46, 118, 150), (x, 0), (x + width, 0), (x + width + 16, 46), (x + 12, 46)
        )
    for y in range(6, 100, 9):
        shift = rng.uniform(0, 6)
        for x in range(0, 80, 20):
            wave = [
                (x + shift + i, y + 0.7 * math.sin(i / 1.4)) for i in range(9)
            ]
            canvas.line(mix((74, 150, 176), (32, 70, 118), y / 100), 0.4, *wave)
    canvas.hill((74, 82, 104), 108, 2, 9, 0)
    canvas.hill((94, 98, 112), 113, 1.5, 13, 2)
    for x, height, color in (
        (7, 26, (44, 116, 92)), (12, 18, (56, 134, 100)), (70, 30, (44, 116, 92)),
        (75, 20, (56, 134, 100)), (40, 13, (44, 116, 92)),
    ):
        stem = [(x + 1.6 * math.sin(i / 3), 114 - i) for i in range(height)]
        canvas.line(color, 1.6, *stem)
    for x, color in ((24, (146, 110, 160)), (56, (176, 134, 104))):
        for lean in (-5, -2, 2, 5):
            canvas.line(color, 1.5, (x, 114), (x + lean * 0.7, 108), (x + lean, 102 + abs(lean)))
    for _ in range(9):
        x, y = rng.uniform(10, 70), rng.uniform(16, 92)
        side = rng.choice((-1, 1))
        color = rng.choice(((176, 164, 92), (110, 168, 180), (140, 134, 186)))
        tail = x - 4.6 * side
        canvas.polygon(color, (x - 2.2 * side, y), (tail, y - 1.6), (tail, y + 1.6))
        canvas.ellipse(color, x, y, 6, 3.2)
        canvas.circle((20, 40, 70), x + 1.7 * side, y - 0.3, 0.35)
    for _ in range(26):
        x, y = rng.uniform(2, 78), rng.uniform(4, 104)
        canvas.circle((92, 154, 180), x, y, rng.uniform(0.4, 1))


def desert(canvas):
    rng = Random(6)
    canvas.gradient((96, 78, 122), (164, 108, 112), (182, 130, 98))
    canvas.circle((220, 176, 126), 58, 17, 8)
    canvas.circle((232, 196, 146), 58, 17, 6)
    for i, color in enumerate((
        (150, 104, 92), (164, 116, 90), (152, 104, 78), (166, 118, 84), (146, 100, 70),
    )):
        canvas.hill(color, 34 + i * 19, 4, 12 + i * 2, i * 2.1)
        for j in range(3):
            y = 41 + i * 19 + j * 4
            ripple = [
                (x, y + 1.6 * math.sin(x / (12 + i * 2) + i * 2.1))
                for x in range(6 + j * 9, 58 + j * 6, 2)
            ]
            canvas.line(mix(color, (255, 220, 170), 0.12), 0.4, *ripple)
    for x, y, size in ((12, 58, 1.2), (66, 74, 1.5), (24, 98, 1.3), (54, 112, 0.9)):
        dark, light = (58, 96, 72), (76, 118, 84)
        for color, width in ((dark, 3.2), (light, 1.8)):
            canvas.line(color, width * size, (x, y), (x, y - 11 * size))
            canvas.line(
                color, width * size * 0.75, (x, y - 4 * size), (x - 4 * size, y - 4 * size),
                (x - 4 * size, y - 8 * size),
            )
            canvas.line(
                color, width * size * 0.75, (x, y - 5.5 * size), (x + 4 * size, y - 5.5 * size),
                (x + 4 * size, y - 9 * size),
            )
    for _ in range(16):
        canvas.ellipse((124, 88, 76), rng.uniform(4, 76), rng.uniform(46, 118), 2.6, 1.4)


def space(canvas):
    rng = Random(11)
    canvas.gradient((20, 18, 50), (36, 24, 72), (22, 26, 66), (12, 14, 40))
    # Туманность из полупрозрачных пятен
    cloud = pygame.Surface(canvas.surface.get_size(), pygame.SRCALPHA)
    for _ in range(60):
        x = rng.gauss(40, 16)
        y = 60 + (x - 40) * 1.3 + rng.gauss(0, 9)
        color = rng.choice(((92, 56, 132), (56, 70, 148), (112, 60, 120)))
        spot = pygame.Surface(cloud.get_size(), pygame.SRCALPHA)
        pygame.draw.circle(spot, (*color, 34), (x * SCALE, y * SCALE), rng.uniform(5, 13) * SCALE)
        cloud.blit(spot, (0, 0))
    canvas.surface.blit(cloud, (0, 0))
    for _ in range(130):
        size = rng.choice((0.25, 0.3, 0.45))
        color = rng.choice(((190, 196, 226), (150, 160, 210), (206, 190, 160)))
        canvas.circle(color, rng.uniform(0, 80), rng.uniform(0, 120), size)
    for x, y, radius, color in (
        (62, 24, 10, (150, 112, 84)), (15, 90, 7, (64, 122, 142)), (66, 101, 4.5, (128, 116, 164)),
    ):
        canvas.circle(shade_dark(color), x, y, radius)
        canvas.circle(color, x - radius * 0.14, y - radius * 0.14, radius * 0.84)
        for i in range(3):
            canvas.ellipse(
                mix(color, (255, 255, 255), 0.14), x - radius * 0.15,
                y - radius * 0.45 + i * radius * 0.36, radius * (1.1 - i * 0.12), radius * 0.13,
            )
    ring = [
        (62 + 15 * math.cos(a / 20), 24 + 4.2 * math.sin(a / 20) - 5 * math.cos(a / 20))
        for a in range(-12, 76)
    ]
    canvas.line((186, 164, 130), 0.9, *ring)
    canvas.line((206, 206, 220), 0.5, (14, 20), (25, 13))
    canvas.circle((230, 230, 236), 13.4, 20.4, 0.9)


def snow(canvas):
    rng = Random(21)
    canvas.gradient((96, 116, 158), (128, 150, 186), (150, 172, 202))
    for i in range(6):
        color = (142, 164, 196) if i % 2 else (156, 178, 206)
        canvas.hill(color, 16 + i * 19, 4, 13 + i, i * 1.9)
    for x, y, size in ((11, 40, 1), (68, 34, 1.2), (70, 78, 1), (9, 92, 1.2), (44, 58, 0.8)):
        canvas.line((92, 78, 84), 1.4 * size, (x, y), (x, y - 3 * size))
        for i in range(3):
            top, wide = y - (6 + i * 3.4) * size, (5.4 - i * 1.4) * size
            canvas.polygon(
                (70, 110, 116), (x - wide, top + 4.4 * size), (x + wide, top + 4.4 * size),
                (x, top - 1.6 * size),
            )
            canvas.polygon(
                (196, 212, 230), (x - wide * 0.45, top + 1.2 * size),
                (x + wide * 0.45, top + 1.2 * size), (x, top - 1.6 * size),
            )
    for _ in range(120):
        canvas.circle((206, 220, 236), rng.uniform(1, 79), rng.uniform(1, 119),
                      rng.choice((0.3, 0.45, 0.6)))


def forest(canvas):
    rng = Random(31)
    canvas.gradient((34, 62, 58), (30, 54, 50), (26, 46, 44))
    for _ in range(46):
        x, y = rng.uniform(0, 80), rng.uniform(0, 120)
        color = rng.choice(((38, 72, 60), (44, 80, 62), (30, 62, 58)))
        for dx, dy, radius in ((0, 0, 4.5), (-3, 2, 3.4), (3, 2, 3.4), (0, 3, 3.6)):
            canvas.circle(color, x + dx, y + dy, radius)
        canvas.circle(mix(color, (120, 170, 110), 0.16), x - 1, y - 1, 2.2)
    for _ in range(12):
        x, y = rng.uniform(5, 75), rng.uniform(6, 114)
        canvas.line((150, 140, 124), 1, (x, y), (x, y - 2))
        canvas.ellipse((150, 104, 74), x, y - 2.4, 4, 2.4)
        canvas.circle((206, 188, 150), x - 0.7, y - 2.7, 0.4)
    for _ in range(26):  # светлячки
        x, y = rng.uniform(2, 78), rng.uniform(2, 118)
        canvas.circle((70, 96, 62), x, y, 1.1)
        canvas.circle((206, 214, 126), x, y, 0.45)


def volcano(canvas):
    rng = Random(41)
    canvas.gradient((58, 36, 52), (52, 34, 44), (38, 28, 38))
    canvas.polygon((74, 52, 58), (6, 46), (30, 12), (46, 12), (74, 46))
    canvas.polygon((92, 64, 64), (30, 12), (38, 12), (34, 46), (6, 46))
    canvas.ellipse((214, 126, 60), 38, 12.4, 15, 3)
    for shift, length in ((-3, 20), (1, 30), (5, 16)):
        flow = [(38 + shift + 1.6 * math.sin(i / 3), 13 + i) for i in range(length)]
        canvas.line((196, 108, 50), 1.7, *flow)
        canvas.line((232, 164, 78), 0.7, *flow)
    for i in range(4):
        canvas.hill((58 - i * 5, 42 - i * 3, 50 - i * 3), 48 + i * 19, 3, 10 + i * 2, i * 2.3)
        crack = [
            (x, 57 + i * 19 + 2.4 * math.sin(x / 7 + i * 2) + rng.uniform(-0.8, 0.8))
            for x in range(4 + i * 5, 60 + i * 4, 3)
        ]
        canvas.line((132, 70, 46), 1.1, *crack)
        canvas.line((206, 128, 60), 0.4, *crack)
    for _ in range(40):
        canvas.circle((178, 116, 78), rng.uniform(2, 78), rng.uniform(2, 118), 0.35)


def cave(canvas):
    rng = Random(51)
    canvas.gradient((66, 62, 84), (54, 52, 74), (44, 42, 62))
    for _ in range(70):
        x, y, r = rng.uniform(0, 80), rng.uniform(0, 120), rng.uniform(3, 7)
        color = rng.choice(((74, 70, 94), (58, 56, 80), (50, 48, 70)))
        canvas.polygon(color, *(
            (x + r * rng.uniform(0.7, 1.1) * math.cos(i * math.tau / 7),
             y + r * rng.uniform(0.7, 1.1) * math.sin(i * math.tau / 7)) for i in range(7)
        ))
    for x, y, color in (
        (12, 26, (96, 170, 186)), (66, 50, (150, 122, 196)), (20, 84, (150, 122, 196)),
        (60, 104, (96, 170, 186)), (42, 14, (110, 176, 150)),
    ):
        for lean, height in ((-2.6, 5), (0, 8), (2.6, 4.4)):
            canvas.polygon(
                color, (x + lean - 1.3, y), (x + lean + 1.3, y), (x + lean * 1.5, y - height)
            )
            canvas.line(mix(color, (255, 255, 255), 0.4), 0.4, (x + lean, y),
                        (x + lean * 1.5, y - height))


def swamp(canvas):
    rng = Random(61)
    canvas.gradient((66, 84, 62), (56, 74, 58), (50, 66, 56))
    for _ in range(16):
        x, y = rng.uniform(6, 74), rng.uniform(6, 114)
        canvas.ellipse((52, 82, 82), x, y, rng.uniform(12, 22), rng.uniform(6, 10))
        canvas.ellipse((62, 96, 94), x - 1, y - 0.6, 9, 3)
    for _ in range(14):
        x, y = rng.uniform(6, 74), rng.uniform(6, 114)
        canvas.ellipse((92, 134, 82), x, y, 5, 3.2)
        canvas.polygon((52, 82, 82), (x, y), (x + 3, y - 1.6), (x + 3, y + 0.6))
    for _ in range(26):
        x, y = rng.uniform(3, 77), rng.uniform(12, 118)
        canvas.line((104, 122, 74), 0.6, (x, y), (x + rng.uniform(-1, 1), y - 7))
        canvas.line((116, 88, 60), 1.3, (x, y - 5), (x, y - 7.5))


def city(canvas):
    canvas.gradient((62, 68, 84), (58, 64, 80))
    for x in (-4, 24, 52, 80):
        canvas.line((50, 54, 68), 8, (x, -4), (x, 124))
    for y in (26, 38, 50, 62, 74, 94):
        canvas.line((50, 54, 68), 5, (-4, y), (84, y))
        for x in range(0, 84, 8):
            canvas.line((150, 144, 112), 0.5, (x, y), (x + 4, y))
    rng = Random(71)
    for x in (4, 32, 60):
        for y in (4, 80, 102):
            color = rng.choice(((88, 92, 112), (98, 88, 104), (82, 98, 106)))
            canvas.polygon(color, (x, y), (x + 14, y), (x + 14, y + 12), (x, y + 12))
            for i in range(3):
                for j in range(3):
                    light = rng.random() < 0.6
                    canvas.circle(
                        (222, 202, 134) if light else (66, 70, 88), x + 3 + i * 4, y + 2.6 + j * 3.4, 0.8
                    )


def castle(canvas):
    rng = Random(81)
    canvas.gradient((82, 74, 92), (72, 66, 84), (62, 56, 74))
    for row in range(16):
        for col in range(-1, 9):
            x, y = col * 10 + (5 if row % 2 else 0), row * 8
            color = mix((84, 76, 96), (66, 60, 80), rng.random())
            canvas.polygon(
                color, (x + 0.4, y + 0.4), (x + 9.6, y + 0.4), (x + 9.6, y + 7.6), (x + 0.4, y + 7.6)
            )
    for x, y in ((14, 24), (66, 24), (14, 84), (66, 84)):
        canvas.polygon((92, 60, 118), (x - 4, y - 8), (x + 4, y - 8), (x + 4, y + 8),
                       (x, y + 5), (x - 4, y + 8))
        canvas.circle((206, 176, 104), x, y - 1, 2)
    for x in (40, 4, 76):
        canvas.line((98, 72, 60), 1.4, (x, 58), (x, 64))
        canvas.circle((186, 128, 66), x, 56, 2.4)
        canvas.circle((240, 206, 124), x, 56, 1.3)


def shade_dark(color):
    return mix(color, (0, 0, 0), 0.4)


# plain — собственный фон стиля, без картинки
PAINTERS = {
    'plain': None,
    'pitch': pitch,
    'meadow': meadow,
    'ocean': ocean,
    'desert': desert,
    'space': space,
    'snow': snow,
    'forest': forest,
    'volcano': volcano,
    'cave': cave,
    'swamp': swamp,
    'city': city,
    'castle': castle,
}
# Их видно только на уровнях путешествия
JOURNEY_ONLY = 'snow', 'forest', 'volcano', 'cave', 'swamp', 'city', 'castle'
ready = {}


def picture_image(name):
    """Готовая картинка или None для собственного фона стиля."""
    painter = PAINTERS[name]
    if painter is None:
        return None
    if name not in ready:
        canvas = Canvas()
        painter(canvas)
        ready[name] = canvas.surface
    return ready[name]
