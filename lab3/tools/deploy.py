"""Дождаться успешного запуска GameLog CI-CD и развернуть выпуск локально."""

import json
import os
import secrets
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[2]
REPO = "empathyy1/devops_labs"
WORKFLOW = ".github/workflows/gamelog.yml"
# У коммитов только с отчётом и скриншотами нет собственного образа.
INPUTS = [
    WORKFLOW, ".dockerignore", "lab0/frontend", "lab0/backend",
    "lab2/Dockerfile*", "lab2/docker-compose.yml", "lab2/nginx.conf",
    ":(glob)lab3/*.py", ":(glob)lab3/*.yml",
]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def revision():
    if git("status", "--porcelain", "--", *INPUTS):
        raise SystemExit("В исходниках или конфигурации есть локальные изменения.")
    return git("log", "-1", "--format=%H", "--", *INPUTS)


def wait_for_ci(sha):
    url = f"https://api.github.com/repos/{REPO}/actions/runs?event=push&head_sha={sha}"
    for _ in range(40):
        with urlopen(url, timeout=15) as response:
            runs = json.load(response)["workflow_runs"]
        matches = [r for r in runs if r["path"] == WORKFLOW and r["head_sha"] == sha
                   and r["head_branch"] in ("lab3", "main")]
        if matches:
            run = max(matches, key=lambda r: r["id"])
            print(run["html_url"], run["conclusion"] or run["status"], flush=True)
            if run["status"] == "completed":
                if run["conclusion"] != "success":
                    raise SystemExit("CI не прошёл. Деплой отменён.")
                return
        time.sleep(20)
    raise SystemExit("Успешный запуск не найден за время ожидания.")


def main():
    sha = revision()
    if not sha:
        raise SystemExit("Не найден коммит приложения.")
    print("Ожидание CI для", sha, flush=True)
    wait_for_ci(sha)
    if revision() != sha:
        raise SystemExit("За время ожидания изменился код. Повторите запуск.")

    password_file = ROOT / "lab3" / ".env"
    if not password_file.exists():
        with password_file.open("x", encoding="ascii") as file:
            print("GAMELOG_DB_PASSWORD=" + secrets.token_hex(24), file=file)
    env = os.environ.copy()
    env.pop("GAMELOG_DB_PASSWORD", None)
    env["GAMELOG_IMAGE"] = f"ghcr.io/{REPO}/gamelog:{sha}"
    print("Образ:", env["GAMELOG_IMAGE"], flush=True)
    compose = ["docker", "compose", "-p", "gamelog-lab3", "--env-file", "lab3/.env",
               "-f", "lab2/docker-compose.yml", "-f", "lab3/compose.yml"]
    for args in (["pull", "backend"], ["up", "-d", "--no-build", "--wait",
                                       "--wait-timeout", "120"], ["ps"]):
        subprocess.run(compose + args, cwd=ROOT, env=env, check=True)
    subprocess.run(["curl.exe" if os.name == "nt" else "curl", "-fsSi", "--max-time",
                    "10", "http://127.0.0.1:8083/api/health"], check=True)


if __name__ == "__main__":
    main()
