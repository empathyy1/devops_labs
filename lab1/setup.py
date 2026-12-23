"""Prepare local nginx files. Run once with Python 3.11+ from Windows."""
from getpass import getpass
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
LOCAL = HERE / "local"


def find_openssl():
    git = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git"
    for folder in ("ucrt64", "mingw64", "usr"):
        path = git / folder / "bin/openssl.exe"
        if path.is_file():
            return str(path)
    return shutil.which("openssl") or "openssl"


def prepare():
    for path in (LOCAL, HERE / "logs", HERE / "temp"):
        path.mkdir(exist_ok=True)
    openssl = find_openssl()
    key, cert = LOCAL / "gamelog.key", LOCAL / "gamelog.crt"
    if key.exists() != cert.exists():
        raise SystemExit("Неполная пара ключа и сертификата. Проверьте lab1/local.")
    if not cert.exists():
        subprocess.run([
            openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256",
            "-days", "90", "-subj", "/CN=gamelog.localhost",
            "-addext", "subjectAltName=DNS:gamelog.localhost,DNS:info.localhost",
            "-keyout", str(key), "-out", str(cert),
        ], check=True)
    auth = LOCAL / ".htpasswd"
    if not auth.exists():
        password = getpass("Новый пароль admin для /admin (12+ символов, латиница, цифры или знаки): ")
        if not (12 <= len(password) <= 64 and password.isascii() and password.isprintable()):
            raise SystemExit("Используйте 12–64 печатных ASCII-символа.")
        if password != getpass("Повторите пароль: "):
            raise SystemExit("Пароли не совпали. Повторите запуск.")
        # Local lab only. Pass the password via stdin, never in the command line.
        result = subprocess.run([openssl, "passwd", "-apr1", "-stdin"],
                                input=(password + "\n").encode("ascii"),
                                stdout=subprocess.PIPE, check=True)
        if not result.stdout.startswith(b"$apr1$"):
            raise SystemExit("Ошибка создания .htpasswd")
        auth.write_bytes(b"admin:" + result.stdout.strip() + b"\n")
    print("Готово. Сертификат и .htpasswd находятся в lab1/local.")


if __name__ == "__main__":
    prepare()
