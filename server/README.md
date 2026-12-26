# Snake server · Сервер «Змейки»

**[English](#english) · [Русский](#русский)**

## English

The server is a single file, [snake_server.py](snake_server.py). It passes messages between two players and stores nothing on disk. The free plan of [PythonAnywhere](https://eu.pythonanywhere.com) is enough.

The game already has a working server built in, `olegegoism.pythonanywhere.com`. You need these instructions only to update it or to run your own.

### Installing on PythonAnywhere

1. Sign up at <https://eu.pythonanywhere.com> for the free **Beginner** plan. If the players are in Europe, this site responds faster than <https://www.pythonanywhere.com>. Your user name becomes part of the server address.
2. Open the **Web** tab and click **Add a new web app**.
3. Choose **Manual configuration**, not Flask or Django, and the newest Python version.
4. On the app page, find the **WSGI configuration file** link in the **Code** section and open it.
5. Delete everything in that file and paste the whole of `snake_server.py`. Save it.
6. Go back to the **Web** tab and click the green **Reload** button.
7. Open `https://NAME.eu.pythonanywhere.com` in a browser. You should see `{"snake": "Сервер «Змейки» работает", "v": 2}`, which means “The Snake server is running”.

### Setting up the game

“Online game” → “Internet” → the button with the server address → `NAME.eu.pythonanywhere.com`. Both players need the address.

To save everyone from typing it, put the address into `DEFAULT_SERVER` in `game/settings.py` and share the game with it already set.

### Good to know

- A free app has to be extended once a month with a button on the **Web** tab. If you forget, it stops but is not deleted.
- Rooms are kept in memory. **Reload** interrupts matches in progress.
- The server must run in a single process. The free plan works that way; on a paid plan keep one web worker.
- If a game update changes the server protocol version, replace the file on the server too. Otherwise the game says that the versions differ.

### Testing on your own computer

```bash
python server/snake_server.py
```

In the game, enter the address `http://127.0.0.1:47650`.

---

## Русский

Сервер — один файл, [snake_server.py](snake_server.py). Он передаёт сообщения между двумя игроками и ничего не хранит на диске. Подходит бесплатный тариф [PythonAnywhere](https://eu.pythonanywhere.com).

В игру уже вписан рабочий сервер `olegegoism.pythonanywhere.com`. Инструкция нужна, чтобы обновить его или поднять свой.

### Установка на PythonAnywhere

1. Зарегистрируйтесь на <https://eu.pythonanywhere.com>, тариф **Beginner** (бесплатный). Европейский сайт отвечает быстрее, чем <https://www.pythonanywhere.com>, если игроки в Европе. Имя пользователя станет частью адреса сервера.
2. Откройте вкладку **Web** и нажмите **Add a new web app**.
3. Выберите **Manual configuration**, а не Flask или Django, и самую новую версию Python.
4. На странице приложения найдите в разделе **Code** ссылку **WSGI configuration file** и откройте её.
5. Удалите всё содержимое этого файла и вставьте целиком содержимое `snake_server.py`. Сохраните.
6. Вернитесь на вкладку **Web** и нажмите зелёную кнопку **Reload**.
7. Откройте в браузере `https://ИМЯ.eu.pythonanywhere.com`. Должно появиться: `{"snake": "Сервер «Змейки» работает", "v": 2}`.

### Настройка игры

«Игра по сети» → «Через интернет» → кнопка с адресом сервера → `ИМЯ.eu.pythonanywhere.com`. Адрес нужен обоим игрокам.

Чтобы никто не вводил адрес вручную, впишите его в `DEFAULT_SERVER` в файле `game/settings.py` и раздайте игру уже с ним.

### Что важно знать

- Бесплатное приложение нужно продлевать раз в месяц кнопкой на вкладке **Web**. Если забыть, оно остановится, но не удалится.
- Комнаты живут в памяти. После **Reload** идущие матчи прервутся.
- Сервер должен работать в одном процессе. На бесплатном тарифе так и есть, на платном оставьте один web worker.
- После обновления игры, где изменилась версия связи, замените и файл на сервере. Иначе игра скажет, что версии разные.

### Проверка у себя

```bash
python server/snake_server.py
```

В игре укажите адрес `http://127.0.0.1:47650`.
