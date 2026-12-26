"""Вывод на экран: координаты в стежках, надписи, кнопки, фон."""
import math

import pygame

from game.constants import CENTER, FIELD_X, FIELD_Y, HEIGHT
from game.core.arena import COLS, ROWS
from game.graphics.art import CELL, frame_pattern, tree_pattern
from game.graphics.pictures import picture_image
from game.graphics.solid import solid
from game.settings import ARROW_KEYS
from game.ui.widgets import patch_center

# Для маленьких клавиш в подсказках
SHORT_KEY_NAMES = {
    'LEFT SHIFT': 'SHIFT', 'RIGHT SHIFT': 'SHIFT', 'LEFT CTRL': 'CTRL',
    'RIGHT CTRL': 'CTRL', 'LEFT ALT': 'ALT', 'RIGHT ALT': 'ALT', 'CAPS LOCK': 'CAPS',
    'BACKSPACE': 'BKSP', 'PAGE UP': 'PGUP', 'PAGE DOWN': 'PGDN',
}


class Drawing:
    """Часть SnakeGame."""

    # --- Вывод на экран ---

    def to_pixels(self, x, y):
        unit = self.art.unit
        return (
            self.origin[0] + round(x * unit),
            self.origin[1] + round((y + self.shift) * unit),
        )

    @staticmethod
    def cell_center(cell):
        return FIELD_X + (cell[0] + 0.5) * CELL, FIELD_Y + (cell[1] + 0.5) * CELL

    def place(self, surface, x, y, anchor='center'):
        """Выводит картинку; anchor — точка привязки Rect (center, topleft…)."""
        rect = surface.get_rect(**{anchor: self.to_pixels(x, y)})
        self.window.blit(surface, rect)

    def fit(self, text, size, max_width, keep_end=False):
        """Уменьшает надпись до нужной ширины, а если это не помогло — обрезает."""
        def width(line):
            return self.art.font(size).size(line)[0] / self.art.unit

        if width(text) > max_width:
            size = math.floor(size * max_width / width(text) * 10) / 10
        while width(text) > max_width and size * self.art.unit > 8:
            size = round(size - 0.1, 1)
        whole = text
        while width(text) > max_width and len(whole) > 1:
            whole = whole[1:] if keep_end else whole[:-1]
            text = '…' + whole if keep_end else whole + '…'
        return text, size

    def text(
        self, text, size, color, x, y, anchor='center', max_width=None, keep_end=False
    ):
        if max_width:
            text, size = self.fit(text, size, max_width, keep_end)
        if anchor in ('center', 'midleft', 'midright'):
            y += size * 0.06  # выравнивание по середине заглавных букв
        self.place(self.art.text(text, size, color), x, y, anchor)

    def patch_text(self, rect, style, text, size, margin):
        self.text(
            text, size, self.colors.BUTTONS[style][3], *patch_center(rect),
            max_width=rect.width - margin,
        )

    def patch_key(self, rect, style, action, size, margin, seat=0):
        """Подписывает кнопку клавишей, назначенной направлению action."""
        code = self.key_sets[seat][action]
        if code in ARROW_KEYS:
            icon = self.art.icon(ARROW_KEYS[code], self.colors.BUTTONS[style][3])
            self.place(icon, *patch_center(rect))
            return
        name = pygame.key.name(code).upper() or '?'
        if code == pygame.K_RETURN:
            name = 'ENTER'
        if rect.width < 14:
            name = SHORT_KEY_NAMES.get(name, name)
        if code == pygame.K_SPACE:
            if rect.width < 10:
                icon = self.art.icon('space', self.colors.BUTTONS[style][3])
                self.place(icon, *patch_center(rect))
                return
            name = self.texts['space']
        self.patch_text(rect, style, name, size, margin)

    def sign(self, lines, color, bottom, scale=1):
        """Вышитая надпись по центру; bottom — нижняя линия последней строки."""
        for line in reversed(lines):
            sign = self.art.sign(line, color, scale)
            width = sign.get_width() // self.art.unit
            self.place(sign, CENTER - width // 2, bottom, 'bottomleft')
            bottom -= sign.get_height() // self.art.unit + 2

    def patch(self, rect, style, focused=False, plain=False):
        """Нашитая кнопка. Под курсором её строчка «бежит» по кругу."""
        w, h = rect.size
        self.place(self.art.shadow(w, h, 0.8, 110), rect.x + w / 2, rect.y + h / 2 + 0.8)
        phase = int(self.time * 10) % 8 if focused and not plain else 0
        self.place(
            self.art.patch(w, h, style, focused, phase, plain), rect.x, rect.y, 'topleft'
        )

    def pointer(self, x, y):
        """Яблоко рядом с выбранным пунктом."""
        self.place(self.art.apple(80), x + 0.4 * math.sin(self.time * 6), y - 0.4)

    def draw_backdrop(self, paint, strength=1.0):
        """Затемнённый экран под полотенцем: он неподвижен и рисуется один раз."""
        if self.backdrop:
            self.window.blit(self.backdrop, (0, 0))
            return
        self.volume_time = 0.0  # иначе надпись о громкости застынет на панели
        paint()
        self.dim.set_alpha(round(165 * strength))
        self.window.blit(self.dim, (0, 0))
        if strength == 1:
            self.backdrop = self.window.copy()

    def background(self, name):
        if name not in self.backgrounds:
            art, unit = self.art, self.art.unit
            size = self.window.get_size()
            surface = solid(size)
            art.cover(surface, surface.get_rect(), art.c.CLOTH_DARK, self.origin)
            art.uneven(surface, 9)
            surface.blit(art.vignette(size, 110), (0, 0))

            def put(image, x, y):
                surface.blit(
                    image, (self.origin[0] + x * unit, self.origin[1] + y * unit)
                )

            if name == 'menu':
                put(art.embroider(frame_pattern(COLS * CELL, HEIGHT - 14, art.c)), 2, 3)
                put(art.embroider(tree_pattern(art.c)), CENTER - 23, 34)
            else:
                frame = frame_pattern(COLS * CELL, ROWS * CELL, art.c)
                put(art.embroider(frame), 2, FIELD_Y - 4)
                put(self.field_image(), FIELD_X, FIELD_Y)
                for x, y in self.level.mud if self.level else ():
                    put(self.art.mud(), FIELD_X + x * CELL, FIELD_Y + y * CELL)
                for x, y in self.level.walls if self.level else ():
                    put(self.art.wall(), FIELD_X + x * CELL, FIELD_Y + y * CELL)
            self.backgrounds[name] = surface
        return self.backgrounds[name]

    def field_image(self, sample=False):
        """sample — выбранная в настройках картинка, даже если на паузе стоит уровень."""
        if sample and self.level:
            if self.sample_field is None:
                image = picture_image(self.look['picture'])
                self.sample_field = self.art.field(COLS, ROWS, image)
            return self.sample_field
        if self.field is None:
            picture = self.level.picture if self.level else self.look['picture']
            image = picture_image(picture)
            self.field = self.art.field(COLS, ROWS, image)
        return self.field

    def thumbnail(self, kind, code, width, height):
        """Миниатюра для выбора оформления."""
        if kind == 'snake2':
            kind = 'snake'
        if (kind, code) in self.thumbnails:
            return self.thumbnails[kind, code]
        art = self.art_for(code) if kind == 'style' else self.art
        unit = self.unit
        size = art.px(width), art.px(height)
        surface = pygame.Surface(size, pygame.SRCALPHA)
        image = picture_image(code) if kind == 'picture' else None
        if image:
            # Нижняя часть картинки в пропорциях миниатюры
            crop = pygame.Rect(0, 0, image.get_width(), image.get_width() * size[1] // size[0])
            crop.bottom = image.get_height()
            surface.blit(pygame.transform.smoothscale(image.subsurface(crop), size), (0, 0))
        else:
            surface.blit(art.field(3, 2), (0, 0))
        if kind == 'style':
            for x in range(math.ceil(width)):
                color = art.c.WHITE if x % 2 else art.c.BLUE
                surface.blit(art.stitch(color), (x * unit, 0))
        if kind != 'picture':
            snake = code if kind == 'snake' else self.look['snake']
            shift = (width / 2 - 9.6) * unit, (height / 2 - 1.7) * unit
            art.draw_snake(surface, shift, [(0, 0), (1, 0), (2, 0)], 1, 3, 1, snake=snake)
        surface.blit(
            self.art.plate(width, height, (255, 255, 255)), (0, 0),
            special_flags=pygame.BLEND_RGBA_MULT,
        )
        self.thumbnails[kind, code] = surface
        return surface

    # --- Экраны ---

    def draw_widgets(self):
        for i, widget in enumerate(self.screens[self.state]):
            widget.draw(self, i == self.focus)

    def draw_card(self, y, height, delay=0.0):
        """Полотенце, на котором размещены пауза, настройки и итог игры."""
        t = min(1.0, max(0.0, (self.state_time - delay) / 0.25))
        self.shift = -8 * (1 - t) ** 3
        self.place(self.art.shadow(72, height, 3, 200), CENTER, y + height / 2 + 2)
        self.place(self.art.towel(72, height), 10, y, 'topleft')
