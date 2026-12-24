# Лабораторная работа № 2. GameLog в Docker

[Наивная сборка](./Dockerfile.bad) · [Оптимизированная сборка](./Dockerfile) · [Docker Compose](./docker-compose.yml) · [nginx](./nginx.conf) · [Скриншоты](./screenshots/)

GameLog из [работы № 0](../lab0/) запущен в трёх контейнерах. После изменения одной строки оптимизированный образ собрался за **1,24 с** и занял **241 МБ**. После пересоздания PostgreSQL все три игры сохранились. К базе удалось подключиться из API, а прямое подключение из контейнера nginx завершилось ошибкой.

| Сервис | Задача | Сеть | Порт контейнера |
| --- | --- | --- | --- |
| `frontend` | nginx отдаёт HTML, CSS и JavaScript, перенаправляет `/api/` в FastAPI | `web` | 80, опубликован на `127.0.0.1:8080` |
| `backend` | FastAPI обрабатывает запросы и работает с PostgreSQL | `web`, `storage` | 8000 |
| `db` | PostgreSQL 17 хранит игры в именованном томе `pgdata` | `storage` | 5432 |

## Запуск

Для запуска нужны Docker с Linux-контейнерами и команда `docker compose`. Проверено на Windows с Docker Desktop и WSL 2. Откройте PowerShell в корне репозитория.

```powershell
Set-Location .\lab2
if (-not (Test-Path .env)) {
    "GAMELOG_DB_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content .env -Encoding ASCII
}
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
```

Откройте [GameLog](http://127.0.0.1:8080). При первом запуске с новым томом [библиотека пуста](./screenshots/gamelog.webp). Данные локальной базы из работы № 0 хранятся отдельно. Пароль создаётся один раз в `lab2/.env`. Файл исключён из Git, его нужно сохранить для последующих запусков с тем же томом.

Compose ожидает готовности PostgreSQL по `pg_isready`, затем запускает API и проверяет его через `HEALTHCHECK`. После успешной проверки API запускается nginx. На [скриншоте сборки и запуска](./screenshots/compose-up.webp) видно создание тома, двух сетей и трёх контейнеров.

![Запущенные контейнеры, их статусы и порты](./screenshots/compose-ps.png)

Проверим пользователя процесса и доступность API через nginx. Все дальнейшие команды выполняются из каталога `lab2`.

```powershell
docker exec (docker compose ps -q backend) whoami
curl.exe -i http://127.0.0.1:8080/api/health
```

В контейнере API команда `whoami` вернула `gamelog`. Обработчик `/api/health` выполнил запрос к таблице игр и вернул [HTTP 200 с телом `{"status":"ok"}`](./screenshots/health.webp).

![Проверка пользователя в контейнере API](./screenshots/whoami.webp)

## Сравнение образов API

| Что сравниваем | [Dockerfile.bad](./Dockerfile.bad) | [Dockerfile](./Dockerfile) |
| --- | --- | --- |
| Базовый образ | Полный `python:3.13` занимает больше места, версия патча может меняться | Облегчённый `python:3.13.18-slim-bookworm` с фиксированной версией Python |
| Порядок слоёв | Исходники и список зависимостей копируются вместе. Правка кода сбрасывает кеш установки пакетов | Сначала копируется `requirements.txt`. Исходники добавляются в конце |
| Сборка и кеш pip | Единственный этап сохраняет кеш скачанных пакетов | Многоэтапная сборка. Этап `builder` создаёт окружение с `--no-cache-dir`, этап `runtime` получает готовое окружение и модули API |
| Права | Uvicorn работает от root | Директива `USER gamelog` переключает процесс на отдельного пользователя |
| Готовность | Проверки состояния нет | `HEALTHCHECK` каждые 5 секунд запрашивает `/api/health` |

[.dockerignore](../.dockerignore) ограничивает контекст сборки модулями Python и списком зависимостей. В обоих образах создаётся пустой каталог `/app/frontend`, который проверяет `StaticFiles` при импорте приложения из работы № 0. Сами файлы сайта подключены к nginx в режиме чтения.

### Измерение после изменения одной строки

[Скрипт измерения](./benchmark.py) использует стандартную библиотеку Python 3. Он собирает оба образа для прогрева кеша, меняет только заголовок FastAPI в одной строке временной копии `main.py` и повторяет обе сборки. Время выполнения каждого `docker build` измеряется через `time.perf_counter()`. Исходники проекта остаются без изменений.

```powershell
python .\benchmark.py
```

| Образ | Место на диске по DISK USAGE | Повторная сборка |
| --- | ---: | ---: |
| `gamelog-bench:bad` | 1,69 ГБ | 10,06 с |
| `gamelog-bench:good` | 241 МБ | 1,24 с |

![Вывод benchmark.py с временем и размером обоих образов](./screenshots/benchmark.webp)

В этом замере оптимизированный образ занял примерно в **7 раз меньше места**, а пересборка прошла в **8,1 раза быстрее**. Основная разница во времени связана с установкой пакетов. В наивном варианте она заняла 7,2 с. В оптимизированном варианте `requirements.txt` остался прежним, и Docker повторно использовал слой с установленными зависимостями.

<details>
<summary>Строки журнала повторных сборок с результатами установки зависимостей</summary>

Наивная сборка, начало и конец этапа установки

```text
#9 [5/5] RUN pip install -r backend/requirements.txt
#9 DONE 7.2s
```

Оптимизированная сборка

```text
#8 [builder 5/5] RUN /opt/venv/bin/pip install --no-cache-dir -r requirements.txt
#8 CACHED
```

</details>

## Сохранение данных при пересоздании PostgreSQL

Через [интерфейс GameLog](./screenshots/games-before.webp) добавлены три игры. Для повторения проверки сначала добавьте хотя бы одну игру. Команды ниже удаляют и заново создают только контейнер `db`. Именованный том остаётся на месте.

```powershell
docker compose ps -q db
curl.exe -s http://127.0.0.1:8080/api/games
docker volume ls

docker compose rm -s -f db
docker compose up -d --wait db

docker compose ps -q db
curl.exe -s http://127.0.0.1:8080/api/games
docker volume ls
```

![Удаление контейнера PostgreSQL и запуск нового](./screenshots/db-recreate.webp)

| Проверка | До удаления | После запуска |
| --- | --- | --- |
| Начало ID контейнера | [1d28faf6007a](./screenshots/db-before.webp) | [3cdf06878180](./screenshots/db-after.webp) |
| Именованный том | [gamelog-lab2_pgdata](./screenshots/volume.webp) | [gamelog-lab2_pgdata](./screenshots/volume-after.webp) |
| Ответ API | [3 игры с ID 3, 2, 1](./screenshots/api-before.png) | [3 игры с ID 3, 2, 1](./screenshots/api-after.webp) |

ID контейнера изменился. Новый контейнер подключил тот же том к `/var/lib/postgresql/data`. В ответах API совпали идентификаторы, названия игр, статусы и оценки.

## Сетевая изоляция

Контейнер nginx подключён только к сети `web`. PostgreSQL подключён только к внутренней сети `storage`. Доступ к обеим сетям есть у API. Чтобы проверить именно TCP-соединение, оба клиента обращались к одному IP-адресу PostgreSQL на порту 5432. Это исключает ошибку поиска имени `db` как причину неудачного подключения.

```powershell
$dbIP = docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' (docker compose ps -q db)
Write-Output $dbIP
docker compose exec -T backend python -c "import socket; socket.create_connection(('$dbIP', 5432), 3).close(); print('backend -> db OK')"
docker compose exec -T frontend wget -qO- http://backend:8000/api/health
docker compose exec -T frontend nc -w 3 $dbIP 5432
Write-Output "Exit code = $LASTEXITCODE"
```

Во время проверки адрес PostgreSQL был [172.19.0.2](./screenshots/db-ip.webp). При повторном запуске он может измениться.

| Откуда | Куда | Результат |
| --- | --- | --- |
| `backend` | `172.19.0.2:5432` | [TCP-соединение установлено](./screenshots/backend-db.webp) |
| `frontend` | `http://backend:8000/api/health` | [API вернул `{"status":"ok"}`](./screenshots/frontend-backend.webp) |
| `frontend` | `172.19.0.2:5432` | [Соединение не установлено, код выхода 1](./screenshots/frontend-db.webp) |

![Проверка прямого доступа из nginx к PostgreSQL](./screenshots/frontend-db.webp)

Таким образом, фронтенд получил ответ от API, а напрямую подключиться к PostgreSQL не смог. В момент проверки база принимала подключения от бэкенда.

## Остановка

```powershell
docker compose down
```

Команда сохраняет том с играми. Добавление флага `-v` удалит его.
