# Проверка nginx командами curl

[К отчёту](README.md) · [Журнал запросов](results/access.txt) · [Журнал лимита](results/limit.txt) · [Автоматическая проверка](check.py)

Команды выполнены в Windows PowerShell из каталога `lab1`. Приведены значимые строки ответов. Ключ `-k` использован только для локального стенда с самоподписанным сертификатом. Скрипт `check.py` вместо этого проверяет сертификат с помощью `local/gamelog.crt`.

## Перенаправление

```powershell
curl.exe -I http://gamelog.localhost
```

```text
HTTP/1.1 301 Moved Permanently
Server: nginx
Location: https://gamelog.localhost/
```

## Балансировка

```powershell
1..6 | ForEach-Object {
    curl.exe -ksS -i https://gamelog.localhost/api/health | Select-String "HTTP/|x-backend"
}
```

```text
HTTP/1.1 200 OK
x-backend: gamelog-8002
HTTP/1.1 200 OK
x-backend: gamelog-8002
HTTP/1.1 200 OK
x-backend: gamelog-8001
HTTP/1.1 200 OK
x-backend: gamelog-8002
HTTP/1.1 200 OK
x-backend: gamelog-8001
HTTP/1.1 200 OK
x-backend: gamelog-8002
```

## Остановка первого экземпляра

После `Ctrl+C` в окне Uvicorn на порту `8001` второй процесс продолжал работу.

```powershell
curl.exe -i http://127.0.0.1:8001/api/health
1..6 | ForEach-Object {
    curl.exe -ksS -i https://gamelog.localhost/api/health | Select-String "HTTP/|x-backend"
}
Get-Content .\logs\access.log -Tail 6
```

```text
curl: (7) Failed to connect to 127.0.0.1 port 8001 after 0 ms: Could not connect to server
HTTP/1.1 200 OK
x-backend: gamelog-8002
HTTP/1.1 200 OK
x-backend: gamelog-8002
HTTP/1.1 200 OK
x-backend: gamelog-8002
HTTP/1.1 200 OK
x-backend: gamelog-8002
HTTP/1.1 200 OK
x-backend: gamelog-8002
HTTP/1.1 200 OK
x-backend: gamelog-8002
```

Первая строка [журнала переключения](screenshots/retry.webp):

```text
gamelog.localhost "GET /api/health HTTP/1.1" 200 upstream=127.0.0.1:8001, 127.0.0.1:8002 result=502, 200
```

Перед следующими проверками первый экземпляр запущен снова.

## Авторизация

```powershell
curl.exe -ki https://gamelog.localhost/admin
curl.exe -kI -u admin https://gamelog.localhost/admin
```

Первый запрос без пароля и второй с паролем, введённым по приглашению curl:

```text
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="GameLog"

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
```

## Каталог справки и страница ошибки

```powershell
curl.exe -ki https://gamelog.localhost/docs/
curl.exe -ki https://gamelog.localhost/nonexistent
```

```text
HTTP/1.1 200 OK
<h1>Как вести библиотеку</h1>

HTTP/1.1 404 Not Found
<h1>404. Страница не найдена</h1>
```

## Виртуальные хосты

```powershell
curl.exe -ks -i https://gamelog.localhost/ | Select-String "HTTP/|<title>|<h1>"
curl.exe -ks -i https://info.localhost/ | Select-String "HTTP/|<title>|<h1>"
curl.exe -kI https://info.localhost/api/health
curl.exe -kI https://gamelog.localhost/ -H "Host: unknown.localhost"
```

```text
HTTP/1.1 200 OK
<title>GameLog — Моя библиотека</title>
<h1>Моя библиотека</h1>

HTTP/1.1 200 OK
<title>Инфо · Второй сайт</title>
<h1>Информационный сайт</h1>

HTTP/1.1 404 Not Found

HTTP/1.1 404 Not Found
```

## Статические файлы

```powershell
curl.exe -kI https://gamelog.localhost/style.css
curl.exe -kI https://gamelog.localhost/script.js
Get-Content .\logs\access.log -Tail 3
```

```text
HTTP/1.1 200 OK
Content-Type: text/css

HTTP/1.1 200 OK
Content-Type: application/javascript; charset=utf-8

info.localhost "GET / HTTP/1.1" 200 upstream=- result=-
gamelog.localhost "HEAD /style.css HTTP/1.1" 200 upstream=- result=-
gamelog.localhost "HEAD /script.js HTTP/1.1" 200 upstream=- result=-
```

## Ограничение запросов

```powershell
curl.exe -ksS -o NUL -w "%{http_code}\n" "https://gamelog.localhost/api/health?check=[1-20]" | Group-Object
Get-Content .\logs\error.log -Tail 5
```

| Код ответа | Число запросов |
| --- | ---: |
| 200 | 11 |
| 429 | 9 |
| Всего | 20 |

[Вывод PowerShell](screenshots/limit.webp) и [сообщения nginx](screenshots/limit-log.png) подтверждают ограничение. Для запросов с 12-го по 20-й в [журнале](results/access.txt) указано `upstream=-`.

## Повторная проверка скриптом

[Вывод двух запусков](results/check.txt) получен на отдельном локальном стенде с копией конфигурации и отдельной тестовой PostgreSQL. Чтобы не занимать порты основной установки, для повтора в копии заменены только номера портов. HTTP и HTTPS работали на 18080 и 18443, а экземпляры FastAPI — на 18001 и 18002. В репозитории используются стандартные для этой работы порты 80, 443, 8001 и 8002.

При параллельной отправке 20 запросов скриптом получено 10 ответов `200` и 10 ответов `429`. В ручной проверке curl запросы отправлялись последовательно. В обоих случаях nginx пропустил часть запросов и ограничил остальные.
