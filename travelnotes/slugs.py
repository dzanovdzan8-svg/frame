"""Формирование slug из русских названий."""
from django.utils.text import slugify

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "i", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def slugify_ru(text, max_length=200):
    """Транслитерация кириллицы и приведение к виду slug."""
    latin = "".join(TRANSLIT.get(char, char) for char in text.lower())
    return slugify(latin)[:max_length].strip("-") or "trip"


def unique_slug(model, text, exclude_pk=None, max_length=200):
    """Slug, которого ещё нет в таблице модели (с суффиксом -2, -3...)."""
    base = slugify_ru(text, max_length - 4)
    slug, number = base, 2
    others = model.objects.exclude(pk=exclude_pk)
    while others.filter(slug=slug).exists():
        slug = f"{base}-{number}"
        number += 1
    return slug
