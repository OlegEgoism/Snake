"""Связь через сервер в интернете (server/snake_server.py).

Бесплатный хостинг не держит постоянных соединений, поэтому игра несколько раз
в секунду отправляет короткий запрос: отдаёт свои сообщения и забирает чужие.
RelayRoom заменяет Listener, RelayDial — Dial, а RelayPeer — Link.
"""
import http.client
import json
import queue
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

from game.network.connection import PROTOCOL

SERVER_VERSION = 2  # то же, что VERSION в server/snake_server.py
CODE_LENGTH = 8
TIMEOUT = 6.0
CYCLE = 0.06  # пауза между запросами во время матча
LOBBY_CYCLE = 0.8  # и пока соперника нет
SILENCE = 8.0  # столько секунд тишины — связь потеряна
WELCOME_TIMEOUT = 10.0
GOODBYE_LIMIT = 3.0  # столько секунд пытаемся попрощаться при сбоях
ERRORS = ('key', 'version', 'busy', 'full')


def clean_server(text):
    """Приводит адрес сервера к виду https://имя; None — адрес неверный."""
    text = text.strip().rstrip('/')
    if '://' not in text:
        text = 'https://' + text
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        return None
    local = parts.hostname in ('127.0.0.1', 'localhost')
    if parts.scheme != 'https' and not (parts.scheme == 'http' and local):
        return None  # без шифрования — только к своему компьютеру
    if not parts.hostname or ('.' not in parts.hostname and not local):
        return None
    if re.search(r'[\s\x00-\x1f\x7f]', text) or '' in parts.hostname.split('.'):
        return None  # с пробелом внутри соединение даже не создать
    return f'{parts.scheme}://{parts.hostname}' + (f':{port}' if port else '') + parts.path


class Refused(Exception):
    """Сервер ответил отказом."""


class Api:
    """Запросы к серверу по одному незакрываемому соединению."""

    def __init__(self, server):
        parts = urlsplit(server)
        kind = http.client.HTTPSConnection
        if parts.scheme == 'http':
            kind = http.client.HTTPConnection
        self.connection = kind(parts.hostname, parts.port, timeout=TIMEOUT)
        self.path = parts.path

    def post(self, action, data):
        body = json.dumps({'v': SERVER_VERSION, **data}, ensure_ascii=False).encode()
        try:
            self.connection.request(
                'POST', f'{self.path}/{action}', body, {'Content-Type': 'application/json'}
            )
            answer = json.loads(self.connection.getresponse().read())
        except (OSError, http.client.HTTPException, ValueError):
            self.connection.close()  # следующий запрос откроет новое
            raise ConnectionError('сервер не ответил') from None
        if not isinstance(answer, dict):
            raise ConnectionError('это не сервер игры')
        if 'error' in answer:
            raise Refused(answer['error'] if answer['error'] in ERRORS else 'key')
        return answer

    def close(self):
        self.connection.close()


def merge(messages, message):
    """Добавляет сообщение в очередь. Из подряд идущих состояний нужно последнее."""
    if messages and message.get('t') in ('state', 'worm'):
        last = messages[-1]
        if last.get('t') == message['t'] and last.get('round') == message.get('round'):
            if message['t'] == 'state':
                message = {**message, 'events': last['events'] + message['events']}
            messages[-1] = message
            return
    messages.append(message)


class RelayPeer:
    """Соперник на другом конце сервера; для матча то же, что Link."""

    stall = 2.5

    def __init__(self, channel):
        self.channel = channel
        self.inbox = queue.Queue()
        self.lost = False
        self.heard = time.monotonic()

    @property
    def quiet(self):
        return time.monotonic() - self.heard

    def start(self):
        """Обмен уже идёт в потоке канала."""

    def send(self, message):
        if not self.lost:
            self.channel.push(self, message)

    def poll(self):
        if self.quiet > SILENCE:
            self.lost = True
        messages = []
        while not self.inbox.empty():
            messages.append(self.inbox.get())
        return messages

    def drop(self):
        self.lost = True

    def close(self, message=None):
        if message:
            self.send(message)
        self.lost = True
        self.channel.finish(self)


class Channel:
    """Обмен с сервером в своём потоке. on_peer вызывается для нового соперника."""

    def __init__(self, server):
        self.api = Api(server)
        self.code = self.token = self.peer = None
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.queue = []  # ещё не отправленные сообщения
        self.batch = []  # отправленные, но не подтверждённые
        self.first = 1  # номер первого сообщения в batch
        self.epoch = self.got = 0
        self.closing = False

    def push(self, peer, message):
        with self.lock:
            if peer is self.peer:
                merge(self.queue, message)
        self.wake.set()

    def finish(self, peer=None):
        """Досылает последние сообщения и закрывает комнату."""
        self.closing = True
        self.wake.set()

    def pause(self, failed=False):
        """Пауза до следующего запроса. False — пора заканчивать."""
        if failed and not self.closing:
            time.sleep(0.4)  # связи нет: не засыпаем сервер запросами
        busy = self.peer is not None and not self.peer.lost
        if not busy:
            self.wake.wait(LOBBY_CYCLE)
        else:
            time.sleep(CYCLE)
        self.wake.clear()
        return not self.closing and threading.main_thread().is_alive()

    def sync(self):
        with self.lock:
            if not self.batch:
                self.batch, self.queue = self.queue, []
            request = {
                'code': self.code, 'token': self.token, 'epoch': self.epoch,
                'got': self.got, 'first': self.first, 'messages': self.batch,
            }
        answer = self.api.post('sync', request)
        try:
            self.accept(answer)
        except (KeyError, TypeError, ValueError):
            raise ConnectionError('непонятный ответ') from None

    def accept(self, answer):
        with self.lock:
            if answer['epoch'] != self.epoch:
                # Сел новый гость: нумерация сообщений начинается заново
                self.epoch, self.got, self.first = int(answer['epoch']), 0, 1
                self.queue, self.batch = [], []
                self.new_peer()
            else:
                self.first += len(self.batch)
                self.batch = []
            first, messages = int(answer['first']), answer['messages']
            fresh = messages[max(0, self.got - first + 1):]
            self.got = max(self.got, first + len(messages) - 1)
        peer = self.peer
        if peer is None:
            return
        if answer['idle'] is not None:
            peer.heard = max(peer.heard, time.monotonic() - float(answer['idle']))
        for message in fresh:
            if isinstance(message, dict):
                self.deliver(peer, message)

    def deliver(self, peer, message):
        peer.inbox.put(message)

    def new_peer(self):
        self.peer = None

    def goodbye(self):
        """Последний обмен: досылает «пока» и освобождает место."""
        deadline = time.monotonic() + GOODBYE_LIMIT
        while True:
            try:
                for _ in range(2):
                    if self.queue or self.batch:
                        self.sync()
                self.api.post('leave', {'code': self.code, 'token': self.token})
                break
            except Refused:
                break
            except ConnectionError:
                # Один сбой не должен заставить соперника ждать нас зря
                if time.monotonic() > deadline:
                    break
                time.sleep(0.3)
        self.api.close()


class RelayRoom(Channel):
    """Комната на сервере, которую открыл этот игрок."""

    def __init__(self, server):
        super().__init__(server)
        self.joined = queue.Queue()  # пары (RelayPeer, приветствие)
        self.error = None
        # Поток не daemon: он успеет попрощаться, даже если игру закрыли
        threading.Thread(target=self.run).start()

    def run(self):
        try:
            room = self.api.post('create', {})
            self.token, self.code = room['token'], room['code']
        except Refused as refusal:
            self.error = str(refusal)
            return
        except (ConnectionError, KeyError):
            self.error = 'no_server'
            return
        failed = False
        while self.pause(failed):
            failed = False
            try:
                self.sync()
            except ConnectionError:
                failed = True
            except Refused:
                self.error = 'lost'  # сервер перезапустился и забыл комнату
                return
        self.goodbye()

    def new_peer(self):
        if self.peer:
            self.peer.lost = True
        self.peer = RelayPeer(self)

    def deliver(self, peer, message):
        if message.get('t') == 'hello':
            if message.get('v') == PROTOCOL:
                self.joined.put((peer, message))
            else:
                peer.send({'t': 'refuse', 'reason': 'version'})
                peer.lost = True  # больше не соперник: запросы снова редкие
        elif peer.lost and message.get('t') != 'bye':
            # Мы уже сочли гостя пропавшим, а он об этом не знает: пусть вернётся
            peer.lost = False
            peer.send({'t': 'drop'})
            peer.lost = True
        else:
            peer.inbox.put(message)

    def finish(self, peer=None):
        # Прощание с одним гостем комнату не закрывает
        if peer is None:
            super().finish()

    def close(self):
        self.finish()


class RelayDial(Channel):
    """Подключение к комнате. Результат — в link или error, как у Dial."""

    def __init__(self, server, code, hello, seat_token=None):
        super().__init__(server)
        # Токен придумываем сами: если ответ сервера потеряется, повтор узнают по нему
        self.code, self.hello, self.token = code, hello, seat_token or secrets.token_hex(16)
        self.link = self.welcome = self.error = None
        self.done = threading.Event()
        threading.Thread(target=self.run).start()

    def run(self):
        try:
            seat = self.join()
            self.token, self.epoch = seat['token'], int(seat['epoch'])
        except Refused as refusal:
            self.error = str(refusal)
        except (ConnectionError, KeyError, TypeError, ValueError):
            self.error = 'no_server'
        if self.error:
            self.done.set()
            return
        if self.closing:
            self.goodbye()  # передумали, пока садились: хозяин о нас не узнает
            return
        self.peer = RelayPeer(self)
        self.push(self.peer, {'t': 'hello', 'v': PROTOCOL, **self.hello})
        deadline = time.monotonic() + WELCOME_TIMEOUT
        while True:
            failed = False
            try:
                self.sync()
            except ConnectionError:
                failed = True
            except Refused:
                self.peer.lost = True
                self.error = self.error or 'key'
                self.done.set()
                return
            if self.welcome is None and time.monotonic() > deadline:
                self.error = 'no_answer'
                self.done.set()
                break
            if self.peer.lost or not self.pause(failed):
                break
        if self.closing and self.error is None:
            self.peer.send({'t': 'bye'})  # иначе хозяин увидит гостя, которого нет
        self.goodbye()

    def join(self):
        """Занимает место. Потерянный ответ не повод сдаваться: пробует ещё раз."""
        request = {'code': self.code, 'token': self.token}
        try:
            return self.api.post('join', request)
        except ConnectionError:
            try:
                return self.api.post('join', request)
            except Refused as refusal:
                if str(refusal) == 'busy':  # место заняли мы сами
                    raise ConnectionError('ответ потерян') from None
                raise

    def deliver(self, peer, message):
        if message.get('t') == 'drop':
            peer.lost = True  # хозяин нас потерял: подключимся заново
        elif self.welcome is None and message.get('t') in ('welcome', 'refuse'):
            if message['t'] == 'welcome' and message.get('v') != PROTOCOL:
                # Старая версия игры пускает нас, но матч с ней не пойдёт
                peer.send({'t': 'bye'})
                self.error = 'version'
                self.closing = True
            elif message['t'] == 'welcome':
                self.welcome, self.link = message, peer
            else:
                reason = message.get('reason')
                self.error = reason if reason in ERRORS else 'busy'
                self.closing = True
            self.done.set()
        else:
            peer.inbox.put(message)

    def cancel(self):
        self.finish()
