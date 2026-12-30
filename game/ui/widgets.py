"""Элементы интерфейса: кнопки, ползунок громкости, ряды выбора."""
import pygame

from game.constants import CENTER, VOLUME_STEP
from game.core.journey import LEVELS_IN_WORLD, STARS
from game.core.records import show_time
from game.settings import CONTROLS, DUEL_OPTIONS, LOOKS
from game.translations import LANGUAGES


def patch_center(rect):
    """Центр лицевой стороны кнопки, без нижнего края."""
    return rect.x + rect.width / 2, rect.y + (rect.height - 0.8) / 2


class Button:
    def __init__(self, rect, label, action, style='blue', icon=None):
        self.rect = pygame.Rect(rect)
        self.label = label  # ключ в TEXTS
        self.action = action
        self.style = style
        self.icon = icon

    def press(self, game, position=None):
        """Клик мышью или Enter (тогда position нет)."""
        self.action()

    def adjust(self, game, step):
        """Клавиши влево и вправо: переход к кнопке в том же ряду."""
        widgets = game.screens[game.state]
        index = game.focus + step
        if 0 <= index < len(widgets) and widgets[index].rect.y == self.rect.y:
            game.focus = index

    def draw(self, game, focused):
        game.patch(self.rect, self.style, focused)
        if focused and not self.icon:
            # У правой кнопки в паре указатель справа, чтобы не закрыть соседнюю
            x = self.rect.x - 5 if self.rect.x < CENTER else self.rect.right + 5
            game.pointer(x, self.rect.centery)
        if self.icon:
            icon = game.art.icon(self.icon, game.colors.BUTTONS[self.style][3])
            game.place(icon, *patch_center(self.rect))
        else:
            game.patch_text(self.rect, self.style, game.texts[self.label], 5.6, 6)


class KeyButton(Button):
    """Клавиша для движения или какашки. seat — номер игрока: 0 или 1."""

    def __init__(self, rect, direction, seat, action):
        super().__init__(rect, 'poop' if direction == 'drop' else direction, action)
        self.direction = direction
        self.seat = seat

    def adjust(self, game, step):
        """Клавиши обоих игроков стоят рядом, стрелки переходят между ними."""
        game.focus = (game.focus + len(CONTROLS)) % (2 * len(CONTROLS))

    def draw(self, game, focused):
        waiting = game.pending_action == (self.seat, self.direction)
        style = 'wait' if waiting else 'blue'
        _, middle = patch_center(self.rect)
        if self.seat == 0:
            if self.direction == 'drop':
                game.place(game.art.bonus('poop', 100), 20, middle)
            else:
                game.place(game.art.icon(self.direction, game.colors.CARD_ACCENT), 20, middle)
            game.text(
                game.texts[self.label], 4.6, game.colors.ON_CARD, 24, middle, 'midleft',
                max_width=15,
            )
        if focused:
            game.pointer(77 if self.seat else 14, middle)
        game.patch(self.rect, style, focused or waiting)
        if waiting:
            game.patch_text(self.rect, style, game.texts['press_key'], 4.6, 3)
        else:
            game.patch_key(self.rect, style, self.direction, 4.6, 3, self.seat)


class VolumeSlider:
    """Ползунок громкости. kind — 'music' или 'sound'."""

    def __init__(self, rect, kind):
        self.rect = pygame.Rect(rect)
        self.kind = kind

    @property
    def track(self):
        return self.rect.x + 2, self.rect.right - 2

    def press(self, game, position=None):
        if position:
            game.dragging = self
            self.drag(game, position)

    def drag(self, game, position):
        left, right = self.track
        game.set_volume(self.kind, (position[0] - left) / (right - left))

    def adjust(self, game, step):
        game.change_volume(step * VOLUME_STEP, self.kind)

    def draw(self, game, focused):
        left, right = self.track
        y = self.rect.bottom - 3
        game.text(
            game.texts[f'volume_{self.kind}'], 5, game.colors.ON_CARD,
            self.rect.x, self.rect.y, 'topleft', max_width=38,
        )
        game.text(
            f'{round(game.volumes[self.kind] * 100)}%', 5, game.colors.CARD_ACCENT,
            self.rect.right, self.rect.y, 'topright',
        )
        if focused:
            game.pointer(self.rect.x - 5, y)
        knob = left + (right - left) * game.volumes[self.kind]
        # Пройденная часть прошита ниткой, дальше — пустая канва
        stitch = game.art.stitch(game.colors.CARD_ACCENT)
        empty = game.art.stitch(game.colors.CARD_EMPTY)
        for x in range(left, right):
            game.place(stitch if x < knob else empty, x, y - 0.5, 'topleft')
        game.place(game.art.sewing_button(focused), knob, y)


class LanguagePicker:
    def __init__(self, rect):
        self.rect = pygame.Rect(rect)
        self.chips = {
            code: pygame.Rect(self.rect.x + i * 9, self.rect.bottom - 8, 7, 8)
            for i, code in enumerate(LANGUAGES)
        }

    def press(self, game, position=None):
        for code, chip in self.chips.items():
            if position and chip.collidepoint(position):
                game.set_language(code)

    def adjust(self, game, step):
        codes = list(LANGUAGES)
        index = (codes.index(game.language) + step) % len(codes)
        game.set_language(codes[index])

    def draw(self, game, focused):
        game.text(
            game.texts['language'], 5, game.colors.ON_CARD, self.rect.x, self.rect.y, 'topleft'
        )
        game.text(
            LANGUAGES[game.language], 5, game.colors.CARD_ACCENT,
            self.rect.right, self.rect.y, 'topright',
        )
        if focused:
            game.pointer(self.rect.x - 5, self.rect.bottom - 4)
        for code, chip in self.chips.items():
            style = 'gold' if code == game.language else 'blue'
            game.patch(chip, style, chip.collidepoint(game.mouse_position()), plain=True)
            game.patch_text(chip, style, code.upper(), 4.2, 1)


class LookPicker:
    """Ряд миниатюр: стиль игры, картинка поля или змейка. bare — без подписей."""

    def __init__(self, rect, kind, width, bare=False):
        self.rect = pygame.Rect(rect)
        self.kind = kind
        self.bare = bare
        options = LOOKS[kind]
        step = (self.rect.width - width) / (len(options) - 1)
        self.chips = {
            code: pygame.FRect(self.rect.x + i * step, self.rect.bottom - 8, width, 8)
            for i, code in enumerate(options)
        }

    def press(self, game, position=None):
        for code, chip in self.chips.items():
            if position and chip.collidepoint(position):
                game.set_look(self.kind, code)

    def adjust(self, game, step):
        options = LOOKS[self.kind]
        index = (options.index(game.look[self.kind]) + step) % len(options)
        game.set_look(self.kind, options[index])

    def draw(self, game, focused):
        rect, colors, chosen = self.rect, game.colors, game.look[self.kind]
        if not self.bare:
            game.text(
                game.texts[f'look_{self.kind}'], 5, colors.ON_CARD, rect.x, rect.y, 'topleft',
                max_width=25,
            )
            game.text(
                game.texts[f'{self.kind}_{chosen}'], 5, colors.CARD_ACCENT,
                rect.right, rect.y, 'topright', max_width=26,
            )
        if focused:
            game.pointer(rect.x - 5, rect.bottom - 4)
        mouse = game.mouse_position()
        for code, chip in self.chips.items():
            if code == chosen or chip.collidepoint(mouse):
                color = colors.CARD_ACCENT if code == chosen else colors.CARD_EMPTY
                rim = game.art.plate(chip.width + 1.6, chip.height + 1.6, color)
                game.place(rim, *chip.center)
            game.place(game.thumbnail(self.kind, code, chip.width, chip.height), *chip.center)


class ChoicePicker:
    """Ряд кнопок, из которых выбрана одна."""

    def __init__(self, rect, name, show, title=None):
        self.rect = pygame.Rect(rect)
        self.name = name  # ключ в DUEL_OPTIONS
        self.show = show  # надпись на кнопке для варианта
        self.title = title  # ключ подписи в TEXTS
        options = DUEL_OPTIONS[name]
        width = (self.rect.width + 2) / len(options) - 2
        self.chips = {
            option: pygame.FRect(self.rect.x + i * (width + 2), self.rect.bottom - 8, width, 8)
            for i, option in enumerate(options)
        }

    def press(self, game, position=None):
        for option, chip in self.chips.items():
            if position and chip.collidepoint(position):
                game.set_duel_rule(self.name, option)

    def adjust(self, game, step):
        options = DUEL_OPTIONS[self.name]
        index = (options.index(game.duel_rules[self.name]) + step) % len(options)
        game.set_duel_rule(self.name, options[index])

    def draw(self, game, focused):
        if self.title:
            game.text(
                game.texts[self.title], 4.6, game.colors.ON_CARD, self.rect.x, self.rect.y,
                'topleft', max_width=self.rect.width,
            )
        if focused:
            game.pointer(self.rect.x - 5, self.rect.bottom - 4)
        mouse = game.mouse_position()
        for option, chip in self.chips.items():
            style = 'gold' if option == game.duel_rules[self.name] else 'blue'
            game.patch(chip, style, chip.collidepoint(mouse), plain=True)
            game.patch_text(chip, style, self.show(option), 4.4, 2)


class TextButton(Button):
    """Кнопка, надпись которой меняется. cycle — что делают клавиши влево и вправо."""

    def __init__(self, rect, text, action, style=lambda: 'blue', cycle=None):
        super().__init__(rect, '', action)
        self.get_text = text
        self.get_style = style
        self.cycle = cycle

    def adjust(self, game, step):
        if self.cycle:
            self.cycle(step)

    def draw(self, game, focused):
        style = self.get_style()
        game.patch(self.rect, style, focused)
        if focused:
            game.pointer(self.rect.x - 5, self.rect.centery)
        game.patch_text(self.rect, style, self.get_text(), 5.6, 6)


class LevelButton(Button):
    """Уровень на карте путешествия: номер и полученные звёзды."""

    def __init__(self, rect, level, action):
        super().__init__(rect, '', action)
        self.level = level

    def adjust(self, game, step):
        """Уровни идут столбцами, влево и вправо — тот же мир."""
        def rows():
            return (len(game.screens['journey']) - 3) // LEVELS_IN_WORLD

        place, row = divmod(game.focus, rows())
        place += step
        if not 0 <= place < LEVELS_IN_WORLD and not game.flip_journey(step):
            return
        # С другого края новой страницы, в том же ряду, если он там есть
        game.focus = place % LEVELS_IN_WORLD * rows() + min(row, rows() - 1)

    def draw(self, game, focused):
        rect, number = self.rect, self.level.number
        opened, result = game.records.level_open(number), game.records.level_result(number)
        style = 'gold' if opened and not result else 'blue' if opened else 'key'
        game.patch(rect, style, focused)
        x, y = rect.x + rect.width / 2, rect.y
        if focused:
            game.place(game.art.apple(64), rect.x + 0.4, y + 0.6)
        if not opened:
            game.place(game.art.lock(game.colors.BUTTONS[style][1]), x, y + 5.4)
            return
        game.text(str(number), 5.4, game.colors.BUTTONS[style][3], x, y + 4)
        for i in range(STARS):
            lit = bool(result) and i < result[0]
            game.place(game.art.star(48, lit), x + (i - 1) * 3, y + 8.6)


class BonusSwitch:
    """Строка бонуса: рисунок, что он делает и выключатель."""

    def __init__(self, rect, kind):
        self.rect = pygame.Rect(rect)
        self.kind = kind

    def press(self, game, position=None):
        game.toggle_bonus(self.kind)

    def adjust(self, game, step):
        if (self.kind in game.bonuses) != (step > 0):
            game.toggle_bonus(self.kind)

    def draw(self, game, focused):
        rect, on = self.rect, self.kind in game.bonuses
        middle = rect.y + rect.height / 2
        game.place(game.art.bonus(self.kind, 140), rect.x + 5, middle)
        if focused:
            game.pointer(rect.x - 3, middle)
        game.text(
            game.texts[self.kind], 5, game.colors.ON_CARD, rect.x + 11, rect.y + 4.4, 'midleft',
            max_width=28,
        )
        game.text(
            game.texts[f'{self.kind}_about'], 3.2, game.colors.ON_CARD_SOFT, rect.x + 11,
            rect.y + 10.4, 'midleft', max_width=47,
        )
        switch = pygame.Rect(rect.right - 17, rect.y + 0.5, 17, 8)
        style = 'gold' if on else 'blue'
        game.patch(switch, style, focused, plain=True)
        game.patch_text(switch, style, game.texts['on' if on else 'off'], 4.2, 2)


class RecordRow:
    """Строка таблицы рекордов. Свои рекорды можно подписать."""

    def __init__(self, rect, place, record):
        self.rect = pygame.Rect(rect)
        self.place = place
        self.record = record

    def press(self, game, position=None):
        if self.record['player'] == game.records.current:
            game.edit_note(self.record)

    def adjust(self, game, step):
        """Строка не меняется стрелками."""

    def draw(self, game, focused):
        rect, colors, record = self.rect, game.colors, self.record
        mine = record['player'] == game.records.current
        if focused:
            game.pointer(rect.x - 4, rect.y + 3.6)
        color = colors.CARD_ACCENT if self.place <= 3 else colors.ON_CARD
        game.text(str(self.place), 4.4, color, rect.x + 5, rect.y + 2.4, 'midright')
        game.text(
            game.records.name(record['player']), 4.4, colors.ON_CARD, rect.x + 8,
            rect.y + 2.4, 'midleft', max_width=36,
        )
        game.text(str(record['score']), 4.8, color, rect.right, rect.y + 2.4, 'midright')
        game.text(
            show_time(record), 3, colors.ON_CARD_SOFT, rect.x + 8, rect.y + 5.8, 'midleft'
        )
        note = record['note'] or (f"+ {game.texts['add_note']}" if mine else '')
        game.text(
            note, 3, colors.CARD_ACCENT if record['note'] else colors.ON_CARD_SOFT,
            rect.right, rect.y + 5.8, 'midright', max_width=30,
        )
