"""Рисует каждый экран игры."""
import math

import pygame

from game.about import AUTHOR, VERSION
from game.constants import CENTER, CRASH_PAUSE, DUEL_COUNTDOWN_STEP, FIELD_X, FIELD_Y, WIDTH
from game.core.arena import COLS, ITEM_LIFE, ROWS
from game.core.journey import LEVELS, STARS, WORLDS, WORLDS_ON_PAGE
from game.core.records import show_time
from game.graphics.art import CELL, ease
from game.network.session import REACTION_TIME, REACTIONS, WAIT_LIMIT
from game.settings import ARROW_KEYS
from game.updates import PAGE


LIGHT = 5  # радиус света на тёмных уровнях, в клетках


def show_seconds(seconds):
    return f'{int(seconds) // 60}:{int(seconds) % 60:02}'


class Screens:
    """Часть SnakeGame."""

    # --- Экраны ---

    def draw_board(self):
        self.window.blit(self.background('game'), (0, 0))
        for gate in self.arena.gates:
            self.draw_gate(gate)
        if self.level and self.level.dark:
            self.draw_darkness()
        for cell, age in self.arena.apples.items():
            x, y = self.cell_center(cell)
            grow = ease(age / 0.2)
            percent = round((96 + 6 * math.sin(self.time * 5)) * grow / 2) * 2
            if percent > 0:
                self.place(self.art.shadow(3, 1, 0.5, 190), x, y + 2.2)
                self.place(self.art.apple(percent), x, y - 0.3)
        for cell, owner in self.arena.poops.items():
            self.draw_poop(cell, owner)
        for cell, (kind, left) in self.arena.bonuses.items():
            self.draw_bonus(cell, kind, left)
        for rider in self.riders:
            worm = rider.worm
            progress = min(1.0, worm.progress)
            self.art.draw_snake(
                self.window, self.to_pixels(FIELD_X, FIELD_Y), worm.trail, progress,
                worm.length - (1 - progress if worm.growing else 0), self.time, rider.bulges,
                dead=worm.crashed, snake=self.snake_name(rider),
            )
            if worm.slow > 0:
                # Лимон над головой: видно, чья змейка сейчас медленнее
                x, y = self.cell_center(worm.head)
                self.place(self.art.bonus('lemon', 60), x, y - 4.4)
        # Поверх змейки и темноты, чтобы не подкрались незаметно
        for mover in self.arena.movers:
            self.draw_mover(mover)
        for x, y, _, _, _, color in self.particles:
            self.place(self.art.stitch(color), x, y)
        if self.session:
            for rider in self.riders:
                self.draw_bubble(rider)
        for x, y, text, _ in self.labels:
            self.text(text, 6, (16, 18, 34), x + 0.35, y + 0.35)
            self.text(text, 6, (255, 246, 196), x, y)
        self.draw_hud()

    def draw_darkness(self):
        """Видно только вокруг головы. Темнеет постепенно: есть время запомнить стены."""
        strength = round(228 * min(1.0, max(0.0, self.arena.clock - 1.5) / 3))
        if self.state == 'game_over' or strength == 0:
            return
        worm, unit = self.me.worm, self.art.unit
        (x0, y0), (x, y) = worm.trail[-2:]
        part = min(1.0, worm.progress)
        center = self.to_pixels(*self.cell_center((x0 + (x - x0) * part, y0 + (y - y0) * part)))
        field = pygame.Rect(
            self.to_pixels(FIELD_X, FIELD_Y), (COLS * CELL * unit, ROWS * CELL * unit)
        )
        glow = self.art.glow(LIGHT)
        glow.set_alpha(strength)
        light = glow.get_rect(center=center)
        clip = self.window.get_clip()
        self.window.set_clip(field.clip(clip))
        self.window.blit(glow, light)
        shade = self.shade
        shade.set_alpha(strength)
        for area in (
            (field.x, field.y, field.w, light.top - field.y),
            (field.x, light.bottom, field.w, field.bottom - light.bottom),
            (field.x, light.y, light.left - field.x, light.h),
            (light.right, light.y, field.right - light.right, light.h),
        ):
            if area[2] > 0 and area[3] > 0:
                self.window.blit(shade, area[:2], (0, 0, *area[2:]))
        self.window.set_clip(clip)

    def draw_mover(self, mover):
        x, y = self.cell_center(mover.place(self.arena.clock))
        turn = int(self.arena.clock * mover.rate * 2) % 8
        self.place(self.art.shadow(3, 1, 0.5, 190), x, y + 2.3)
        self.place(self.art.mover(self.level.picture, turn), x, y)

    def draw_gate(self, gate):
        """Перед закрытием шлюз мигает."""
        left = gate.left(self.arena.clock)
        shut = not left or left < gate.WARNING and left * 6 % 2 < 1
        for x, y in gate.cells:
            self.place(self.art.gate(shut), FIELD_X + x * CELL, FIELD_Y + y * CELL, 'topleft')

    def draw_poop(self, cell, owner):
        """Под какашкой — цвет змейки, которая её отложила: своя безвредна."""
        x, y = self.cell_center(cell)
        color = self.skin(self.riders[owner]).head
        self.place(self.art.plate(4, 4, color), x, y)
        self.place(self.art.bonus('poop', 88), x, y - 0.3)

    def draw_bubble(self, rider):
        """Реакция игрока в облачке над головой его змейки."""
        reaction = self.session.reactions[rider.seat]
        if not reaction:
            return
        x, y = self.cell_center(rider.worm.head)
        x = min(WIDTH - 12, max(12, x))
        side = 1 if y < 34 else -1  # у верхнего края облачко снизу
        lift = 7.5 + 1.5 * ease(min(1, (REACTION_TIME - reaction[1]) / 0.2))
        self.place(self.art.shadow(8, 8, 0.8, 110), x, y + side * lift + 0.8)
        self.place(self.art.patch(8, 8, 'key', False, 0, True), x, y + side * lift)
        self.place(self.art.reaction(reaction[0]), x, y + side * lift - 0.4)

    def draw_bonus(self, cell, kind, left):
        """Бонус появляется плавно, а перед исчезновением мигает."""
        if left < 1 and left * 8 % 2 < 0.8:
            return
        x, y = self.cell_center(cell)
        if kind == 'gold' and self.gold_view:
            x, y = self.gold_view
            y -= abs(math.sin(self.time * 12)) * 0.8  # бежит вприпрыжку
        grow = ease((ITEM_LIFE[kind] - left) / 0.2)
        percent = round((104 + 5 * math.sin(self.time * 6)) * grow / 2) * 2
        if percent > 0:
            self.place(self.art.shadow(3, 1, 0.5, 190), x, y + 2.2)
            self.place(self.art.bonus(kind, percent), x, y)

    def draw_hud(self):
        if self.level:
            self.draw_level_hud()
            return
        if self.duel:
            self.draw_duel_hud()
            return
        worm, colors = self.me.worm, self.colors
        self.place(self.art.apple(150), 9.5, 6.6)
        color = colors.ACCENT if self.me.score_flash > 0 else colors.ON_CLOTH
        self.place(self.art.sign(str(worm.score), color), 16, 11, 'bottomleft')

        # Побитый рекорд становится золотым
        record = self.records.best(self.me.player)
        beaten = self.new_record or worm.score > record > 0
        best = max(worm.score, record)
        self.text(
            self.texts['best'], 3.4, self.colors.ON_CLOTH_SOFT, 37, 3, 'topleft', max_width=12
        )
        color = self.colors.ACCENT if beaten else self.colors.ON_CLOTH
        self.text(str(best), 5.6, color, 37, 6.6, 'topleft')

        # Шкала показывает, насколько змейка уже разогналась от яблок. Когда
        # меняют громкость, она ненадолго показывает громкость.
        stitches = 17
        label, filled = 'speed', 1 + int(worm.speedup * (stitches - 1))
        color = self.colors.ON_CLOTH_SOFT
        if self.volume_time > 0:
            label, value = self.shown_volume()
            filled = math.ceil(value * stitches)
        elif worm.slow > 0:
            label, color = 'slow', self.colors.ACCENT
        elif worm.boost:
            label, filled, color = 'boost', stitches, self.colors.ACCENT
        self.text(self.texts[label], 3.4, color, 50, 3, 'topleft', max_width=stitches)
        for i in range(stitches):
            stitch = self.art.stitch(self.colors.ACCENT if i < filled else self.colors.EMPTY)
            for row in (7, 8):
                self.place(stitch, 50 + i, row, 'topleft')
        self.draw_hud_buttons()

    def draw_level_hud(self):
        """Сколько яблок собрано, время и звёзды, которые ещё можно получить."""
        worm, colors, level = self.me.worm, self.colors, self.level
        self.place(self.art.apple(150), 9.5, 6.6)
        color = colors.ACCENT if self.me.score_flash > 0 else colors.ON_CLOTH
        score = self.art.sign(str(worm.score), color)
        self.place(score, 16, 11, 'bottomleft')
        x = 18 + score.get_width() / self.art.unit
        self.text(f'/ {level.goal}', 5, colors.ON_CLOTH_SOFT, x, 8.4, 'midleft', 10)
        if self.volume_time > 0:
            label, value = self.shown_volume()
            label, value = self.texts[label], f'{round(value * 100)}%'
        else:
            label, value = self.texts['level'].format(level.number), show_seconds(self.arena.clock)
        self.text(label, 3.4, colors.ON_CLOTH_SOFT, 42, 3, 'topleft', max_width=24)
        self.text(value, 5.6, colors.ON_CLOTH, 42, 6.6, 'topleft')
        for i in range(STARS):
            lit = i < level.stars(self.arena.clock)
            self.place(self.art.star(62, lit), 57 + i * 4, 8.8)
        self.draw_hud_buttons()

    def draw_duel_hud(self):
        """Счёт обоих игроков, а между ними — время или цель матча."""
        colors = self.colors
        for rider, x in zip(self.riders, (5, 47)):
            self.place(self.art.head(54, 'open', False, self.snake_name(rider)), x, 7)
            color = colors.ACCENT if rider.worm.boost else colors.ON_CLOTH_SOFT
            self.text(
                self.rider_name(rider), 3, color, x + 5, 1, 'topleft', max_width=16
            )
            color = colors.ACCENT if rider.score_flash > 0 else colors.ON_CLOTH
            self.place(self.art.sign(str(rider.worm.score), color), x + 5, 12, 'bottomleft')
            if 'poop' in self.arena.kinds:
                stock = rider.worm.stock
                if stock:
                    self.place(self.art.bonus('poop', 58), x - 1.4, 11.8)
                    self.text(f'×{stock}', 3, colors.ON_CLOTH, x + 0.4, 11.8, 'midleft')
        if self.volume_time > 0:
            label, value = self.shown_volume()
            label, value = self.texts[label], f'{round(value * 100)}%'
        elif self.arena.rules.mode == 'time':
            left = math.ceil(self.arena.time_left)
            label, value = self.texts['duel_left'], f'{left // 60}:{left % 60:02}'
        else:
            label, value = self.texts['duel_until'], str(self.arena.rules.goal)
        self.text(label, 3.2, colors.ON_CLOTH_SOFT, 36, 3, 'midtop', max_width=15)
        self.text(value, 5.6, colors.ON_CLOTH, 36, 6.6, 'midtop')
        self.draw_hud_buttons()

    def shown_volume(self):
        """Подпись и громкость, которую только что меняли."""
        if self.volume_shown is None:
            return 'volume', self.loudness
        return f'volume_{self.volume_shown}', self.volumes[self.volume_shown]

    def draw_hud_buttons(self):
        mouse = self.mouse_position()
        self.sound_button.icon = 'sound' if self.loudness > 0 else 'muted'
        self.pause_button.icon = 'play' if self.state == 'paused' else 'pause'
        for button in (self.sound_button, self.pause_button):
            button.draw(self, button.rect.collidepoint(mouse))

    def draw_keycap(self, action, x, y, style, seat=0):
        rect = pygame.FRect(x, y, 7, 7)
        self.patch(rect, style, plain=True)
        self.patch_key(rect, style, action, 4.4, 1.4, seat)

    def draw_key_cross(self, x, y, seat=0):
        """Четыре клавиши движения крестом; x, y — левый верхний угол средней."""
        for action, dx, dy in (('up', 0, 0), ('left', -8, 8), ('down', 0, 8), ('right', 8, 8)):
            self.draw_keycap(action, x + dx, y + dy, 'blue', seat)

    def draw_menu_background(self):
        self.window.blit(self.background('menu'), (0, 0))

    def draw_menu(self):
        self.draw_menu_background()
        logo = self.art.logo(self.texts['logo'])
        width = logo.get_width() // self.art.unit
        self.place(logo, CENTER - width // 2, 26, 'bottomleft')

        # Змейка бежит вокруг яблони
        loop = (
            [(x, 0) for x in range(1, 18)] + [(18, y) for y in range(0, 11)]
            + [(x, 11) for x in range(18, 1, -1)] + [(1, y) for y in range(11, 0, -1)]
        )
        position = self.time * 6
        index = int(position)
        trail = [loop[(index + i) % len(loop)] for i in range(16)]
        self.art.draw_snake(
            self.window, self.to_pixels(FIELD_X, 29), trail, position - index, 13,
            self.time, snake=self.look['snake'],
        )

        if self.best:
            line = f"{self.records.name()} · {self.texts['best_line'].format(self.best)}"
        else:
            line = self.texts['tagline']
        if self.update_button not in self.screens['menu']:
            self.text(line, 4.6, self.colors.ON_CLOTH, CENTER, 81, max_width=70)
        self.draw_widgets()
        self.text(f'v{VERSION}  ·  {AUTHOR}', 3.5, self.colors.ON_CLOTH, CENTER, 135, max_width=68)

    def draw_settings_card(self, title):
        from_pause = self.settings_from == 'paused'
        self.draw_backdrop(self.draw_board if from_pause else self.draw_menu_background)
        self.draw_card(1, 138)
        self.sign(self.texts[title], self.colors.CARD_ACCENT, 24)

    def draw_sample_field(self, x, y, cols, rows):
        """Кусок игрового поля в рамке. Возвращает его левый верхний угол в пикселях."""
        width, height = cols * CELL, rows * CELL
        line = self.art.stitch(self.colors.CARD_ACCENT)
        for i in range(-1, width + 1):
            self.place(line, x + i, y - 1, 'topleft')
            self.place(line, x + i, y + height, 'topleft')
        for i in range(height):
            self.place(line, x - 1, y + i, 'topleft')
            self.place(line, x + width, y + i, 'topleft')
        corner = self.to_pixels(x, y)
        unit = self.art.unit
        area = pygame.Rect(4 * CELL * unit, 20 * CELL * unit, width * unit, height * unit)
        self.window.blit(self.field_image(sample=True), corner, area)
        return corner

    def draw_look(self):
        self.draw_settings_card('sign_look')
        # Живой пример: кусок поля, по которому ползает змейка
        x, y = 20, 28
        corner = self.draw_sample_field(x, y, 13, 6)
        loop = (
            [(i, 1) for i in range(1, 8)] + [(8, 2), (8, 3)]
            + [(i, 4) for i in range(8, 1, -1)] + [(1, 4), (1, 3), (1, 2)]
        )
        position = self.time * 5
        index = int(position)
        trail = [loop[(index + i) % len(loop)] for i in range(12)]
        self.art.draw_snake(
            self.window, corner, trail, position - index, 9, self.time,
            snake=self.look['snake'],
        )
        self.place(self.art.apple(100), x + 10.5 * CELL, y + 2.5 * CELL)
        self.draw_widgets()

    def draw_settings(self):
        self.draw_settings_card('sign_settings')
        self.draw_widgets()

    def draw_players(self):
        self.draw_settings_card('sign_players')
        self.draw_widgets()
        self.text(
            self.texts['rename_hint'], 3.4, self.colors.ON_CARD_SOFT, CENTER, 125,
            max_width=62,
        )

    def draw_records(self):
        self.draw_settings_card('sign_top')
        self.draw_widgets()
        if len(self.screens['records']) == 2:
            self.text(
                self.texts['no_records'], 4.6, self.colors.ON_CARD_SOFT, CENTER, 70,
                max_width=58,
            )

    def draw_entry(self):
        entry, colors = self.typing, self.colors
        after_game = entry['from'] == 'game_over'
        under = self.draw_menu_background
        if after_game or self.settings_from == 'paused':
            under = self.draw_board
        self.draw_backdrop(under)
        self.draw_card(34, 80)
        self.text(self.texts[entry['title']], 6, colors.CARD_ACCENT, CENTER, 51, max_width=60)
        field = pygame.Rect(16, 58, 60, 12)
        self.patch(field, 'key', plain=True)
        ink = colors.BUTTONS['key'][3]
        cursor = '|' if self.time % 1 < 0.55 else ' '
        shown = entry['text']
        if entry['title'] == 'net_key':
            shown = '-'.join(shown[i:i + 4] for i in range(0, len(shown), 4))
        self.text(shown + cursor, 5.4, ink, 20, 63.6, 'midleft', 52, True)
        if entry['taken']:
            wrong = {
                'net_key': 'net_wrong_key', 'net_server': 'net_wrong_server',
            }.get(entry['title'], 'name_taken')
            self.text(
                self.texts[wrong], 3.8, colors.CARD_ACCENT, CENTER, 75, max_width=58
            )
        else:
            hint = f"{len(entry['text'])} / {entry['limit']}"
            if entry['title'] == 'net_key':
                hint = self.texts['net_key_hint']
            elif entry['title'] == 'net_server':
                hint = self.texts['net_server_hint']
            self.text(hint, 3.4, colors.ON_CARD_SOFT, CENTER, 75, max_width=62)
        self.draw_widgets()

    def draw_bonuses(self):
        self.draw_settings_card('sign_bonuses')
        self.draw_widgets()
        self.text(
            self.texts['bonuses_hint'], 3.4, self.colors.ON_CARD_SOFT, CENTER, 107.4,
            max_width=62,
        )

    def draw_controls(self):
        self.draw_settings_card('sign_controls')
        for x, seat in ((47.5, 0), (64.5, 1)):
            self.text(
                f"{self.texts['player']} {seat + 1}", 3.8, self.colors.ON_CARD, x, 33,
                max_width=16,
            )
        self.draw_widgets()
        hint = 'rebind_hint' if self.pending_action else 'arrows_hint'
        self.text(self.texts[hint], 3.6, self.colors.ON_CARD_SOFT, CENTER, 106, max_width=62)

    def draw_playing(self):
        self.draw_board()
        if self.level and self.me.worm.heading is None:
            self.draw_level_task()
        elif not self.duel and self.me.worm.heading is None:
            self.patch(pygame.Rect(16, 91, 60, 42), 'key')
            self.text(
                self.texts['choose_direction'], 5, self.colors.BUTTONS['key'][3],
                CENTER, 96.4, max_width=54,
            )
            self.draw_key_cross(42.5, 101)
            # Пробел может быть занят движением, а Esc — никогда
            space_busy = self.action_for(pygame.K_SPACE) is not None
            pause = 'pause_hint_esc' if space_busy else 'pause_hint'
            for line, y in (('boost_hint', 121), (pause, 126.4)):
                self.text(
                    self.texts[line], 3.8, self.colors.ON_CARD_SOFT, CENTER, y, max_width=54
                )
        waiting = self.session and (self.session.absent is not None or self.session.stalled)
        if self.countdown > 0:
            rows = (4, 14, 24)
            if self.duel and self.countdown_step == DUEL_COUNTDOWN_STEP:
                self.draw_seats()
                rows = (4, 10)  # ниже стоят имена
            # Отсчёт встаёт там, где не закрывает головы и по возможности яблоки
            heads = [rider.worm.head[1] for rider in self.riders]
            places = [r for r in rows if all(abs(r - head) > 4 for head in heads)]
            middle = min(places, key=lambda r: sum(abs(r - y) <= 4 for _, y in self.arena.apples))
            top = FIELD_Y + middle * CELL - 10
            number = math.ceil(self.countdown / self.countdown_step)
            if not waiting:
                self.patch(pygame.Rect(CENTER - 11, top, 22, 24), 'blue')
                self.sign((str(number),), self.colors.BUTTONS['blue'][3], top + 19, scale=2)
        if waiting:
            self.draw_absent()

    def draw_level_task(self):
        """Что нужно сделать на уровне. Карточка стоит вверху: змейка всегда внизу."""
        level, ink = self.level, self.colors.BUTTONS['key'][3]
        hints = sum(map(bool, (level.dark, level.mud, level.long)))
        self.patch(pygame.Rect(14, 24, 64, 34 + 5 * hints), 'key')
        self.text(self.texts['level'].format(level.number), 5.6, ink, CENTER, 29.5, max_width=58)
        self.text(self.texts['level_goal'].format(level.goal), 4.4, ink, CENTER, 36, max_width=58)
        for i, seconds in enumerate(level.times):
            y = 43 + i * 5.6
            for star in range(i + 2):
                self.place(self.art.star(62), 30 + star * 4, y)
            self.text(
                self.texts['level_time'].format(seconds), 3.8, self.colors.ON_CARD_SOFT,
                44, y, 'midleft', 30,
            )
        y = 54
        for hint, shown in (('dark', level.dark), ('mud', level.mud), ('long', level.long)):
            if shown:
                self.text(self.texts[f'level_{hint}'], 3.6, ink, CENTER, y, max_width=58)
                y += 4.6
        self.text(
            self.texts['choose_direction'], 3.8, self.colors.CARD_ACCENT, CENTER, y, max_width=58
        )

    def draw_absent(self):
        """Соперник пропал или замолчал: сколько ещё его ждём."""
        left = WAIT_LIMIT if self.session.absent is None else self.session.absent
        line = self.texts['net_absent'].format(math.ceil(left))
        rect = pygame.Rect(16, 22, 60, 10)
        self.patch(rect, 'key', plain=True)
        self.patch_text(rect, 'key', line, 4.4, 4)

    def draw_seats(self):
        """Перед матчем: чья это змейка и какими клавишами ею управлять."""
        for rider in self.riders:
            x, y = self.cell_center(rider.worm.head)
            name = self.rider_name(rider)
            self.patch(pygame.FRect(x - 14, y - 13, 28, 8), 'key', plain=True)
            self.text(name, 4.4, self.colors.BUTTONS['key'][3], x, y - 9.4, max_width=25)
            if not self.session:
                self.draw_key_cross(x - 3.5, y + 6, rider.seat)
            elif rider.seat == self.session.seat:
                self.draw_key_cross(x - 3.5, y + 6)
            else:
                continue
            if 'poop' in self.arena.kinds:
                self.draw_drop_key(x - 9, y + 23, 0 if self.session else rider.seat)

    def draw_drop_key(self, x, y, seat):
        """Клавиша, которой откладывают какашку, и сама какашка рядом."""
        code = self.key_sets[seat]['drop']
        wide = len(pygame.key.name(code)) > 1 and code not in ARROW_KEYS
        rect = pygame.FRect(x, y, 13 if wide else 7, 7)
        self.patch(rect, 'blue', plain=True)
        self.patch_key(rect, 'blue', 'drop', 4, 1.6, seat)
        self.place(self.art.bonus('poop', 100), rect.right + 4.5, y + 3.2)

    def draw_net_menu(self):
        """Выход из матча, когда паузы больше нет. Матч под окном продолжается."""
        self.draw_board()
        self.dim.set_alpha(110)
        self.window.blit(self.dim, (0, 0))
        self.draw_card(42, 58)
        line = self.texts['net_no_pause']
        if self.session.absent is not None:
            line = self.texts['net_absent'].format(math.ceil(self.session.absent))
        self.text(line, 4.4, self.colors.ON_CARD, CENTER, 59, max_width=62)
        self.draw_widgets()

    def draw_net_paused(self):
        session = self.session
        self.draw_backdrop(self.draw_board)
        self.draw_card(28, 92)
        self.sign(self.texts['sign_pause'], self.colors.CARD_ACCENT, 50)
        if session.absent is None:
            line = self.texts['net_pause'].format(
                self.rider_name(self.riders[session.paused_by]), math.ceil(session.pause_left)
            )
        else:
            line = self.texts['net_absent'].format(math.ceil(session.absent))
        self.text(line, 4.6, self.colors.ON_CARD, CENTER, 55, max_width=62)
        self.draw_widgets()

    def draw_pause(self):
        self.draw_backdrop(self.draw_board)
        self.draw_hud_buttons()
        self.draw_card(18, 114)
        self.sign(self.texts['sign_pause'], self.colors.CARD_ACCENT, 41)
        self.draw_widgets()

    def draw_game_over(self):
        # Сначала видно, где змейка врезалась, затем опускается полотенце
        if not self.card_visible():
            self.draw_board()
            return
        fade = min(1.0, (self.state_time - CRASH_PAUSE) / 0.25)
        self.draw_backdrop(self.draw_board, fade)
        self.draw_card(14, 118, CRASH_PAUSE)
        if self.level:
            self.draw_level_result()
            self.draw_widgets()
            return
        if self.duel:
            self.draw_duel_result()
            self.draw_widgets()
            return
        if self.arena.reason == 'full':
            self.sign(self.texts['sign_win'], self.colors.CARD_ACCENT, 38)
            self.text(self.texts['win'], 4.4, self.colors.ON_CARD, CENTER, 45, max_width=62)
        else:
            self.sign(self.texts['sign_over'], self.colors.CARD_ACCENT, 43)

        digits = self.art.sign(str(self.me.worm.score), self.colors.ON_CARD, 2)
        width = digits.get_width() / self.art.unit
        left = round(CENTER - (width + 15) / 2)
        self.place(self.art.apple(230), left + 6, 56.5)
        self.place(digits, left + 15, 64, 'bottomleft')
        if self.new_record:
            line, color = self.texts['new_best'], self.colors.CARD_ACCENT
        else:
            line = self.texts['best_line'].format(self.records.best(self.me.player))
            color = self.colors.ON_CARD_SOFT
        self.text(line, 5, color, CENTER, 71, max_width=62)
        if self.result:
            line = f'{self.records.name(self.result["player"])} · {show_time(self.result)}'
            self.text(line, 3.6, self.colors.ON_CARD_SOFT, CENTER, 76.4, max_width=62)
            self.text(
                self.result['note'], 3.8, self.colors.ON_CARD, CENTER, 80.8, max_width=62
            )
        self.draw_widgets()

    def draw_level_result(self):
        colors, texts, level = self.colors, self.texts, self.level
        passed = self.stars > 0
        self.sign(texts['sign_win' if passed else 'sign_lose'], colors.CARD_ACCENT, 36)
        self.text(
            texts['level'].format(level.number), 5, colors.ON_CARD, CENTER, 42, max_width=62
        )
        # Звёзды загораются по одной
        shown = self.state_time - CRASH_PAUSE
        for i in range(STARS):
            lit = i < self.stars and shown > 0.35 + i * 0.3
            size = 250 if i == 1 else 210
            self.place(self.art.star(size, lit), CENTER + (i - 1) * 16, 54 - (i == 1) * 2)
        if passed:
            line = texts['level_took'].format(show_seconds(self.arena.clock))
            best = self.records.level_result(level.number, self.me.player)[1]
            note = texts['level_best'].format(show_seconds(best))
            if self.new_record:
                note = texts['level_record']
            elif self.stars < STARS:
                note = texts['level_next_star'].format(level.times[self.stars - 1])
        else:
            line = texts['level_got'].format(self.me.worm.score, level.goal)
            note = texts['level_try']
        self.text(line, 5, colors.ON_CARD, CENTER, 68, max_width=62)
        self.text(note, 3.8, colors.ON_CARD_SOFT, CENTER, 75.5, max_width=62)

    def draw_update(self):
        """Обновление игры: что вышло, ход скачивания и чем закончилось."""
        updates, texts, colors = self.updates, self.texts, self.colors
        self.draw_backdrop(self.draw_menu_background)
        self.draw_card(22, 96)
        self.sign(texts['sign_update'], colors.CARD_ACCENT, 46)
        self.text(
            texts['update_title'].format(updates.version), 5.4, colors.ON_CARD, CENTER, 53,
            max_width=60,
        )
        state, lines = updates.state, ()
        if state == 'found':
            lines = ('update_keep', f'update_how_{updates.kind}')
        elif state == 'failed':
            lines = ('update_failed', 'update_by_hand')
        elif state in ('installing', 'restart'):
            lines = ('update_installing',)
        elif state == 'loading':
            lines = ('update_loading',)
            full, done = 52, round(52 * updates.progress)
            for x in range(full):
                stitch = self.art.stitch(colors.CARD_ACCENT if x < done else colors.CARD_EMPTY)
                for row in (72, 73):
                    self.place(stitch, 20 + x, row, 'topleft')
        y = 60
        for line in lines:
            line = texts[line].format(VERSION, round(updates.progress * 100))
            y = self.paragraph(line, 4, y, 58) + 1.6
        if state == 'failed' or state == 'found' and not updates.kind:
            address = PAGE.removeprefix('https://')
            self.text(address, 3.8, colors.CARD_ACCENT, CENTER, y, max_width=58)
        self.draw_widgets()

    def draw_journey(self):
        self.draw_settings_card('sign_journey')
        total = f'{self.records.star_count()} / {len(LEVELS) * STARS}'
        self.place(self.art.star(80), 37, 29.6)
        self.text(
            f'{total}  ·  {self.records.name()}', 4, self.colors.ON_CARD, 41, 29.6, 'midleft', 34
        )
        first = self.journey_page * WORLDS_ON_PAGE
        for world, (picture, _) in enumerate(WORLDS[first:first + WORLDS_ON_PAGE]):
            self.text(
                self.texts[f'picture_{picture}'], 3.6, self.colors.CARD_ACCENT,
                15, 35.4 + world * 19, 'midleft', 40,
            )
        self.draw_widgets()

    def draw_duel_result(self):
        arena, colors, texts = self.arena, self.colors, self.texts
        names = [self.rider_name(rider) for rider in self.riders]
        titles = [self.seat_name(rider.seat) for rider in self.riders]
        lost = self.session and arena.winner != self.session.seat
        if arena.winner is None:
            self.sign(texts['sign_draw'], colors.CARD_ACCENT, 36)
        else:
            self.sign(texts['sign_lose' if lost else 'sign_win'], colors.CARD_ACCENT, 36)
            line = texts['duel_winner'].format(titles[arena.winner])
            self.text(line, 5.2, colors.ON_CARD, CENTER, 42, max_width=62)
        # Два трёхзначных счёта крупными цифрами рядом не помещаются
        scale = 1 if max(rider.worm.score for rider in self.riders) > 99 else 2
        for i, (rider, x) in enumerate(zip(self.riders, (29, 63))):
            self.place(self.art.head(54, 'dead' if rider.worm.crashed else 'open', False,
                                     self.snake_name(rider)), x, 50)
            self.text(titles[i], 4, colors.ON_CARD, x, 56, max_width=30)
            if self.session and self.session.reactions[rider.seat]:
                number = self.session.reactions[rider.seat][0]
                self.place(self.art.reaction(number), x + 7, 48)
            color = colors.CARD_ACCENT if i == arena.winner else colors.ON_CARD
            digits = self.art.sign(str(rider.worm.score), color, scale)
            width = digits.get_width() // self.art.unit
            self.place(digits, x - width // 2, 72, 'bottomleft')
        crashed = [name for name, rider in zip(names, self.riders) if rider.worm.crashed]
        if len(crashed) == 1:
            # Победить так можно и с меньшим счётом, поэтому напоминаем правило
            line = texts['duel_crashed'].format(crashed[0])
            self.text(line, 4.2, colors.CARD_ACCENT, CENTER, 74.6, max_width=62)
            self.text(
                texts['duel_crash_rule'], 3.4, colors.ON_CARD_SOFT, CENTER, 78.4, max_width=62
            )
        else:
            line = texts[f'duel_reason_{arena.reason}']
            self.text(line, 3.8, colors.ON_CARD_SOFT, CENTER, 76, max_width=62)
        if self.session:
            wins = self.session.wins
            self.text(self.lobby_status(), 4.2, colors.ON_CARD, CENTER, 101, max_width=62)
        else:
            wins = self.records.tally(*(rider.player for rider in self.riders))
        line = f"{texts['duel_tally']}  {wins[0]} : {wins[1]}"
        self.text(line, 4.2, colors.ON_CARD, CENTER, 82.4, max_width=62)

    def lobby_status(self):
        """Что происходит с соперником, одной строкой."""
        session, other = self.session, 1 - self.session.seat
        if session.absent is not None:
            return self.texts['net_absent'].format(math.ceil(session.absent))
        if session.names[other] is None:
            if session.phase == 'over':
                return '' if self.arena.reason == 'left' else self.texts['net_left']
            connecting = session.seat or not session.key
            return self.texts['net_connecting' if connecting else 'net_wait']
        if session.ready[other]:
            return self.texts['net_ready'].format(session.names[other])
        if session.ready[session.seat]:
            return self.texts['net_not_ready'].format(session.names[other])
        return ''

    def draw_net(self):
        self.draw_settings_card('sign_net')
        self.draw_widgets()
        line, color = self.texts['net_rules_hint'], self.colors.ON_CARD_SOFT
        if self.net_message:
            line, color = self.texts[self.net_message], self.colors.CARD_ACCENT
        self.text(line, 3.8, color, CENTER, 115.2, max_width=62)

    def draw_lobby(self):
        session, colors, texts = self.session, self.colors, self.texts
        self.draw_settings_card('sign_net')
        if session.seat == 0 and session.names[1] is None:
            self.text(texts['net_key'], 5, colors.ON_CARD, CENTER, 36, max_width=62)
            rect = pygame.Rect(14, 42, 64, 14)
            self.patch(rect, 'key', plain=True)
            self.patch_text(rect, 'key', session.key or '…', 7, 4)
            line, color = 'net_send_key', colors.ON_CARD_SOFT
            if self.copied_time > 0:
                line = 'net_copied'
            elif not session.online and session.address.startswith('127.'):
                line, color = 'net_offline', colors.CARD_ACCENT
            self.text(texts[line], 3.8, color, CENTER, 62, max_width=62)
        elif session.names[0] is not None:
            for seat, x in ((0, 29), (1, 63)):
                head = self.art.head(54, 'open', False, session.snakes[seat])
                self.place(head, x, 40)
                self.text(self.seat_name(seat), 4.6, colors.ON_CARD, x, 47, max_width=30)
                if session.ready[seat]:
                    self.text(texts['ready'], 3.8, colors.CARD_ACCENT, x, 53, max_width=28)
            by_time = session.rules.mode == 'time'
            goal = session.rules.goal // 60 if by_time else session.rules.goal
            label = texts['duel_minutes' if by_time else 'duel_goal']
            self.text(f'{label}: {goal}', 4.6, colors.ON_CARD, CENTER, 63, max_width=62)
            self.draw_lobby_reactions()
        self.text(self.lobby_status(), 4.6, colors.ON_CARD, CENTER, 71, max_width=62)
        self.draw_widgets()

    def draw_lobby_reactions(self):
        """Подсказка: какая клавиша что показывает — и сами реакции игроков."""
        for number in range(REACTIONS):
            x = 26 + number * 13
            self.text(str(number + 1), 4, self.colors.ON_CARD_SOFT, x - 1.5, 81, 'midright')
            self.place(self.art.reaction(number), x + 3, 81)
        for seat, x in ((0, 29), (1, 63)):
            if self.session.reactions[seat]:
                self.place(self.art.reaction(self.session.reactions[seat][0]), x + 6.5, 36)

    def draw_duel(self):
        self.draw_settings_card('sign_duel')
        self.draw_widgets()
        self.text(
            self.texts['duel_crash_rule'], 3.6, self.colors.ON_CARD_SOFT, CENTER, 100.2,
            max_width=62,
        )

    def draw(self):
        if pygame.display.get_surface().get_size() != self.dim.get_size():
            self.layout()
        screen = pygame.display.get_surface()
        self.window = self.canvas or screen
        # Ткань вокруг игры неподвижна. Всё окно обновляется, только когда экран
        # меняется, поэтому игра не тормозит и на мониторах 4K и 5K.
        t = self.state_time - (CRASH_PAUSE if self.state == 'game_over' else 0)
        phase = 'before' if t < 0 else 'opening' if t < 0.3 else 'still'
        look = tuple(self.look.values())
        scene = self.state, self.settings_from, self.language, look, phase
        whole = scene != self.scene or phase == 'opening'
        if scene != self.scene:
            self.scene = scene
            self.backdrop = None
        self.window.set_clip(None if whole else self.view)
        {
            'menu': self.draw_menu,
            'settings': self.draw_settings,
            'look': self.draw_look,
            'controls': self.draw_controls,
            'bonuses': self.draw_bonuses,
            'help': self.draw_help,
            'duel': self.draw_duel,
            'net': self.draw_net,
            'lobby': self.draw_lobby,
            'net_paused': self.draw_net_paused,
            'net_menu': self.draw_net_menu,
            'players': self.draw_players,
            'records': self.draw_records,
            'journey': self.draw_journey,
            'update': self.draw_update,
            'entry': self.draw_entry,
            'playing': self.draw_playing,
            'paused': self.draw_pause,
            'game_over': self.draw_game_over,
        }[self.state]()
        self.shift = 0
        if self.canvas:
            area = screen.get_rect() if whole else self.view
            screen.blit(self.canvas, area, area)
        if whole:
            pygame.display.flip()
        else:
            pygame.display.update(self.view)
