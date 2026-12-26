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
}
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
