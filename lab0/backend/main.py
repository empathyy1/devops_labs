import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import FastAPI, HTTPException, Path as PathParam, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .database import connect, init_db
from .models import Game, GameInput

logger = logging.getLogger("uvicorn.error")
GameId = Annotated[int, PathParam(gt=0, le=2147483647)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
    except psycopg.Error as error:
        # Даже при сбое базы доступны интерфейс и диагностика через /api/health.
        logger.error("Не удалось подготовить базу GameLog: %s", error)
    yield


app = FastAPI(title="GameLog", lifespan=lifespan)


@app.exception_handler(psycopg.Error)
async def database_error(request: Request, error: psycopg.Error):
    logger.error("Ошибка PostgreSQL: %s", error)
    if isinstance(error, psycopg.errors.UndefinedTable):
        message = "Таблица игр не создана. Проверьте настройки базы и перезапустите сервер."
    else:
        message = "База данных недоступна. Проверьте подключение к PostgreSQL."
    return JSONResponse(status_code=503, content={"detail": message})


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    problem = error.errors()[0]
    messages = {
        "id": "Укажите корректный идентификатор игры.",
        "title": "Название должно содержать от 1 до 150 символов в одну строку.",
        "status": "Выберите один из четырёх статусов игры.",
        "rating": "Оценка должна быть целым числом от 1 до 10 или null.",
    }
    message = messages.get(problem["loc"][-1], "Проверьте поля и формат JSON.")
    return JSONResponse(status_code=422, content={"detail": message})


@app.get("/api/health")
def health():
    with connect() as db:
        db.execute("SELECT 1 FROM games LIMIT 1")
    return {"status": "ok"}


@app.get("/api/games", response_model=list[Game])
def list_games():
    with connect() as db:
        return db.execute(
            "SELECT id, title, status, rating FROM games ORDER BY id DESC"
        ).fetchall()


@app.post("/api/games", response_model=Game, status_code=201)
def create_game(game: GameInput):
    with connect() as db:
        return db.execute(
            """
            INSERT INTO games (title, status, rating)
            VALUES (%s, %s, %s)
            RETURNING id, title, status, rating
            """,
            (game.title, game.status, game.rating),
        ).fetchone()


@app.put("/api/games/{id}", response_model=Game)
def update_game(id: GameId, game: GameInput):
    with connect() as db:
        updated = db.execute(
            """
            UPDATE games SET title = %s, status = %s, rating = %s
            WHERE id = %s
            RETURNING id, title, status, rating
            """,
            (game.title, game.status, game.rating, id),
        ).fetchone()
        if updated is None:
            raise HTTPException(status_code=404, detail="Игра не найдена.")
        return updated


@app.delete("/api/games/{id}", status_code=204)
def delete_game(id: GameId):
    with connect() as db:
        result = db.execute("DELETE FROM games WHERE id = %s", (id,))
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Игра не найдена.")
    return Response(status_code=204)


# Для локального запуска один процесс обслуживает и API, и отдельную папку статики.
frontend = Path(__file__).resolve().parents[1] / "frontend"
app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
