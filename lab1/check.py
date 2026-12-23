"""Проверка локального nginx. Запуск из lab1: python check.py [--failover]."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path
import socket
import ssl
import time

BASE = Path(__file__).resolve().parent
SITE = "gamelog.localhost"
INFO = "info.localhost"
TLS = ssl.create_default_context(cafile=str(BASE / "local/gamelog.crt"))


def get(path, site=SITE, *, https=True, host=None):
    """Соединяемся только с локальным nginx, имя сайта передаём в SNI и Host."""
    conn = HTTPConnection("127.0.0.1", 443 if https else 80, timeout=12)
    try:
        conn.connect()
        if https:
            conn.sock = TLS.wrap_socket(conn.sock, server_hostname=site)
        conn.request("GET", path, headers={"Host": host or site})
        response = conn.getresponse()
        return response.status, response.headers, response.read()
    finally:
        conn.close()


def check(label, condition):
    print("OK  " if condition else "FAIL", label)
    if not condition:
        raise SystemExit(1)


def files_and_hosts():
    code, h, _ = get("/", https=False)
    check("HTTP -> HTTPS 301", code == 301 and h.get("Location") == f"https://{SITE}/")
    for path, file, status, mime in [
        ("/", "../lab0/frontend/index.html", 200, "text/html"),
        ("/style.css", "../lab0/frontend/style.css", 200, "text/css"),
        ("/script.js", "../lab0/frontend/script.js", 200, "application/javascript"),
        ("/docs/", "docs/index.html", 200, "text/html"),
        ("/nonexistent", "pages/404.html", 404, "text/html"),
    ]:
        code, h, data = get(path)
        check(f"{path} {code} {h.get_content_type()}",
              code == status and h.get_content_type() == mime and data == (BASE / file).read_bytes())
    code, h, _ = get("/admin")
    check("/admin 401 Basic", code == 401 and h.get("WWW-Authenticate", "").startswith("Basic "))
    code, _, data = get("/", INFO)
    check("info.localhost 200", code == 200 and data == (BASE / "second/index.html").read_bytes())
    check("info.localhost/api/health 404", get("/api/health", INFO)[0] == 404)
    check("unknown.localhost 404", get("/", host="unknown.localhost")[0] == 404)


def api(failover):
    if failover:
        try:
            with socket.create_connection(("127.0.0.1", 8001), timeout=3):
                raise SystemExit("Остановите Uvicorn на порту 8001 и повторите проверку.")
        except ConnectionRefusedError:
            print("OK   8001 offline")
    time.sleep(2)
    seen = set()
    for _ in range(6):
        code, h, _ = get("/api/health")
        server = h.get("X-Backend")
        check(f"/api/health {code} {server}", code == 200 and bool(server))
        seen.add(server)
    expected = {"gamelog-8002"} if failover else {"gamelog-8001", "gamelog-8002"}
    check("failover" if failover else "load balancing", seen == expected)


def rate_limit():
    time.sleep(2)
    with ThreadPoolExecutor(max_workers=8) as pool:
        counts = Counter(pool.map(lambda i: get(f"/api/health?check={i}")[0], range(1, 21)))
    check(f"limit_req {dict(sorted(counts.items()))}", set(counts) == {200, 429})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--failover", action="store_true", help="Проверка при остановленном 8001")
    args = parser.parse_args()
    if not args.failover:
        files_and_hosts()
    api(args.failover)
    if not args.failover:
        rate_limit()
