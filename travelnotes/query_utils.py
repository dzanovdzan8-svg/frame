"""Общие функции для построения ORM-запросов."""
from datetime import date

from django.db.models import Q


def text_search(query, *fields):
    """Условие поиска подстроки query сразу в нескольких полях.

    В SQLite оператор LIKE не различает регистр только для латиницы,
    поэтому для кириллицы дополнительно ищем варианты
    «как введено», «строчными» и «с заглавной буквы».
    """
    variants = {query, query.lower(), query.capitalize()}
    condition = Q()
    for field in fields:
        for variant in variants:
            condition |= Q(**{f"{field}__icontains": variant})
    return condition


def parse_date(value):
    """Строка ГГГГ-ММ-ДД -> date; некорректное значение -> None."""
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def parse_positive_int(value, default=None):
    """Положительное целое из параметра запроса или default."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if number > 0 else default
