"""Страницы заявок. Обработчик страницы вызывает ту же функцию, что и REST-ручка из api/routers/requests.py:
те же проверки прав, та же бизнес-логика и те же DTO, только ответ — HTML."""
from fastapi import APIRouter, Depends, Request

from api.deps import get_current_user, get_db, get_settings, require_role
from api.routers import categories as categories_api
from api.routers import deals as deals_api
from api.routers import requests as requests_api
from api.schemas.requests import StageChange
from api.web.forms import form_data
from api.web.render import PREFIX, redirect, render
from db.crud.requests import next_stages

router = APIRouter(prefix=f"{PREFIX}/requests", include_in_schema=False)


def reference_data(session, user):
    """Справочники для подписей: названия категорий по id и стадии по порядку."""
    categories = {c.id: c.name for c in categories_api.list_categories(session, user)}
    return categories, categories_api.list_stages(session, user)


@router.get("")
def request_list(request: Request, stage: str | None = None, deal_id: int | None = None, session=Depends(get_db),
                 settings=Depends(get_settings), user=Depends(get_current_user)):
    items = requests_api.list_requests(deal_id, stage, session, settings, user)
    categories, stages = reference_data(session, user)
    return render(request, "requests/list.html", user=user, items=items, categories=categories, stages=stages,
                  stage=stage, deal_id=deal_id)


@router.get("/{request_id}")
def request_card(request: Request, request_id: int, session=Depends(get_db), settings=Depends(get_settings),
                 user=Depends(get_current_user)):
    item = requests_api.get_request(request_id, session, settings, user)
    categories, stages = reference_data(session, user)
    # Сделку REST отдаёт только менеджеру и руководителю, специалист видит её номер.
    deal = deals_api.get_deal(item.deal_id, session, settings, user) if user.role in ("manager", "head") else None
    return render(
        request, "requests/detail.html", user=user, item=item, deal=deal,
        category=categories.get(item.category_id),
        assignees=requests_api.list_assignees(request_id, session, user),
        history=requests_api.request_history(request_id, session, user),
        stage_names={s.code: s.name for s in stages},
        next_stages=next_stages(item.stage_code, user.role),
        can_delete=user.role in ("manager", "head"),
    )


@router.post("/{request_id}/stage")
def change_stage(request_id: int, data=Depends(form_data), session=Depends(get_db), settings=Depends(get_settings),
                 user=Depends(get_current_user)):
    requests_api.change_stage(request_id, StageChange(to=data.get("to", "")), session, settings, user)
    return redirect(f"{PREFIX}/requests/{request_id}")


@router.post("/{request_id}/delete")
def delete_request(request_id: int, session=Depends(get_db), user=Depends(require_role("manager", "head"))):
    requests_api.delete_request(request_id, session, user)
    return redirect(f"{PREFIX}/requests")
