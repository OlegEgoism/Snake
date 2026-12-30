"""Правила игры: поле, яблоки и змейки.

Модуль не знает ни о графике, ни о клавиатуре. Ему передают повороты и
прошедшее время, он возвращает события. В игре по сети такая арена есть у
каждого из двоих, а главная — у того, кто создал игру.
"""
import random
from functools import lru_cache

COLS, ROWS = 20, 30
FPS = 60
# Скорость из настроек: сколько клеток в секунду змейка проползает в начале игры
PACES = {1: 2.5, 2: 3.25, 3: 4.0, 4: 5.5, 5: 7.0}
NORMAL_PACE = 3
SPEEDUP = 0.02  # каждое яблоко добавляет столько от начальной скорости
MAX_SPEEDUP = 0.6  # но всего не больше этого
SPEED_LIMITS = 1, 60  # какая длительность шага годится в сообщении соперника
# Столько клеток пути позади хвоста помним: чтобы плавно вести чужую змейку
# и проверить, что за хвост её схватили честно
HISTORY = 14
# Бонусы: сколько секунд лежат на поле
BONUS_LIFE = {'banana': 3.0, 'mine': 10.0, 'lemon': 8.0}
# Всё, что можно выключить в настройках
BONUSES = (*BONUS_LIFE, 'gold', 'poop', 'tail')
POINTS = {'apple': 1, 'banana': 3, 'gold': 5, 'tail': 1}  # на сколько змейка вырастет и сколько даст очков
MINE_CUT = 3  # на сколько клеток укорачивает мина
LEMON_TIME = 5.0  # сколько секунд змейка ползёт медленнее
LEMON_SLOWDOWN = 1.7
MUD_SLOWDOWN = 1.8  # во сколько раз медленнее по грязи на уровнях
BONUS_PAUSE = (4.0, 8.0)  # секунд между появлением бонусов
MAX_BONUSES = 2
# Золотое яблоко убегает от змеек
GOLD_LIFE = 14.0
GOLD_FIRST, GOLD_PAUSE = (20.0, 35.0), (50.0, 70.0)  # когда появляется
GOLD_SIGHT = 7  # с какого расстояния замечает змейку, в клетках
GOLD_PACE = 2.1  # во сколько раз быстрее змейки без ускорения
# По сети оно не убегает, а бежит своим путём: обе игры знают этот путь заранее,
# поэтому задержка связи никому не помогает
GOLD_RUN = 1.6  # во сколько раз быстрее змейки
GOLD_SLACK = 0.1  # на столько секунд могут разойтись часы
ITEM_LIFE = {**BONUS_LIFE, 'gold': GOLD_LIFE}  # всё, что лежит на поле не вечно
LATE = 1.5  # столько исчезнувший бонус ещё засчитывается игроку по сети
THEFT_PAUSE = 1.5  # столько секунд после кражи хвост нельзя украсть снова
TOUCH_PAUSE = 1.0  # и столько молчим, если змейка так и ползёт по чужому хвосту
POOP_PRICE = 5  # за каждые столько яблок змейка получает одну какашку
POOP_FINE = 5  # сколько очков теряет соперник, который на неё наполз
REASONS = (None, 'crash', 'time', 'apples', 'full', 'left')  # почему окончена игра
BOOST = 2.5  # во сколько раз змейка быстрее при ускорении
BOOST_MIN_SPEED = 2.5  # быстрее змейкой уже не управлять

DIRECTIONS = {
    'up': (0, -1),
    'down': (0, 1),
    'left': (-1, 0),
    'right': (1, 0),
}


def read_number(value, low, high):
    """Проверяет число, которое прислала другая игра."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError('ожидалось число')
    if not low <= value <= high:
        raise ValueError('число вне допустимых границ')
    return value


def read_cells(cells):
    """Клетки из сообщения; путь начинается за клетку до края поля."""
    if len(cells) > COLS * ROWS + HISTORY:
        raise ValueError('слишком много клеток')
    return [
        (int(read_number(x, -1, COLS)), int(read_number(y, -1, ROWS))) for x, y in cells
    ]


class Worm:
    """Одна змейка: где она, куда ползёт и сколько яблок съела."""

    def __init__(self, cell):
        x, y = cell
        # trail — путь головы, от старых клеток к новым. Змейка занимает его
        # последние length клеток, остальные нужны для плавного движения хвоста.
        self.trail = [(x, y + 1), (x, y)]
        self.length = 1
        self.growing = False
        self.direction = None
        self.turns = []
        self.progress = 1.0  # какая часть шага уже пройдена
        self.score = 0
        self.pace = NORMAL_PACE  # ключ в PACES
        self.boost = False
        self.slow = 0.0  # сколько секунд ещё действует лимон
        self.stomach = 0  # на сколько клеток ещё предстоит вырасти
        self.eaten = 0  # всего съедено яблок; штрафы его не уменьшают
        self.update_speed()
        self.dropped = 0  # сколько какашек уже отложено
        self.robbed_at = -THEFT_PAUSE  # когда у змейки последний раз украли хвост
        self.touched_at = -TOUCH_PAUSE  # когда она сама коснулась чужого хвоста
        self.crashed = False
        self.remote = False  # змейку ведёт другой компьютер
        self.path = []  # клетки, которые чужой змейке ещё предстоит проползти

    @property
    def head(self):
        return self.trail[-1]

    @property
    def tail(self):
        """Кончик хвоста. Путь чужой змейки по сети может ненадолго отстать от длины."""
        return self.trail[-min(self.length, len(self.trail))]

    @property
    def body(self):
        """Клетки, в которые нельзя врезаться. Ту, с которой уходит хвост, не считаем."""
        return self.trail[1 - self.length:] if self.length > 1 else []

    @property
    def cells(self):
        return self.trail[-self.length:]

    @property
    def heading(self):
        """Куда змейка поползёт после всех запомненных поворотов."""
        return self.turns[-1] if self.turns else self.direction

    @property
    def step_frames(self):
        frames = max(BOOST_MIN_SPEED, self.speed / BOOST) if self.boost else self.speed
        return frames * LEMON_SLOWDOWN if self.slow > 0 else frames

    def turn(self, new):
        """Запоминает до двух поворотов, чтобы быстрые нажатия не терялись."""
        if self.direction is None:
            self.turns = []  # до старта можно передумать
        last = self.heading
        if last and (new == last or new == (-last[0], -last[1])):
            return
        if len(self.turns) < 2:
            self.turns.append(new)

    @property
    def speedup(self):
        """Какая часть возможного разгона уже набрана: от 0 до 1."""
        return min(1.0, self.eaten * SPEEDUP / MAX_SPEEDUP)

    def update_speed(self):
        """speed — длительность одного шага в кадрах (при 60 FPS)."""
        self.speed = FPS / (PACES[self.pace] * (1 + self.speedup * MAX_SPEEDUP))

    def swallow(self, kind):
        points = POINTS.get(kind, 0)
        self.score += points
        self.eaten += points
        self.stomach += points
        self.update_speed()
        if kind == 'mine':
            self.length = max(1, self.length - MINE_CUT)
        elif kind == 'lemon':
            self.slow = LEMON_TIME
        elif kind == 'poop':
            self.fine()

    def lose_tail(self, times=1):
        """У змейки украли кончик хвоста: минус яблоко и клетка длины."""
        self.score = max(0, self.score - times)
        self.length = max(1, self.length - times)

    def fine(self):
        self.score = max(0, self.score - POOP_FINE)

    @property
    def stock(self):
        """Сколько какашек змейка может отложить сейчас."""
        return max(0, self.eaten // POOP_PRICE - self.dropped)

    def digest(self):
        """За каждый шаг змейка вырастает не больше чем на клетку."""
        self.growing = self.stomach > 0
        if self.growing:
            self.stomach -= 1
            self.length += 1

    def forfeit(self, points):
        """Возвращает очки за яблоки, которые на самом деле достались сопернику."""
        spare = min(points, self.stomach)
        self.stomach -= spare
        self.length = max(1, self.length - (points - spare))
        self.score = max(0, self.score - points)
        self.eaten = max(0, self.eaten - points)
        self.update_speed()
        self.growing = False

    def move(self, blocked=()):
        """Делает шаг. Возвращает False, если впереди стена или своё тело."""
        if self.turns:
            first_move = self.direction is None
            self.direction = self.turns.pop(0)
            if first_move:
                x, y = self.head
                self.trail[0] = (x - self.direction[0], y - self.direction[1])
        x, y = self.head
        cell = (x + self.direction[0], y + self.direction[1])
        inside = 0 <= cell[0] < COLS and 0 <= cell[1] < ROWS
        if not inside or cell in blocked or cell in self.body:
            return False
        self.trail = (self.trail + [cell])[-(self.length + HISTORY):]
        return True

    @property
    def obstacle(self):
        """Во что врезалась змейка: в стену или в себя."""
        (x, y), (dx, dy) = self.head, self.direction or (0, 0)
        return 'body' if (x + dx, y + dy) in self.body else 'wall'

    # --- Змейка другого компьютера ---

    def aim(self, trail):
        """Получен новый путь: ведём змейку к его концу без скачков."""
        known = [i for i, cell in enumerate(trail) if cell == self.head]
        ahead = trail[known[-1] + 1:] if known else trail
        if not known or len(ahead) > HISTORY:
            self.jump(trail)
        else:
            self.path = ahead

    def jump(self, trail):
        self.trail, self.path, self.progress = trail, [], 1.0

    def follow(self, dt):
        """Ползёт по известному пути, догоняя, если отстала. True — был шаг."""
        hurry = 1 + 0.35 * max(0, len(self.path) - 1)
        self.progress += dt * FPS / self.step_frames * hurry
        moved = False
        while self.progress >= 1 and self.path:
            self.progress -= 1
            self.trail = (self.trail + [self.path.pop(0)])[-(self.length + HISTORY):]
            moved = True
        self.progress = min(1.0, self.progress)
        return moved

    def mirror(self, news):
        """Повторяет змейку, которую ведёт другой компьютер; очки считает хозяин."""
        self.length, self.speed = news.length, news.speed
        self.boost, self.slow = news.boost, news.slow
        self.aim(news.trail)


    def snapshot(self):
        return {
            'trail': self.trail, 'length': self.length, 'growing': self.growing,
            'direction': self.direction, 'turns': self.turns, 'progress': self.progress,
            'score': self.score, 'speed': self.speed, 'boost': self.boost,
            'crashed': self.crashed, 'slow': self.slow,
            'eaten': self.eaten, 'dropped': self.dropped,
        }

    def restore(self, data):
        trail = read_cells(data['trail'])
        if len(trail) < 2:
            raise ValueError('слишком короткий путь')
        steps = [tuple(step) for step in data['turns'][:2]]
        direction = tuple(data['direction']) if data['direction'] else None
        if not {*steps, direction} <= {*DIRECTIONS.values(), None}:
            raise ValueError('неизвестное направление')
        self.trail, self.turns, self.direction = trail, steps, direction
        self.length = int(read_number(data['length'], 1, COLS * ROWS))
        self.growing = bool(data['growing'])
        self.progress = read_number(data['progress'], 0, 100)
        self.score = int(read_number(data['score'], 0, COLS * ROWS))
        self.speed = read_number(data['speed'], *SPEED_LIMITS)
        self.boost = bool(data['boost'])
        self.crashed = bool(data['crashed'])
        self.slow = read_number(data['slow'], 0, LEMON_TIME)
        self.eaten = int(read_number(data['eaten'], 0, 10 ** 6))
        self.dropped = int(read_number(data['dropped'], 0, 10 ** 6))


class Rules:
    """Условия матча: mode 'time' (goal — секунды) или 'apples' (goal — яблоки)."""

    def __init__(self, mode, goal):
        self.mode = mode
        self.goal = goal


@lru_cache(4)
def gold_route(seed, start):
    """Путь золотого яблока по сети; одинаковый на обоих компьютерах."""
    rng, ways = random.Random(seed), list(DIRECTIONS.values())
    (x, y), way, route = start, None, [start]
    while len(route) < 200:
        # Бежит прямо, иногда сворачивает, назад не поворачивает
        options = [
            (dx, dy) for dx, dy in ways
            if 0 <= x + dx < COLS and 0 <= y + dy < ROWS and (way is None or (-dx, -dy) != way)
        ]
        if way not in options or rng.random() < 0.22:
            way = options[int(rng.random() * len(options))]
        x, y = x + way[0], y + way[1]
        route.append((x, y))
    return route


class Gate:
    """Шлюз на уровне путешествия: по часам игры то открыт, то закрыт."""

    WARNING = 0.9  # за сколько секунд до закрытия начинает мигать

    def __init__(self, cells, period, opened, shift=0.0):
        """Из каждых period секунд открыт первые opened; shift сдвигает начало."""
        self.cells = cells
        self.period, self.opened, self.shift = period, opened, shift

    def left(self, clock):
        """Сколько секунд ещё открыт; 0 — закрыт."""
        return max(0.0, self.opened - (clock + self.shift) % self.period)


class Mover:
    """Препятствие, которое катается по прямой туда и обратно."""

    TOUCH = 0.7  # ближе этого к голове — столкновение, в клетках

    def __init__(self, start, end, rate, shift=0.0):
        """rate — клеток в секунду; shift — где начинает, в клетках от start."""
        self.start, self.end = start, end
        self.rate, self.shift = rate, shift
        self.length = abs(end[0] - start[0]) + abs(end[1] - start[1])

    @property
    def cells(self):
        (x, y), (x2, y2) = self.start, self.end
        return [
            (i, j) for i in range(min(x, x2), max(x, x2) + 1)
            for j in range(min(y, y2), max(y, y2) + 1)
        ]

    def place(self, clock):
        """Где оно сейчас; координаты дробные."""
        way = (clock * self.rate + self.shift) % (2 * self.length)
        part = min(way, 2 * self.length - way) / self.length
        (x, y), (x2, y2) = self.start, self.end
        return x + (x2 - x) * part, y + (y2 - y) * part

    def hits(self, point, clock):
        x, y = self.place(clock)
        return abs(point[0] - x) < self.TOUCH and abs(point[1] - y) < self.TOUCH


class Arena:
    """Игра одного (rules нет) или матч нескольких змеек.

    В матче змейки свободно проходят друг через друга. Проигрывает та, что
    врезалась в стену или в себя. Иначе решает число яблок: по истечении
    времени — у кого больше, а в игре до яблок — кто первый набрал goal.
    """

    def __init__(
        self, starts, apples=1, rules=None, first_rows=ROWS, rng=random, bonuses=(),
        pace=NORMAL_PACE, walls=(), gates=(), movers=(),
        mud=(),
    ):
        self.rng = rng
        self.rules = rules
        self.kinds = tuple(bonuses)  # какие бонусы включены
        self.bonuses = {}  # клетка: [вид, сколько секунд осталось]
        self.gone = {}  # только что исчезнувшие бонусы, в том же виде
        self.next_bonus = rng.uniform(*BONUS_PAUSE)
        self.poops = {}  # клетка: номер змейки, которая её отложила
        self.next_gold = rng.uniform(*GOLD_FIRST)
        self.gold_wait = 0.0  # когда золотое яблоко сделает следующий шаг
        self.gold_run = None  # путь по сети: [число для gold_route, x, y, когда появилось]
        self.walls = frozenset(walls)
        self.gates = tuple(gates)
        self.mud = frozenset(mud)
        self.movers = tuple(movers)
        self.tracks = {cell for mover in self.movers for cell in mover.cells}
        self.closed = self.walls | {cell for gate in self.gates for cell in gate.cells}
        # Часы матча идут, только пока змейки ползут. У каждого компьютера они
        # свои, и по ним видно, кто на самом деле раньше дополз до яблока.
        self.clock = 0.0
        self.leads = []  # на сколько наши часы опережали последние сообщения хозяина
        self.log = {}  # клетка: (что съедено, когда) — недавняя добыча
        self.stolen = 0  # сколько раз хозяин украл хвост у гостя
        self.thefts = []  # и когда это было
        self.careful = False  # по сети: не объявлять итог, пока не ответит соперник
        self.verdict = None  # отложенный итог: (причина, когда случилось)
        self.hosted = True  # False — яблоки и бонусы раскладывает другой компьютер
        self.worms = [Worm(cell) for cell in starts]
        self.set_pace(pace)
        self.apples = {}  # клетка: сколько секунд там лежит яблоко
        self.time_left = rules.goal if rules and rules.mode == 'time' else None
        self.finished = False
        self.reason = None  # crash, time, apples, full или left
        self.winner = None  # номер змейки; None — ничья или игра одного
        for _ in range(apples):
            self.spawn_apple(first_rows)

    def set_pace(self, pace):
        """Скорость на всех одна, её задают в настройках."""
        self.pace = pace
        for worm in self.worms:
            worm.pace = pace
            worm.update_speed()

    def blocked(self):
        """Клетки, в которые сейчас нельзя: стены и закрытые шлюзы."""
        shut = [gate for gate in self.gates if not gate.left(self.clock)]
        return self.walls.union(*(gate.cells for gate in shut)) if shut else self.walls

    def dead_end(self, cell):
        """Тупик: длинной змейке оттуда не выбраться."""
        x, y = cell
        ways = [
            (x + dx, y + dy) for dx, dy in DIRECTIONS.values()
            if 0 <= x + dx < COLS and 0 <= y + dy < ROWS
        ]
        return sum(way not in self.closed for way in ways) < 2

    def spawn_apple(self, rows=ROWS):
        free = self.free_cells(rows)
        if self.closed:
            free = [cell for cell in free if not self.dead_end(cell)]
        if free:
            self.apples[self.rng.choice(free)] = 0.0

    def free_cells(self, rows=ROWS):
        busy = {*self.apples, *self.bonuses, *self.gone, *self.poops, *self.closed}
        busy |= self.tracks
        busy.update(*(worm.cells for worm in self.worms))
        return [(x, y) for x in range(COLS) for y in range(rows) if (x, y) not in busy]

    def spawn_bonus(self):
        kind = self.rng.choice([kind for kind in self.kinds if kind in BONUS_LIFE])
        free = self.free_cells()
        if self.gold_run and self.gold is not None:
            seed, x, y, _ = self.gold_run
            route = set(gold_route(seed, (x, y)))
            free = [cell for cell in free if cell not in route]
        heads = [worm.head for worm in self.worms]

        def far(cell, head):
            return abs(cell[0] - head[0]) + abs(cell[1] - head[1])

        if kind == 'mine':
            # Не под самым носом: от мины нужно успеть увернуться
            free = [cell for cell in free if min(far(cell, head) for head in heads) > 4]
        elif kind == 'banana':
            # За 3 секунды до банана нужно успеть доползти
            head = self.rng.choice(heads)
            free = [cell for cell in free if 2 <= far(cell, head) <= 7] or free
        if free:
            self.bonuses[self.rng.choice(free)] = [kind, BONUS_LIFE[kind]]

    def update_bonuses(self, dt):
        for cells in (self.bonuses, self.gone):
            for bonus in cells.values():
                bonus[1] -= dt
        for cell in [cell for cell, bonus in self.bonuses.items() if bonus[1] <= 0]:
            self.gone[cell] = [self.bonuses.pop(cell)[0], LATE]
        self.gone = {cell: bonus for cell, bonus in self.gone.items() if bonus[1] > 0}
        self.next_bonus -= dt
        if self.next_bonus <= 0 and any(kind in BONUS_LIFE for kind in self.kinds):
            self.next_bonus = self.rng.uniform(*BONUS_PAUSE)
            if len(self.bonuses) < MAX_BONUSES:
                self.spawn_bonus()
        if 'gold' in self.kinds:
            self.update_gold(dt)

    # --- Золотое яблоко ---

    @property
    def gold(self):
        """Клетка, где оно сейчас, или None."""
        return next((cell for cell, (kind, _) in self.bonuses.items() if kind == 'gold'), None)

    def update_gold(self, dt):
        cell = self.gold
        if cell is None:
            self.next_gold -= dt
            if self.next_gold <= 0:
                self.next_gold = self.rng.uniform(*GOLD_PAUSE)
                far = [c for c in self.free_cells() if self.danger(c) > GOLD_SIGHT]
                if far:
                    cell = self.rng.choice(far)
                    if self.careful:
                        for _ in range(50):  # путь не должен задеть лежащие бонусы
                            seed = self.rng.randrange(2 ** 31)
                            if self.bonuses.keys().isdisjoint(gold_route(seed, cell)):
                                break
                        self.gold_run = [seed, *cell, self.clock]
                    self.bonuses[cell] = ['gold', GOLD_LIFE]
            return
        if self.gold_run:
            self.run_gold()
            return
        self.gold_wait -= dt
        if self.gold_wait > 0:
            return
        self.gold_wait = 1 / (GOLD_PACE * PACES[self.pace])
        if self.danger(cell) > GOLD_SIGHT:
            return
        free = set(self.free_cells())
        x, y = cell
        ways = [(x + dx, y + dy) for dx, dy in DIRECTIONS.values() if (x + dx, y + dy) in free]
        if ways:
            # Подальше от змеек, но не в угол: оттуда не убежать
            best = max(ways, key=lambda way: self.danger(way) + 0.4 * self.freedom(way, free))
            self.bonuses[best] = self.bonuses.pop(cell)

    def danger(self, cell):
        """Сколько клеток до ближайшей головы."""
        heads = [worm.head for worm in self.worms]
        return min(abs(cell[0] - x) + abs(cell[1] - y) for x, y in heads)

    @staticmethod
    def freedom(cell, free):
        x, y = cell
        return sum(
            (x + dx * n, y + dy * n) in free for dx, dy in DIRECTIONS.values() for n in (1, 2)
        )

    def run_gold(self):
        """По сети: ставит яблоко туда, где оно должно быть по нашим часам."""
        cell = self.gold
        if self.gold_run and cell is not None:
            place = self.gold_place(self.clock)
            if place != cell:
                self.bonuses[place] = self.bonuses.pop(cell)

    def gold_place(self, clock):
        seed, x, y, born = self.gold_run
        route = gold_route(seed, (x, y))
        steps = int(max(0.0, clock - born) * GOLD_RUN * PACES[self.pace])
        return route[min(steps, len(route) - 1)]

    def grant_gold(self, cell, moment):
        """Гость поймал золотое яблоко. Путь у обоих один, сверяем только время."""
        near = (moment - GOLD_SLACK, moment, moment + GOLD_SLACK)
        if not self.gold_run or cell not in [self.gold_place(clock) for clock in near]:
            return False
        for things in (self.bonuses, self.gone):
            for place, (kind, _) in things.items():
                if kind == 'gold':
                    del things[place]
                    return True
        for place, (kind, when) in self.log.items():
            if kind == 'gold' and moment < when and when >= self.gold_run[3]:
                del self.log[place]
                self.worms[0].forfeit(POINTS['gold'])
                self.reconsider_verdict()
                return True
        return False

    # --- Ход игры ---

    def start(self):
        """Матч начинается одновременно: кто не выбрал направление, ползёт вверх."""
        for worm in self.worms:
            if worm.heading is None and not worm.remote:
                worm.turns.append(DIRECTIONS['up'])

    def finish(self, reason):
        self.finished = True
        self.reason = reason
        for worm in self.worms:
            if worm.crashed:
                if worm.path:
                    worm.jump((worm.trail + worm.path)[-(worm.length + HISTORY):])
                if not self.movers:  # иначе видно, где змейку сбили
                    worm.progress = 1.0
                worm.growing = False
        if self.rules is None:
            return
        alive = [i for i, worm in enumerate(self.worms) if not worm.crashed]
        if reason == 'crash' and len(alive) == 1:
            self.winner = alive[0]
            return
        scores = [worm.score for worm in self.worms]
        leaders = [i for i, score in enumerate(scores) if score == max(scores)]
        self.winner = leaders[0] if len(leaders) == 1 else None

    def update(self, dt):
        """Двигает змеек. Возвращает события: ('eat', змейка, клетка, что съедено),
        ('touch', змейка, клетка) — коснулась чужого хвоста, но ничего не украла,
        ('move', змейка), ('crash', змейка, 'wall' или 'body') и ('finish',)."""
        events = []
        if self.finished:
            return events
        own = [worm for worm in self.worms if not worm.remote and worm.heading]
        if self.verdict:
            own = []  # своя змейка ждёт, чужую ещё показываем
        elif own:
            self.clock += dt
            self.update_bonuses(dt)
        for worm in own:
            self.advance(worm, dt)
        while not self.finished and not self.verdict:
            ready = [worm for worm in own if worm.progress >= 1]
            if not ready:
                break
            # Первой ходит та, что раньше дошла до клетки: яблоко достаётся ей.
            # Если дошли одновременно, решает жребий.
            lateness = {id(worm): (worm.progress - 1) * worm.step_frames for worm in ready}
            latest = max(lateness.values())
            group = [worm for worm in ready if latest - lateness[id(worm)] < 1e-6]
            self.rng.shuffle(group)
            for worm in group:
                self.step(worm, events)
            done = [worm for worm in group if self.reached_goal(worm)]
            if done:
                self.conclude('apples', self.log[done[0].head][1])
            elif any(worm.crashed for worm in group):
                self.conclude('crash', self.clock)
            elif not self.apples:
                self.finish('full')
        if self.movers and not self.finished:
            self.check_movers(own, events)
        for worm in self.worms:
            if worm.remote and worm.follow(dt):
                events.append(('move', worm))
        if not self.finished and not self.verdict and self.time_left is not None:
            self.time_left = max(0.0, self.time_left - dt)
            if self.time_left == 0:
                self.conclude('time', self.clock)
        if self.finished:
            events.append(('finish',))
        return events

    def check_movers(self, worms, events):
        """Препятствие могло само наехать на голову между шагами змейки."""
        for worm in worms:
            (x0, y0), (x, y) = worm.trail[-2:]
            part = min(1.0, worm.progress)
            point = x0 + (x - x0) * part, y0 + (y - y0) * part
            if any(mover.hits(point, self.clock) for mover in self.movers):
                worm.crashed = True
                events.append(('crash', worm, 'wall'))
                self.finish('crash')
                return

    def conclude(self, reason, moment):
        """Матч решён. По сети сперва узнаём, что к этому моменту успел соперник."""
        if self.careful:
            self.verdict = reason, moment
        else:
            self.finish(reason)

    def reconsider_verdict(self):
        """Решающее яблоко хозяина оказалось чужим: играем дальше."""
        if self.verdict and self.verdict[0] == 'apples':
            if not self.reached_goal(self.worms[0]):
                self.verdict = None

    def arrival(self, worm):
        """Когда по часам матча змейка доползла до клетки, в которой стоит."""
        return self.clock - worm.progress * worm.step_frames / FPS

    def reached_goal(self, worm):
        rules = self.rules
        return bool(rules) and rules.mode == 'apples' and worm.score >= rules.goal

    def advance(self, worm, dt):
        frames = worm.step_frames * (MUD_SLOWDOWN if worm.head in self.mud else 1)
        worm.progress += dt * FPS / frames
        worm.slow = max(0.0, worm.slow - dt)

    def take(self, worm):
        """Убирает с поля то, что лежит под головой, и говорит, что это было."""
        cell = worm.head
        if self.poops.get(cell) not in (None, self.worms.index(worm)):
            del self.poops[cell]
            return 'poop'
        if self.apples.pop(cell, None) is not None:
            return 'apple'
        return self.bonuses.pop(cell, (None,))[0]

    def step(self, worm, events):
        worm.progress -= 1
        kind = self.take(worm) or self.steal(worm)
        if kind:
            self.log[worm.head] = kind, self.arrival(worm)
            worm.swallow(kind)
            if kind == 'apple' and self.hosted:
                self.spawn_apple()
            events.append(('eat', worm, worm.head, kind))
        elif self.touches_tail(worm):
            events.append(('touch', worm, worm.head))
        worm.digest()
        if kind:
            if self.reached_goal(worm) or (self.hosted and not self.apples):
                # Игра окончена на этой клетке, дальше змейка не ползёт
                worm.progress = 1.0
                return
        if worm.move(self.blocked()):
            events.append(('move', worm))
        else:
            worm.crashed, worm.growing, worm.progress = True, False, 1.0
            events.append(('crash', worm, worm.obstacle))

    def steal(self, worm):
        """Голова коснулась кончика чужого хвоста: яблоко переходит вору."""
        for victim in self.worms:
            if victim is worm or not self.can_rob(victim):
                continue
            if worm.head == victim.tail:
                self.rob(victim)
                worm.touched_at = self.clock
                return 'tail'
        return None

    def touches_tail(self, worm):
        """Голова на кончике чужого хвоста. Повторно — не раньше чем через TOUCH_PAUSE."""
        if self.rules is None or self.clock - worm.touched_at < TOUCH_PAUSE:
            return False
        touched = any(
            other is not worm and worm.head == other.tail
            for other in self.worms
        )
        if touched:
            worm.touched_at = self.clock
        return touched

    def can_rob(self, victim, clock=None):
        """clock — часы вора, если он на другом компьютере."""
        clock = self.clock if clock is None else clock
        return (
            self.rules is not None and 'tail' in self.kinds and victim.length > 1
            and victim.score > 0 and clock - victim.robbed_at >= THEFT_PAUSE
        )

    def rob(self, victim):
        victim.robbed_at = self.clock
        if self.hosted:
            victim.lose_tail()
            if victim.remote:
                self.stolen += 1
                self.thefts.append(self.clock)

    def undo_thefts(self, moment):
        """Гость раньше набрал нужный счёт: кражи после этого уже не считаются."""
        host, guest = self.worms
        late = sum(stolen > moment for stolen in self.thefts)
        if not late or self.rules.mode != 'apples' or guest.score + late < self.rules.goal:
            return
        self.thefts = [stolen for stolen in self.thefts if stolen <= moment]
        self.stolen -= late
        guest.score += late
        host.forfeit(late)
        self.reconsider_verdict()

    def drop_poop(self, worm):
        """Откладывает какашку сразу за хвостом. Возвращает клетку или None."""
        if self.rules is None or 'poop' not in self.kinds or not worm.stock:
            return None
        if self.finished or self.verdict or worm.direction is None or worm.crashed:
            return None
        cell = worm.trail[-min(worm.length + 1, len(worm.trail))]
        if not self.can_drop(cell):
            return None
        worm.dropped += 1
        self.poops[cell] = self.worms.index(worm)
        return cell

    def can_drop(self, cell):
        inside = 0 <= cell[0] < COLS and 0 <= cell[1] < ROWS
        return inside and not any(
            cell in things for things in (self.poops, self.apples, self.bonuses)
        )

    # --- Для игры по сети ---

    def snapshot(self):
        """Состояние матча из простых типов, чтобы отправить его другому игроку."""
        return {
            'worms': [worm.snapshot() for worm in self.worms],
            'apples': list(self.apples),
            'bonuses': [[*cell, *bonus] for cell, bonus in self.bonuses.items()],
            'poops': [[*cell, owner] for cell, owner in self.poops.items()],
            'gold_run': self.gold_run, 'kinds': self.kinds, 'pace': self.pace, 'clock': self.clock, 'time_left': self.time_left,
            'finished': self.finished, 'reason': self.reason, 'winner': self.winner,
        }

    def restore(self, data, own=None):
        """Применяет состояние от хозяина матча. own — змейка, которую ведём сами."""
        if data['pace'] not in PACES:
            raise ValueError('неизвестная скорость')
        if data['pace'] != self.pace:
            self.set_pace(data['pace'])
        for worm, saved in zip(self.worms, data['worms'], strict=True):
            if worm is own:
                continue
            news = Worm((0, 0))
            news.restore(saved)
            worm.score, worm.crashed = news.score, news.crashed
            worm.eaten, worm.dropped = news.eaten, news.dropped
            worm.mirror(news)
        cells = read_cells(data['apples'])
        self.apples = {cell: self.apples.get(cell, 0.0) for cell in cells}
        self.bonuses = {}
        for x, y, kind, left in data['bonuses'][:10]:
            if kind not in ITEM_LIFE:
                raise ValueError('неизвестный бонус')
            self.bonuses[read_cells([(x, y)])[0]] = [kind, read_number(left, 0, 60)]
        self.gold_run = None
        if data['gold_run'] is not None:
            seed, x, y, born = data['gold_run']
            cell = read_cells([(x, y)])[0]
            self.gold_run = [
                int(read_number(seed, 0, 2 ** 31)), *cell, read_number(born, 0, 10 ** 6),
            ]
        self.poops = {}
        for x, y, owner in data['poops'][:COLS * ROWS]:
            if owner not in (0, 1):
                raise ValueError('непонятно, чья это какашка')
            self.poops[read_cells([(x, y)])[0]] = owner
        self.kinds = tuple(
            kind for kind in data['kinds'] if kind in BONUSES
        )
        # Наши часы отстают от хозяйских ровно на время пути сообщения.
        # Быть позади того, что уже пришло, они не могут.
        clock = read_number(data['clock'], 0, 10 ** 6)
        self.clock = max(self.clock, clock)
        # А если постоянно впереди — у хозяина игра подвисала: убираем лишнее
        self.leads = [*self.leads[-14:], self.clock - clock]
        if len(self.leads) == 15:
            extra = min(self.leads)
            self.clock -= extra
            self.leads = [lead - extra for lead in self.leads]
        self.run_gold()
        if self.rules.mode == 'time':
            # Конец матча считаем по тем же часам, иначе он прыгал бы вместе с сетью
            left = read_number(data['time_left'], 0, 3600)
            self.time_left = max(0.0, left + clock - self.clock)
        if data['reason'] not in REASONS or data['winner'] not in (None, 0, 1):
            raise ValueError('непонятный итог матча')
        self.finished = bool(data['finished'])
        self.reason, self.winner = data['reason'], data['winner']

    def grant(self, worm, cell, kind, moment):
        """Чужая змейка сообщила о добыче. Возвращает True, если она её по праву.

        Если то же самое уже съел хозяин, добыча достаётся тому, кто дополз
        раньше по своим часам матча.
        """
        if kind == 'tail':
            # Вор видел хвост с опозданием, поэтому годится и место, где он был недавно
            host = self.worms[0]
            behind = host.trail[:len(host.trail) - host.length + 3]
            if cell not in behind or not self.can_rob(host, moment + 0.1):
                return False
            self.rob(host)
            host.robbed_at = moment  # защиту хвоста вор тоже считает по своим часам
            self.reconsider_verdict()
            worm.score += POINTS[kind]
            worm.eaten += POINTS[kind]
            return True
        if kind == 'poop':
            if self.poops.get(cell, 1) == 1:
                return False
            del self.poops[cell]
            worm.fine()
            return True
        if kind == 'gold':
            if not self.grant_gold(cell, moment):
                return False
        elif kind == 'apple' and self.apples.pop(cell, None) is not None:
            self.spawn_apple()
        elif self.bonuses.get(cell, (None,))[0] == kind:
            del self.bonuses[cell]
        elif self.gone.get(cell, (None,))[0] == kind:
            del self.gone[cell]  # исчез, пока сообщение было в пути
        elif self.log.get(cell, (None, 0))[0] == kind and moment < self.log[cell][1]:
            del self.log[cell]
            host = self.worms[0]
            host.forfeit(POINTS.get(kind, 0))
            if kind == 'lemon':
                host.slow = 0.0
            self.reconsider_verdict()
        else:
            return False
        worm.score += POINTS.get(kind, 0)
        worm.eaten += POINTS.get(kind, 0)
        return True
