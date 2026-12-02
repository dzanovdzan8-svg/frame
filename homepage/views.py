from django.shortcuts import render
from django.views.generic import TemplateView

from travelnotes.utils import DataMixin


class IndexView(DataMixin, TemplateView):
    """Главная страница."""

    template_name = "homepage/index.html"
    title_page = "Главная"


def page_not_found(request, exception):
    return render(request, "404.html", status=404)
