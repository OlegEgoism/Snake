"""Игроки и результаты игр. Хранятся в records.json в папке пользователя."""
import json
import os
from datetime import datetime

from game.core.journey import STARS

MAX_PLAYERS = 8
NAME_LENGTH = 14
NOTE_LENGTH = 24
TOP = 10


class Records:
    def __init__(self, path, first_name):
        """first_name — имя первого игрока."""
        self.path = path
        self.players = []  # [{'id': 1, 'name': 'Олег'}]
        self.games = []  # [{'player': 1, 'score': 7, 'time': '2026-12-25T22:15', 'note': ''}]
        self.duels = []  # [{'players': [1, 2], 'scores': [9, 7], 'winner': 1, 'time': '…'}]
        self.current = 1
        self.second = None  # с кем играет текущий игрок
        self.journey = {}  # игрок: {уровень: [звёзды, лучшее время]}
        self.path_read = False  # удалось ли прочитать файл
        self.read_only = False  # файл прочитать не вышло: перезаписывать его нельзя
        self.load()
        self.stamp = self.file_stamp()
        if not self.players:
            self.players = [{'id': 1, 'name': first_name}]
            self.current = 1
        if self.player(self.current) is None:
            self.current = self.players[0]['id']
        if self.player(self.second) is None or self.second == self.current:
            self.second = None

    # --- Файл ---

    def load(self):
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            players = [
                {'id': int(p['id']), 'name': str(p['name'])[:NAME_LENGTH]}
                for p in data['players']
            ]
            known = {p['id'] for p in players}
            games = [
                {
                    'player': int(g['player']), 'score': int(g['score']),
                    'time': str(g.get('time', '')), 'note': str(g.get('note', ''))[:NOTE_LENGTH],
                }
                for g in data['games'] if g['player'] in known
            ]
            duels = [
                {
                    'players': [int(p) for p in d['players']],
                    'scores': [int(v) for v in d['scores']],
                    'winner': d['winner'], 'time': str(d.get('time', '')),
                }
                for d in data.get('duels', []) if set(d['players']) <= known
            ]
            journey = {}
            for player, levels in dict(data.get('journey', {})).items():
                if int(player) in known:
                    journey[int(player)] = {
                        int(number): [min(STARS, max(1, int(stars))), float(seconds)]
                        for number, (stars, seconds) in dict(levels).items()
                    }
            self.current = int(data.get('current', 1))
            self.second = data.get('second')
        except OSError:
            self.read_only = True  # файл цел, просто сейчас недоступен
            return
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
            # Испорченный файл не затираем, а откладываем в сторону
            try:
                stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
                os.replace(self.path, f'{self.path}.{stamp}.bak')
            except OSError:
                self.read_only = True
            return
        self.players, self.games, self.duels = players, games, duels
        self.journey = journey
        self.path_read = True

    def file_stamp(self):
        """По нему видно, что файл записала другая открытая копия игры."""
        try:
            stat = os.stat(self.path)
        except OSError:
            return None
        return stat.st_mtime_ns, stat.st_size, stat.st_ino

    def merge(self):
        """Добавляет то, что успела записать другая копия игры."""
        other = Records(self.path, '?')
        if other.read_only or not other.path_read:
            return
        known = {p['id'] for p in self.players}
        self.players += [p for p in other.players if p['id'] not in known]
        ours = {(g['player'], g['time'], g['score']): g for g in self.games}
        for game in other.games:
            same = ours.get((game['player'], game['time'], game['score']))
            if same is None:
                self.games.append(game)
            elif not same['note']:
                same['note'] = game['note']
        self.duels += [duel for duel in other.duels if duel not in self.duels]
        for player, levels in other.journey.items():
            mine = self.journey.setdefault(player, {})
            for number, (stars, seconds) in levels.items():
                old = mine.get(number, [stars, seconds])
                mine[number] = [max(old[0], stars), min(old[1], seconds)]

    def save(self):
        """Пишет во временный файл и подменяет им старый: сбой не испортит рекорды."""
        if self.read_only:
            return
        if self.file_stamp() not in (None, self.stamp):
            self.merge()
        data = {
            'current': self.current, 'second': self.second, 'players': self.players,
            'games': self.games, 'duels': self.duels, 'journey': self.journey,
        }
        draft = self.path + '.tmp'
        try:
            with open(draft, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            os.replace(draft, self.path)
            self.stamp = self.file_stamp()
        except OSError:
            pass

    # --- Игроки ---

    def player(self, player_id):
        return next((p for p in self.players if p['id'] == player_id), None)

    def name(self, player_id=None):
        return self.player(self.current if player_id is None else player_id)['name']

    def name_taken(self, name, player_id=None):
        """Есть ли такое имя у другого игрока (регистр не важен)."""
        return any(
            p['name'].casefold() == name.casefold() and p['id'] != player_id
            for p in self.players
        )

    def add_player(self, name):
        """Создаёт игрока и сразу выбирает его."""
        if self.file_stamp() not in (None, self.stamp):
            self.merge()  # другая копия игры могла занять следующий номер
        self.current = max(p['id'] for p in self.players) + 1
        self.players.append({'id': self.current, 'name': name})
        self.save()

    def rename(self, player_id, name):
        self.player(player_id)['name'] = name
        self.save()

    def choose(self, player_id):
        if player_id == self.second:
            self.second = self.current
        self.current = player_id
        self.save()

    def choose_second(self, player_id):
        if player_id == self.current:
            self.current = self.second
        self.second = player_id
        self.save()

    def ensure_second(self, word):
        """Находит соперника текущему игроку, а если его нет — создаёт «Игрок 2»."""
        if self.second is not None:
            return
        others = [p['id'] for p in self.players if p['id'] != self.current]
        if not others:
            current, number = self.current, 2
            while self.name_taken(f'{word} {number}'):
                number += 1
            self.add_player(f'{word} {number}')
            others, self.current = [self.current], current
        self.second = others[0]
        self.save()

    # --- Результаты ---

    def add_game(self, score, player_id=None):
        """player_id — кто играл; None — текущий игрок."""
        game = {
            'player': player_id or self.current, 'score': score,
            'time': datetime.now().isoformat(timespec='seconds'), 'note': '',
        }
        self.games.append(game)
        self.save()
        return game

    def add_duel(self, players, scores, winner):
        self.duels.append({
            'players': players, 'scores': scores, 'winner': winner,
            'time': datetime.now().isoformat(timespec='seconds'),
        })
        self.save()

    def tally(self, first, second):
        """Сколько матчей друг с другом выиграл каждый из двух игроков."""
        winners = [d['winner'] for d in self.duels if set(d['players']) == {first, second}]
        return winners.count(first), winners.count(second)

    # --- Путешествие ---

    def level_result(self, number, player_id=None):
        """[звёзды, лучшее время] или None, если уровень ещё не пройден."""
        return self.journey.get(player_id or self.current, {}).get(number)

    def level_open(self, number, player_id=None):
        return number == 1 or self.level_result(number - 1, player_id) is not None

    def pass_level(self, number, stars, seconds, player_id):
        """Запоминает лучшее. Возвращает True, если время — новый рекорд уровня."""
        levels = self.journey.setdefault(player_id, {})
        old = levels.get(number)
        seconds = int(seconds * 10) / 10  # не округляем: на экране доли отброшены
        levels[number] = [
            max(stars, old[0]) if old else stars, min(seconds, old[1]) if old else seconds,
        ]
        self.save()
        return old is not None and seconds < old[1]

    def star_count(self, player_id=None):
        return sum(stars for stars, _ in self.journey.get(player_id or self.current, {}).values())

    # --- Таблица ---

    def sign(self, game, note):
        game['note'] = note
        self.save()

    def best(self, player_id=None):
        """Лучший результат игрока; None — текущего."""
        player_id = player_id or self.current
        return max((g['score'] for g in self.games if g['player'] == player_id), default=0)

    def top(self, player_id=None):
        """Лучшие игры всех или одного игрока; при равенстве выше более ранняя."""
        games = [g for g in self.games if player_id in (None, g['player'])]
        return sorted(games, key=lambda g: (-g['score'], g['time']))[:TOP]


def show_time(game):
    try:
        return datetime.fromisoformat(game['time']).strftime('%d.%m.%Y  %H:%M')
    except ValueError:
        return '—'
