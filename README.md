# Snake · Змейка

**[English](#english) · [Русский](#русский)**

![Menu, game styles, appearance, records and a two-player match · Меню, стили, оформление, рекорды и игра вдвоём](docs/screenshots.png)

## English

A Snake game in Python and pygame-ce for one or two players, on one computer or over the network: four styles, six backgrounds, six snakes, a high score table and six languages.

### Installation

Download the game from the [releases page](https://github.com/OlegEgoism/Snake/releases/latest). You do not need Python.

- **Windows 10 and 11:** download the `…-windows-setup.exe` file and run it. The game has no paid signature, so Windows may show a warning: click “More info” → “Run anyway”.
- **Mac, Apple or Intel:** download the `…-mac.dmg` file, open it and drag the game to Applications. The game has no paid Apple signature, so macOS blocks the first launch: open System Settings → Privacy & Security and click “Open Anyway”.
- **Ubuntu, Debian, Mint:** download the `….deb` file and open it, or install it with `sudo apt install ./file-name.deb`.
- **Other Linux systems:** unpack `….tar.gz` and run `zmeika` from the folder.

From version 1.2.1 the game tells you about updates itself: when a new version is out, an “Update to …” button appears in the main menu. On start the game only asks GitHub for the latest version number; it downloads and installs nothing until you click. The downloaded file is checked against the checksum on the releases page. On a Mac you still drag the new version to Applications yourself. You can also install a new version over the old one by hand. Your records and settings are kept: they are stored in your user folder, `%APPDATA%\zmeika` on Windows, `~/Library/Application Support/zmeika` on Mac and `~/.local/share/zmeika` on Linux. They also stay when you uninstall the game.

### Features

- **Two players** on one computer. See the rules below.
- **Online game** with a connection key.
- **Appearance** (Settings → Appearance). Mix anything you like and see the result at once:
  - style: Embroidery, Paper, Neon, Pixels;
  - background: No picture, Stadium, Meadow, Ocean, Desert, Space;
  - snake: Coral, Python, Cobra, Candy, Skeleton, Rainbow.
- **Journey**: 60 levels in twelve worlds, with walls, gates that open and close, moving obstacles, mud and darkness. Collect the required apples; you get up to three stars, depending on your time. Each level opens after the previous one, every player has their own stars, and levels do not count towards the Top 10.
- **Bonuses**: a banana, a mine, a lemon and a golden apple, plus poops and tail theft in matches. Each can be turned off.
- **Illustrated guide**: “How to play” in the main menu, six pages.
- **Speed** (Settings → Speed): five levels, from 1 to 5. Apples speed the snake up gradually, by no more than 1.6 times. Online, the choice of the player who created the game applies.
- **Volume** of music and sounds is set separately. Hitting a wall, touching a tail, apples and bonuses all sound different.
- **Players** (Settings → Player). Create up to eight players, choose who is playing and rename them.
- **Top 10** (a button in the main menu), for all players or just one, with date and time. You can add a note to your own records, right after a game or in the table.
- **Boost**. Hold a direction key and the snake speeds up after a quarter of a second. Press it twice to speed up at once.
- **Languages**: Russian, English, Spanish, German, French and Portuguese. On first launch the game uses the system language.
- A window of any size and full screen. The picture is drawn for the window size and stays sharp.
- The game pauses by itself when you switch to another window. A 3-2-1 countdown follows every pause.

### Bonuses

They appear on the field every few seconds, in addition to apples.

| Bonus | What it does | How long it stays |
| --- | --- | --- |
| Banana | +3 apples: both score and length | 3 seconds |
| Mine | makes the snake 3 cells shorter, the score stays | 10 seconds |
| Lemon | slows the snake down for 5 seconds | 8 seconds |
| Golden apple | +5 apples, but it runs away: boost to catch it. Appears about once a minute | 14 seconds |

A bonus blinks before it disappears. Turn bonuses on and off in Settings → Bonuses; changes apply from the next game. Journey levels have their own set of bonuses. Online, the choice of the player who created the game applies.

### Two players

- The snake that collects more apples wins.
- A match lasts a set time (1, 2, 3 or 5 minutes) or goes up to 10, 15, 25 or 50 apples, and the first to collect them wins. Set this in Settings → Two players or just before a match.
- Hit yourself or a wall and you lose at once, whatever the score. So you can win a match to 15 apples with only 5.
- Snakes pass freely through each other.
- An equal score is a draw.
- **Poops.** Every 5 apples eaten give the snake one poop. Drop it behind your tail with `E` (first player) or `Enter` (second player). The rival loses 5 points for crawling over it. Your own is harmless: it has your snake's colour under it. Your stock is shown under the score.
- **Tail theft.** Touch the very tip of the rival's tail with your head to steal an apple: +1 for you, −1 point and −1 cell of length for the rival. The tail is then protected for 1.5 seconds. There is nothing to steal from a snake with no points or only one cell long.
- The game keeps a tally of wins for each pair of players. Matches do not count towards the Top 10.

### Online game

1. The first player opens “Online game”, chooses “At home” or “Internet” and the match rules, and clicks “Create a game”. A key appears, for example `K7PX-3MQA-9TRB`.
2. They send the key to the other player. There is a “Copy the key” button.
3. The other player clicks “Join a game” and types or pastes the key (`Ctrl+V`).
4. Both click “Ready”.

The rules are the same as for two players on one computer. In addition:

- each player has one pause per match, up to 30 seconds;
- if the connection is lost, the match waits 15 seconds; then the player who created the game gets the win, and for the guest the match just ends;
- whoever leaves during a match loses it;
- a contested apple goes to the snake that reached it first, not to the one whose message arrived first;
- keys `1`–`4` show the rival a reaction: laughter, surprise, tears or a heart;
- you can drop a poop with either player's key, `E` or `Enter` by default;
- a tail theft is decided by what the thief saw on their own screen;
- the golden apple does not run away but follows a route of its own, the same for both players, so network delay gives nobody an advantage;
- the win tally lasts until one of the players leaves and is not saved to the records.

**At home.** If both computers are on the same home network, there is nothing to set up. The key has 12 characters. If the firewall asks, allow the game to use the network: it uses TCP ports 47600–47615.

**Internet.** This needs a server that passes messages between the players. One is already running, and its address is built into the game. You can run your own for free on PythonAnywhere: see the [instructions](server/README.md). The key has 8 characters. Each computer moves its own snake, so network delay does not affect your controls. You see the rival's snake slightly late, so an apple that was already counted sometimes goes to the player who really got there first.

Both players need the same version of the game. Internet games use HTTPS; home network games are not encrypted.

### Controls

| Action | Keys |
| --- | --- |
| Move, one player | `W` `A` `S` `D` or arrows; works with a Russian keyboard layout too |
| Move, two players | first player: `W` `A` `S` `D`, second player: arrows |
| Boost | hold a direction key |
| Drop a poop (match) | `E` for the first player, `Enter` for the second |
| Reactions (online game) | `1` `2` `3` `4` |
| Pause and resume | `Space`, `P`, `Esc` or the button on the panel |
| Menu | mouse, or arrows and `Enter` |
| Overall volume | `+` and `-`, mouse wheel |
| Music and sounds separately | sliders in the settings and on the pause screen |
| Mute and unmute | `M` or the button on the panel |
| Full screen | `F11` |

Both players' movement and poop keys can be changed in Settings → Controls.

### Running from source

```bash
pip install -r requirements.txt
```

```bash
python Snake.py
```

If you have the original `pygame` installed, remove it first with `pip uninstall pygame`. It does not work alongside `pygame-ce`.

### Project structure

```
Snake.py              starts the game
game/
  app.py              window, screen changes, main loop
  settings.py         player's settings
  constants.py        screen sizes and durations
  paths.py            where files are stored
  translations.py     texts in six languages
  about.py            version and author
  updates.py          in-game updates
  check.py            self-check of a packaged game
  core/               rules: field and snakes (arena.py), levels (journey.py), players and records (records.py)
  network/            home network (connection.py), server (relay.py), match (session.py, play.py)
  graphics/           drawing (art.py), styles (styles.py), backgrounds (pictures.py)
  ui/                 buttons, screens and their drawing, mouse and keyboard
server/               server for internet games
assets/               sounds and pictures
docs/                 screenshots for this README
packaging/            builds for Windows, Mac and Linux
```

To release a new version, set it in `VERSION` in `game/about.py`, commit, and push a tag with the same number, such as `v1.2.2`, to GitHub. The game is then built, checked and published on the releases page automatically.

```bash
git tag v1.2.2
```

```bash
git push origin v1.2.2
```

To extend the game:

- a language: add it to `LANGUAGES` and `TEXTS` in `translations.py`;
- a style: add a class to `ARTS` in `graphics/styles.py`;
- a background: add a function to `PAINTERS` in `graphics/pictures.py`;
- a snake: add its colours to `SNAKES` in `graphics/art.py`;
- a Journey world: add five levels to the end of `WORLDS` in `core/journey.py`.

New styles, backgrounds and snakes also need a name in `translations.py`.

### Author

[OlegEgoism](https://github.com/OlegEgoism) · project page: <https://github.com/OlegEgoism/Snake>

The game version is shown at the bottom of the main menu.

---

## Русский

Игра «Змейка» на Python и pygame-ce для одного или двоих, за одним компьютером или по сети: четыре стиля, шесть фонов, шесть змеек, таблица рекордов и шесть языков.

### Установка

Готовая игра лежит на [странице загрузки](https://github.com/OlegEgoism/Snake/releases/latest), Python для неё не нужен.

- **Windows 10 и 11:** скачайте файл `…-windows-setup.exe` и запустите. У игры нет платной подписи, поэтому Windows может показать предупреждение: нажмите «Подробнее» → «Выполнить в любом случае».
- **Mac с процессором Apple или Intel:** скачайте файл `…-mac.dmg`, откройте его и перетащите игру в «Программы». У игры нет платной подписи Apple, поэтому macOS не даст запустить её с первого раза: откройте «Системные настройки» → «Конфиденциальность и безопасность» и нажмите «Всё равно открыть».
- **Ubuntu, Debian, Mint:** скачайте файл `….deb` и откройте его или установите командой `sudo apt install ./имя-файла.deb`.
- **Другой Linux:** распакуйте `….tar.gz` и запустите `zmeika` из папки.

Начиная с версии 1.2.1 игра сама сообщает об обновлениях: когда выходит новая версия, в главном меню появляется кнопка «Обновить до …». При запуске игра только узнаёт на GitHub номер последней версии, а скачивает и ставит её лишь после нажатия. Скачанный файл она сверяет с контрольной суммой со страницы загрузки. На Mac новую версию нужно самому перетащить в «Программы». Можно и вручную установить новую версию поверх старой. Рекорды и настройки сохранятся: они лежат в папке пользователя, `%APPDATA%\zmeika` в Windows, `~/Library/Application Support/zmeika` на Mac и `~/.local/share/zmeika` в Linux. При удалении игры они тоже остаются.

### Возможности

- **Игра вдвоём** на одном компьютере. Правила ниже.
- **Игра по сети** с ключом подключения.
- **Оформление** (Настройки → Оформление). Любые сочетания, результат сразу виден в примере:
  - стиль: вышивка, бумага, неон, пиксели;
  - фон поля: без картинки, стадион, луг, море, пустыня, космос;
  - змейка: коралловая, питон, кобра, карамель, скелет, радуга.
- **Путешествие**: 60 уровней в двенадцати мирах, со стенами, шлюзами, которые открываются и закрываются, движущимися препятствиями, грязью и темнотой. Соберите нужное число яблок; за скорость дают до трёх звёзд. Уровень открывается после предыдущего, звёзды у каждого игрока свои, в Топ-10 уровни не входят.
- **Бонусы**: банан, мина, лимон и золотое яблоко, а в матчах ещё какашки и кража хвоста. Каждый можно выключить.
- **Инструкция с картинками**: «Как играть» в главном меню, шесть страниц.
- **Скорость** (Настройки → Скорость): пять уровней, от 1 до 5. От яблок змейка разгоняется плавно, не больше чем в 1,6 раза. По сети действует выбор того, кто создал игру.
- **Громкость** музыки и звуков настраивается отдельно. Удар о стену, касание хвоста, яблоки и бонусы звучат по-разному.
- **Игроки** (Настройки → Игрок). Можно создать до восьми игроков, выбрать, кто играет, и изменить имя.
- **Рекорды** (кнопка в главном меню). Топ-10 всех игроков или одного, с датой и временем. Свои рекорды можно подписать: сразу после игры или в таблице.
- **Ускорение**. Держите клавишу направления: змейка ускорится через четверть секунды. Если нажать дважды, ускорится сразу.
- **Языки**: русский, английский, испанский, немецкий, французский и португальский. При первом запуске игра берёт язык системы.
- Окно любого размера и полный экран. Картинка рисуется под размер окна и остаётся чёткой.
- Пауза включается сама, если переключиться на другое окно. После паузы идёт отсчёт 3-2-1.

### Бонусы

Появляются на поле раз в несколько секунд, кроме яблок.

| Бонус | Что делает | Сколько лежит |
| --- | --- | --- |
| Банан | +3 яблока: и очки, и длина | 3 секунды |
| Мина | укорачивает змейку на 3 клетки, очки остаются | 10 секунд |
| Лимон | замедляет змейку на 5 секунд | 8 секунд |
| Золотое яблоко | +5 яблок, но убегает: догоняйте с ускорением. Появляется примерно раз в минуту | 14 секунд |

Перед исчезновением бонус мигает. Включить и выключить их можно в Настройки → Бонусы, изменения действуют со следующей игры. На уровнях путешествия бонусы свои. По сети действует выбор того, кто создал игру.

### Игра вдвоём

- Побеждает змейка, которая собрала больше яблок.
- Матч идёт на время (1, 2, 3 или 5 минут) или до 10, 15, 25 или 50 яблок: побеждает тот, кто наберёт их первым. Условия задаются в Настройки → Игра вдвоём или перед матчем.
- Врезался в себя или в стену — сразу проиграл, какой бы ни был счёт. Поэтому матч до 15 яблок можно выиграть и с пятью.
- Друг через друга змейки проходят свободно.
- При равном счёте — ничья.
- **Какашки.** За каждые 5 съеденных яблок змейка получает одну какашку. Её можно отложить позади хвоста: `E` у первого игрока, `Enter` у второго. Соперник, который на неё наползёт, теряет 5 очков. Своя безвредна: под ней виден цвет вашей змейки. Запас показан под счётом.
- **Кража хвоста.** Коснитесь головой самого кончика чужого хвоста и заберёте яблоко: вам +1, сопернику −1 очко и −1 клетка длины. После кражи хвост 1,5 секунды защищён. У змейки без очков или длиной в одну клетку красть нечего.
- Игра помнит счёт побед каждой пары игроков. В Топ-10 матчи не входят.

### Игра по сети

1. Первый игрок открывает «Игра по сети», выбирает «Дома» или «Через интернет», условия матча и нажимает «Создать игру». Появится ключ, например `K7PX-3MQA-9TRB`.
2. Он отправляет ключ сопернику. Есть кнопка «Скопировать ключ».
3. Соперник нажимает «Подключиться» и вводит или вставляет ключ (`Ctrl+V`).
4. Оба нажимают «Готов».

Правила те же, что и вдвоём за одним компьютером. Кроме того:

- у каждого одна пауза на матч, до 30 секунд;
- если пропала связь, матч ждёт 15 секунд; потом победа засчитывается тому, кто создал игру, а у гостя матч прерывается;
- кто вышел во время матча, тот проиграл;
- спорное яблоко достаётся тому, кто дополз раньше, а не тому, чьё сообщение пришло первым;
- клавиши `1`–`4` показывают сопернику реакцию: смех, удивление, слёзы или сердце;
- какашку можно отложить клавишей любого из двух игроков, по умолчанию `E` и `Enter`;
- кражу хвоста решает то, что видел на своём экране вор;
- золотое яблоко не убегает, а бежит своим путём, одинаковым у обоих, поэтому задержка связи никому не помогает;
- счёт побед ведётся, пока оба не вышли из игры, и в рекорды не попадает.

**Дома.** Если компьютеры в одной домашней сети, настраивать ничего не нужно. Ключ из 12 знаков. Если брандмауэр спросит разрешение, разрешите игре доступ к сети: она использует порты TCP 47600–47615.

**Через интернет.** Нужен сервер, который передаёт сообщения между игроками. Он уже работает, и его адрес вписан в игру. Свой можно бесплатно запустить на PythonAnywhere: [инструкция](server/README.md). Ключ из 8 знаков. Свою змейку каждый компьютер ведёт сам, поэтому задержка связи не мешает управлять. Змейка соперника видна с небольшим опозданием, поэтому иногда уже засчитанное яблоко переходит тому, кто на самом деле дополз первым.

Версии игры у обоих должны совпадать. Через интернет данные идут по HTTPS, в домашней сети — без шифрования.

### Управление

| Действие | Клавиши |
| --- | --- |
| Движение, один игрок | `W` `A` `S` `D` или стрелки; русская раскладка не мешает |
| Движение, двое | первый игрок — `W` `A` `S` `D`, второй — стрелки |
| Ускорение | держать клавишу направления |
| Отложить какашку (матч) | `E` — первый игрок, `Enter` — второй |
| Реакции (игра по сети) | `1` `2` `3` `4` |
| Пауза и продолжение | `Пробел`, `P`, `Esc` или кнопка на панели |
| Меню | мышь или стрелки и `Enter` |
| Громкость всего сразу | `+` и `-`, колёсико мыши |
| Отдельно музыка и звуки | ползунки в настройках и на паузе |
| Выключить и включить звук | `M` или кнопка на панели |
| Полный экран | `F11` |

Клавиши движения и какашки обоих игроков можно переназначить: Настройки → Управление.

### Запуск из исходного кода

```bash
pip install -r requirements.txt
```

```bash
python Snake.py
```

Если раньше стоял обычный `pygame`, сначала удалите его: `pip uninstall pygame`. Вместе с `pygame-ce` он работать не будет.

### Устройство проекта

```
Snake.py              запуск игры
game/
  app.py              окно, переходы между экранами, главный цикл
  settings.py         настройки игрока
  constants.py        размеры экрана и длительности
  paths.py            где лежат файлы
  translations.py     тексты на шести языках
  about.py            версия и автор
  updates.py          обновление игры
  check.py            самопроверка собранной игры
  core/               правила: поле и змейки (arena.py), уровни (journey.py), игроки и рекорды (records.py)
  network/            домашняя сеть (connection.py), сервер (relay.py), матч (session.py, play.py)
  graphics/           рисование (art.py), стили (styles.py), картинки поля (pictures.py)
  ui/                 кнопки, состав экранов, их рисование, мышь и клавиатура
server/               сервер для игры через интернет
assets/               звуки и картинки
docs/                 скриншоты для README
packaging/            сборка для Windows, Mac и Linux
```

Чтобы выпустить новую версию, укажите её в `VERSION` в файле `game/about.py`, сделайте коммит и отправьте на GitHub метку с тем же номером, например `v1.2.2`: игра соберётся, проверится и появится на странице загрузки сама.

```bash
git tag v1.2.2
```

```bash
git push origin v1.2.2
```

Как дополнить игру:

- язык — допишите его в `LANGUAGES` и `TEXTS` в `translations.py`;
- стиль — добавьте класс в `ARTS` в `graphics/styles.py`;
- картинку поля — добавьте функцию в `PAINTERS` в `graphics/pictures.py`;
- змейку — добавьте раскраску в `SNAKES` в `graphics/art.py`;
- мир путешествия — допишите пять уровней в конец `WORLDS` в `core/journey.py`.

Для новых стилей, картинок и змеек нужно ещё название в `translations.py`.

### Автор

[OlegEgoism](https://github.com/OlegEgoism) · страница проекта: <https://github.com/OlegEgoism/Snake>

Версия игры написана внизу главного меню.
