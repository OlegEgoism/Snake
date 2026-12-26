"""Состав экранов: какие кнопки где стоят."""
from game.core.journey import LEVELS, LEVELS_IN_WORLD, WORLDS, WORLDS_ON_PAGE
from game.core.records import MAX_PLAYERS
from game.settings import BONUSES, CONTROLS, VOLUMES
from game.ui.widgets import (
    BonusSwitch, Button, ChoicePicker, KeyButton, LanguagePicker, LevelButton, LookPicker, RecordRow,
    TextButton, VolumeSlider,
)


def volume_sliders(y):
    return [VolumeSlider((20, y + i * 12, 52, 11), kind) for i, kind in enumerate(VOLUMES)]


class Menus:
    """Часть SnakeGame."""

    # --- Подготовка ---

    def make_screens(self):
        def column(y, step, *buttons):
            return [
                Button((20, y + i * step, 52, step - 2), label, action, 'blue' if i else 'gold')
                for i, (label, action) in enumerate(buttons)
            ]

        return {
            'menu': [
                Button((20, 85, 52, 8), 'play', self.start_game, 'gold'),
                Button((20, 95, 52, 8), 'journey', self.open_journey),
                Button((20, 105, 25, 8), 'duel', self.open_duel),
                Button((47, 105, 25, 8), 'net', self.open_net),
                Button((20, 115, 25, 8), 'top', self.open_records),
                Button((47, 115, 25, 8), 'settings', self.open_settings),
                Button((20, 125, 25, 8), 'help', self.open_help),
                Button((47, 125, 25, 8), 'quit', self.quit),
            ],
            'playing': [],
            'paused': column(
                47, 11,
                ('resume', self.toggle_pause),
                ('restart', self.restart),
                ('settings', self.open_settings),
                ('menu', self.go_to_menu),
            ) + volume_sliders(92),
            'net_paused': [],
            'help': [
                Button((20, 116, 12, 10), '', lambda: self.flip_help(-1), icon='left'),
                Button((34, 116, 24, 10), 'back', self.close_help, 'gold'),
                Button((60, 116, 12, 10), '', lambda: self.flip_help(1), icon='right'),
            ],
            'net_menu': [
                Button((20, 66, 52, 10), 'net_continue', self.toggle_pause, 'gold'),
                Button((20, 78, 52, 10), 'net_leave', self.go_to_menu),
            ],
            'settings': [
                *volume_sliders(27),
                LanguagePicker((20, 51, 52, 14)),
                ChoicePicker((20, 66, 52, 14), 'speed', str, 'speed'),
                Button((20, 82, 52, 8), 'look', self.open_look),
                TextButton(
                    (20, 91, 52, 8),
                    lambda: self.texts['player_line'].format(self.records.name()),
                    self.open_players,
                ),
                Button((20, 100, 25, 8), 'bonuses', lambda: self.open('bonuses')),
                Button((47, 100, 25, 8), 'controls', lambda: self.open('controls')),
                Button((20, 109, 52, 8), 'duel', self.open_duel),
                Button((20, 119, 52, 9), 'back', self.close_settings, 'gold'),
            ],
            'bonuses': [
                BonusSwitch((17, 27 + i * 13, 58, 12), kind) for i, kind in enumerate(BONUSES)
            ] + [Button((20, 111, 52, 10), 'back', self.close_page, 'gold')],
            'controls': [
                KeyButton(
                    (40 + seat * 17, 36 + i * 10, 15, 9), action, seat,
                    lambda s=seat, a=action: self.start_rebinding(s, a),
                )
                for seat in (0, 1) for i, action in enumerate(CONTROLS)
            ] + [
                Button((20, 92, 52, 9), 'reset_keys', self.reset_keys),
                Button((20, 111, 52, 10), 'back', self.close_page, 'gold'),
            ],
            'duel': [],
            'net': [],
            'lobby': [],
            'look': [
                LookPicker((20, 56, 52, 14), 'style', 10),
                LookPicker((20, 72, 52, 14), 'picture', 7),
                LookPicker((20, 88, 52, 14), 'snake', 7),
                Button((20, 111, 52, 10), 'back', self.close_page, 'gold'),
            ],
            'players': [],
            'records': [],
            'journey': [],
            'update': [],
            'entry': [
                Button((20, 80, 52, 10), 'done', self.finish_entry, 'gold'),
                Button((20, 92, 52, 10), 'cancel', self.close_entry),
            ],
            'game_over': [],
        }

    def rule_pickers(self, y):
        """Условия матча: на время или на яблоки и сколько."""
        by_time = self.duel_rules['duel_mode'] == 'time'
        return [
            ChoicePicker(
                (20, y, 52, 8), 'duel_mode', lambda mode: self.texts[f'duel_by_{mode}']
            ),
            ChoicePicker(
                (20, y + 10, 52, 13), 'duel_time' if by_time else 'duel_apples', str,
                'duel_minutes' if by_time else 'duel_goal',
            ),
        ]

    def make_net(self):
        self.screens['net'] = [
            TextButton(
                (20, 28, 52, 8), lambda: self.records.name(), self.press_net_player,
                cycle=lambda step: self.change_duelist(0, step),
            ),
            LookPicker((20, 38, 52, 8), 'snake', 7, bare=True),
            ChoicePicker(
                (20, 49, 52, 8), 'net_mode', lambda mode: self.texts[f'net_{mode}']
            ),
            *self.rule_pickers(59),
            Button((20, 84, 52, 9), 'net_create', self.host_game, 'gold'),
            Button((20, 94, 52, 9), 'net_join', self.ask_key),
        ]
        if self.duel_rules['net_mode'] == 'internet':
            self.screens['net'].append(
                TextButton((20, 104, 52, 8), self.server_name, self.ask_server)
            )
        self.screens['net'].append(Button((20, 118, 52, 8), 'back', self.go_to_menu))

    def server_name(self):
        if not self.server:
            return self.texts['net_no_server_set']
        return self.server.removeprefix('https://')

    def ready_button(self, y, label):
        """После нажатия кнопка остаётся на месте, чтобы повторный Enter
        не попал в «Выйти»."""
        if self.session.ready[self.session.seat]:
            return Button((20, y, 52, 10), 'net_wait', lambda: None, 'key')
        return Button((20, y, 52, 10), label, self.session.set_ready, 'gold')

    def make_lobby(self):
        session = self.session
        rows = []
        if session.names[1 - session.seat] is not None:
            rows.append(self.ready_button(90, 'ready'))
        elif session.seat == 0:
            if session.key:
                rows.append(Button((20, 78, 52, 10), 'net_copy', self.copy_key, 'gold'))
            if len(session.addresses) > 1:
                rows.append(TextButton(
                    (20, 90, 52, 10),
                    lambda: self.texts['net_address'].format(session.address),
                    session.next_address,
                ))
        rows.append(Button((20, 114, 52, 10), 'net_leave', self.go_to_menu))
        self.screens['lobby'] = rows

    def make_net_paused(self):
        session = self.session
        rows = [
            *volume_sliders(72),
            Button((20, 98, 52, 10), 'net_leave', self.go_to_menu),
        ]
        if session.paused_by == session.seat:
            rows.insert(0, Button((20, 59, 52, 10), 'resume', session.resume, 'gold'))
        self.screens['net_paused'] = rows

    def make_duel(self):
        def seat_button(y, seat):
            return TextButton(
                (20, y, 52, 8), lambda: f'{seat + 1}:  {self.records.name(self.duelists[seat])}',
                lambda: self.change_duelist(seat, 1),
                cycle=lambda step: self.change_duelist(seat, step),
            )

        self.screens['duel'] = [
            seat_button(28, 0),
            LookPicker((20, 38, 52, 8), 'snake', 7, bare=True),
            seat_button(51, 1),
            LookPicker((20, 61, 52, 8), 'snake2', 7, bare=True),
            *self.rule_pickers(74),
            Button((20, 103, 52, 10), 'duel_start', self.start_duel, 'gold'),
            Button((20, 115, 52, 9), 'back', self.close_page),
        ]

    def make_players(self):
        records = self.records
        rows = [
            TextButton(
                (20, 28 + i * 9, 52, 8), lambda p=player: p['name'],
                lambda p=player: self.press_player(p['id']),
                lambda p=player: 'gold' if p['id'] == records.current else 'blue',
            )
            for i, player in enumerate(records.players)
        ]
        if len(rows) < MAX_PLAYERS:
            rows.append(Button((20, 101, 52, 9), 'new_player', self.create_player, 'key'))
        rows.append(Button((20, 111, 52, 10), 'back', self.close_page, 'gold'))
        self.screens['players'] = rows

    def make_records(self):
        def owner():
            return self.records.name() if self.table_player else self.texts['all_players']

        rows = [TextButton((20, 26, 52, 8), owner, self.switch_table)]
        for i, record in enumerate(self.records.top(self.table_player)):
            rows.append(RecordRow((17, 36 + i * 8, 58, 8), i + 1, record))
        rows.append(Button((20, 117, 52, 9), 'back', self.close_page, 'gold'))
        self.screens['records'] = rows

    def make_journey(self):
        first = self.journey_page * WORLDS_ON_PAGE
        worlds = WORLDS[first:first + WORLDS_ON_PAGE]
        # Столбцами, чтобы стрелки вверх и вниз вели в соседний мир
        self.screens['journey'] = [
            LevelButton(
                (15 + place * 13, 38 + world * 19, 10, 12), levels[place],
                lambda level=levels[place]: self.start_level(level),
            )
            for place in range(LEVELS_IN_WORLD) for world, (_, levels) in enumerate(worlds)
        ] + [
            Button((20, 114, 12, 10), '', lambda: self.flip_journey(-1), icon='left'),
            Button((34, 114, 24, 10), 'back', self.close_journey, 'gold'),
            Button((60, 114, 12, 10), '', lambda: self.flip_journey(1), icon='right'),
        ]

    def make_update(self):
        """Кнопки зависят от того, что происходит с обновлением."""
        state, by_hand = self.updates.state, self.updates.kind is None
        rows = []
        if state in ('found', 'failed') and not by_hand:
            label = 'update_now' if state == 'found' else 'again'
            rows.append(Button((20, 84, 52, 10), label, self.updates.start, 'gold'))
        if state == 'loading':
            rows.append(Button((20, 96, 52, 10), 'cancel', self.cancel_update))
        elif state in ('found', 'failed'):
            rows.append(Button((20, 96, 52, 10), 'update_later', self.close_update))
        self.screens['update'] = rows
        self.focus = 0

    def make_game_over(self):
        if self.level:
            number, player = self.level.number, self.me.player
            rows = [('again', self.restart), ('to_levels', lambda: self.open_journey(number))]
            if self.stars and number < len(LEVELS):
                rows.insert(0, ('next_level', lambda: self.start_level(LEVELS[number], player)))
            self.screens['game_over'] = [
                Button((20, 85 + i * 12, 52, 10), label, action, 'blue' if i else 'gold')
                for i, (label, action) in enumerate(rows)
            ]
            return
        if self.session:
            session = self.session
            rows = [Button((20, 109, 52, 10), 'net_leave', self.go_to_menu)]
            alone = session.names[1 - session.seat] is None
            if not (alone and session.seat):
                # Хозяин без соперника возвращается к ключу, чтобы позвать нового
                rows.insert(0, self.ready_button(85, 'net_key' if alone else 'rematch'))
            self.screens['game_over'] = rows
            return
        if self.duel:
            self.screens['game_over'] = [
                Button((20, 85, 52, 10), 'rematch', self.start_duel, 'gold'),
                Button((20, 97, 52, 10), 'duel_change', self.open_duel),
                Button((20, 109, 52, 10), 'menu', self.go_to_menu),
            ]
            return
        rows = [('play_again', self.start_game)]
        if self.result:
            rows.append(('add_note', lambda: self.edit_note(self.result)))
        rows.append(('menu', self.go_to_menu))
        self.screens['game_over'] = [
            Button((20, 85 + i * 12, 52, 10), label, action, 'blue' if i else 'gold')
            for i, (label, action) in enumerate(rows)
        ]
