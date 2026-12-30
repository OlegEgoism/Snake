"""Мышь, клавиатура и ввод текста."""
import math
import re

import pygame

from game.constants import CRASH_PAUSE, VOLUME_STEP
from game.core.arena import DIRECTIONS
from game.network.connection import clean_key, parse_key
from game.network.relay import CODE_LENGTH, clean_server
from game.settings import ACTIONS, ARROW_KEYS, DEFAULT_KEYS, free_keys

# Клавиши, на которых в русской раскладке стоят Х, Ъ, Ж, Э, Б, Ю и Ё
SIGN_KEYS = {
    pygame.KSCAN_LEFTBRACKET: pygame.K_LEFTBRACKET,
    pygame.KSCAN_RIGHTBRACKET: pygame.K_RIGHTBRACKET,
    pygame.KSCAN_SEMICOLON: pygame.K_SEMICOLON,
    pygame.KSCAN_APOSTROPHE: pygame.K_QUOTE,
    pygame.KSCAN_COMMA: pygame.K_COMMA,
    pygame.KSCAN_PERIOD: pygame.K_PERIOD,
    pygame.KSCAN_GRAVE: pygame.K_BACKQUOTE,
}
# Номер клавиши на клавиатуре: какая реакция
REACTION_KEYS = {
    pygame.KSCAN_1: 0, pygame.KSCAN_2: 1, pygame.KSCAN_3: 2, pygame.KSCAN_4: 3,
    pygame.KSCAN_KP1: 0, pygame.KSCAN_KP2: 1, pygame.KSCAN_KP3: 2, pygame.KSCAN_KP4: 3,
}
CONFIRM_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
PASTE_MODS = pygame.KMOD_CTRL | pygame.KMOD_META
SYSTEM_MODS = pygame.KMOD_META | pygame.KMOD_LALT
# Если такой клавишей рулят, сочетания с ней не отбрасываем
SYSTEM_KEYS = pygame.K_LMETA, pygame.K_RMETA, pygame.K_LALT
VOLUME_UP_KEYS = (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS)
VOLUME_DOWN_KEYS = (pygame.K_MINUS, pygame.K_KP_MINUS)


def event_key(event):
    """Код клавиши; в русской раскладке — код латинской буквы на той же клавише."""
    if 127 < event.key < 0x40000000:
        index = event.scancode - pygame.KSCAN_A
        if 0 <= index < 26:
            return pygame.K_a + index
        if event.key in range(0x400, 0x500):
            return SIGN_KEYS.get(event.scancode, event.key)
    return event.key


class Controls:
    """Часть SnakeGame."""

    # --- Игроки и рекорды ---

    def open_entry(self, title, text, limit, finish, player_id=None):
        """Ввод текста. finish получает готовую строку; имя игрока не бывает пустым."""
        self.typing = {
            'title': title, 'text': text, 'limit': limit, 'finish': finish,
            'player_id': player_id, 'from': self.state, 'focus': self.focus,
            'taken': False,
        }
        self.open('entry')
        pygame.key.start_text_input()
        pygame.key.set_repeat(400, 40)

    def type_text(self, text):
        """Добавляет только символы, которые есть в шрифте."""
        entry = self.typing
        entry['taken'] = False
        if entry['title'] == 'net_key':
            entry['text'] = clean_key(entry['text'] + text)
            return
        for symbol in text:
            if len(entry['text']) < entry['limit'] and self.art.can_show(symbol):
                if symbol != ' ' or entry['text']:
                    entry['text'] += symbol

    def paste(self):
        try:
            text = pygame.scrap.get_text()
        except pygame.error:
            return  # в буфере обмена не текст
        if self.typing['title'] == 'net_key':
            # Ключ могли скопировать вместе с соседними словами
            found = re.search(r'\w{4}-\w{4}(-\w{4})?', text, re.ASCII) or re.search(
                r'\b\w{12}\b|\b\w{8}\b', text, re.ASCII
            )
            if found:
                text = found[0]
            if found or len(self.typing['text']) == self.typing['limit']:
                self.typing['text'] = ''
        self.type_text(text)

    def finish_entry(self):
        entry = self.typing
        text = ' '.join(entry['text'].split())
        if entry['title'] == 'net_key':
            entry['taken'] = len(text) != CODE_LENGTH and parse_key(text) is None
            if entry['taken']:
                return
        elif entry['title'] == 'net_server':
            entry['taken'] = bool(text) and clean_server(text) is None
            if entry['taken']:
                return
        elif entry['title'] != 'add_note':
            entry['taken'] = self.records.name_taken(text, entry['player_id'])
            if not text or entry['taken']:
                return
        if entry['title'] == 'net_key':
            self.close_entry()
            entry['finish'](text)
            return
        entry['finish'](text)
        self.close_entry()

    def close_entry(self):
        entry, self.typing = self.typing, None
        pygame.key.stop_text_input()
        pygame.key.set_repeat()
        if entry['from'] == 'players':
            self.open_players()
        elif entry['from'] == 'net':
            self.open_net()
            if entry['title'] == 'net_key':
                self.focus_on_button('net_join')
            elif entry['title'] == 'player_name':
                self.focus = 0
        elif entry['from'] == 'records':
            self.make_records()
            self.open('records')
            self.focus = min(entry['focus'], len(self.screens['records']) - 1)
        else:
            self.open('game_over')
            self.state_time = CRASH_PAUSE + 0.3

    # --- Настройки ---

    @property
    def key_sets(self):
        return self.keys, self.keys2

    def start_rebinding(self, seat, action):
        self.pending_action = seat, action

    def rebind(self, key):
        seat, action = self.pending_action
        self.pending_action = None
        if key in (pygame.K_ESCAPE, pygame.K_F11):
            return
        # Если клавиша уже занята, действия меняются клавишами
        old = self.key_sets[seat][action]
        for keys in self.key_sets:
            for other, code in keys.items():
                if code == key:
                    keys[other] = old
        self.key_sets[seat][action] = key
        self.save()

    def reset_keys(self):
        self.keys = dict(DEFAULT_KEYS)
        self.keys2 = free_keys(self.keys)
        self.save()

    def action_for(self, key):
        """Направление для клавиши: сначала назначенные, затем стрелки."""
        for action in ACTIONS:
            if self.keys[action] == key:
                return action
        return ARROW_KEYS.get(key)

    def steer(self, key):
        """Передаёт клавишу змейке. Возвращает False, если клавиша не для движения."""
        if self.session:
            action = self.action_for(key)
            if action is None:
                return False
            rider = self.riders[self.session.seat]
            self.session.turn(DIRECTIONS[action])
            rider.tap(key, action, self.time)
            return True
        if self.duel:
            for rider in self.riders:
                for action in ACTIONS:
                    if self.key_sets[rider.seat][action] == key:
                        break
                else:
                    continue
                break
            else:
                return False
        else:
            rider, action = self.me, self.action_for(key)
            if action is None:
                return False
        rider.worm.turn(DIRECTIONS[action])
        rider.tap(key, action, self.time)
        return True

    # --- Окно и мышь ---

    def mouse_position(self, position=None):
        """Положение мыши в стежках."""
        x, y = position or pygame.mouse.get_pos()
        return (x - self.origin[0]) / self.art.unit, (y - self.origin[1]) / self.art.unit

    def clickable(self):
        """Элементы, на которые сейчас можно нажать мышью."""
        if not self.card_visible():
            return []
        widgets = list(self.screens[self.state])
        if self.state in ('playing', 'paused'):
            widgets += [self.sound_button, self.pause_button]
        return widgets

    def widget_at(self, position):
        for widget in self.clickable():
            if widget.rect.collidepoint(position):
                return widget
        return None

    def update_cursor(self):
        hand = self.widget_at(self.mouse_position()) is not None
        if hand != self.hand_cursor:
            self.hand_cursor = hand
            pygame.mouse.set_cursor(
                pygame.SYSTEM_CURSOR_HAND if hand else pygame.SYSTEM_CURSOR_ARROW
            )

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window_size = self.window.get_size()
            pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            pygame.display.set_mode(self.window_size, pygame.RESIZABLE)

    # --- Обработка событий ---

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.quit()
        elif event.type == pygame.WINDOWEXPOSED:
            self.scene = None
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.typed_key = None
            started = self.duel or self.me.worm.direction
            if self.state == 'playing' and started and not self.session:
                self.toggle_pause()
        elif event.type == pygame.TEXTINPUT:
            if self.typing and (self.typing['title'] != 'net_key' or event.text.isascii()):
                self.type_text(event.text)
        elif event.type == pygame.KEYDOWN:
            key = event_key(event)
            if key == self.typed_key:
                self.typed_key = None  # повтор бывает только один
                return
            if self.typing and key == pygame.K_v and event.dict.get('mod', 0) & PASTE_MODS:
                self.paste()
            elif self.typing and self.typing['title'] == 'net_key' and key != event.key:
                self.type_text(chr(key))  # ключ можно набирать и в русской раскладке
            elif (
                not self.pending_action and event.dict.get('mod', 0) & SYSTEM_MODS
                and not any(code in SYSTEM_KEYS for keys in self.key_sets for code in keys.values())
            ):
                pass  # Cmd+M, Alt+Enter и подобное — для системы, а не для игры
            elif not self.pending_action and (
                self.drop(key) or self.react(event.scancode, key)
            ):
                pass
            else:
                self.handle_key(key)
        elif event.type == pygame.KEYUP:
            self.typed_key = None
            for rider in self.riders:
                rider.key_up(event_key(event))
        elif event.type == pygame.MOUSEWHEEL:
            if event.y:
                self.change_volume(math.copysign(VOLUME_STEP, event.y))
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.handle_click(self.mouse_position(event.pos))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.dragging:
                self.dragging = None
                self.save()
        elif event.type == pygame.MOUSEMOTION:
            position = self.mouse_position(event.pos)
            if self.dragging:
                self.dragging.drag(self, position)
            elif not self.typing:
                # При вводе текста Enter всегда значит «Готово», где бы ни была мышь
                self.focus_on(self.widget_at(position))

    def react(self, scancode, key):
        """Клавиши 1–4 в игре по сети; раскладка не важна."""
        if not self.session or self.typing or scancode not in REACTION_KEYS:
            return False
        if self.state == 'playing' and self.action_for(key):
            return False  # клавишу назначили для движения
        self.session.react(REACTION_KEYS[scancode])
        return True

    def drop(self, key):
        """Отложить какашку, если это клавиша для неё."""
        if self.state != 'playing' or not self.duel or self.countdown > 0:
            return False
        assigned = any(key in keys.values() for keys in self.key_sets)
        if key == pygame.K_KP_ENTER and not assigned:
            key = pygame.K_RETURN
        first, second = (keys['drop'] for keys in self.key_sets)
        if self.session:
            # По сети годится клавиша любого из двух мест, если ею не рулят
            if key != first and (key != second or self.action_for(key)):
                return False
            seat = self.session.seat
        elif key in (first, second):
            seat = 0 if key == first else 1
        else:
            return False
        rider = self.riders[seat]
        cell = self.session.drop_poop() if self.session else self.arena.drop_poop(rider.worm)
        if cell:
            self.handle_arena_event('drop', rider.worm, cell)
        return True

    def card_visible(self):
        return self.state != 'game_over' or self.state_time >= CRASH_PAUSE

    def focus_on(self, widget):
        if widget in self.screens[self.state]:
            self.focus = self.screens[self.state].index(widget)

    def handle_click(self, position):
        if self.pending_action:
            self.pending_action = None
            return
        widget = self.widget_at(position)
        if widget:
            self.focus_on(widget)
            widget.press(self, position)

    def handle_key(self, key):
        if self.pending_action:
            self.rebind(key)
            return
        if key == pygame.K_F11:
            self.toggle_fullscreen()
            return
        if self.typing:
            entry = self.typing
            self.handle_entry_key(key)
            if self.typing is not entry:
                self.typed_key = key  # её повтор не должен нажать кнопку на новом экране
            return
        action = self.action_for(key)
        in_menu = self.state != 'playing'
        if self.state == 'net_paused' and self.session.paused_by != self.session.seat:
            # Паузу поставил соперник: клавиши, которыми только что рулили,
            # не должны менять громкость или выводить из матча
            if key == pygame.K_SPACE or (self.state_time < 0.7 and key != pygame.K_ESCAPE):
                return
        if not in_menu and self.steer(key):
            pass
        elif key == pygame.K_ESCAPE:
            self.handle_escape()
        elif key == pygame.K_p and self.state in ('playing', 'paused', 'net_paused', 'net_menu'):
            self.toggle_pause()
        elif key == pygame.K_SPACE and not in_menu:
            self.toggle_pause()
        elif key == pygame.K_SPACE and self.state in ('paused', 'net_paused', 'net_menu'):
            self.toggle_pause()  # пробел продолжает игру, что бы ни было выбрано
        elif key in CONFIRM_KEYS and in_menu:
            if self.card_visible() and self.screens[self.state]:
                self.screens[self.state][self.focus].press(self)
        elif action and in_menu:
            self.move_focus(action)
        elif key in VOLUME_UP_KEYS:
            self.change_volume(VOLUME_STEP)
        elif key in VOLUME_DOWN_KEYS:
            self.change_volume(-VOLUME_STEP)
        elif key == pygame.K_m:
            self.toggle_mute()

    def handle_entry_key(self, key):
        if key == pygame.K_BACKSPACE:
            self.typing['text'] = self.typing['text'][:-1]
            self.typing['taken'] = False
        elif key == pygame.K_ESCAPE:
            self.close_entry()
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.screens['entry'][self.focus].press(self)
        elif key in (pygame.K_UP, pygame.K_DOWN, pygame.K_TAB):
            self.focus = 1 - self.focus

    def handle_escape(self):
        if not self.card_visible():
            return  # итог ещё не показан: Esc нажимали, чтобы поставить паузу
        if self.state in ('playing', 'paused'):
            self.toggle_pause()
        elif self.state == 'settings':
            self.close_settings()
        elif self.state in ('look', 'controls', 'bonuses', 'players', 'records', 'duel'):
            self.close_page()
        elif self.state in ('net_paused', 'net_menu'):
            self.toggle_pause()
        elif self.state == 'help':
            self.close_help()
        elif self.state == 'journey':
            self.close_journey()
        elif self.state == 'update':
            if self.updates.state == 'loading':
                self.cancel_update()
            elif self.updates.state in ('found', 'failed'):
                self.close_update()
        elif self.state == 'game_over' and self.level:
            self.open_journey(self.level.number)
        elif self.state in ('game_over', 'net', 'lobby'):
            self.go_to_menu()

    def move_focus(self, action):
        if not self.card_visible() or not self.screens[self.state]:
            return
        if self.state == 'help' and action in ('left', 'right'):
            self.flip_help(1 if action == 'right' else -1)
            return
        widgets = self.screens[self.state]
        if action in ('up', 'down'):
            step = 1 if action == 'down' else -1
            self.focus = (self.focus + step) % len(widgets)
        else:
            widgets[self.focus].adjust(self, 1 if action == 'right' else -1)
