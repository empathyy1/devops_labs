"""Время пересборки после изменения одной строки во временной копии API."""

import shutil
import subprocess
import tempfile
import time
from pathlib import Path

LAB = Path(__file__).resolve().parent
ROOT = LAB.parent
IMAGES = {"bad": "Dockerfile.bad", "good": "Dockerfile"}


def build(context, variant):
    command = [
        "docker", "build", "--progress=plain",
        "-f", f"lab2/{IMAGES[variant]}",
        "-t", f"gamelog-bench:{variant}", ".",
    ]
    start = time.perf_counter()
    subprocess.run(command, cwd=context, check=True)
    return time.perf_counter() - start


def main():
    with tempfile.TemporaryDirectory() as tmp:
        context = Path(tmp)
        backend = context / "lab0" / "backend"
        backend.mkdir(parents=True)
        (context / "lab2").mkdir()
        shutil.copy2(ROOT / ".dockerignore", context)
        for name in IMAGES.values():
            shutil.copy2(LAB / name, context / "lab2")
        source = ROOT / "lab0" / "backend"
        for path in [*source.glob("*.py"), source / "requirements.txt"]:
            shutil.copy2(path, backend)

        print("Прогрев кеша для обоих образов", flush=True)
        for variant in IMAGES:
            build(context, variant)

        main_py = backend / "main.py"
        code = main_py.read_bytes()
        before = b'FastAPI(title="GameLog"'
        after = f'FastAPI(title="GameLog-{time.time_ns()}"'.encode()
        if code.count(before) != 1:
            raise RuntimeError("Строка с названием FastAPI изменилась")
        main_py.write_bytes(code.replace(before, after))

        print("Меняем только заголовок FastAPI в main.py", flush=True)
        elapsed = {variant: build(context, variant) for variant in IMAGES}
        print("Пересборка после правки одной строки")
        for variant, seconds in elapsed.items():
            print(f"{IMAGES[variant]:16} {seconds:.2f} с")
        subprocess.run(["docker", "image", "ls", "gamelog-bench"], check=True)


if __name__ == "__main__":
    main()
