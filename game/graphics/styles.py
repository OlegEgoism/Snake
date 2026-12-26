"""Стили игры: вышивка, бумага, неон и пиксели.

Каждый стиль — палитра и класс, который по-своему рисует ткань, стежки,
кнопки, окна и тело змейки. Всё остальное наследуется от Art (game/graphics/art.py).
"""
import math
from random import Random

import pygame

from game.graphics.art import CELL, Art, Palette, mix, shade
from game.graphics.solid import solid


# --- Бумага: аппликация из цветного картона ---

class PaperPalette(Palette):
    CLOTH_DARK = (222, 226, 210)
    CLOTH = (176, 206, 182)
    CLOTH_ALT = (188, 215, 192)
    CARD = (252, 249, 241)
    SHADE = (54, 70, 74)
    SHADOW = (40, 56, 60)

    ON_CLOTH = (42, 62, 72)
    ON_CLOTH_SOFT = (84, 104, 108)
    ON_CARD = (42, 62, 72)
    ON_CARD_SOFT = (104, 114, 116)
    ACCENT = (178, 84, 12)
    CARD_ACCENT = (196, 62, 58)
    EMPTY = (190, 200, 184)
    CARD_EMPTY = (218, 214, 204)

    INK = (42, 62, 72)
    WHITE = (255, 253, 247)
    BLUE = (92, 158, 160)
    GOLD = (242, 158, 60)
    LOGO_SHADOW = (150, 74, 34)
    GREEN = (108, 172, 100)
    GREEN_DARK = (62, 128, 84)
    BROWN = (150, 104, 72)

    BUTTONS = {
        'gold': ((246, 176, 74), (198, 118, 34), (255, 222, 160), (54, 44, 32)),
        'blue': ((50, 118, 128), (28, 78, 88), (140, 194, 196), (255, 253, 247)),
        'key': ((255, 253, 247), (194, 192, 180), (214, 210, 196), (42, 62, 72)),
        'wait': ((206, 62, 58), (146, 34, 40), (255, 253, 247), (255, 253, 247)),
    }


class PaperArt(Art):
    c = PaperPalette

    def cover(self, surface, rect, color, origin=(0, 0)):
        surface.fill(color, rect)

    def uneven(self, surface, strength):
        """Волокна бумаги: короткие светлые и тёмные штрихи."""
        rng = Random(5)
        w, h = surface.get_size()
        layer = pygame.Surface((w, h), pygame.SRCALPHA)
        for _ in range(w * h // max(60, 12 * self.unit ** 2)):
            x, y = rng.randrange(w), rng.randrange(h)
            angle, length = rng.uniform(0, math.pi), rng.uniform(0.6, 1.8) * self.unit
            tone = rng.choice(((255, 255, 255, 34), (70, 70, 50, 20)))
            end = x + math.cos(angle) * length, y + math.sin(angle) * length
            pygame.draw.line(layer, tone, (x, y), end, max(1, self.unit // 8))
        surface.blit(layer, (0, 0))

    def draw_stitch(self, s, u, color):
        """Квадратик цветной бумаги."""
        s.fill(color)
        s.fill(shade(color, 0.14), (0, 0, u, u * 0.14))
        s.fill(shade(color, -0.1), (0, u * 0.88, u, u * 0.12 + 1))

    def draw_picture(self, surface, image, width, height):
        """Картинка из слоёв картона: мало цветов и чёткие границы."""
        small = pygame.transform.smoothscale(image, (width * 2, height * 2))
        for x in range(width * 2):
            for y in range(height * 2):
                color = small.get_at((x, y))
                flat = [min(255, round(v / 26) * 26 + 24) for v in color[:3]]
                small.set_at((x, y), flat)
        pygame.transform.smoothscale(small, surface.get_size(), surface)
        self.uneven(surface, 0)

    def draw_towel_edge(self, surface, width, height, fringe):
        """Нижний край листа вырезан волнами."""
        u = self.unit

        def paint(s, big):
            for x in range(0, width, 4):
                center = (x + 2) * big, 0
                pygame.draw.circle(s, shade(self.c.CARD, -0.12), center, 2.2 * big)
                pygame.draw.circle(s, self.c.CARD, center, 1.95 * big)

        surface.blit(self.render(width, fringe, self.c.CARD, paint), (0, height * u))

    def draw_segment(self, big, u, color):
        """Кружок картона, который отбрасывает тень на следующий."""
        c = big.get_width() / 2
        pygame.draw.circle(big, shade(color, -0.34), (c, c), 1.66 * u)
        pygame.draw.circle(big, color, (c + 0.06 * u, c), 1.5 * u)
        pygame.draw.circle(big, shade(color, 0.22), (c + 0.3 * u, c), 0.62 * u)


# --- Неон: светящиеся трубки в темноте ---

class NeonPalette(Palette):
    CLOTH_DARK = (12, 10, 26)
    CLOTH = (18, 16, 40)
    CLOTH_ALT = (24, 21, 50)
    CARD = (22, 18, 46)
    SHADE = (4, 3, 12)
    SHADOW = (0, 0, 8)

    ON_CLOTH = (226, 244, 255)
    ON_CLOTH_SOFT = (138, 168, 220)
    ON_CARD = (226, 240, 255)
    ON_CARD_SOFT = (150, 156, 206)
    ACCENT = (255, 226, 92)
    CARD_ACCENT = (255, 96, 196)
    EMPTY = (44, 42, 88)
    CARD_EMPTY = (62, 54, 106)

    INK = (16, 14, 34)
    WHITE = (222, 250, 255)
    BLUE = (54, 160, 255)
    GOLD = (64, 236, 246)
    LOGO_SHADOW = (190, 38, 150)
    RED = (255, 62, 84)
    RED_DARK = (170, 16, 58)
    PINK = (255, 176, 186)
    GREEN = (92, 246, 150)
    GREEN_DARK = (32, 160, 112)
    BROWN = (196, 112, 255)

    # У неоновых кнопок цвет задаёт трубка: стекло, тень, трубка, надпись
    BUTTONS = {
        'gold': ((70, 20, 62), (28, 8, 28), (255, 96, 196), (255, 238, 250)),
        'blue': ((18, 36, 66), (8, 14, 30), (64, 200, 246), (222, 250, 255)),
        'key': ((28, 26, 58), (10, 10, 26), (150, 140, 255), (234, 236, 255)),
        'wait': ((84, 58, 10), (30, 20, 4), (255, 226, 92), (255, 250, 220)),
    }


class NeonArt(Art):
    c = NeonPalette

    def cover(self, surface, rect, color, origin=(0, 0)):
        surface.fill(color, rect)

    def uneven(self, surface, strength):
        """Неон светится ровно: неровностей у фона нет."""

    def plain_field(self, surface, cols, rows):
        """Тёмное поле со светящейся сеткой."""
        cell = CELL * self.unit
        surface.fill(self.c.CLOTH)
        for i in range(max(cols, rows) + 1):
            for width, color in ((max(3, self.unit // 2), (24, 24, 58)), (1, (44, 50, 104))):
                pygame.draw.line(surface, color, (i * cell, 0), (i * cell, rows * cell), width)
                pygame.draw.line(surface, color, (0, i * cell), (cols * cell, i * cell), width)

    def draw_picture(self, surface, image, width, height):
        """Приглушённая картинка с яркими контурами и строками экрана."""
        size = surface.get_size()
        dark = pygame.transform.smoothscale(image, size)
        dark.fill((92, 84, 128), special_flags=pygame.BLEND_RGB_MULT)
        surface.blit(dark, (0, 0))
        edges = pygame.transform.laplacian(image)
        edges = pygame.transform.gaussian_blur(edges, 2)
        edges.fill((110, 130, 190), special_flags=pygame.BLEND_RGB_MULT)
        edges = pygame.transform.smoothscale(edges, size)
        surface.blit(edges, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        line = solid((size[0], max(1, self.unit // 4)))
        line.set_alpha(46)
        for y in range(0, size[1], self.unit):
            surface.blit(line, (0, y))

    def draw_stitch(self, s, u, color):
        """Светодиод: яркая середина и мягкий ореол."""
        s.fill((*color, 46))
        block = pygame.Rect(0, 0, round(u * 0.82), round(u * 0.82))
        block.center = u / 2, u / 2
        pygame.draw.rect(s, shade(color, -0.12), block, border_radius=round(u * 0.26))
        pygame.draw.circle(s, shade(color, 0.45), (u / 2, u / 2), u * 0.24)

    def draw_towel_cloth(self, cloth, width, height):
        """Стеклянная панель; контур рисует draw_towel_rim."""
        cloth.fill(self.c.CARD)
        shine = solid((cloth.get_width(), self.unit * 30))
        shine.fill((60, 70, 160))
        for i in range(30):
            part = pygame.Rect(0, i * self.unit, cloth.get_width(), self.unit)
            shine.set_alpha(round(30 * (1 - i / 30)))
            cloth.blit(shine, part, part)

    def draw_towel_rim(self, cloth):
        rect = cloth.get_rect()
        for part, amount in ((0.9, 0.72), (0.55, 0.4), (0.22, -0.3)):
            color = mix((54, 160, 255), self.c.CARD, max(0, amount))
            color = shade(color, 0.5) if amount < 0 else color
            width = max(1, round(part * self.unit))
            inset = rect.inflate(-(self.unit - width), -(self.unit - width))
            pygame.draw.rect(cloth, color, inset, width)

    def draw_towel_edge(self, surface, width, height, fringe):
        """Отсвет под панелью."""
        glow = pygame.Surface((width * self.unit, fringe * self.unit), pygame.SRCALPHA)
        for y in range(glow.get_height()):
            strength = 1 - y / glow.get_height()
            glow.fill((54, 160, 255, round(90 * strength ** 2)), (0, y, glow.get_width(), 1))
        surface.blit(glow, (0, height * self.unit))

    def draw_patch(self, s, u, width, height, button, radius, lit, phase, plain):
        fabric, _, tube, _ = button
        whole = s.get_rect()
        corner = round(radius * u)
        pygame.draw.rect(s, (*tube, 40), whole, border_radius=corner)
        inner = whole.inflate(-0.5 * u, -0.5 * u)
        pygame.draw.rect(s, (*tube, 110), inner, border_radius=corner)
        inner = whole.inflate(-1.0 * u, -1.0 * u)
        pygame.draw.rect(s, tube, inner, border_radius=corner)
        glass = whole.inflate(-1.7 * u, -1.7 * u)
        inside = max(0, corner - round(0.4 * u))
        pygame.draw.rect(s, mix(fabric, tube, 0.34 if lit else 0), glass, border_radius=inside)
        core = max(1, round(0.16 * u))
        pygame.draw.rect(
            s, shade(tube, 0.7), whole.inflate(-1.2 * u, -1.2 * u), core, border_radius=corner
        )

    def draw_segment(self, big, u, color):
        c = big.get_width() / 2
        for radius, alpha in ((2.1, 26), (1.8, 60)):
            pygame.draw.circle(big, (*color, alpha), (c, c), radius * u)
        pygame.draw.circle(big, shade(color, -0.3), (c, c), 1.5 * u)
        pygame.draw.circle(big, color, (c, c), 1.24 * u)
        pygame.draw.circle(big, shade(color, 0.55), (c, c), 0.6 * u)


# --- Пиксели: приставка из восьмидесятых ---

class PixelPalette(Palette):
    CLOTH_DARK = (29, 43, 53)
    CLOTH = (58, 92, 84)
    CLOTH_ALT = (66, 103, 92)
    CARD = (238, 226, 188)
    SHADE = (14, 20, 28)
    SHADOW = (12, 18, 26)

    ON_CLOTH = (244, 240, 216)
    ON_CLOTH_SOFT = (168, 200, 184)
    ON_CARD = (44, 48, 62)
    ON_CARD_SOFT = (110, 98, 88)
    ACCENT = (255, 206, 84)
    CARD_ACCENT = (190, 48, 50)
    EMPTY = (58, 78, 88)
    CARD_EMPTY = (204, 188, 148)

    INK = (34, 38, 52)
    WHITE = (244, 240, 216)
    BLUE = (104, 170, 140)
    GOLD = (255, 206, 84)
    LOGO_SHADOW = (190, 78, 44)
    RED = (226, 58, 60)
    RED_DARK = (146, 30, 52)
    GREEN = (138, 200, 84)
    GREEN_DARK = (62, 136, 78)
    BROWN = (172, 112, 70)

    BUTTONS = {
        'gold': ((255, 206, 84), (188, 116, 40), (188, 116, 40), (44, 48, 62)),
        'blue': ((60, 104, 116), (32, 60, 74), (122, 176, 172), (244, 240, 216)),
        'key': ((244, 240, 216), (164, 156, 132), (204, 196, 166), (44, 48, 62)),
        'wait': ((200, 46, 52), (124, 24, 46), (244, 240, 216), (255, 250, 230)),
    }


class PixelArt(Art):
    """Те же рисунки, но собранные из крупных квадратных точек."""

    c = PixelPalette

    def finish(self, big, size):
        dot = max(1, self.unit // 2)
        small = max(1, round(size[0] / dot)), max(1, round(size[1] / dot))
        shape = pygame.transform.smoothscale(big, small)
        for x in range(small[0]):
            for y in range(small[1]):
                r, g, b, a = shape.get_at((x, y))
                shape.set_at((x, y), (r, g, b, 255 if a > 118 else 0))
        return pygame.transform.scale(shape, size)

    def cover(self, surface, rect, color, origin=(0, 0)):
        surface.fill(color, rect)

    def uneven(self, surface, strength):
        """Редкие точки посветлее вместо фактуры ткани."""
        rng = Random(5)
        w, h = surface.get_size()
        dot = solid((self.unit, self.unit))
        dot.fill((255, 255, 255))
        dot.set_alpha(9)
        cols, rows = w // self.unit + 1, h // self.unit + 1
        for _ in range(cols * rows // 14):
            place = rng.randrange(cols) * self.unit, rng.randrange(rows) * self.unit
            surface.blit(dot, place)

    def vignette(self, size, strength):
        return pygame.Surface((1, 1), pygame.SRCALPHA)

    def draw_stitch(self, s, u, color):
        s.fill(color)

    def draw_picture(self, surface, image, width, height):
        points = pygame.transform.smoothscale(image, (width, height))
        for x in range(width):
            for y in range(height):
                # Шахматный сдвиг яркости заменяет плавные переходы
                shift = 8 if (x + y) % 2 else -8
                color = [
                    min(255, max(0, round((v + shift) / 32) * 32))
                    for v in points.get_at((x, y))[:3]
                ]
                points.set_at((x, y), color)
        pygame.transform.scale(points, surface.get_size(), surface)

    def draw_towel_edge(self, surface, width, height, fringe):
        u = self.unit
        surface.fill(shade(self.c.CARD, -0.4), (0, height * u, width * u, u))
        surface.fill((*self.c.SHADOW, 110), (u, (height + 1) * u, (width - 2) * u, u))

    def draw_towel_rim(self, cloth):
        u = self.unit
        pygame.draw.rect(cloth, self.c.ON_CARD, cloth.get_rect(), u)
        light = cloth.get_rect().inflate(-2 * u, -2 * u)
        pygame.draw.rect(cloth, shade(self.c.CARD, 0.5), light, max(1, u // 2))

    def draw_patch(self, s, u, width, height, button, radius, lit, phase, plain):
        """Кнопка со ступенчатыми углами."""
        fabric, edge, line, _ = button
        w, h = s.get_size()
        step = round(u)
        for inset, color in ((0, edge), (1, line if lit else shade(fabric, 0.3))):
            low = h - (step if inset else 0)
            s.fill(color, (step, inset * step // 2, w - 2 * step, low - inset * step // 2))
            s.fill(color, (0, step, w, low - 2 * step))
        s.fill(fabric, (step, step, w - 2 * step, h - 3 * step))
        if lit and not plain:
            for x in range(phase % 4, round(width) - 2, 4):
                s.fill(self.c.WHITE, ((x + 1) * step, 0, step, step // 2))

    def draw_segment(self, big, u, color):
        side = big.get_width()
        block = pygame.Rect(0, 0, round(3.2 * u), round(3.2 * u))
        block.center = side / 2, side / 2
        pygame.draw.rect(big, shade(color, -0.24), block)
        pygame.draw.rect(big, color, block.inflate(-0.9 * u, -0.9 * u))

    def segment_angle(self, angle):
        return 0  # квадраты не поворачиваются

    def head_angle(self, angle):
        return round(angle / 18) * 18 % 72  # только четыре стороны


ARTS = {
    'stitch': Art,
    'paper': PaperArt,
    'neon': NeonArt,
    'pixel': PixelArt,
}
