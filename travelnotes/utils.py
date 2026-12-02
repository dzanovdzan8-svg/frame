"""Общие средства классовых представлений проекта."""

SITE_NAME = "Путевые заметки"


class DataMixin:
    """Повторяющиеся операции представлений.

    - заголовок страницы (title_page или get_title_page());
    - размер страницы для ListView (paginate_by);
    - общие переменные шаблона (extra_context).

    Примесь указывается первой в списке родителей, чтобы её
    get_context_data() вызывался раньше метода базового представления.
    """

    title_page = ""
    paginate_by = 5
    extra_context = {"site_name": SITE_NAME}

    def get_title_page(self):
        return self.title_page

    def get_mixin_context(self, context, **kwargs):
        title = self.get_title_page()
        context["title"] = f"{title} – {SITE_NAME}" if title else SITE_NAME
        context["page_heading"] = title
        context.update(kwargs)
        return context

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(context)
