from fastapi import APIRouter, Depends, Request

from api.deps import get_current_user, get_db
from api.routers import notifications as notifications_api
from api.web.render import PREFIX, redirect, render
from notification_service.messages import render_text

router = APIRouter(prefix=f"{PREFIX}/notifications", include_in_schema=False)


@router.get("")
def notifications(request: Request, unread: bool = False, session=Depends(get_db), user=Depends(get_current_user)):
    items = [
        (item, render_text(item.event_type, item.payload))
        for item in notifications_api.list_notifications(unread, session, user)
    ]
    return render(request, "notifications.html", user=user, items=items, unread=unread)


@router.post("/{notification_id}/read")
def mark_read(notification_id: int, unread: bool = False, session=Depends(get_db), user=Depends(get_current_user)):
    notifications_api.mark_read(notification_id, session, user)
    return redirect(f"{PREFIX}/notifications" + ("?unread=true" if unread else ""))
