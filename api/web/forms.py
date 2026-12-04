"""Разбор HTML-форм в те же Pydantic-модели, что принимает REST."""
from fastapi import Request
from pydantic import ValidationError

MESSAGES = {
    "missing": "Обязательное поле",
    "string_too_short": "Не может быть пустым",
    "string_too_long": "Не длиннее {max_length} символов",
    "int_parsing": "Нужно целое число",
    "decimal_parsing": "Нужно число",
    "float_parsing": "Нужно число",
    "greater_than_equal": "Не меньше {ge}",
    "less_than_equal": "Не больше {le}",
    "enum": "Выберите значение из списка",
    "value_error": "Некорректное значение",
}


async def form_data(request: Request):
    """Поля отправленной формы, обрезанные по краям. Зависимость: обработчик страницы остаётся синхронным."""
    form = await request.form()
    return {key: value.strip() for key, value in form.items() if isinstance(value, str)}


def message(error):
    template = MESSAGES.get(error["type"])
    if template is None:
        return error["msg"]
    if error["type"] == "string_too_short" and error.get("ctx", {}).get("min_length", 1) > 1:
        return f"Не короче {error['ctx']['min_length']} символов"
    return template.format(**error.get("ctx", {}))


def parse(model, data):
    """Модель из полей формы: только присланные поля модели. Возвращает (модель, None) или (None, ошибки по полям)."""
    values = {key: value for key, value in data.items() if key in model.model_fields}
    try:
        return model.model_validate(values), None
    except ValidationError as exc:
        return None, {str(error["loc"][0]): message(error) for error in exc.errors()}
