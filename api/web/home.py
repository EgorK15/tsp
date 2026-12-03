"""Главная страница: у каждой роли своя очередь работы. И стили всех страниц."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from api.deps import get_current_user, get_db, get_settings
from api.routers import requests as requests_api
from api.web.render import PREFIX, WEB_DIR, render
from api.web.requests import reference_data

router = APIRouter(prefix=PREFIX, include_in_schema=False)


@router.get("/static/style.css")
def stylesheet():
    """Обычный маршрут, а не StaticFiles: смонтированное приложение Starlette ищет файл относительно
    root_path (/api), а страницы приходят мимо него — за Nginx стили отдавали бы 404."""
    return FileResponse(WEB_DIR / "static" / "style.css", media_type="text/css")


@router.get("/")
def home(request: Request, session=Depends(get_db), settings=Depends(get_settings), user=Depends(get_current_user)):
    if user.role == "specialist":
        title, items = "Мои заявки", requests_api.my_requests(session, settings, user)
    elif user.role == "head":
        title, items = "Новые заявки — ждут назначения", requests_api.list_requests(None, "new", session, settings, user)
    else:
        title, items = "Заявки по моим сделкам", requests_api.list_requests(None, None, session, settings, user)
    categories, _ = reference_data(session, user)
    return render(request, "home.html", user=user, title=title, items=items, categories=categories)
