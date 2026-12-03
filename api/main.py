import logging
import os
from contextlib import asynccontextmanager
from uuid import uuid4

import grpc
from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from api.routers import auth, categories, dashboard, deals, notifications, requests, settings, users
from api.web import assignment as web_assignment
from api.web import auth as web_auth
from api.web import dashboard as web_dashboard
from api.web import deals as web_deals
from api.web import home as web_home
from api.web import notifications as web_notifications
from api.web import requests as web_requests
from api.web.render import error_page, is_page
from db.database import SessionLocal
from events.hooks import publish_after_commit, request_scope
from events.publisher import EventPublisher
from load_service.client import LoadClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

GRPC_ERRORS = {
    grpc.StatusCode.UNAVAILABLE: (503, "Сервис загрузки недоступен"),
    grpc.StatusCode.DEADLINE_EXCEEDED: (504, "Сервис загрузки не ответил вовремя"),
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """На воркер — один клиент сервиса загрузки и один публикатор событий, оба закрываются при остановке."""
    app.state.load_client = LoadClient.from_env()
    publisher = EventPublisher.from_env().start()
    stop_events = publish_after_commit(SessionLocal, publisher)
    try:
        yield
    finally:
        stop_events()
        publisher.close()
        app.state.load_client.close()


app = FastAPI(title="ТехОчередь", root_path=os.getenv("ROOT_PATH", ""), lifespan=lifespan)

for router in [auth.router, users.router, categories.router, deals.router, requests.router,
               dashboard.router, settings.router, notifications.router]:
    app.include_router(router)

# Веб-интерфейс (ЛР6): страницы вызывают те же функции, что и REST-ручки выше.
for router in [web_auth.router, web_home.router, web_requests.router, web_deals.router,
               web_assignment.router, web_dashboard.router, web_notifications.router]:
    app.include_router(router)


@app.middleware("http")
async def add_trace_id(request: Request, call_next):
    request.state.trace_id = uuid4().hex
    with request_scope(request.state.trace_id):
        response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.trace_id
    return response


def error_response(request: Request, status_code, detail):
    """Одна ошибка — два представления: страница для веб-интерфейса, JSON для REST."""
    if is_page(request):
        return error_page(request, status_code, detail)
    return JSONResponse(status_code=status_code, content={"detail": detail})


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    if is_page(request):
        return error_page(request, exc.status_code, exc.detail)
    return await http_exception_handler(request, exc)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    if is_page(request):
        return error_page(request, 422, "Неверный адрес или параметры запроса")
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(ValueError)
def value_error_handler(request: Request, exc: ValueError):
    return error_response(request, 400, str(exc))


@app.exception_handler(IntegrityError)
def integrity_error_handler(request: Request, exc: IntegrityError):
    return error_response(request, 409, "Нарушено ограничение БД: " + str(exc.orig).split("\n")[0])


@app.exception_handler(grpc.RpcError)
def grpc_error_handler(request: Request, exc: grpc.RpcError):
    status_code, detail = GRPC_ERRORS.get(exc.code(), (502, "Ошибка сервиса загрузки"))
    return error_response(request, status_code, detail)


@app.get("/ping")
def ping():
    return {"status": "ok"}
