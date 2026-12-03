from fastapi import APIRouter, Depends, Request

from api.deps import get_db, get_settings, require_role
from api.routers import deals as deals_api
from api.routers import requests as requests_api
from api.schemas.deals import DealCreate, DealUpdate
from api.web.forms import form_data, parse
from api.web.render import PREFIX, redirect, render
from api.web.requests import reference_data

router = APIRouter(prefix=f"{PREFIX}/deals", include_in_schema=False)

AXES = (
    ("budget_status", "Бюджет"),
    ("timeline_status", "Сроки"),
    ("need_status", "Потребность"),
)
AXIS_LABELS = {"none": "Нет данных", "stated": "Обозначено", "confirmed": "Подтверждено"}


def deal_form(request, user, deal, values, errors, status_code=200):
    return render(request, "deals/form.html", status_code, user=user, deal=deal,
                  values=values, errors=errors, axes=AXES, axis_labels=AXIS_LABELS)


@router.get("")
def deal_list(request: Request, session=Depends(get_db), settings=Depends(get_settings),
              user=Depends(require_role("manager", "head"))):
    return render(request, "deals/list.html", user=user, deals=deals_api.list_deals(session, settings, user))


@router.get("/new")
def new_deal_form(request: Request, user=Depends(require_role("manager"))):
    return deal_form(request, user, None, {"amount": 0, "tz_percent": 0}, {})


@router.post("/new")
def create_deal(request: Request, data=Depends(form_data), session=Depends(get_db),
                settings=Depends(get_settings), user=Depends(require_role("manager"))):
    deal_in, errors = parse(DealCreate, data)
    if errors:
        return deal_form(request, user, None, data, errors, 422)
    deal = deals_api.create_deal(deal_in, session, settings, user)
    return redirect(f"{PREFIX}/deals/{deal.id}")


@router.get("/{deal_id}")
def deal_detail(request: Request, deal_id: int, session=Depends(get_db), settings=Depends(get_settings),
                user=Depends(require_role("manager", "head"))):
    deal = deals_api.get_deal(deal_id, session, settings, user)
    items = requests_api.list_requests(deal_id, None, session, settings, user)
    categories, _ = reference_data(session, user)
    return render(request, "deals/detail.html", user=user, deal=deal, items=items, categories=categories,
                  axes=AXES, axis_labels=AXIS_LABELS)


@router.get("/{deal_id}/edit")
def edit_deal_form(request: Request, deal_id: int, session=Depends(get_db), settings=Depends(get_settings),
                   user=Depends(require_role("manager", "head"))):
    deal = deals_api.get_deal(deal_id, session, settings, user)
    return deal_form(request, user, deal, deal.model_dump(mode="json"), {})


@router.post("/{deal_id}/edit")
def update_deal(request: Request, deal_id: int, data=Depends(form_data), session=Depends(get_db),
                settings=Depends(get_settings), user=Depends(require_role("manager", "head"))):
    changes, errors = parse(DealUpdate, data)
    if errors:
        deal = deals_api.get_deal(deal_id, session, settings, user)
        return deal_form(request, user, deal, data, errors, 422)
    deals_api.update_deal(deal_id, changes, session, settings, user)
    return redirect(f"{PREFIX}/deals/{deal_id}")


@router.post("/{deal_id}/delete")
def delete_deal(deal_id: int, session=Depends(get_db), user=Depends(require_role("manager", "head"))):
    deals_api.delete_deal(deal_id, session, user)
    return redirect(f"{PREFIX}/deals")
