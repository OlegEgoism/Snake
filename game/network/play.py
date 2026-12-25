"""Экраны и ход игры по сети со стороны интерфейса."""
import pygame

from game.core.arena import Rules
from game.network.connection import KEY_LENGTH, parse_key
from game.network.relay import CODE_LENGTH, clean_server
from game.network.session import GuestSession, HostSession, home_dial, server_dial

SERVER_LENGTH = 60


class OnlinePlay:
    """Часть SnakeGame."""

    # --- Игра по сети ---

    def open_net(self, message=''):
        self.net_message = message
        self.settings_from = 'menu'
        self.make_net()
        self.open('net')
        self.focus_on_button('net_create')

    def host_game(self):
        internet = self.duel_rules['net_mode'] == 'internet'
        if internet and not self.server:
            self.ask_server()
            return
        mode, goal = self.match_goal()
        try:
            self.session = HostSession(
                self.records.name(), self.look['snake'], Rules(mode, goal),
                self.server if internet else None, self.bonuses, self.duel_rules['speed'],
            )
        except OSError:
            self.open_net('net_no_port')
            return
        self.enter_lobby()

    def press_net_player(self):
        """Следующий игрок, а если он один — смена имени."""
        if len(self.records.players) == 1:
            self.press_player(self.records.current)
        else:
            self.change_duelist(0, 1)

    def ask_key(self):
        self.open_entry('net_key', '', KEY_LENGTH, self.join_game)

    def join_game(self, text):
        # По длине ключа видно, домашняя это игра или через интернет
        if len(text) == CODE_LENGTH:
            if not self.server:
                self.ask_server()
                return
            dial = server_dial(self.server, text)
        else:
            dial = home_dial(*parse_key(text))
        self.session = GuestSession(dial, self.records.name(), self.look['snake'])
        self.enter_lobby()

    def ask_server(self):
        self.open_entry('net_server', self.server, SERVER_LENGTH, self.set_server)

    def set_server(self, text):
        self.server = clean_server(text) if text else ''
        self.make_net()
        self.save()

    def enter_lobby(self):
        self.net_message = ''
        self.net_view = None
        self.names_seen = ['', '']  # имя остаётся на экране, даже если соперник ушёл
        self.make_lobby()
        self.open('lobby')

    def leave_session(self):
        if self.session:
            self.session.leave()
            self.session = None
            self.reset_game()

    def copy_key(self):
        try:
            pygame.scrap.put_text(self.session.key)
        except pygame.error:
            return
        self.copied_time = 1.5

    def update_session(self, dt):
        """Двигает матч по сети и переключает экраны вслед за ним."""
        session = self.session
        self.copied_time = max(0.0, self.copied_time - dt)
        seen = [reaction and reaction[0] for reaction in session.reactions]
        events = session.update(dt)
        for old, new in zip(seen, session.reactions):
            if new and old is None:
                self.pop_sound.play()
        if session.ended:
            reason = session.ended
            self.leave_session()
            # Старый ключ и выключенный компьютер для игрока одно и то же
            self.open_net('net_no_answer' if reason == 'key' else f'net_{reason}')
            return
        if session.arena and session.arena is not self.arena:
            self.set_arena(session.arena, (None, None))
        for seat, name in enumerate(session.names):
            self.names_seen[seat] = name or self.names_seen[seat]
        self.countdown = session.countdown
        self.countdown_step = session.countdown_total / 3

        state = {
            'lobby': 'lobby', 'play': 'playing', 'pause': 'net_paused', 'over': 'game_over',
        }[session.phase]
        self.net_menu = self.net_menu and session.phase == 'play'
        if self.net_menu:
            state = 'net_menu'
        view = (
            session.phase, session.round, session.paused_by, *session.names,
            *session.ready, session.seat == 0 and session.key,
        )
        if view != self.net_view:
            self.net_view = view
            focus = self.focus if self.state == state else 0
            before = len(self.screens[state])
            {
                'lobby': self.make_lobby, 'net_paused': self.make_net_paused,
                'game_over': self.make_game_over,
            }.get(state, lambda: None)()
            rows = len(self.screens[state])
            if rows != before:
                # Кнопки сменились: выбранной останется только последняя, «Выйти»
                focus = rows - 1 if 0 < focus == before - 1 else 0
            self.focus = max(0, min(focus, rows - 1))
        for event in events:
            self.handle_arena_event(*event)
        if self.state != state:
            self.open(state)
        if state == 'playing':
            me = self.riders[session.seat]
            wanted = me.boost_key is not None
            if wanted != self.boost_sent:
                self.boost_sent = wanted
                session.boost(wanted)
        else:
            self.boost_sent = False
