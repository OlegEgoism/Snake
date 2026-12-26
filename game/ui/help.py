"""Инструкция «Как играть»: страницы с картинками, которые рисует сама игра."""
import math

import pygame

from game.constants import CENTER
from game.core.arena import ITEM_LIFE
from game.graphics.art import CELL, SNAKES
from game.graphics.styles import ARTS
from game.network.session import REACTIONS

PICTURE_TOP = 38  # верх картинки на странице
TEXT_TOP = 76


def ring(cols, rows):
    """Клетки по краю прямоугольника — путь, по которому ползают змейки на картинках."""
    return (
        [(x, 0) for x in range(cols)] + [(cols - 1, y) for y in range(1, rows)]
        + [(x, rows - 1) for x in range(cols - 2, -1, -1)]
        + [(0, y) for y in range(rows - 2, 0, -1)]
    )


class Help:
    """Часть SnakeGame."""

    def draw_help(self):
        self.draw_settings_card('sign_help')
        pages = self.texts['help_pages']
        title, paragraphs = pages[self.help_page]
        self.text(title, 5.6, self.colors.CARD_ACCENT, CENTER, 31, max_width=60)
        (
            self.draw_help_goal, self.draw_help_keys, self.draw_help_bonuses,
            self.draw_help_duel, self.draw_help_net, self.draw_help_more,
        )[self.help_page]()
        y = TEXT_TOP
        for paragraph in paragraphs:
            y = self.paragraph(paragraph, 4, y) + 1.6
        for i in range(len(pages)):
            color = self.colors.CARD_ACCENT if i == self.help_page else self.colors.CARD_EMPTY
            self.place(self.art.plate(2, 2, color), CENTER + (i - len(pages) / 2 + 0.5) * 4, 112.4)
        self.draw_widgets()

    def paragraph(self, text, size, y, width=62):
        """Текст с переносом по словам. Возвращает, где кончилась последняя строка.

        Неразрывный пробел не переносится: французские « » не отрываются от слова.
        """
        font, lines = self.art.font(size), ['']
        for word in text.split(' '):
            longer = f'{lines[-1]} {word}'.strip()
            if font.size(longer)[0] <= width * self.art.unit or not lines[-1]:
                lines[-1] = longer
            else:
                lines.append(word)
        for line in lines:
            line = line.replace('\xa0', ' ')
            self.text(line, size, self.colors.ON_CARD, CENTER, y, max_width=width)
            y += size * 1.2
        return y

    def crawl(self, corner, loop, length, snake, shift=0, speed=5):
        """Змейка, которая ползёт по кругу. Возвращает клетки её пути."""
        position = self.time * speed + shift
        index = int(position)
        trail = [loop[(index + i) % len(loop)] for i in range(length + 3)]
        self.art.draw_snake(
            self.window, corner, trail, position - index, length, self.time, snake=snake
        )
        return trail

    # --- Картинки страниц ---

    def draw_help_goal(self):
        x, y = 20, PICTURE_TOP
        self.draw_sample_field(x, y, 13, 8)
        inner = self.to_pixels(x + 2 * CELL, y + 1 * CELL)
        loop = ring(9, 6)
        # Яблоко лежит на пути: змейка доползает и съедает его
        trail = self.crawl(inner, loop, 7, self.look['snake'])
        apple = loop[5]
        if (loop.index(trail[-1]) - 5) % len(loop) > 5:
            self.place(
                self.art.apple(100), x + (2.5 + apple[0]) * CELL, y + (1.5 + apple[1]) * CELL
            )

    def draw_help_keys(self):
        self.draw_key_cross(28.5, PICTURE_TOP + 4)
        for name, dx, dy in (('up', 0, 0), ('left', -8, 8), ('down', 0, 8), ('right', 8, 8)):
            rect = pygame.FRect(57.5 + dx, PICTURE_TOP + 4 + dy, 7, 7)
            self.patch(rect, 'blue', plain=True)
            icon = self.art.icon(name, self.colors.BUTTONS['blue'][3])
            self.place(icon, rect.centerx, rect.centery - 0.4)
        # Зажатая клавиша — и змейка разгоняется
        held = self.time % 3 > 1.2
        rect = pygame.FRect(18, PICTURE_TOP + 25 + (0.8 if held else 0), 7, 7)
        self.patch(rect, 'gold' if held else 'blue', plain=True)
        self.patch_key(rect, 'gold' if held else 'blue', 'right', 4.4, 1.4)
        self.art.draw_snake(
            self.window, self.to_pixels(29, PICTURE_TOP + 26.5),
            [(i, 0) for i in range(8)], 1, 6, self.time, snake=self.look['snake'],
        )
        if held:
            for i in range(3):
                x = 64 + i * 3 + self.time * 6 % 3
                self.place(self.art.icon('right', self.colors.CARD_ACCENT), x, PICTURE_TOP + 28.5)

    def draw_help_bonuses(self):
        for i, kind in enumerate(ITEM_LIFE):
            y = PICTURE_TOP + 1.5 + i * 9.2
            size = 145 + round(4 * math.sin(self.time * 4 + i)) * 2
            self.place(self.art.bonus(kind, size), 22, y)
            self.text(self.texts[kind], 4.6, self.colors.ON_CARD, 30, y - 2, 'midleft', 44)
            self.text(
                self.texts[f'{kind}_about'], 3.4, self.colors.ON_CARD_SOFT, 30, y + 2.4,
                'midleft', 48,
            )

    def draw_help_duel(self):
        x, y = 14, PICTURE_TOP
        corner = self.draw_sample_field(x, y, 9, 8)
        # Одна змейка догоняет хвост другой
        loop = ring(9, 8)
        self.crawl(corner, loop, 9, self.look['snake2'], shift=13)
        self.crawl(corner, loop, 6, self.look['snake'], shift=6)
        color = SNAKES[self.look['snake2']].head
        cx, cy = x + 4.5 * CELL, y + 4.5 * CELL
        self.place(self.art.plate(5, 5, color), cx - 6, cy)
        self.place(self.art.bonus('poop', 110), cx - 6, cy - 0.2)
        self.place(self.art.bonus('tail', 130), cx + 5, cy - 1)
        for seat in (0, 1):
            top = PICTURE_TOP + 6 + seat * 14
            head = self.art.head(54, 'open', False, self.look['snake2' if seat else 'snake'])
            self.place(head, 54.5, top + 3.4)
            self.draw_drop_key(58.5, top, seat)

    def draw_help_net(self):
        y = PICTURE_TOP + 9
        for seat, x in ((0, 24), (1, 68)):
            self.patch(pygame.FRect(x - 9, y - 7, 18, 14), 'blue', plain=True)
            snake = self.look['snake2' if seat else 'snake']
            self.place(self.art.head(36 * seat, 'open', False, snake), x, y - 0.6)
        # Ключ переезжает от одного игрока к другому
        way = min(1, self.time % 3 / 1.6)
        self.patch(pygame.FRect(34.5, y - 4, 23, 8), 'key', plain=True)
        self.patch_text(pygame.FRect(34.5, y - 4, 23, 8), 'key', 'K7PX-3MQA', 4, 2)
        self.place(self.art.icon('right', self.colors.CARD_ACCENT), 36 + 20 * way, y + 9)
        for number in range(REACTIONS):
            x = 24 + number * 13
            self.text(str(number + 1), 4.4, self.colors.ON_CARD_SOFT, x - 1, y + 22, 'midright')
            self.place(self.art.reaction(number), x + 4, y + 22)

    def draw_help_more(self):
        for i, style in enumerate(ARTS):
            self.place(self.thumbnail('style', style, 10, 8), 25 + i * 14, PICTURE_TOP + 5)
        for i, snake in enumerate(SNAKES):
            self.place(self.thumbnail('snake', snake, 7, 8), 23.5 + i * 9, PICTURE_TOP + 17)
        for i, (place, score) in enumerate(((2, 98), (1, 142), (3, 77))):
            x, height = 32 + i * 14, (7, 10, 5)[i]
            rect = pygame.FRect(x - 6, PICTURE_TOP + 35 - height, 12, height)
            self.patch(rect, 'gold' if place == 1 else 'blue', plain=True)
            self.patch_text(rect, 'gold' if place == 1 else 'blue', str(score), 4, 2)
