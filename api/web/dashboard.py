from fastapi import APIRouter, Depends, Request

from api.deps import get_db, get_load_client, get_trace_id, require_role
from api.routers import categories as categories_api
from api.routers import dashboard as dashboard_api
from api.web.render import PREFIX, render

router = APIRouter(prefix=PREFIX, include_in_schema=False)


@router.get("/dashboard")
def dashboard(request: Request, session=Depends(get_db), user=Depends(require_role("head")),
              client=Depends(get_load_client), trace_id=Depends(get_trace_id)):
    report = dashboard_api.get_dashboard(user, client, trace_id)
    stages = {stage.code: stage.name for stage in categories_api.list_stages(session, user)}
    return render(request, "dashboard.html", user=user, report=report, stages=stages)
