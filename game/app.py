"""Игра целиком: окно, переходы между экранами и главный цикл.

SnakeGame собран из частей, чтобы файлы оставались обозримыми:
Menus — состав экранов, Screens, Help и Drawing — рисование, Controls — мышь
и клавиатура, OnlinePlay — игра по сети.
"""
import math
import os
import time
from random import uniform

import pygame

from game import paths
from game.constants import (
    COUNTDOWN_STEP, DOUBLE_TAP, DUEL_APPLES_ON_FIELD, DUEL_COUNTDOWN_STEP, DUEL_STARTS,
    HEIGHT, HOLD_TIME, WIDTH,
)
from game.core.arena import (
    COLS, DIRECTIONS, FPS, MINE_CUT, POINTS, POOP_FINE, ROWS, Arena, Rules,
)
from game.core.journey import LEVELS, PAGE, WORLDS, WORLDS_ON_PAGE
from game.core.records import NAME_LENGTH, NOTE_LENGTH, Records
from game.graphics.art import DARK, SNAKES, Art
from game.graphics.solid import solid
from game.graphics.styles import ARTS
from game.network.play import OnlinePlay
from game.settings import (
    BONUSES, DEFAULT_SERVER, DUEL_OPTIONS, LOOKS, VOLUMES, load_settings, save_settings,
)
from game.translations import TEXTS
from game.updates import Updates
from game.ui.controls import Controls
from game.ui.drawing import Drawing
from game.ui.help import Help
from game.ui.menus import Menus
from game.ui.screens import Screens
from game.ui.widgets import Button, TextButton


SLEPT = 2000  # миллисекунд между кадрами: дольше игра сама не думает


class Rider:
    """Игрок за змейкой: клавиши, ускорение и всё, что нужно только для показа."""

    def __init__(self, worm, seat, player=None):
        self.worm = worm
        self.seat = seat  # 0 или 1: чьи клавиши и чья змейка
        self.player = player  # номер игрока в таблице рекордов; по сети не нужен
        self.boost_key = None  # клавиша, которую держат ради ускорения
        self.last_tap = None, 0.0  # последнее направление и время нажатия
        self.held = None  # зажатая клавиша движения
        self.bulges = []  # проглоченные яблоки: расстояние от головы
        self.score_flash = 0.0

    def tap(self, key, action, time):
        """Нажата клавиша движения. Двойное нажатие ускоряет змейку сразу."""
        last_action, last_time = self.last_tap
        self.last_tap = action, time
        self.held = key
        double = action == last_action and time - last_time <= DOUBLE_TAP
        if double:
            self.start_boost()

    def hold(self, time):
        """Клавишу держат достаточно долго — змейка ускоряется."""
        if self.held is not None and self.boost_key is None:
            if time - self.last_tap[1] >= HOLD_TIME:
                self.start_boost()

    def start_boost(self):
        # Клавиша в сторону, куда змейка не повернула, не ускоряет
        if DIRECTIONS[self.last_tap[0]] == self.worm.heading:
            self.boost_key = self.held
            self.worm.boost = True

    def key_up(self, key):
        if key == self.held:
            self.held = None
        if key == self.boost_key:
            self.boost_key = None
            self.worm.boost = False

    def release(self):
        self.boost_key = self.held = None
        self.last_tap = None, 0.0
        self.worm.boost = False


class SnakeGame(Menus, Screens, Help, Drawing, Controls, OnlinePlay):
    def __init__(self):
        pygame.init()
        try:
            pygame.mixer.init()
        except pygame.error:
            os.environ['SDL_AUDIODRIVER'] = 'dummy'  # звука нет — играем молча
            pygame.mixer.init()

        settings = load_settings()
        self.look = {kind: settings[kind] for kind in LOOKS}

        # Окно занимает не больше 82% высоты экрана
        desktop_height = pygame.display.get_desktop_sizes()[0][1]
        unit = max(3, int(desktop_height * 0.82) // HEIGHT)
        self.window_size = (WIDTH * unit, HEIGHT * unit)
        self.fullscreen = False
        # Размер посчитан для главного монитора, на нём окно и открываем
        self.window = pygame.display.set_mode(self.window_size, pygame.RESIZABLE, display=0)
        self.arts = {}
        self.layout()
        pygame.display.set_icon(self.make_icon())
        self.clock = pygame.time.Clock()

        self.point_sound = pygame.mixer.Sound(paths.sound('point.wav'))
        self.eat_sound = pygame.mixer.Sound(paths.sound('eat.wav'))
        self.mine_sound = pygame.mixer.Sound(paths.sound('mine.wav'))
        self.lemon_sound = pygame.mixer.Sound(paths.sound('lemon.wav'))
        self.drop_sound = pygame.mixer.Sound(paths.sound('drop.wav'))
        self.splat_sound = pygame.mixer.Sound(paths.sound('splat.wav'))
        self.pop_sound = pygame.mixer.Sound(paths.sound('pop.wav'))
        self.snip_sound = pygame.mixer.Sound(paths.sound('snip.wav'))
        self.tail_sound = pygame.mixer.Sound(paths.sound('tail.wav'))
        self.bump_sound = pygame.mixer.Sound(paths.sound('bump.wav'))
        self.gold_sound = pygame.mixer.Sound(paths.sound('gold.wav'))
        pygame.mixer.music.load(paths.sound('game.wav'))
        pygame.mixer.music.play(-1)

        self.keys = settings['keys']
        self.keys2 = settings['keys2']
        self.duel_rules = {name: settings[name] for name in DUEL_OPTIONS}
        self.server = settings['server']  # адрес сервера для игры через интернет
        self.duel_from = 'menu'
        self.session = None  # матч по сети: HostSession или GuestSession
        self.net_message = ''  # ключ в TEXTS: почему закончился матч по сети
        self.net_view = None  # что показано на экране ожидания
        self.net_menu = False  # открыто ли окно «Выйти» поверх идущего матча
        self.copied_time = 0.0
        self.bonuses = settings['bonuses']  # какие бонусы включены
        self.volumes = {kind: settings[kind] for kind in VOLUMES}
        self.volumes_before_mute = settings['unmuted'] or {
            kind: value if self.loudness else 0.3 for kind, value in self.volumes.items()
        }
        self.wheel_from = self.wheel_last = None  # см. change_volume
        self.typed_key = None  # клавиша, которой закончили ввод текста
        self.apply_volume()
        self.apply_language(settings['language'])
        self.records = Records(paths.RECORDS_FILE, f"{self.texts['player']} 1")
        self.table_player = None  # чьи рекорды показаны; None — всех
        self.typing = None  # что сейчас вводят с клавиатуры, см. open_entry
        self.level = None  # уровень путешествия, если идёт он
        self.journey_page = 0  # страница карты уровней
        self.updates = Updates()
        self.update_seen = None  # состояние обновления, для которого сделаны кнопки

        self.running = True
        self.time = 0.0
        self.volume_time = 0.0  # сколько ещё показывать громкость в панели
        self.volume_shown = None  # какую именно: 'music', 'sound' или None — общую
        self.settings_from = 'menu'
        self.hand_cursor = False
        self.help_page = 0

        self.sound_button = Button((69, 2, 10, 10), '', self.toggle_mute)
        self.pause_button = Button((80, 2, 10, 10), '', self.toggle_pause)
        self.screens = self.make_screens()
        self.update_button = TextButton(
            (20, 76, 52, 8),
            lambda: self.texts['update_button'].format(self.updates.version), self.open_update,
            lambda: 'key',
        )
        self.reset_game()
        self.open('menu')

    # --- Подготовка ---

    def layout(self):
        """Подбирает размер стежка под окно и ставит игру по центру."""
        self.window = pygame.display.get_surface()
        width, height = self.window.get_size()
        unit = max(2, min(width // WIDTH, height // HEIGHT))
        if any(art.unit != unit for art in self.arts.values()):
            self.arts = {}
        self.unit = unit
        self.origin = ((width - WIDTH * unit) // 2, (height - HEIGHT * unit) // 2)
        self.view = pygame.Rect(self.origin, (WIDTH * unit, HEIGHT * unit))
        self.scene = None  # что нарисовано сейчас; None — перерисовать всё
        self.backdrop = None
        self.shift = 0  # сдвиг выезжающего окна по вертикали
        self.dim = solid((width, height))
        self.shade = solid((WIDTH * unit, HEIGHT * unit))  # темнота на уровнях
        self.shade.fill(DARK)
        # Запасной кадр для окна с прозрачностью, см. game/graphics/solid.py
        self.canvas = solid((width, height)) if self.window.get_masks()[3] else None
        self.apply_look()

    def art_for(self, style):
        if style not in self.arts:
            self.arts[style] = ARTS[style](self.unit)
        return self.arts[style]

    def apply_look(self):
        """Готовит рисование под выбранный стиль и картинку."""
        self.art = self.art_for(self.look['style'])
        self.colors = self.art.c
        self.backgrounds = {}
        self.field = self.sample_field = None
        self.thumbnails = {}
        self.dim.fill(self.colors.SHADE)

    @staticmethod
    def make_icon():
        art = Art(10)
        icon = art.patch(12, 12, 'blue').copy()
        head = art.head(-18, 'open', False)
        icon.blit(head, head.get_rect(center=(60, 60)))
        return pygame.transform.smoothscale(icon, (64, 64))

    # --- Переходы между экранами ---

    def open(self, state):
        self.state = state
        self.state_time = 0.0
        self.focus = 0
        self.dragging = None
        self.pending_action = None
        for rider in self.riders:
            rider.release()

    def start_game(self):
        self.finish_game()
        self.reset_game()
        self.open('playing')

    def toggle_pause(self):
        if self.session:
            if self.state == 'playing' and self.session.can_pause:
                self.session.pause()
            elif self.session.phase == 'play':
                # Пауза уже потрачена: матч идёт, но выйти из него можно
                self.net_menu = not self.net_menu
            else:
                self.session.resume()
            return
        if self.state == 'playing':
            self.open('paused')
        else:
            # Отсчёт даёт время найти змейку глазами
            moving = self.duel or self.me.worm.direction
            self.start_countdown(COUNTDOWN_STEP if moving else 0)
            self.open('playing')

    def start_countdown(self, step):
        self.countdown_step = step
        self.countdown = 3 * step

    def restart(self):
        if self.level:
            self.start_level(self.level, self.me.player)
        elif self.duel:
            self.start_duel()
        else:
            self.start_game()

    def go_to_menu(self):
        if self.session or self.state == 'net':
            back = 'net' if self.session else 'menu'
            self.leave_session()
            if back == 'net':
                self.open_net()
                return
        self.finish_game()
        self.leave_level()
        self.open('menu')

    def open_settings(self):
        self.settings_from = self.state
        self.open('settings')

    def close_settings(self):
        self.save()
        self.open(self.settings_from)
        self.focus_on_button('settings')

    def open_look(self):
        self.open('look')

    def close_page(self):
        """Возврат со страницы настроек к кнопке, которой её открыли."""
        page = self.state
        self.save()
        if page == 'records' or page == 'duel' and self.duel_from == 'menu':
            self.open('menu')
            self.focus_on_button('top' if page == 'records' else 'duel')
            return
        self.open('settings')
        if page == 'players':
            # У этой кнопки вместо подписи имя игрока
            self.focus = next(
                i for i, widget in enumerate(self.screens['settings'])
                if getattr(widget, 'action', None) == self.open_players
            )
        else:
            self.focus_on_button(page)

    # --- Путешествие ---

    def open_journey(self, number=None):
        """Карта уровней; выбран number или первый ещё не пройденный."""
        self.finish_game()
        self.leave_level()
        self.settings_from = 'menu'
        if number is None or not self.records.level_open(number):
            number = next(
                (level.number for level in LEVELS if not self.records.level_result(level.number)),
                1,
            )
        self.journey_page = (number - 1) // PAGE
        self.make_journey()
        self.open('journey')
        self.focus = next(
            i for i, widget in enumerate(self.screens['journey'])
            if getattr(widget, 'level', None) is LEVELS[number - 1]
        )

    def flip_journey(self, step):
        """Листает карту. False — дальше страниц нет."""
        page = self.journey_page + step
        if not 0 <= page * WORLDS_ON_PAGE < len(WORLDS):
            return False
        focus, old = self.focus, len(self.screens['journey'])
        self.journey_page = page
        self.make_journey()
        new = len(self.screens['journey'])
        # Три последние — кнопки под картой, а миров на странице бывает меньше
        self.focus = focus + new - old if focus >= old - 3 else min(focus, new - 4)
        self.scene = None
        return True

    def close_journey(self):
        self.open('menu')
        self.focus_on_button('journey')

    def start_level(self, level, player=None):
        """player — кто играл до этого: на паузе могли выбрать другого."""
        player = player or self.records.current
        if not self.records.level_open(level.number, player):
            self.bump_sound.play()
            return
        self.finish_game()
        self.set_arena(level.arena(), (player,), level)
        self.open('playing')

    def leave_level(self):
        if self.level:
            self.reset_game()

    def finish_level(self):
        """Уровень закончен: считает звёзды и запоминает результат."""
        seconds = self.arena.clock
        self.stars = 0
        if self.arena.reached_goal(self.me.worm):
            self.stars = self.level.stars(seconds)
            self.new_record = self.records.pass_level(
                self.level.number, self.stars, seconds, self.me.player,
            )
            self.gold_sound.play()
        self.make_game_over()
        self.open('game_over')

    # --- Обновление ---

    def open_update(self):
        self.settings_from = 'menu'
        self.make_update()
        self.open('update')
        self.update_seen = self.updates.state

    def close_update(self):
        self.open('menu')

    def cancel_update(self):
        if self.updates.cancel():
            self.close_update()

    def follow_update(self):
        """Показывает, что изменилось в фоновой работе обновления."""
        state = self.updates.state
        if state and self.update_button not in self.screens['menu']:
            self.screens['menu'].append(self.update_button)
        if self.state == 'update' and state != self.update_seen:
            self.update_seen = state
            self.make_update()
            if state == 'restart':
                self.running = False

    # --- Инструкция ---

    def open_help(self):
        self.settings_from = 'menu'
        self.help_page = 0
        self.open('help')
        self.focus = 2  # сразу на «дальше»

    def close_help(self):
        self.open('menu')
        self.focus_on_button('help')

    def flip_help(self, step):
        self.help_page = (self.help_page + step) % len(self.texts['help_pages'])

    # --- Игра вдвоём ---

    @property
    def duel(self):
        """Идёт ли сейчас матч, а не игра одного."""
        return self.arena.rules is not None and self.level is None

    @property
    def duelists(self):
        return self.records.current, self.records.second

    def open_duel(self):
        self.records.ensure_second(self.texts['player'])
        self.duel_from = 'settings' if self.state == 'settings' else 'menu'
        if self.duel_from == 'menu':
            self.settings_from = 'menu'
        self.make_duel()
        self.open('duel')
        self.focus = len(self.screens['duel']) - 2  # сразу на «Начать»

    def change_duelist(self, seat, step):
        """Следующий игрок на этом месте. Если он сидит на другом — меняются местами."""
        ids = [player['id'] for player in self.records.players]
        player_id = ids[(ids.index(self.duelists[seat]) + step) % len(ids)]
        if player_id == self.duelists[seat]:
            return
        if seat == 0:
            self.records.choose(player_id)
        else:
            self.records.choose_second(player_id)
        self.table_player = None

    def set_duel_rule(self, name, option):
        self.duel_rules[name] = option
        if name == 'speed' and not self.session and not self.level:
            self.arena.set_pace(option)  # на паузе меняется сразу
        self.make_duel()
        self.make_net()
        self.save()

    def match_goal(self):
        mode = self.duel_rules['duel_mode']
        return mode, self.duel_rules[f'duel_{mode}'] * (60 if mode == 'time' else 1)

    def start_duel(self):
        self.finish_game()
        self.records.ensure_second(self.texts['player'])
        mode, goal = self.match_goal()
        arena = Arena(
            DUEL_STARTS, DUEL_APPLES_ON_FIELD, Rules(mode, goal), ROWS // 2,
            bonuses=self.bonuses, pace=self.duel_rules['speed'],
        )
        self.set_arena(arena, self.duelists)
        self.open('playing')
        self.start_countdown(DUEL_COUNTDOWN_STEP)

    # --- Игроки и рекорды ---

    @property
    def best(self):
        return self.records.best()

    def open_players(self):
        self.make_players()
        self.open('players')
        self.focus = self.records.players.index(self.records.player(self.records.current))

    def press_player(self, player_id):
        """Первое нажатие выбирает игрока, повторное открывает его имя."""
        if player_id != self.records.current:
            self.records.choose(player_id)
            self.table_player = None
            return

        def rename(name):
            self.records.rename(player_id, name)

        self.open_entry('player_name', self.records.name(), NAME_LENGTH, rename, player_id)

    def create_player(self):
        def create(name):
            self.records.add_player(name)
            self.table_player = None

        self.open_entry('new_player', '', NAME_LENGTH, create)

    def open_records(self):
        self.settings_from = 'menu'
        self.make_records()
        self.open('records')

    def switch_table(self):
        """Все игроки или только текущий."""
        self.table_player = None if self.table_player else self.records.current
        self.make_records()

    def edit_note(self, record):
        self.open_entry(
            'add_note', record['note'], NOTE_LENGTH,
            lambda note: self.records.sign(record, note),
        )

    def focus_on_button(self, label):
        self.focus = next(
            i for i, widget in enumerate(self.screens[self.state])
            if getattr(widget, 'label', '') == label
        )

    def quit(self):
        self.running = False

    # --- Настройки ---

    def save(self):
        save_settings({
            'keys': self.keys,
            'keys2': self.keys2,
            **self.volumes,
            'unmuted': self.volumes_before_mute if self.loudness == 0 else None,
            'bonuses_off': [kind for kind in BONUSES if kind not in self.bonuses],
            # Встроенный адрес не запоминаем: в новой версии он может смениться
            'server': '' if self.server == DEFAULT_SERVER else self.server,
            'language': self.language,
            **self.look,
            **self.duel_rules,
        })

    def apply_language(self, language):
        self.language = language
        self.texts = TEXTS[language]
        pygame.display.set_caption(self.texts['caption'])

    def set_language(self, language):
        self.apply_language(language)
        self.save()

    def set_look(self, kind, option):
        # Одинаковых змеек у двух игроков не бывает: они меняются
        other = {'snake': 'snake2', 'snake2': 'snake'}.get(kind)
        if other and self.look[other] == option:
            self.look[other] = self.look[kind]
        self.look[kind] = option
        self.apply_look()
        self.save()

    def toggle_bonus(self, kind):
        """Включает или выключает бонус; действует со следующей игры."""
        self.bonuses = [k for k in BONUSES if (k in self.bonuses) != (k == kind)]
        self.save()

    @property
    def loudness(self):
        return max(self.volumes.values())

    def apply_volume(self):
        sound = self.volumes['sound']
        pygame.mixer.music.set_volume(self.volumes['music'])
        for effect in (
            self.eat_sound, self.mine_sound, self.lemon_sound, self.drop_sound,
            self.splat_sound, self.pop_sound, self.snip_sound,
            self.tail_sound, self.bump_sound, self.gold_sound,
        ):
            effect.set_volume(sound)
        # Сигнал очка тише, чтобы не заглушать хруст и глоток
        self.point_sound.set_volume(sound * 0.5)

    def set_volume(self, kind, value):
        self.volumes[kind] = round(min(1.0, max(0.0, value)), 2)
        self.apply_volume()
        self.volume_time, self.volume_shown = 1.4, kind

    def change_volume(self, delta, kind=None):
        """Без kind меняет и музыку, и звуки, но выключенное не включает."""
        if kind is None:
            if self.volumes != self.wheel_last:
                # Отсюда начали крутить: до нуля и обратно вернётся то, что звучало
                self.wheel_from = dict(
                    self.volumes if self.loudness else self.volumes_before_mute
                )
            names = [name for name in VOLUMES if self.wheel_from[name] > 0] or VOLUMES
        else:
            names = (kind,)
        for name in names:
            self.set_volume(name, self.volumes[name] + delta)
        if kind is None:
            self.wheel_last = dict(self.volumes)
            if self.loudness == 0:
                self.volumes_before_mute = dict(self.wheel_from)
        self.volume_shown = kind
        self.save()

    def toggle_mute(self):
        muted = self.loudness == 0
        if not muted:
            self.volumes_before_mute = dict(self.volumes)
        for kind in VOLUMES:
            self.set_volume(kind, self.volumes_before_mute[kind] if muted else 0)
        self.volume_shown = None
        self.save()

    # --- Игровая логика ---

    def set_arena(self, arena, players=(None,), level=None):
        if level is not self.level:
            # У уровня своя картинка поля и стены
            self.level = level
            self.field = None
            self.backgrounds.pop('game', None)
        self.arena = arena
        self.stars = 0  # сколько звёзд получено за уровень
        self.gold_view = None  # где нарисовано золотое яблоко: оно скользит между клетками
        self.riders = [
            Rider(worm, seat, player)
            for seat, (worm, player) in enumerate(zip(arena.worms, players))
        ]
        self.start_countdown(0)
        self.new_record = False
        self.result = None  # запись об игре в таблице рекордов
        self.particles = []
        self.labels = []  # всплывающие «+3» и «−3»: x, y, надпись, сколько ещё видна

    @property
    def me(self):
        return self.riders[0]

    def reset_game(self):
        # Первое яблоко — в верхней половине, чтобы его не закрыла подсказка
        self.set_arena(Arena(
            [(COLS // 2, ROWS // 2)], first_rows=ROWS // 2 - 1, bonuses=self.bonuses,
            pace=self.duel_rules['speed'],
        ), (self.records.current,))

    def finish_game(self):
        """Записывает результат игры одного, если его ещё нет в таблице."""
        score = self.me.worm.score
        if not self.duel and not self.level and score and self.result is None:
            # На паузе могли выбрать другого игрока, а очки набрал этот
            player = self.me.player
            self.new_record = score > self.records.best(player)
            self.result = self.records.add_game(score, player)

    def game_over(self):
        if self.level:
            self.finish_level()
            return
        self.finish_game()
        if self.duel:
            winner = self.arena.winner
            self.records.add_duel(
                [rider.player for rider in self.riders],
                [rider.worm.score for rider in self.riders],
                None if winner is None else self.riders[winner].player,
            )
        self.make_game_over()
        self.open('game_over')

    def skin(self, rider):
        return SNAKES[self.snake_name(rider)]

    def rider_name(self, rider):
        if self.session:
            return self.session.names[rider.seat] or self.names_seen[rider.seat]
        return self.records.name(rider.player)

    def seat_name(self, seat):
        """Имя для показа; в игре по сети своё отмечено."""
        name = self.rider_name(self.riders[seat]) if self.duel else self.session.names[seat]
        if self.session and seat == self.session.seat:
            return self.texts['net_you'].format(name)
        return name

    def snake_name(self, rider):
        if self.session:
            return self.session.snakes[rider.seat]
        return self.look['snake2' if rider.seat else 'snake']

    def burst(self, cell, colors, count):
        """Разлетающиеся обрывки ниток."""
        x, y = self.cell_center(cell)
        for i in range(count):
            angle, speed = uniform(0, math.tau), uniform(8, 26)
            self.particles.append([
                x, y, math.cos(angle) * speed, math.sin(angle) * speed,
                uniform(0.25, 0.5), colors[i % len(colors)],
            ])

    def handle_arena_event(self, name, worm=None, cell=None, kind=None):
        rider = next((r for r in self.riders if r.worm is worm), None)
        if name == 'eat':
            self.show_eaten(rider, cell, kind)
        elif name == 'move' and worm.boost:
            self.burst(worm.trail[0], self.skin(rider).bands, 2)
        elif name == 'drop':
            self.drop_sound.play()
            self.burst(cell, ((150, 92, 48),), 6)
        elif name == 'touch':
            self.tail_sound.play()
        elif name == 'crash':
            # Здесь cell — во что врезалась: в стену или в собственный хвост
            (self.tail_sound if cell == 'body' else self.bump_sound).play()
            self.burst(worm.head, self.skin(rider).bands, 12)
        elif name == 'finish' and not self.session:
            self.game_over()

    def show_eaten(self, rider, cell, kind):
        """Звук, брызги и надпись, когда змейка что-то съела."""
        x, y = self.cell_center(cell)
        if kind == 'poop':
            self.splat_sound.play()
            self.burst(cell, ((150, 92, 48), (188, 128, 76)), 24)
            self.labels.append([x, y, f'−{POOP_FINE}', 1.1])
            return
        if kind == 'mine':
            self.mine_sound.play()
            self.burst(cell, ((255, 150, 60), (92, 98, 122), self.colors.WHITE), 26)
            self.labels.append([x, y, f'−{MINE_CUT}', 0.9])
            return
        if kind == 'tail':
            self.tail_sound.play()
            self.snip_sound.play()
            rider.bulges.append(0.0)
            rider.score_flash = 0.35
            victim = self.riders[1 - rider.seat]
            self.burst(cell, self.skin(victim).bands, 16)
            self.labels.append([x, y, f"+{POINTS['tail']}", 0.9])
            hx, hy = self.cell_center(victim.worm.head)
            self.labels.append([hx, hy - 4, f"−{POINTS['tail']}", 0.9])
            return
        self.eat_sound.play()
        rider.bulges.append(0.0)
        if kind == 'lemon':
            self.lemon_sound.play()
            self.burst(cell, ((238, 240, 76), self.colors.WHITE), 12)
            return
        self.point_sound.play()
        rider.score_flash = 0.35
        if kind == 'gold':
            self.gold_sound.play()
            self.burst(cell, (self.colors.GOLD, self.colors.WHITE), 30)
            self.labels.append([x, y, f"+{POINTS['gold']}", 1.2])
        elif kind == 'banana':
            self.burst(cell, ((255, 220, 70), self.colors.WHITE), 18)
            self.labels.append([x, y, f"+{POINTS['banana']}", 0.9])
        else:
            self.burst(cell, (self.colors.RED, self.colors.WHITE), 12)

    def update(self, dt):
        self.time += dt
        self.state_time += dt
        self.volume_time = max(0.0, self.volume_time - dt)
        self.follow_update()
        if self.state in ('playing', 'net_menu', 'game_over'):
            for cell in self.arena.apples:
                self.arena.apples[cell] += dt
            for rider in self.riders:
                rider.score_flash = max(0.0, rider.score_flash - dt)
                rider.bulges = [b + dt * 14 for b in rider.bulges if b < rider.worm.length]
            for p in self.particles:
                p[0] += p[2] * dt
                p[1] += p[3] * dt
                p[4] -= dt
            self.particles = [p for p in self.particles if p[4] > 0]
            self.labels = [
                [x, y - 5 * dt, text, left - dt] for x, y, text, left in self.labels if left > dt
            ]
        if self.state in ('playing', 'net_menu'):
            self.follow_gold(dt)
        if self.state == 'playing':
            for rider in self.riders:
                rider.hold(self.time)
        if self.session:
            self.update_session(dt)
            return
        if self.state != 'playing':
            return
        if self.countdown > 0:
            self.countdown -= dt
            if self.countdown <= 0 and self.duel:
                self.arena.start()
            return
        for event in self.arena.update(dt):
            self.handle_arena_event(*event)

    def follow_gold(self, dt):
        """Золотое яблоко перескакивает по клеткам, а рисуем его плавно."""
        cell = self.arena.gold
        if cell is None:
            self.gold_view = None
            return
        x, y = self.cell_center(cell)
        if self.gold_view is None:
            self.pop_sound.play()  # появилось
            self.gold_view = [x, y]
        step = min(1.0, dt * 18)
        self.gold_view[0] += (x - self.gold_view[0]) * step
        self.gold_view[1] += (y - self.gold_view[1]) * step

    # --- Главный цикл ---

    def run(self):
        self.updates.check()
        woke = time.time()
        while self.running:
            passed = self.clock.tick(FPS)
            # Во сне часы pygame стоят, а обычные идут
            now = time.time()
            slept, woke = max(passed, (now - woke) * 1000) > SLEPT, now
            dt = min(0.1, passed / 1000)
            if slept and self.state == 'playing' and not self.session:
                self.toggle_pause()  # компьютер спал: даём время вспомнить, где змейка
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.update_cursor()
            self.draw()
        self.finish_game()
        self.save()
        if self.session:
            self.session.leave()
        pygame.quit()
        if self.updates.state == 'restart':
            self.updates.launch()


def main():
    paths.prepare()
    SnakeGame().run()
