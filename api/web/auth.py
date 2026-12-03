"""Вход, регистрация, выход и главная страница веб-интерфейса."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import OAuth2PasswordRequestForm

from api.deps import get_current_user, get_db
from api.routers import auth as auth_api
from api.schemas.users import UserRegister
from api.security import COOKIE_NAME, EXPIRE_MINUTES
from api.web.forms import form_data, parse
from api.web.render import PREFIX, redirect, render, safe_next

router = APIRouter(prefix=PREFIX, include_in_schema=False)


@router.get("/login")
def login_page(request: Request, next_page: str = Query("", alias="next"), registered: bool = False):
    return render(request, "login.html", next=next_page, registered=registered)


@router.post("/login")
def login(request: Request, data=Depends(form_data), session=Depends(get_db)):
    """Та же проверка пароля и тот же JWT, что у POST /auth/login; токен кладём в cookie."""
    form = OAuth2PasswordRequestForm(username=data.get("email", ""), password=data.get("password", ""))
    try:
        token = auth_api.login(form, session)
    except HTTPException as exc:
        return render(request, "login.html", exc.status_code, error=exc.detail, email=form.username,
                      next=data.get("next", ""))
    response = redirect(safe_next(data.get("next")))
    response.set_cookie(COOKIE_NAME, token.access_token, max_age=EXPIRE_MINUTES * 60, path=PREFIX,
                        httponly=True, samesite="lax")
    return response


@router.get("/register")
def register_page(request: Request):
    return render(request, "register.html", values={}, errors={})


@router.post("/register")
def register(request: Request, data=Depends(form_data), session=Depends(get_db)):
    user_in, errors = parse(UserRegister, data)
    if errors:
        return render(request, "register.html", 422, values=data, errors=errors)
    try:
        auth_api.register(user_in, session)
    except ValueError as exc:
        return render(request, "register.html", 400, values=data, errors={"email": str(exc)})
    return redirect(f"{PREFIX}/login?registered=1")


@router.post("/logout")
def logout():
    response = redirect(f"{PREFIX}/login")
    response.delete_cookie(COOKIE_NAME, path=PREFIX)
    return response


@router.get("/")
def home(request: Request, user=Depends(get_current_user)):
    return render(request, "home.html", user=user)
