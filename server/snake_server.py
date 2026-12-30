"""Сервер «Змейки» для игры через интернет.

Он не знает правил игры, а только передаёт сообщения между двумя игроками
одной комнаты. Нужна только стандартная библиотека Python, поэтому файл можно
целиком вставить в WSGI-файл на PythonAnywhere (см. server/README.md).

Комнаты хранятся в памяти, поэтому сервер должен работать в одном процессе.
На бесплатном тарифе PythonAnywhere так и есть.

Проверить у себя: python server/snake_server.py
"""
import hmac
import json
import secrets
import threading
import time

VERSION = 2  # должна совпадать с SERVER_VERSION в game/network/relay.py
ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'
CODE_LENGTH = 8
MAX_ROOMS = 200
MAX_BODY = 128 * 1024
MAX_WAITING = 400  # непрочитанных сообщений у одного игрока
MAX_WAITING_SIZE = 512 * 1024  # и сколько знаков они занимают вместе
ROOM_LIFE = 120  # секунд без хозяина, после которых комната закрывается
SEAT_LIFE = 20  # столько молчит гость, прежде чем его место можно занять

rooms = {}
lock = threading.Lock()


class Seat:
    """Место игрока и сообщения, которые его ждут."""

    def __init__(self):
        self.token = secrets.token_hex(16)
        self.asked = None  # токен, с которым гость просил место
        self.seen = time.monotonic()
        self.restart()

    def restart(self):
        self.waiting = []  # текстом: так они занимают гораздо меньше памяти
        self.first = 1  # номер первого из ждущих сообщений
        self.received = 0  # номер последнего сообщения, принятого от игрока

    def put(self, messages):
        self.waiting += [json.dumps(message) for message in messages]
        size = keep = 0
        for text in reversed(self.waiting):
            size += len(text)
            if keep == MAX_WAITING or size > MAX_WAITING_SIZE:
                break
            keep += 1
        extra = len(self.waiting) - keep
        del self.waiting[:extra]
        self.first += extra

    def confirm(self, number):
        """Игрок получил все сообщения до number включительно."""
        count = min(len(self.waiting), max(0, number - self.first + 1))
        del self.waiting[:count]
        self.first += count


class Room:
    def __init__(self):
        self.host = Seat()
        self.guest = None
        self.epoch = 0  # растёт, когда на место гостя кто-то садится
        self.closed = False  # хозяин ушёл, гостю осталось забрать последние сообщения


class Refusal(Exception):
    """Отказ, причину которого нужно сообщить игре."""


def create(data):
    now = time.monotonic()
    for code in [c for c, r in rooms.items() if now - r.host.seen > ROOM_LIFE]:
        del rooms[code]
    if len(rooms) >= MAX_ROOMS:
        raise Refusal('full')
    code = ''.join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
    room = rooms[code] = Room()
    return {'code': code, 'token': room.host.token}


def find_room(data):
    room = rooms.get(str(data.get('code')))
    if room is None or time.monotonic() - room.host.seen > ROOM_LIFE:
        raise Refusal('key')
    return room


def same(seat, token):
    return seat is not None and hmac.compare_digest(seat.token, str(token))


def join(data):
    room = find_room(data)
    if room.closed:
        raise Refusal('key')
    guest = room.guest
    asked = str(data.get('token') or '')
    # Прежний ответ мог потеряться: тогда гость повторяет просьбу с тем же токеном
    again = guest and asked and hmac.compare_digest(guest.asked or '', asked)
    if guest and not again and not same(guest, asked):
        if time.monotonic() - guest.seen < SEAT_LIFE:
            raise Refusal('busy')
    room.guest = Seat()
    room.guest.asked = asked
    room.host.restart()
    room.epoch += 1
    return {'token': room.guest.token, 'epoch': room.epoch}


def sync(data):
    """Принимает сообщения игрока и отдаёт те, что пришли ему."""
    room = find_room(data)
    if same(room.host, data.get('token')):
        me, other = room.host, room.guest
    elif same(room.guest, data.get('token')):
        me, other = room.guest, room.host
    else:
        raise Refusal('key')
    now = time.monotonic()
    me.seen = now
    if data.get('epoch') == room.epoch:
        me.confirm(int(data['got']))
        messages, first = data['messages'], int(data['first'])
        if not isinstance(messages, list):
            raise ValueError('messages')
        # Запрос могли повторить: уже принятые сообщения пропускаем
        fresh = messages[max(0, me.received - first + 1):]
        me.received = max(me.received, first + len(messages) - 1)
        if other:
            other.put(fresh)
    if room.closed and not me.waiting:
        del rooms[data['code']]
        raise Refusal('key')
    return {
        'epoch': room.epoch, 'first': me.first,
        'messages': [json.loads(text) for text in me.waiting],
        'idle': None if other is None else round(now - other.seen, 3),
    }


def leave(data):
    room = find_room(data)
    if same(room.host, data.get('token')):
        room.closed = True
        if room.guest is None or not room.guest.waiting:
            del rooms[data['code']]
    elif same(room.guest, data.get('token')):
        room.guest = None
    return {}


ACTIONS = {'create': create, 'join': join, 'sync': sync, 'leave': leave}


def handle(method, path, body):
    """Возвращает код ответа и словарь."""
    if method != 'POST':
        return '200 OK', {'snake': 'Сервер «Змейки» работает', 'v': VERSION}
    action = ACTIONS.get(path.strip('/').split('/')[-1])
    if action is None:
        return '404 Not Found', {'error': 'unknown'}
    try:
        data = json.loads(body)
        if data.get('v') != VERSION:
            raise Refusal('version')
        with lock:
            return '200 OK', action(data)
    except Refusal as refusal:
        return '200 OK', {'error': str(refusal)}
    except (
        AttributeError, KeyError, OverflowError, RecursionError, TypeError, ValueError,
    ):
        return '400 Bad Request', {'error': 'bad'}


def application(environ, start_response):
    try:
        length = int(environ.get('CONTENT_LENGTH') or 0)
    except ValueError:
        length = 0
    if length > MAX_BODY:
        status, answer = '413 Content Too Large', {'error': 'bad'}
    else:
        body = environ['wsgi.input'].read(length)
        status, answer = handle(environ['REQUEST_METHOD'], environ.get('PATH_INFO', ''), body)
    data = json.dumps(answer, ensure_ascii=environ['REQUEST_METHOD'] != 'GET').encode()
    start_response(status, [
        ('Content-Type', 'application/json; charset=utf-8'),
        ('Content-Length', str(len(data))),
        ('Cache-Control', 'no-store'),
    ])
    return [data]


if __name__ == '__main__':
    from wsgiref.simple_server import make_server

    print('Сервер запущен: http://127.0.0.1:47650')
    make_server('127.0.0.1', 47650, application).serve_forever()
