"""Общее для HTML-страниц: шаблоны Jinja2, ответы-страницы, перенаправления и страница ошибки."""
import os
from datetime import datetime
from http import HTTPStatus
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from api.security import COOKIE_NAME

PREFIX = "/ui"
WEB_DIR = Path(__file__).parent
TIMEZONE = ZoneInfo(os.getenv("TIMEZONE", "Europe/Samara"))

ROLE_NAMES = {"manager": "менеджер", "specialist": "специалист", "head": "руководитель"}
ERROR_TITLES = {
    400: "Действие невозможно", 403: "Нет доступа", 404: "Не найдено", 409: "Конфликт данных",
    422: "Неверные данные", 502: "Ошибка сервиса", 503: "Сервис недоступен", 504: "Сервис не ответил",
}


def local_time(value: datetime | None):
    return value.astimezone(TIMEZONE).strftime("%d.%m.%Y %H:%M") if value else "—"


templates = Jinja2Templates(directory=WEB_DIR / "templates")
templates.env.filters["dt"] = local_time
templates.env.globals["ROLE_NAMES"] = ROLE_NAMES


def is_page(request: Request):
    """Запрос к веб-интерфейсу, а не к REST: на него отвечаем HTML."""
    return request.scope["path"].startswith(PREFIX)


def render(request: Request, name, status_code=200, **context):
    return templates.TemplateResponse(request, name, context, status_code=status_code)


def redirect(path):
    """Ответ на успешную отправку формы: 303, браузер перейдёт по адресу методом GET."""
    return RedirectResponse(path, status_code=303)


def login_redirect(request: Request):
    """Без входа или с истёкшим токеном — на форму входа, после неё обратно на ту же страницу."""
    target = request.scope["path"] + (f"?{request.url.query}" if request.url.query else "")
    response = redirect(f"{PREFIX}/login?next={quote(target)}")
    response.delete_cookie(COOKIE_NAME, path=PREFIX)
    return response


def safe_next(path):
    """Куда вернуть после входа: только страницы веб-интерфейса, чтобы ссылка не увела на чужой сайт."""
    return path if path and path.startswith(f"{PREFIX}/") else f"{PREFIX}/"


def error_page(request: Request, status_code, detail):
    """Ошибка на странице: тот же код ответа, что у REST, и понятный текст."""
    if status_code == 401:
        return login_redirect(request)
    phrase = HTTPStatus(status_code).phrase if status_code in HTTPStatus._value2member_map_ else ""
    return render(request, "error.html", status_code, status=status_code,
                  title=ERROR_TITLES.get(status_code, "Ошибка"), detail="" if detail == phrase else detail)
