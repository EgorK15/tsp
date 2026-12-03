from fastapi import APIRouter, Depends, Request

from api.deps import get_db, get_load_client, get_settings, get_trace_id, require_role
from api.routers import requests as requests_api
from api.schemas.requests import AssignIn
from api.web.forms import parse
from api.web.render import PREFIX, redirect, render

router = APIRouter(prefix=f"{PREFIX}/requests", include_in_schema=False)


async def assignment_form(request: Request):
    async with request.form() as form:
        return {"main_id": form.get("main_id", ""), "co_ids": form.getlist("co_ids")}


def assignment_page(request, request_id, session, settings, user, client, trace_id, values=None, errors=None):
    item = requests_api.get_request(request_id, session, settings, user)
    candidates = requests_api.suggest_specialists(request_id, session, user, client, trace_id)
    if values is None:
        current = requests_api.list_assignees(request_id, session, user)
        values = {
            "main_id": next((str(person.specialist_id) for person in current if person.is_main), ""),
            "co_ids": [str(person.specialist_id) for person in current if not person.is_main],
        }
    return render(request, "requests/assign.html", 422 if errors else 200, user=user, item=item,
                  candidates=candidates, values=values, errors=errors or {})


@router.get("/{request_id}/assign")
def assign_form(request: Request, request_id: int, session=Depends(get_db), settings=Depends(get_settings),
                user=Depends(require_role("head")), client=Depends(get_load_client), trace_id=Depends(get_trace_id)):
    return assignment_page(request, request_id, session, settings, user, client, trace_id)


@router.post("/{request_id}/assign")
def assign(request: Request, request_id: int, data=Depends(assignment_form),
           session=Depends(get_db), settings=Depends(get_settings), user=Depends(require_role("head")),
           client=Depends(get_load_client), trace_id=Depends(get_trace_id)):
    assignment, errors = parse(AssignIn, data)
    if errors:
        return assignment_page(request, request_id, session, settings, user, client, trace_id, data, errors)
    requests_api.assign(request_id, assignment, session, user)
    return redirect(f"{PREFIX}/requests/{request_id}")
