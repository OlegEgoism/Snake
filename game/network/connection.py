"""Связь двух игр: ключ подключения и обмен сообщениями.

Ключ — 12 знаков вида K7PX-3MQA-9TRB. В нём записаны адрес и порт компьютера,
который создал игру, секрет комнаты и контрольная сумма, поэтому сервер для
поиска соперника не нужен. Сообщения — строки JSON поверх TCP.

Сеть работает в отдельных потоках. Игра забирает готовые события через poll()
и никогда не ждёт.
"""
import hmac
import json
import queue
import secrets
import socket
import struct
import sys
import threading
import time
import zlib

PROTOCOL = 8  # меняется, когда версии игры перестают понимать друг друга
FIRST_PORT, PORTS = 47600, 16
MAX_LINE = 64 * 1024
HELLO_TIMEOUT = 5.0
PING_EVERY = 0.3
SILENCE = 5.0  # столько секунд без единого сообщения — связь потеряна
MAX_HANDSHAKES = 8

# --- Ключ ---

# Нет букв I, L, O, U: их легко спутать с 1, 0 и V
ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'
LOOKALIKES = str.maketrans('OIL', '011')
KEY_LENGTH = 12
SECRET_BITS = 19


def checksum(number):
    return zlib.crc32(number.to_bytes(7, 'big')) & 31


def make_key(address, port, secret):
    number = int.from_bytes(socket.inet_aton(address), 'big')
    number = number << 4 | port - FIRST_PORT
    number = number << SECRET_BITS | secret
    number = number << 5 | checksum(number)
    symbols = [ALPHABET[number >> 5 * i & 31] for i in reversed(range(KEY_LENGTH))]
    return '-'.join(''.join(symbols[i:i + 4]) for i in range(0, KEY_LENGTH, 4))


def clean_key(text):
    """Оставляет знаки ключа; похожие буквы заменяет цифрами."""
    text = text.upper().translate(LOOKALIKES)
    return ''.join(symbol for symbol in text if symbol in ALPHABET)[:KEY_LENGTH]


def parse_key(text):
    """Возвращает (адрес, порт, секрет) или None, если в ключе ошибка."""
    text = clean_key(text)
    if len(text) != KEY_LENGTH:
        return None
    number = 0
    for symbol in text:
        number = number << 5 | ALPHABET.index(symbol)
    number, control = number >> 5, number & 31
    if checksum(number) != control:
        return None
    secret = number & (1 << SECRET_BITS) - 1
    number >>= SECRET_BITS
    address = socket.inet_ntoa((number >> 4).to_bytes(4, 'big'))
    return address, FIRST_PORT + (number & 15), secret


# Сети виртуальных машин, контейнеров и VPN: домашний соперник до них не дотянется
VIRTUAL = (
    'lo', 'docker', 'br-', 'veth', 'virbr', 'vmnet', 'vboxnet', 'tun', 'tap', 'wg', 'utun',
    'tailscale', 'ppp', 'bridge', 'zt', 'lxc', 'lxd', 'awdl', 'llw',
)


def interface_addresses():
    """[(сетевая карта, её адрес)] в Linux и на Mac; в Windows — без названий карт."""
    if sys.platform == 'win32':
        try:
            addresses = socket.gethostbyname_ex(socket.gethostname())[2]
        except OSError:
            return []
        default = default_address()

        def order(address):
            """Сначала домашняя сеть: маршрут по умолчанию может вести в VPN.
            Адреса на .1 — обычно виртуальные машины на этом же компьютере."""
            home = address.startswith('192.168.') and not address.endswith('.1')
            return not home, address != default

        return [
            ('', address) for address in sorted(addresses, key=order)
            if not address.startswith(('127.', '0.', '169.254.'))
        ]
    import fcntl

    request = 0xc0206921 if sys.platform == 'darwin' else 0x8915  # SIOCGIFADDR
    result = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        for _, name in socket.if_nameindex():
            try:
                answer = fcntl.ioctl(probe, request, struct.pack('256s', name.encode()[:15]))
            except OSError:
                continue  # у карты нет адреса
            address = socket.inet_ntoa(answer[20:24])
            if not address.startswith(('127.', '0.', '169.254.')):
                result.append((name, address))
    return result


def default_address():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(('8.8.8.8', 9))
            return probe.getsockname()[0]
        except OSError:
            return None


def local_addresses():
    """Адреса этого компьютера в разных сетях; первый — в основной.

    connect для UDP ничего не отправляет, а только выбирает подходящую сеть.
    Второй адрес в списке относится к Tailscale: через него можно играть
    с компьютером из другой домашней сети.
    """
    found = []
    # Первым — адрес домашней сети: если включён VPN, маршрут по умолчанию ведёт в него
    for name, address in interface_addresses():
        if not name.startswith(VIRTUAL):
            found.append(address)
    for target in ('8.8.8.8', '100.100.100.100', '192.168.0.1', '10.0.0.1', '172.16.0.1'):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            try:
                probe.connect((target, 9))
                address = probe.getsockname()[0]
            except OSError:
                continue
        if address not in found and not address.startswith(('127.', '0.')):
            found.append(address)
    return found or ['127.0.0.1']


# --- Соединение ---

class Link:
    """Соединение с другой игрой. Приём и отправка идут в своих потоках."""

    stall = 1.0  # сколько секунд тишины терпим, прежде чем остановить матч

    def __init__(self, sock, rest=b''):
        self.sock = sock
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock.settimeout(SILENCE)
        self.rest = rest
        self.inbox = queue.Queue(maxsize=2000)
        self.outbox = queue.Queue(maxsize=600)
        self.lost = False
        self.heard = time.monotonic()  # когда другая сторона последний раз отозвалась

    @property
    def quiet(self):
        """Сколько секунд от другой стороны ничего нет."""
        return time.monotonic() - self.heard

    def start(self):
        self.heard = time.monotonic()
        threading.Thread(target=self.receive, daemon=True).start()
        self.sender = threading.Thread(target=self.transmit, daemon=True)
        self.sender.start()

    def receive(self):
        try:
            while not self.lost:
                message, self.rest = read_message(self.sock, self.rest)
                self.heard = time.monotonic()
                if message.get('t') != 'ping':
                    self.inbox.put_nowait(message)
        except (OSError, ValueError, RecursionError, queue.Full):
            pass
        self.drop()

    def transmit(self):
        try:
            while True:
                try:
                    message = self.outbox.get(timeout=PING_EVERY)
                except queue.Empty:
                    message = {'t': 'ping'}
                if message is None or self.lost:
                    break
                write_message(self.sock, message)
        except (OSError, ValueError):
            pass
        self.drop()

    def send(self, message):
        try:
            self.outbox.put_nowait(message)
        except queue.Full:
            self.drop()  # другая сторона давно ничего не принимает

    def poll(self):
        messages = []
        while True:
            try:
                messages.append(self.inbox.get_nowait())
            except queue.Empty:
                return messages

    def drop(self):
        self.lost = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()

    def close(self, message=None):
        """Прощается и закрывает соединение, не задерживая игру надолго."""
        if message and not self.lost:
            self.send(message)
        try:
            self.outbox.put_nowait(None)
        except queue.Full:
            pass
        self.sender.join(0.5)
        self.drop()


def write_message(sock, message):
    sock.sendall(json.dumps(message, ensure_ascii=False).encode() + b'\n')


def say_goodbye(sock):
    """Передумали подключаться: хозяин не должен ждать гостя, которого нет."""
    try:
        write_message(sock, {'t': 'bye'})
    except OSError:
        pass
    sock.close()


def refuse_constant(name):
    raise ValueError(f'недопустимое число {name}')  # NaN и Infinity


def read_message(sock, rest=b'', deadline=None):
    """Читает одно сообщение. Возвращает его и начало следующего."""
    while b'\n' not in rest:
        if len(rest) > MAX_LINE:
            raise ValueError('слишком длинное сообщение')
        if deadline is not None:
            sock.settimeout(max(0.01, deadline - time.monotonic()))
        data = sock.recv(16384)
        if not data:
            raise ConnectionError('соединение закрыто')
        rest += data
    line, rest = rest.split(b'\n', 1)
    message = json.loads(line, parse_constant=refuse_constant)
    if not isinstance(message, dict):
        raise ValueError('сообщение должно быть словарём')
    return message, rest


class Listener:
    """Ждёт соперника на компьютере, где создали игру."""

    def __init__(self):
        self.secret = secrets.randbits(SECRET_BITS)
        self.joined = queue.Queue()  # пары (Link, приветствие)
        self.handshakes = threading.Semaphore(MAX_HANDSHAKES)
        self.closed = False
        self.sock = self.port = None
        self.error = None
        for port in range(FIRST_PORT, FIRST_PORT + PORTS):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            if sys.platform != 'win32':
                # В Windows этот флаг позволил бы двум играм занять один порт
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(('', port))
                sock.listen(4)
            except OSError:
                sock.close()
                continue
            self.sock, self.port = sock, port
            break
        if self.sock is None:
            raise OSError('нет свободного порта')
        threading.Thread(target=self.accept, daemon=True).start()

    def key(self, address):
        return make_key(address, self.port, self.secret)

    def accept(self):
        while not self.closed:
            try:
                sock, _ = self.sock.accept()
            except OSError:
                if self.closed:
                    return
                time.sleep(0.1)
                continue
            if self.handshakes.acquire(blocking=False):
                threading.Thread(target=self.greet, args=(sock,), daemon=True).start()
            else:
                sock.close()

    def greet(self, sock):
        """Проверяет ключ и версию игры."""
        try:
            message, rest = read_message(sock, deadline=time.monotonic() + HELLO_TIMEOUT)
            reason = None
            if message.get('t') != 'hello' or message.get('v') != PROTOCOL:
                reason = 'version'
            elif not hmac.compare_digest(str(message.get('secret')), str(self.secret)):
                time.sleep(1)  # подбирать секрет становится очень долго
                reason = 'key'
            if reason or self.closed:
                write_message(sock, {'t': 'refuse', 'reason': reason or 'key'})
                sock.close()
                return
            self.joined.put((Link(sock, rest), message))
        except (OSError, ValueError, TypeError, RecursionError):
            sock.close()
        finally:
            self.handshakes.release()

    def close(self):
        self.closed = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)  # будит accept
        except OSError:
            pass
        self.sock.close()


class Dial:
    """Одна попытка подключиться. Идёт в фоне, результат — в link или error."""

    def __init__(self, address, port, hello):
        self.link = None
        self.welcome = None
        self.error = None  # no_answer, key, version или busy
        self.cancelled = False
        self.done = threading.Event()
        threading.Thread(target=self.run, args=(address, port, hello), daemon=True).start()

    def cancel(self):
        self.cancelled = True
        if self.link:
            say_goodbye(self.link.sock)

    def run(self, address, port, hello):
        sock = None
        try:
            sock = socket.create_connection((address, port), timeout=HELLO_TIMEOUT)
            write_message(sock, {'t': 'hello', 'v': PROTOCOL, **hello})
            deadline = time.monotonic() + HELLO_TIMEOUT
            message, rest = read_message(sock, deadline=deadline)
            if message.get('t') == 'welcome' and self.cancelled:
                say_goodbye(sock)
            elif message.get('t') == 'welcome':
                self.welcome = message
                self.link = Link(sock, rest)
            else:
                reason = message.get('reason')
                self.error = reason if reason in ('key', 'version', 'busy') else 'no_answer'
                sock.close()
        except (OSError, ValueError, RecursionError):
            self.error = 'no_answer'
            if sock:
                sock.close()
        self.done.set()
