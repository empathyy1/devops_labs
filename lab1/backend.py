"""Run the GameLog backend with a per-instance response header."""

from fastapi import Request

from lab0.backend.main import app


@app.middleware("http")
async def identify_backend(request: Request, call_next):
    response = await call_next(request)
    # Use the local listening port, independent of the Host sent by nginx.
    if request.url.path.startswith("/api/"):
        port = request.scope["server"][1]
        response.headers["X-Backend"] = f"gamelog-{port}"
    return response
