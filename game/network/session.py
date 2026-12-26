"""Матч по сети. Ведёт его компьютер, где создали игру.

Змейки проходят друг через друга, поэтому каждый компьютер сам ведёт свою:
управление не зависит от задержки связи. Хозяин матча решает остальное: где
лежат яблоки, кому досталось спорное, сколько осталось времени и кто победил.
HostSession — сторона хозяина, GuestSession — гостя. Для экранов у обоих одни
и те же поля и методы.
"""
import secrets
import traceback

from game import paths
from game.constants import DUEL_APPLES_ON_FIELD, DUEL_COUNTDOWN_STEP, DUEL_STARTS
from game.core.arena import (
    BONUSES, HISTORY, NORMAL_PACE, POINTS, Arena, Rules, Worm, read_cells, read_number,
)
from game.core.records import NAME_LENGTH
from game.graphics.art import SNAKES
from game.network.connection import PROTOCOL, Dial, Listener, local_addresses
from game.network.relay import RelayDial, RelayRoom

COUNTDOWN = 3 * DUEL_COUNTDOWN_STEP  # перед матчем
RESUME_COUNTDOWN = 1.5  # после паузы и обрыва связи
PAUSE_LIMIT = 30.0
WAIT_LIMIT = 15.0  # сколько ждать соперника, у которого пропала связь
REPORT_EVERY = 0.1  # как часто хозяин рассылает состояние, если ничего не случилось
VERDICT_WAIT = 1.5  # столько ждём, не был ли соперник раньше, прежде чем объявить итог
REACTIONS = 4
REACTION_TIME = 2.2  # сколько секунд видна реакция
REACTION_PAUSE = 0.7  # и как часто их можно слать
MAX_EVENTS = 60  # событий в одном сообщении
# Чем кончается разбор сообщения, которое прислала неисправная игра
BAD_MESSAGE = (
    AttributeError, IndexError, KeyError, OverflowError, TypeError, ValueError,
)


def log_error():
    """Записывает последнюю ошибку связи: игроку видно только «Связь потеряна»."""
    try:
        with open(paths.LOG_FILE, 'w', encoding='utf-8') as f:
            f.write(traceback.format_exc())
    except OSError:
        pass


def clean_name(name):
    """Имя соперника без непечатных символов."""
    name = ''.join(symbol for symbol in str(name)[:100] if symbol.isprintable())
    return name.strip()[:NAME_LENGTH] or '?'


def other_snake(name):
    return next(snake for snake in SNAKES if snake != name)


class Session:
    """Общее состояние матча. seat — место этого игрока: 0 — хозяин, 1 — гость."""

    def __init__(self, seat):
        self.seat = seat
        self.phase = 'lobby'  # lobby, play, pause, over
        self.names = [None, None]  # None — на этом месте никого нет
        self.snakes = [None, None]
        self.ready = [False, False]
        self.wins = [0, 0]
        self.paused_by = None
        self.pause_left = 0.0
        self.pauses_used = [False, False]
        self.countdown = 0.0
        self.countdown_total = COUNTDOWN
        self.absent = None  # сколько ещё ждать пропавшего соперника
        self.rules = None
        self.arena = None
        self.round = 0  # номер матча; растёт с каждым реваншем
        self.ended = None  # почему всё закончилось: lost, left, key, version…
        self.reactions = [None, None]  # [какая, сколько ещё видна] для каждого места
        self.reaction_in = 0.0  # когда можно послать следующую

    def turn(self, direction):
        self.arena.worms[self.seat].turn(direction)

    def drop_poop(self):
        """Возвращает клетку, куда легла какашка, или None."""
        return self.arena.drop_poop(self.arena.worms[self.seat])

    def react(self, number):
        """Показывает реакцию у себя и отправляет сопернику."""
        if self.reaction_in > 0 or self.link is None or self.phase == 'pause':
            return False
        self.reaction_in = REACTION_PAUSE
        self.reactions[self.seat] = [number, REACTION_TIME]
        self.link.send({'t': 'react', 'n': number})
        return True

    def receive_reaction(self, message):
        number = message['n']
        if isinstance(number, int) and 0 <= number < REACTIONS:
            self.reactions[1 - self.seat] = [number, REACTION_TIME]

    def fade_reactions(self, dt):
        self.reaction_in = max(0.0, self.reaction_in - dt)
        for seat, reaction in enumerate(self.reactions):
            if reaction:
                reaction[1] -= dt
                if reaction[1] <= 0:
                    self.reactions[seat] = None

    @property
    def stalled(self):
        """Соперник молчит: матч замирает, чтобы никто не играл один."""
        return self.link is not None and self.link.quiet > self.link.stall

    @property
    def can_pause(self):
        return (
            self.phase == 'play' and self.absent is None and not self.pauses_used[self.seat]
        )


class HostSession(Session):
    def __init__(self, name, snake, rules, server=None, bonuses=(), pace=NORMAL_PACE):
        """server — адрес сервера в интернете; без него игра ждёт в домашней сети."""
        super().__init__(0)
        self.online = server is not None
        self.listener = RelayRoom(server) if server else Listener()
        self.addresses = [] if server else local_addresses()
        self.address = None if server else self.addresses[0]
        self.names[0], self.snakes[0] = name, snake
        self.rules = rules
        self.bonuses = bonuses
        self.pace = pace
        self.link = None
        self.token = None  # по нему узнаём гостя, который вернулся после обрыва
        self.report_in = 0.0
        self.taken = self.denied = 0
        self.guest_events = []

    @property
    def key(self):
        """Ключ для соперника; None, пока сервер его не выдал."""
        if self.online:
            code = self.listener.code
            return code and f'{code[:4]}-{code[4:]}'
        return self.listener.key(self.address)

    def next_address(self):
        index = self.addresses.index(self.address) + 1
        self.address = self.addresses[index % len(self.addresses)]

    # --- Действия игрока ---

    def set_ready(self):
        if self.names[1] is None:
            self.phase = 'lobby'  # соперник ушёл: снова показываем ключ
            return
        self.ready[0] = True

    def pause(self, seat=0):
        if self.phase == 'play' and self.absent is None and not self.pauses_used[seat]:
            self.pauses_used[seat] = True
            self.phase, self.paused_by, self.pause_left = 'pause', seat, PAUSE_LIMIT

    def resume(self, seat=0):
        if self.phase == 'pause' and self.paused_by == seat:
            self.continue_match()

    def leave(self):
        if self.link:
            self.link.close({'t': 'bye'})
        self.listener.close()

    # --- Ход матча ---

    def continue_match(self):
        self.phase, self.paused_by = 'play', None
        self.countdown = self.countdown_total = RESUME_COUNTDOWN

    def start_round(self):
        self.arena = Arena(
            DUEL_STARTS, DUEL_APPLES_ON_FIELD, self.rules, first_rows=15, bonuses=self.bonuses,
            pace=self.pace,
        )
        self.arena.worms[1].remote = True
        self.arena.careful = True
        self.guest_clock = 0.0  # до какого момента мы знаем, что делал гость
        self.guest_goal = None  # когда гость набрал нужное число яблок
        self.verdict_in = VERDICT_WAIT
        self.taken = 0  # номер последнего яблока, о котором сообщил гость
        self.denied = 0  # сколько очков за них не засчитано: успел хозяин
        self.guest_events = []
        self.phase = 'play'
        self.round += 1
        self.ready, self.pauses_used = [False, False], [False, False]
        self.paused_by = self.absent = None
        self.countdown = self.countdown_total = COUNTDOWN

    def finish_round(self, winner=None):
        """winner задан, когда соперник бросил игру."""
        if winner is not None:
            self.arena.finish('left')
            self.arena.winner = winner
        self.phase, self.paused_by, self.absent = 'over', None, None
        if self.arena.winner is not None:
            self.wins[self.arena.winner] += 1

    def update(self, dt):
        """Возвращает события арены, как Arena.update."""
        self.fade_reactions(dt)
        if self.listener.error:
            self.ended = self.listener.error
            return []
        self.guest_events = []
        for link, hello in self.joined():
            try:
                self.welcome(link, hello)
            except BAD_MESSAGE:
                log_error()
                link.drop()
        for message in self.link.poll() if self.link else ():
            try:
                self.receive(message)
            except BAD_MESSAGE:
                log_error()
                self.link.drop()
            if self.link is None:
                break  # соперник попрощался
        if self.link and self.link.lost:
            self.link = None
            if self.names[1] is not None:
                self.absent = WAIT_LIMIT

        events = self.guest_events
        before = self.phase, self.countdown > 0, self.absent is None
        if self.phase in ('play', 'pause') and self.arena.finished:
            self.finish_round()
            events.append(('finish',))
        elif self.absent is not None:
            self.absent -= dt
            if self.absent <= 0:
                if self.phase in ('play', 'pause'):
                    self.finish_round(winner=0)
                self.absent = None
                self.forget_guest()
        elif self.phase == 'play' and self.stalled:
            self.countdown = self.countdown_total = max(self.countdown, RESUME_COUNTDOWN)
        elif self.phase == 'pause':
            self.pause_left -= dt
            if self.pause_left <= 0:
                self.continue_match()
        elif self.phase == 'play' and self.countdown > 0:
            self.countdown -= dt
            if self.countdown <= 0:
                self.arena.start()
        elif self.phase == 'play':
            events += self.arena.update(dt)
            self.consider_verdict(dt, events)
            if self.arena.finished:
                self.finish_round()
        elif all(self.ready) and self.link:
            self.start_round()

        self.report_in -= dt
        after = self.phase, self.countdown > 0, self.absent is None
        if self.link and (events or before != after or self.report_in <= 0):
            self.report_in = REPORT_EVERY
            self.link.send(self.report(events))
        return events

    def consider_verdict(self, dt, events):
        """Объявляет отложенный итог, когда ясно, что успел к этому моменту гость."""
        arena = self.arena
        if arena.finished or not arena.verdict:
            self.verdict_in = VERDICT_WAIT
            return
        self.verdict_in -= dt
        reason, moment = arena.verdict
        if self.guest_clock >= moment or self.verdict_in <= 0:
            arena.finish(reason)
            if reason == 'apples' and self.guest_goal is not None:
                arena.winner = 1 if self.guest_goal < moment else 0
            events.append(('finish',))

    def joined(self):
        while not self.listener.joined.empty():
            yield self.listener.joined.get()

    def welcome(self, link, hello):
        link.start()
        returned = self.token is not None and hello.get('token') == self.token
        playing = self.phase in ('play', 'pause')
        alive = self.link and not self.link.lost
        if self.names[1] is not None and not returned and (alive or playing):
            link.close({'t': 'refuse', 'reason': 'busy'})
            return
        if returned and self.link:
            self.link.drop()
        self.link = link
        if not returned:
            if self.phase == 'over':
                self.phase = 'lobby'
            self.token = secrets.token_hex(8)
            self.wins = [0, 0]
            self.ready = [False, False]
            self.names[1] = clean_name(hello.get('name'))
            snake = hello.get('snake')
            if str(snake) not in SNAKES or snake == self.snakes[0]:
                snake = other_snake(self.snakes[0])
            self.snakes[1] = snake
        elif self.absent is not None and playing:
            if self.phase == 'play':
                self.countdown = self.countdown_total = max(self.countdown, RESUME_COUNTDOWN)
        self.absent = None
        link.send({'t': 'welcome', 'v': PROTOCOL, 'token': self.token})
        self.report_in = 0.0

    def forget_guest(self):
        self.token = None
        self.names[1] = None
        self.ready = [False, False]

    def receive(self, message):
        kind = message.get('t')
        if kind == 'worm':
            if self.phase in ('play', 'pause') and message['round'] == self.round:
                self.follow_guest(message)
        elif kind == 'react':
            self.receive_reaction(message)
        elif kind == 'ready' and self.phase in ('lobby', 'over'):
            self.ready[1] = True
        elif kind == 'pause':
            self.pause(1)
        elif kind == 'resume':
            self.resume(1)
        elif kind == 'bye':
            if self.phase in ('play', 'pause'):
                self.finish_round(winner=0)
            self.forget_guest()
            self.link.drop()
            self.link = None

    def follow_guest(self, message):
        """Гость прислал, где его змейка и какие яблоки она съела."""
        arena, worm = self.arena, self.arena.worms[1]
        if arena.finished:
            return
        news = Worm((0, 0))
        news.restore(message['worm'])
        clock = read_number(message['clock'], 0, 10 ** 6)
        for number, cell, kind, moment in message['eaten'][:MAX_EVENTS]:
            if number != self.taken + 1:
                continue
            self.taken, cell = number, read_cells([cell])[0]
            moment = read_number(moment, 0, 10 ** 6)
            if kind == 'drop':
                if worm.stock and arena.can_drop(cell):
                    worm.dropped += 1
                    arena.poops[cell] = 1
                    self.guest_events.append(('drop', worm, cell))
                continue
            if arena.verdict and moment > arena.verdict[1]:
                granted = False  # матч к этому моменту уже был решён
            else:
                granted = arena.grant(worm, cell, kind, moment)
            if granted:
                arena.undo_thefts(moment)
                self.guest_events.append(('eat', worm, cell, kind))
                if self.guest_goal is None and arena.reached_goal(worm):
                    self.guest_goal = moment
            else:
                self.denied += POINTS.get(kind, 0)
        self.guest_clock = max(self.guest_clock, clock)
        # Гость мог ещё не знать, что хозяин укоротил ему хвост
        stolen = arena.stolen - int(read_number(message['stolen'], 0, 10 ** 6))
        news.length = max(1, news.length - max(0, stolen))
        crashed_at = read_number(message['crashed_at'], 0, 10 ** 6)
        both = arena.verdict and arena.verdict[0] == 'crash'
        worm.mirror(news)
        if arena.reached_goal(worm):
            # Если хозяин тоже набрал своё, раньше был тот, у кого меньше на часах
            if not arena.verdict:
                arena.finish('apples')
                arena.winner = 1
        elif news.crashed and (
            not arena.verdict or arena.verdict[0] == 'time'
            or both and crashed_at <= arena.verdict[1]
        ):
            # Время у гостя ещё шло, раз змейка ползла: столкновение было раньше конца
            worm.crashed = True
            self.guest_events.append(('crash', worm, news.obstacle))
            arena.finish('crash')
            if both:
                arena.winner = 0  # врезались оба, но гость раньше

    def report(self, events):
        worms = self.arena.worms if self.arena else []
        return {
            't': 'state', 'phase': self.phase, 'round': self.round,
            'names': self.names, 'snakes': self.snakes, 'ready': self.ready,
            'wins': self.wins, 'rules': [self.rules.mode, self.rules.goal],
            'paused_by': self.paused_by, 'pause_left': self.pause_left,
            'pauses_used': self.pauses_used,
            'countdown': [self.countdown, self.countdown_total],
            'arena': self.arena.snapshot() if self.arena else None,
            'taken': self.taken, 'denied': self.denied,
            'stolen': self.arena.stolen if self.arena else 0,
            'events': [
                [name, *(worms.index(part) if part in worms else part for part in rest)]
                for name, *rest in events if name not in ('move', 'touch')
            ],
        }


class GuestSession(Session):
    def __init__(self, dial, name, snake):
        """dial(hello) начинает подключение: см. home_dial и server_dial."""
        super().__init__(1)
        self.start_dial = dial
        self.hello = {'name': name, 'snake': snake}
        self.link = None
        self.connected = False  # подключались ли хоть раз
        self.dial = dial(self.hello)
        self.retry_in = 0.0
        self.report_in = 0.0
        # Съеденное, которое хозяин ещё не подтвердил: [номер, клетка, что это, когда]
        self.eaten = []
        self.eaten_count = 0
        self.denied = 0
        self.stolen = 0  # сколько раз хозяин украл наш хвост
        self.crashed_at = 0.0  # когда мы врезались по часам матча
        self.wants_ready = False  # «Готов» нажат, а матч ещё не начался

    # --- Действия игрока ---

    def send(self, message):
        if self.link:
            self.link.send(message)

    def set_ready(self):
        self.ready[1] = self.wants_ready = True
        self.send({'t': 'ready'})

    def pause(self):
        self.send({'t': 'pause'})

    def resume(self):
        self.send({'t': 'resume'})

    def leave(self):
        if self.dial:
            self.dial.cancel()
        if self.link:
            self.link.close({'t': 'bye'})

    # --- Ход матча ---

    def update(self, dt):
        self.fade_reactions(dt)
        events = []
        if self.dial and self.dial.done.is_set():
            self.finish_dial()
        for message in self.link.poll() if self.link else ():
            try:
                events += self.receive(message)
            except BAD_MESSAGE:
                log_error()
                self.ended = 'lost'  # такое состояние показать нельзя
                return []
            if self.link is None:
                break  # хозяин попрощался
        if self.link and self.link.lost:
            self.link = None
            self.absent = WAIT_LIMIT
            self.retry_in = 0.0
        if self.absent is not None:
            self.absent -= dt
            self.retry_in -= dt
            if self.absent <= 0:
                self.ended = 'lost'
            elif self.dial is None and self.retry_in <= 0:
                self.dial = self.start_dial(self.hello)
        elif self.phase == 'pause':
            self.pause_left = max(0.0, self.pause_left - dt)
        elif self.phase == 'play' and self.countdown > 0:
            self.countdown = max(0.0, self.countdown - dt)
        elif self.phase == 'play' and not self.stalled:
            events += self.move(dt)
        return events

    def move(self, dt):
        """Ведёт свою змейку и показывает чужую."""
        arena, own = self.arena, self.arena.worms[1]
        events = []
        arena.start()
        if arena.worms[0].follow(dt):
            events.append(('move', arena.worms[0]))
        if arena.time_left is not None:
            arena.time_left = max(0.0, arena.time_left - dt)
        for bonus in arena.bonuses.values():
            bonus[1] = max(0.0, bonus[1] - dt)
        # Когда время вышло, своя змейка стоит и ждёт, что скажет хозяин
        over = arena.time_left == 0
        if not over:
            arena.clock += dt
            arena.run_gold()
            arena.advance(own, dt)
        while own.progress >= 1 and not over:
            if own.crashed or arena.reached_goal(own):
                own.progress = 1.0  # ждём, что скажет хозяин
                break
            steps = []
            arena.step(own, steps)
            for name, _, *rest in steps:
                if name == 'crash':
                    self.crashed_at = arena.clock
                if name == 'eat':
                    self.claim(*rest, arena.log[rest[0]][1])
            events += steps
        self.report_in -= dt
        if events or self.report_in <= 0:
            self.report_in = REPORT_EVERY
            self.send({
                't': 'worm', 'round': self.round, 'worm': own.snapshot(), 'eaten': self.eaten,
                'crashed_at': self.crashed_at, 'stolen': self.stolen,
                'clock': 10 ** 6 if over else arena.clock,
            })
        return events

    def claim(self, cell, kind, moment):
        """Записывает добычу или какашку, о которой нужно сообщить хозяину."""
        self.eaten_count += 1
        self.eaten.append([self.eaten_count, cell, kind, moment])

    def drop_poop(self):
        cell = super().drop_poop()
        if cell:
            self.claim(cell, 'drop', self.arena.clock)
            self.report_in = 0.0
        return cell

    def settle_apples(self, taken, denied, stolen):
        """Хозяин проверил яблоки: если спорное съел он, своё возвращаем."""
        own = self.arena.worms[1]
        self.eaten = [apple for apple in self.eaten if apple[0] > taken]
        if denied > self.denied:
            own.forfeit(denied - self.denied)
            self.denied = denied
        if stolen > self.stolen:
            own.lose_tail(stolen - self.stolen)
            self.stolen = stolen
        for _, cell, kind, _ in self.eaten:
            if kind == 'drop':
                self.arena.poops[cell] = 1
            elif kind == 'gold':
                # Пока ответа нет, хозяин мог успеть передвинуть уже съеденное
                self.arena.bonuses.pop(self.arena.gold, None)
            else:
                for things in (self.arena.apples, self.arena.bonuses, self.arena.poops):
                    things.pop(cell, None)

    def finish_dial(self):
        dial, self.dial = self.dial, None
        if dial.link:
            self.link = dial.link
            self.link.start()
            self.hello['token'] = dial.welcome.get('token')
            self.connected = True
            self.absent = None
        elif not self.connected or dial.error in ('key', 'version', 'busy'):
            # Хозяин закрыл комнату или забыл нас — ждать больше нечего
            self.ended = 'lost' if self.connected else dial.error
        else:
            self.retry_in = 1.0

    def receive(self, message):
        """Применяет сообщение хозяина, возвращает события для показа."""
        if message['t'] == 'bye':
            if self.phase in ('play', 'pause'):
                self.arena.finish('left')
                self.arena.winner = 1
                self.wins[1] += 1
                self.phase = 'over'
            elif self.phase == 'lobby':
                self.ended = 'left'
            self.names[0] = None
            self.link.drop()
            self.link = None
            return []
        if message['t'] == 'react':
            self.receive_reaction(message)
            return []
        if message['t'] != 'state':
            return []
        phase = message['phase']
        if phase not in ('lobby', 'play', 'pause', 'over'):
            raise ValueError(phase)
        mode, goal = message['rules']
        if mode not in ('time', 'apples'):
            raise ValueError(mode)
        rules = Rules(mode, int(read_number(goal, 1, 3600)))
        arena = self.arena
        if message['arena'] is not None:
            fresh = arena is None or message['round'] != self.round
            if fresh:
                arena = Arena(DUEL_STARTS, 0, rules)
                arena.hosted = False
                arena.worms[0].remote = True
            own = arena.worms[1]
            arena.restore(message['arena'], own)
        elif phase != 'lobby':
            raise ValueError('нет арены')
        paused_by = message['paused_by']
        if (phase == 'pause') != (paused_by in (0, 1)):
            raise ValueError('непонятно, кто поставил паузу')
        first, second = message['names']
        names = [None if name is None else clean_name(name) for name in (first, second)]
        first, second = message['snakes']
        snakes = [snake if str(snake) in SNAKES else 'coral' for snake in (first, second)]
        ready = [bool(flag) for flag in message['ready']]
        used = [bool(flag) for flag in message['pauses_used']]
        wins = [int(read_number(count, 0, 10 ** 6)) for count in message['wins']]
        if not len(ready) == len(used) == len(wins) == 2:
            raise ValueError('в матче ровно два игрока')
        countdown, total = (read_number(value, -1, 60) for value in message['countdown'])
        pause_left = read_number(message['pause_left'], -1, 60)
        match_round = int(read_number(message['round'], 0, 10 ** 9))
        # О своей змейке гость уже всё показал сам
        events = [
            self.read_event(arena, *event) for event in message['events'][:MAX_EVENTS]
            if event[1:2] != [1]
        ]
        taken = int(read_number(message['taken'], 0, 10 ** 6))
        denied = int(read_number(message['denied'], 0, 10 ** 6))
        stolen = int(read_number(message['stolen'], 0, 10 ** 6))
        self.rules, self.arena, self.names, self.snakes = rules, arena, names, snakes
        if arena is not None:
            if fresh:
                self.eaten, self.eaten_count = [], 0
                self.denied = self.stolen = 0
            self.settle_apples(taken, denied, stolen)
            last = Worm((0, 0))
            last.restore(message['arena']['worms'][1])
            if arena.finished or not self.eaten:
                own.score, own.eaten, own.dropped = last.score, last.eaten, last.dropped
                own.update_speed()
            if arena.finished:
                own.crashed = last.crashed
                rival = arena.worms[0]
                if rival.crashed:  # показываем её там, где она врезалась
                    rival.jump((rival.trail + rival.path)[-(rival.length + HISTORY):])
        if phase in ('play', 'pause') or (self.phase, phase) == ('over', 'lobby'):
            self.wants_ready = False
        elif self.wants_ready and not ready[1]:
            # Нажатие потерялось при обрыве связи: повторяем
            ready[1] = True
            self.send({'t': 'ready'})
        self.phase, self.round = phase, match_round
        self.ready, self.pauses_used, self.wins = ready, used, wins
        self.paused_by = paused_by
        self.pause_left = pause_left
        self.countdown, self.countdown_total = countdown, max(0.1, total)
        return events

    @staticmethod
    def read_event(arena, name, worm=None, cell=None, kind='apple'):
        if name == 'finish':
            return (name,)
        if name not in ('eat', 'crash', 'drop') or worm not in (0, 1):
            raise ValueError('непонятное событие')
        if name == 'eat':
            if kind not in ('apple', *BONUSES):
                raise ValueError('неизвестный бонус')
            return name, arena.worms[worm], read_cells([cell])[0], kind
        if name == 'drop':
            return name, arena.worms[worm], read_cells([cell])[0]
        return name, arena.worms[worm], 'body' if cell == 'body' else 'wall'


def home_dial(address, port, secret):
    """Подключение в домашней сети."""
    return lambda hello: Dial(address, port, {'secret': secret, **hello})


def server_dial(server, code):
    """Подключение через сервер. Место на нём помнится, чтобы вернуться после обрыва."""
    last = None

    def dial(hello):
        nonlocal last
        last = RelayDial(server, code, hello, last and last.token)
        return last

    return dial
