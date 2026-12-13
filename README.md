# Путевые заметки

Дневник путешествий на Python с веб-интерфейсом на Django: поездки,
путешественники и заметки по дням.

## 1. Назначение проекта

Приложение помогает путешественнику вести записи о поездках: хранить
маршруты, фиксировать впечатления по дням и находить их после поездки.
Проект развивается поэтапно: консольная версия (ПР1–ПР3) дополнена
веб-интерфейсом на Django (ПР5), веб-страницы переведены на систему
шаблонов Django (ПР6), данные перенесены в реляционную базу SQLite
(ПР7), затем описаны моделями Django и получаются через Django ORM
(ПР9); настроена административная панель, статусы заметок и анализ
SQL-запросов (ПР10); заметки и поездки создаются и редактируются через
веб-формы Django, к поездке можно загрузить фотографию (ПР11);
страницы переведены на представления на основе классов с общей примесью
`DataMixin` (ПР13); путешественники стали пользователями сайта:
регистрация, вход, восстановление пароля и разграничение доступа к
заметкам (ПР14).

**Целевая аудитория:** путешественники, любители походов, travel-блогеры.

## 2. Используемые технологии

- Python 3.11+;
- Django 5.2 (LTS);
- Django Template Language (DTL);
- HTML5, CSS3, JavaScript;
- Bootstrap 5.3.3 (локальная копия в `homepage/static/homepage/css/`);
- SQLite, Django ORM (модели, миграции, QuerySet);
- Django Admin, Django Debug Toolbar;
- Django Forms (`Form`, `ModelForm`), Pillow (`ImageField`);
- модуль `sqlite3` – только для чтения базы ПР7 при переносе данных;
- JSON — исходные данные и консольная версия;
- pytest, pytest-django – автоматизированные тесты;
- Git, flake8.

## 3. Предметная область

Основные сущности описаны моделями Django (ПР9):

| Модель | Приложение | Поля | Связи и ограничения |
|--------|------------|------|---------------------|
| `Trip` – поездка | `trips` | `title`, `slug`, `country`, `start_date`, `end_date`, `image`, `duration_days` | `CheckConstraint`: окончание не раньше начала; `slug` уникален, формируется из названия; `duration_days` – `GeneratedField` |
| `Traveler` – путешественник | `travelers` | `name`, `email` (unique) | – |
| `Note` – заметка | `notes` | `trip`, `traveler`, `note_date`, `text`, `status` | `ForeignKey` на `Trip` (`CASCADE`, `related_name="notes"`) и `Traveler` (`PROTECT`, `related_name="notes"`); `UniqueConstraint` по (`trip`, `note_date`) с условием `status="active"` |

Обратные связи: `trip.notes.all()`, `traveler.notes.all()`.

Статусы заметки (`Note.Status`, `TextChoices`): `active` – «Активна»
(занимает день поездки), `draft` – «Черновик», `archived` – «В архиве».
Черновики и архивные заметки день не занимают.

Классы консольной версии (пакет `models/`) сохранены:

- **Trip** — поездка: `id`, `title`, `country`, `start_date`,
  `end_date`; свойство `duration_days`, методы `lasts_at_least()`,
  `includes_day()`;
- **Traveler** — путешественник: `id`, `name`, `email`;
- **Note** — заметка: `id`, `trip` (объект `Trip`), `note_date`,
  `traveler` (объект `Traveler`), `text`, `is_archived`; метод
  `archive()`.

Правила: заметку можно создать только на день поездки; на один день
поездки — одна активная заметка; архивная заметка день не блокирует.

Данные хранятся в JSON-файлах `data/trips.json`,
`data/travelers.json`, `data/notes.json`. В JSON заметка хранит
идентификаторы `trip_id` и `traveler_id`; при загрузке
`storage.py` восстанавливает ссылки на объекты.

**На текущем этапе:** веб-страницы получают данные из базы Django
`db.sqlite3` через ORM. База ПР7 `data/travelnotes.sqlite` осталась
источником для переноса данных, JSON-файлы – источником для консольной
версии (`main.py`).

## 4. Структура проекта

```text
travel_notes/
├── README.md
├── requirements.txt
├── manage.py
├── main.py                  # консольная версия (ПР3)
├── storage.py               # JSON <-> объекты
├── utils.py                 # безопасный ввод
├── pytest.ini               # настройки pytest и pytest-django
├── conftest.py              # общие фикстуры тестов (ПР15)
├── .flake8
│
├── db/                      # работа с SQLite (ПР7)
│   ├── database.py          # подключение, создание схемы
│   ├── import_json.py       # перенос JSON -> SQLite
│   └── testing.py           # временная БД для тестов
├── sql/
│   ├── schema.sql           # CREATE TABLE, ключи, индексы
│   └── queries.sql          # 15 SQL-запросов с комментариями
│
├── fixtures/
│   └── travelnotes.json     # данные проекта для loaddata и тестов (ПР9)
│
├── travelnotes/             # настройки и маршрутизация Django
│   ├── settings.py
│   ├── forms.py             # BootstrapFormMixin для всех форм
│   ├── utils.py             # DataMixin для классовых представлений
│   ├── query_utils.py       # поиск, разбор параметров запроса
│   ├── slugs.py             # slug из русского названия
│   ├── context_processors.py
│   └── urls.py
│
├── templates/               # шаблоны уровня проекта
│   ├── base.html
│   ├── 404.html
│   └── includes/
│       ├── navigation.html
│       ├── pagination.html
│       ├── form_fields.html   # поля формы, подсказки, ошибки
│       └── messages.html      # сообщения django.contrib.messages
│
├── homepage/
│   ├── static/homepage/
│   │   ├── css/style.css
│   │   ├── js/main.js
│   │   └── img/logo.png
│   ├── templates/homepage/index.html
│   ├── tests/               # test_views, test_urls
│   ├── urls.py
│   └── views.py
│
├── trips/
│   ├── migrations/
│   ├── admin.py             # TripAdmin + заметки поездки (inline)
│   ├── forms.py             # TripForm, AvailableDateForm
│   ├── models.py            # модель Trip
│   ├── templates/trips/
│   │   ├── includes/trip_card.html
│   │   ├── trip_list.html
│   │   └── trip_detail.html
│   ├── tests/               # conftest, test_models, test_forms,
│   │                        # test_views, test_urls
│   ├── urls.py
│   └── views.py
│
├── travelers/               # пользователи сайта (ПР14)
│   ├── management/commands/
│   │   └── setup_groups.py  # группы и права
│   ├── migrations/
│   ├── templates/travelers/ # вход, регистрация, профиль, пароли, письмо
│   ├── admin.py             # TravelerAdmin на основе UserAdmin
│   ├── forms.py             # LoginForm, RegisterForm, ProfileForm
│   ├── models.py            # Traveler(AbstractUser)
│   ├── tests/               # test_models, test_forms, test_views,
│   │                        # test_urls, test_permissions
│   ├── urls.py
│   └── views.py
│
├── notes/
│   ├── management/commands/
│   │   └── load_pr7_data.py # перенос данных из базы ПР7
│   ├── migrations/
│   ├── admin.py             # NoteAdmin
│   ├── forms.py             # NoteFilterForm, NoteForm
│   ├── models.py            # модель Note, NoteQuerySet
│   ├── templates/notes/
│   │   ├── includes/note_status.html
│   │   ├── note_list.html
│   │   └── note_detail.html
│   ├── tests/               # test_models, test_managers, test_forms,
│   │                        # test_views, test_urls, test_access,
│   │                        # test_note_statistics, test_admin
│   ├── urls.py
│   └── views.py
│
├── models/                  # классы предметной области
│   ├── trips.py
│   ├── travelers.py
│   └── notes.py
├── data/
│   ├── trips.json
│   ├── travelers.json
│   ├── notes.json
│   └── travelnotes.sqlite   # база данных SQLite (ПР7)
└── tests/                   # консольная модель, хранилище, БД ПР7
```

## 5. Веб-интерфейс

| URL | Имя маршрута | View | Шаблон |
|-----|--------------|------|--------|
| `/` | `homepage:index` | `IndexView` (TemplateView) | `homepage/index.html` |
| `/trips/?q=&country=&min_days=&sort=` | `trips:list` | `TripListView` (ListView) | `trips/trip_list.html` |
| `/trips/create/` | `trips:create` | `TripCreateView` (CreateView) | `trips/trip_form.html` |
| `/trips/<slug:slug>/edit/` | `trips:edit` | `TripUpdateView` (UpdateView) | `trips/trip_form.html` |
| `/trips/available/?date=` | `trips:available` | `AvailableTripsView` (TemplateView) | `trips/available.html` |
| `/trips/<slug:slug>/` | `trips:detail` | `TripDetailView` (DetailView) | `trips/trip_detail.html` |
| `/notes/?status=&q=&date_from=&date_to=&trip=&traveler=&sort=&page=` | `notes:list` | `NoteListView` (ListView) | `notes/note_list.html` |
| `/notes/create/?trip=&date=` | `notes:create` | `NoteCreateView` (CreateView) | `notes/note_form.html` |
| `/notes/<int:note_id>/edit/` | `notes:edit` | `NoteUpdateView` (UpdateView) | `notes/note_form.html` |
| `/notes/<int:note_id>/archive/` (POST) | `notes:archive` | `note_archive()` | – |
| `/notes/<int:note_id>/delete/` | `notes:delete` | `NoteDeleteView` (DeleteView) | `notes/note_confirm_delete.html` |
| `/notes/statistics/` | `notes:statistics` | `StatisticsView` (TemplateView) | `notes/statistics.html` |
| `/notes/<int:note_id>/` | `notes:detail` | `NoteDetailView` (DetailView) | `notes/note_detail.html` |
| `/auth/login/`, `/auth/logout/` (POST) | `travelers:login`, `travelers:logout` | `LoginView`, `LogoutView` | `travelers/login.html` |
| `/auth/register/`, `/auth/register/done/` | `travelers:register`, `travelers:register_done` | `RegisterView` (CreateView), `RegisterDoneView` | `travelers/register.html`, `register_done.html` |
| `/auth/profile/`, `/auth/profile/edit/` | `travelers:profile`, `travelers:profile_edit` | `ProfileView` (DetailView), `ProfileUpdateView` (UpdateView) | `travelers/profile.html`, `profile_form.html` |
| `/auth/password/change/` … `/change/done/` | `travelers:password_change`, `…_done` | `PasswordChangeView`, `PasswordChangeDoneView` | `travelers/password_change_*.html` |
| `/auth/password/reset/` … `/reset/complete/` | `travelers:password_reset`, `…_done`, `…_confirm`, `…_complete` | `PasswordReset*View` | `travelers/password_reset_*.html` |
| `/admin/` | – | Django Admin | – |

Если поездка или заметка не найдены, `get_object_or_404()` возвращает
ответ 404, который оформляется шаблоном `templates/404.html`
(`handler404`).

HTML в Python-коде не формируется. Страницы обрабатываются
представлениями на основе классов (ПР13); функциями остались только
перенос заметки в архив (`@require_POST`) и обработчик 404.

## 6. Django Template Language

- **Базовый шаблон** `templates/base.html`: структура страницы,
  подключение Bootstrap, собственного CSS и JS, шапка, навигация, подвал,
  блоки `{% block title %}` и `{% block content %}`.
- **Наследование:** дочерние шаблоны начинаются с
  `{% extends "base.html" %}`.
- **Включаемые шаблоны** (`{% include %}`): навигация
  `includes/navigation.html`, карточка поездки `trip_card.html`,
  статус заметки `note_status.html` (используется в списке заметок,
  на странице заметки и на странице поездки).
- **Контекст:** view готовит данные (`{"trips": ...}`, `{"note": ...}`)
  и передаёт их в `render()`.
- **Циклы и условия:** `{% for %}…{% empty %}`, `{% if %}…{% else %}`
  (пустые списки, ненайденные объекты, активная/архивная заметка).
- **Именованные URL и пространства имён:** в `urls.py` заданы
  `app_name` и `name`, ссылки строятся тегом
  `{% url 'trips:detail' trip.id %}`.
- **Фильтры:** `length` (количество поездок и заметок), `default`
  (название поездки по умолчанию), `truncatechars` (краткий текст
  заметки), `linebreaksbr` (переносы строк в тексте заметки).

## 7. Статические файлы

В `homepage/static/homepage/`:

- `css/bootstrap.min.css` — Bootstrap 5.3.3 (локальная копия, работает без доступа к CDN);
- `css/style.css` — собственные стили (карточки, шапка, статусы);
- `js/main.js` — текущий год в подвале и подсветка активного пункта
  навигации;
- `img/logo.png` — логотип.

Подключаются через `{% load static %}` и `{% static '...' %}`.

## 8. База данных ПР7 (SQL)

### Структура базы

Три таблицы (файл `sql/schema.sql`):

| Таблица | Поля | Ключи и ограничения |
|---------|------|---------------------|
| `trips` | `id`, `title`, `country`, `start_date`, `end_date` | PK `id`; `CHECK (end_date >= start_date)` |
| `travelers` | `id`, `name`, `email` | PK `id` |
| `notes` | `id`, `trip_id`, `traveler_id`, `note_date`, `text`, `is_archived` | PK `id`; FK `trip_id` → `trips.id`; FK `traveler_id` → `travelers.id`; `is_archived IN (0, 1)` |

Связи: одна поездка — много заметок (1:N), один путешественник — много
заметок (1:N). Правило предметной области «одна активная заметка на день
поездки» закреплено уникальным частичным индексом
`ux_notes_active_day ON notes (trip_id, note_date) WHERE is_archived = 0`.
Даты хранятся как текст `ГГГГ-ММ-ДД`, логическое значение — как 0/1
(в SQLite нет отдельных типов даты и bool).

### Создание базы и перенос данных

```text
python -m db.import_json
```

Команда создаёт `data/travelnotes.sqlite`, таблицы из `sql/schema.sql` и
переносит данные из JSON в одной транзакции. Порядок импорта —
`trips`, `travelers`, `notes` (из-за внешних ключей). Повторный запуск
безопасен: записи обновляются (`ON CONFLICT(id) DO UPDATE`), дубли не
создаются.

Просмотр базы: расширение «SQLite Viewer» в VS Code или консоль:

```text
sqlite3 data/travelnotes.sqlite
.tables
.schema notes
```

### SQL-запросы

Файл `sql/queries.sql` содержит 15 запросов с комментариями, каждый
проверен на данных проекта:

| Вид | Запросы |
|-----|---------|
| Списки | Q1 поездки, Q2 путешественники |
| `WHERE` | Q3 поездки по стране и длительности, Q4 активные заметки, Q5 заметки за период |
| `JOIN` | Q6 заметки с поездкой и автором, Q7 заметки поездки с авторами |
| Подзапрос | Q8 поездки без заметки на выбранный день (`NOT IN`) |
| Агрегаты | Q9 `COUNT`, Q10 `COUNT`, `MIN`, `MAX`, `AVG` |
| `GROUP BY` / `HAVING` | Q11 заметки по поездкам (`LEFT JOIN`), Q12 поездки по странам (`SUM`), Q13 поездки с несколькими заметками (`HAVING`), Q14 заметки по авторам |
| `LIMIT` | Q15 три последние заметки |

Длительность поездки считается в SQL:
`julianday(end_date) - julianday(start_date) + 1`.

### SQL в Django-представлениях (до ПР9)

В ПР7 представления использовали `sqlite3` напрямую; в ПР9 эти
запросы заменены ORM-выражениями (раздел 9):

- соединение берётся из `db.database.get_connection()`;
- `conn.row_factory = sqlite3.Row` — к полям можно обращаться по имени, а
  в шаблонах — `{{ note.trip_title }}`;
- значения передаются только параметрами `?`, f-строки в SQL не
  используются (защита от SQL-инъекций);
- соединение закрывается через `contextlib.closing`.

| Страница | Что делает SQL |
|----------|----------------|
| `/trips/` | список с фильтром по стране и минимальной длительности (`WHERE`, параметры из формы) |
| `/trips/<id>/` | поездка по `id`, её заметки (`JOIN`), есть ли заметка на сегодня (`COUNT`) |
| `/trips/available/?date=...` | поездки без активной заметки на дату (`BETWEEN`, `NOT IN`) |
| `/notes/?status=...` | активные, архивные или все заметки (`JOIN`) |
| `/notes/<id>/` | заметка с поездкой и автором (`JOIN`) |
| `/notes/statistics/` | `COUNT`, `MIN`, `MAX`, `AVG`, `GROUP BY`, `HAVING`, `LIMIT` |

Если страницы пишут ошибку «no such table», база не создана — выполните
`python -m db.import_json`.

## 9. Django ORM (ПР9)

### Стратегия перехода

Модели описаны заново по структуре базы ПР7, таблицы создаются
миграциями в отдельной базе `db.sqlite3` (в `.gitignore`), данные
переносятся командой:

```text
python manage.py migrate
python manage.py load_pr7_data
```

Команда читает `data/travelnotes.sqlite` в режиме только для чтения и
создаёт объекты через `update_or_create()` с исходными `id`, поэтому
связи заметок с поездками и авторами сохраняются, а повторный запуск не
создаёт дублей. Всё выполняется в одной транзакции
(`transaction.atomic()`). Перенесено 3 поездки, 2 путешественника,
7 заметок.

Те же данные выгружены в фикстуру `fixtures/travelnotes.json`
(`dumpdata`); её можно загрузить в чистую базу командой
`python manage.py loaddata travelnotes`, на ней работают тесты.

### ORM-запросы в представлениях

| Вид | Где | Выражение |
|-----|-----|-----------|
| Получение набора | список поездок, статистика | `Trip.objects.annotate(...)`, `Note.objects.filter(...).count()` |
| Получение объекта | карточки | `get_object_or_404(Trip, pk=...)`, `get_object_or_404(Note.objects.select_related(...), pk=...)` |
| Фильтр по одному условию | список поездок | `filter(country=...)` |
| Несколько условий | карточка поездки, заметки | `trip.notes.filter(note_date=..., is_archived=False).exists()`; фильтры по поездке, автору, дате |
| Поле связанной модели | заметки | `filter(text_search(q, "text", "trip__title"))`, `order_by("traveler__name")` |
| `exclude()` | свободные поездки | `Trip.objects.filter(start_date__lte=d, end_date__gte=d).exclude(pk__in=...)` |
| Поиск | поездки, заметки | `icontains` по нескольким полям через `Q(...) \| Q(...)` |
| Сортировка | поездки, заметки | словари `TRIP_SORTING`, `NOTE_SORTING` – в `order_by()` попадают только разрешённые поля |
| Связи | карточка поездки, заметки | `trip.notes.select_related("traveler")`, `select_related("trip", "traveler")` |
| `values()` + `F()` | список заметок | `annotate(trip_title=F("trip__title"), traveler_name=F("traveler__name")).values(...)` |
| `aggregate()` | статистика | `Count`, `Min`, `Max`, `Avg` длительности поездок |
| `annotate()` + группировка | статистика | заметки по поездкам и авторам (`Count(..., filter=Q(...))`, поездки без заметок не теряются), поездки по странам (`values("country").annotate(Count, Sum)`), «больше одной заметки» (`filter(notes_count__gt=1)`) |
| Срез | статистика | три последние заметки `[:3]` |
| Пагинация | список заметок | `Paginator(..., 5)`, `get_page()`; ссылки строятся тегом `{% querystring page=... %}` и сохраняют фильтры |

Длительность поездки считается выражением
`ExpressionWrapper(F("end_date") - F("start_date"), DurationField())`.
Поиск по кириллице: в SQLite `LIKE` не различает регистр только для
латиницы, поэтому `text_search()` проверяет варианты строки «как
введено», строчными и с заглавной буквы.

Некорректные параметры (`min_days=abc`, неизвестный `sort` или
`status`, неверная дата, `page=x`) не приводят к ошибке: подставляются
значения по умолчанию или выводится сообщение.

## 10. Административная панель и анализ запросов (ПР10)

### Django Admin

Адрес `/admin/`, вход под суперпользователем
(`python manage.py createsuperuser`). Интерфейс на русском:
`LANGUAGE_CODE = "ru-RU"`, у приложений `verbose_name` («Поездки»,
«Путешественники», «Заметки»), у моделей и полей – `verbose_name`,
заголовки `admin.site.site_header` / `site_title` / `index_title`.

| Модель | Список | Поиск | Фильтры | Прочее |
|--------|--------|-------|---------|--------|
| `Trip` | название, страна, даты, длительность, число активных заметок | название, страна | страна, дата начала | `date_hierarchy`, `slug` и длительность только для чтения, заметки поездки – `TabularInline`, кнопка «Смотреть на сайте» (`get_absolute_url()`) |
| `Traveler` | id, имя, e-mail, всего заметок | имя, e-mail | – | заметки автора – `TabularInline` |
| `Note` | id, дата, поездка, автор, статус, начало текста | текст, название поездки, имя автора | статус, поездка, автор, дата | `list_editable` для статуса, `list_select_related`, `autocomplete_fields`, `date_hierarchy`, действия «Перенести в архив» и «Сделать активными» |

Число заметок в списках поездок и авторов считается через
`get_queryset().annotate(Count(...))` – одним запросом, сортировка по
этому столбцу работает. Действие «Сделать активными» проверяет, не занят
ли день поездки другой активной заметкой; при прямом изменении статуса в
форме проверку выполняет `UniqueConstraint` (форма показывает ошибку).

### Статусы и менеджер QuerySet

Поле `is_archived` заменено полем `status`. Переход выполнен тремя
миграциями: `0002_note_status` (новое поле), `0003_status_from_is_archived`
(перенос данных `RunPython`, есть обратная операция),
`0004_remove_is_archived` (удаление старого поля и новое условие
уникальности).

`NoteQuerySet` (`Note.objects = NoteQuerySet.as_manager()`):
`active()`, `drafts()`, `archived()`, `with_related()`
(`select_related("trip", "traveler")`), `on_date(day)`,
`blocking(trip, day, exclude_pk)` – активные заметки, которые занимают
день. Методы используются в представлениях и в админке.

### slug, GeneratedField, контекстный процессор

- `Trip.slug` – адрес поездки `/trips/baikal-nedelya-na-beregu/`;
  заполнен для старых записей миграцией `0003_fill_trip_slugs`, для новых
  формируется в `save()`; ссылки строятся через `get_absolute_url()`.
- `Trip.duration_days` – `GeneratedField`
  (`julianday(end_date) - julianday(start_date) + 1`, `db_persist=True`);
  используется в фильтре, сортировке и статистике (`Min`, `Max`, `Avg`,
  `Sum`).
- `travelnotes.context_processors.site_summary` передаёт во все шаблоны
  число поездок и активных заметок (бейджи в навигации), одним
  запросом.

### Django Debug Toolbar

Подключается только при `DEBUG = True` и не во время тестов
(`INTERNAL_IPS = ["127.0.0.1"]`). Результаты проверки (панель SQL):

| Страница | Запросов | Что выполняется |
|----------|----------|-----------------|
| `/trips/` | 3 | навигация; поездки с `COUNT` заметок (`LEFT JOIN`, `GROUP BY`); список стран |
| `/trips/<slug>/` | 4 | навигация; поездка по slug; заметки с авторами (`INNER JOIN`); `EXISTS` заметки на сегодня |
| `/notes/` | 5 | навигация; `COUNT` для пагинатора; страница заметок (`JOIN` поездки и автора, `LIMIT`); списки для фильтров |
| `/admin/notes/note/` | не зависит от числа заметок | `list_select_related` вместо отдельного запроса на каждую строку |

Число запросов закреплено тестами (`assertNumQueries`,
`CaptureQueriesContext`).

## 11. Веб-формы (ПР11)

### Формы

| Форма | Класс | Где | Назначение |
|-------|-------|-----|------------|
| `NoteFilterForm` | `forms.Form` | `/notes/` (GET) | поиск, период `date_from`–`date_to`, поездка, автор, статус, сортировка |
| `AvailableDateForm` | `forms.Form` | `/trips/available/` (GET) | дата для поиска поездок без заметки |
| `NoteForm` | `ModelForm` | создание и редактирование заметки (POST) | поля `trip`, `traveler`, `note_date`, `text`, `status` |
| `TripForm` | `ModelForm` | создание и редактирование поездки (POST, `multipart/form-data`) | поля `title`, `country`, `start_date`, `end_date`, `image` |

Классы Bootstrap (`form-control`, `form-select`, `is-invalid`) добавляет
`BootstrapFormMixin`; поля выводятся общим шаблоном
`includes/form_fields.html` (подпись, отметка обязательности, подсказка,
ошибки поля и общие ошибки формы). Для дат используется виджет
`DateInput(attrs={"type": "date"})`.

### Проверка данных

- `NoteFilterForm`: некорректная дата или несуществующая поездка
  становятся ошибками формы, фильтр не применяется, страница работает;
  `clean()` проверяет, что начало периода не позже окончания.
- `NoteForm.clean_text()`: текст не короче 5 символов (пробелы по
  краям убираются).
- `NoteForm.clean()`: дата должна входить в период поездки
  (`trip.includes_day()`); активная заметка не может занять день, на
  который уже есть активная заметка этой поездки
  (`Note.objects.blocking(trip, day, exclude_pk=self.instance.pk)`). При
  редактировании сама заметка из проверки исключается. Черновик на
  занятый день сохранить можно.
- Тот же текст ошибки задан в `violation_error_message` ограничения
  `UniqueConstraint`, поэтому правило работает и в админке; повторное
  сообщение в форме не выводится.
- `TripForm`: окончание не раньше начала; при сокращении периода нельзя
  оставить заметки вне поездки; изображение проверяется `ImageField`
  (Pillow) и по размеру (не больше 2 МБ); лишние пробелы в названии
  убираются.

### Обработка запросов

- Создание и редактирование: `GET` – пустая или заполненная форма,
  `POST` – проверка; объект сохраняется только после `is_valid()`, затем
  сообщение (`messages.success`) и перенаправление на страницу объекта.
  При ошибках форма возвращается с введёнными данными.
- `/notes/create/?trip=1&date=2026-07-15` – начальные значения формы
  (ссылки «+ Заметка» в карточке поездки и «Написать заметку» на
  странице свободных дней).
- Архивирование – только `POST` (`@require_POST`), статус меняется на
  `archived`, день поездки освобождается.
- Удаление – страница подтверждения (`GET`) и удаление (`POST`).
- Все формы с `method="post"` содержат `{% csrf_token %}`; отсутствующие
  объекты – `get_object_or_404()` (404).

### Загрузка изображений

`Trip.image = ImageField(upload_to="trips/", blank=True)`, миграция
`0005_trip_image`. Файлы хранятся в `MEDIA_ROOT = BASE_DIR / "media"`
(каталог в `.gitignore`), адрес `MEDIA_URL = "media/"`; при
`DEBUG = True` раздаются через `static()` в `travelnotes/urls.py`.
Фото показывается в карточке поездки, в списке поездок и в форме
редактирования.

## 12. Представления на основе классов (ПР13)

| Представление | Базовый класс | Что настроено |
|---------------|---------------|---------------|
| `IndexView` | `TemplateView` | `template_name`, заголовок |
| `NoteListView` | `ListView` | `model`, `template_name`, `context_object_name = "notes"`, `paginate_by = 5`, `allow_empty = True`, `get_queryset()` (фильтры из `NoteFilterForm`, сортировка `NOTE_SORTING`, `values()` + `F()`), `get_context_data()` (форма, статус, общее число и число активных заметок) |
| `NoteDetailView` | `DetailView` | `pk_url_kwarg = "note_id"`, `get_queryset()` с `select_related()` |
| `NoteCreateView` | `CreateView` | `form_class = NoteForm`, `get_initial()` из `?trip=&date=`, `form_valid()` – сообщение, `get_success_url()` – карточка заметки |
| `NoteUpdateView` | `UpdateView` | та же `NoteForm`; проверка занятости дня исключает саму заметку (`exclude_pk=self.instance.pk`) |
| `NoteDeleteView` | `DeleteView` | страница подтверждения (GET) и удаление (POST) |
| `StatisticsView` | `TemplateView` | агрегаты в `get_context_data()` |
| `TripListView` | `ListView` | фильтры, сортировка `TRIP_SORTING`, без пагинации (`paginate_by = None`) |
| `TripDetailView` | `DetailView` | поиск по `slug`, заметки поездки в контексте |
| `AvailableTripsView` | `TemplateView` | форма даты и поездки без активной заметки |
| `TripCreateView`, `TripUpdateView` | `CreateView`, `UpdateView` | `TripForm` с загрузкой фотографии |

Формы и проверки ПР11 (`NoteForm`, `TripForm`) не дублируются: классовые
представления используют их как `form_class`. При ошибках формы
`CreateView`/`UpdateView` повторно выводят её с введёнными данными.

### Примесь DataMixin

`travelnotes/utils.py`:

- `title_page` / `get_title_page()` – заголовок страницы; в шаблоне
  `base.html` он попадает в `<title>` как «Заголовок – Путевые заметки»;
- `paginate_by = 5` – размер страницы по умолчанию для `ListView`;
- `extra_context` – общие переменные шаблона (`site_name`);
- `get_mixin_context(context, **kwargs)` – дополняет контекст заголовком
  и переданными значениями.

Примесь стоит первой в списке родителей
(`class NoteListView(DataMixin, ListView)`), поэтому её
`get_context_data()` вызывается раньше метода базового представления и
через `super()` получает его контекст. В ПР14 перед примесью встают
только примеси доступа (`LoginRequiredMixin`, `PermissionRequiredMixin`),
которые проверяют пользователя до формирования страницы.

### Пагинация

`ListView` создаёт `paginator`, `page_obj` и `is_paginated`; ссылки
строит общий шаблон `includes/pagination.html` тегом
`{% querystring page=... %}`, поэтому фильтры и сортировка при переходе
сохраняются. Неверный или слишком большой номер страницы (`?page=x`,
`?page=99`) даёт ответ 404.

## 13. Пользователи и права доступа (ПР14)

### Модель пользователя

`Traveler` наследуется от `AbstractUser`, в настройках указано
`AUTH_USER_MODEL = "travelers.Traveler"`. К стандартным полям (логин,
пароль, имя, фамилия, почта, флаги `is_staff`, `is_active`, группы и
права) добавлено имя для отображения `name`; почта уникальна.
Внешний ключ заметки ссылается на `settings.AUTH_USER_MODEL`.

Существующая таблица путешественников не пересоздаётся: миграция
`travelers/0002_traveler_as_user` добавляет поля пользователя и
заполняет логины из адресов почты (`anna`, `ivan`). Пароль у перенесённых
записей непригоден для входа, его задаёт `changepassword` или
восстановление пароля. Админка показывает пользователей через
`UserAdmin` с полем `name` и заметками автора.

### Вход, выход, регистрация, пароли

- `LoginView` с формой `LoginForm` (на основе `AuthenticationForm`),
  `redirect_authenticated_user=True`, параметр `next` сохраняется;
- `LogoutView` – только POST-запросом (кнопка «Выйти» – форма с CSRF);
- `RegisterView` – `CreateView` с `RegisterForm` (на основе
  `UserCreationForm`): логин, имя, почта, пароль и подтверждение;
  пароль проверяется валидаторами `AUTH_PASSWORD_VALIDATORS` и
  сохраняется в виде хеша; почта уникальна без учёта регистра;
- профиль: `ProfileView` и `ProfileUpdateView` (только имя и почта,
  логин не меняется), объект – всегда `request.user`;
- смена пароля – `PasswordChangeView`, восстановление –
  `PasswordResetView` → письмо со ссылкой → `PasswordResetConfirmView`.
  Письма сохраняются в папку `sent_emails/`
  (`EMAIL_BACKEND = filebased`), шаблон письма –
  `travelers/emails/password_reset_email.txt`.

`LOGIN_URL = "travelers:login"`, после входа и выхода – главная страница.

### Разграничение доступа

| Страница | Гость | Путешественник | Модератор заметок | Организатор поездок |
|----------|-------|----------------|-------------------|---------------------|
| поездки, статистика, свободные дни | да | да | да | да |
| список и карточка заметок | вход | только свои | все (просмотр) | только свои |
| создание заметки | вход | да, автор – он сам | да | да |
| изменение, архив, удаление заметки | вход | только свои, чужие – 404 | только свои | только свои |
| создание и изменение поездки | вход | 403 | 403 | да |

- заметки: `LoginRequiredMixin`, `@login_required`; выборка
  ограничивается методами `Note.objects.visible_to(user)` и
  `owned_by(user)`, поэтому чужая заметка отвечает 404;
- поле «Автор» убрано из `NoteForm`, автор подставляется в
  `NoteCreateView.form_valid()` (`form.instance.traveler = request.user`);
- поездки: `PermissionRequiredMixin` с `trips.add_trip` и
  `trips.change_trip`; отказ оформляет шаблон `templates/403.html`;
- собственное разрешение модели заметки – `notes.view_all_notes`
  («Может просматривать заметки всех путешественников»);
- в шаблонах: `user.is_authenticated`, `user.is_staff` (ссылка
  «Админка»), `perms.trips.add_trip`, `perms.notes.view_all_notes`;
  собственный контекстный процессор `site_summary` добавляет
  `can_manage_trips` – по нему в навигации показывается ссылка
  «+ Поездка».

Группы создаёт команда `python manage.py setup_groups`:

- «Организаторы поездок» – `add_trip`, `change_trip`, `view_trip`;
- «Модераторы заметок» – `view_note`, `view_all_notes`.

Пользователь включается в группу в админке
(Путешественники → пользователь → Группы).

## 14. Автоматизированное тестирование (ПР15)

Все тесты проекта написаны на pytest и запускаются одной командой
`pytest` из корня проекта. Для Django-приложений используется плагин
pytest-django: тестовая база создаётся автоматически, рабочая
`db.sqlite3` не затрагивается, каждый тест выполняется в транзакции,
которая откатывается после проверки.

### Настройка

`pytest.ini`:

- `DJANGO_SETTINGS_MODULE = travelnotes.settings` – настройки Django;
- `python_files = test_*.py` – тестовые модули;
- `testpaths = .` – поиск начинается с корня проекта;
- `addopts = -v` – подробный вывод;
- маркер `access` – проверки разграничения доступа
  (`pytest -m access`).

### Структура

Тесты лежат в каталоге `tests/` каждого приложения и разделены по
назначению: `test_models.py` – модели, `test_managers.py` – методы
`NoteQuerySet`, `test_forms.py` – формы, `test_views.py` – страницы,
`test_urls.py` – маршруты, `test_access.py` и `test_permissions.py` –
доступ к данным и права, `test_note_statistics.py` – статистика,
`test_admin.py` – админка. Каталог `tests/` в корне проверяет
консольную версию и базу ПР7.

### Фикстуры

Корневой `conftest.py`:

| Фикстура | Что создаёт |
|---|---|
| `user`, `another_user` | два путешественника с паролем `password` |
| `moderator`, `organizer` | члены групп из `setup_groups` |
| `make_user`, `make_note` | фабрики пользователей и заметок |
| `trip`, `another_trip` | поездки на 2027 год |
| `note`, `draft_note`, `archived_note` | заметки `user` с тремя статусами на один день |
| `another_note` | активная заметка `another_user` |
| `auth_client`, `another_client` | клиенты, авторизованные как `user` и `another_user` |
| `travel_data`, `anna`, `ivan` | учебные данные `fixtures/travelnotes.json` |

Встроенные фикстуры pytest-django: `db`, `client`, `rf`,
`admin_client`, `settings`, `mailoutbox`,
`django_assert_num_queries`.

### Что проверяется

- модели: создание, связи, `__str__`, slug, вычисляемая длительность,
  ограничение «одна активная заметка на день поездки»;
- `NoteQuerySet`: `active()`, `drafts()`, `archived()`, `on_date()`,
  `blocking()`, `visible_to()`, `owned_by()`, `with_related()`;
- формы: дата вне периода поездки, занятый день, черновик и архивная
  заметка не занимают день, редактирование не конфликтует с самой
  заметкой, регистрация, профиль;
- страницы: статусы ответов, шаблоны, контекст, 404, пагинация,
  фильтры, число SQL-запросов;
- пользователи: хеширование пароля, регистрация, вход, выход
  (только POST), профиль, смена и восстановление пароля;
- доступ: гость направляется на страницу входа, чужая заметка
  отвечает 404 и не изменяется, права организатора и модератора.

### Запуск

```text
pytest                                    # все тесты
pytest notes/tests/                       # одно приложение
pytest notes/tests/test_forms.py          # один модуль
pytest -k "foreign"                       # тесты по части имени
pytest -m access                          # только проверки доступа
pytest --collect-only -q                  # список тестов без запуска
pytest -x --tb=short                      # остановка на первой ошибке
pytest --lf                               # только упавшие в прошлый раз
```

Найденная тестами ошибка: блок «Последние заметки» на странице
статистики показывал ссылки на чужие заметки (и гостю тоже), хотя их
карточки отвечают 404. Теперь блок строится через
`Note.objects.visible_to(user)`.

## 15. Запуск

```text
python -m venv venv
venv\Scripts\activate          # Windows; Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py load_pr7_data # перенести данные из базы ПР7
python manage.py setup_groups  # группы и права (ПР14)
python manage.py changepassword anna
python manage.py createsuperuser
python manage.py runserver
```

После перехода на собственную модель пользователя (ПР14) база,
созданная до ПР14, несовместима с журналом админки: удалите
`db.sqlite3` и выполните команды заново (данные восстановит
`load_pr7_data` или `loaddata travelnotes`).

Адрес: http://127.0.0.1:8000/

Консольная версия (сохранена):

```text
python main.py
```

## 16. Проверка

```text
python manage.py check
python manage.py showmigrations
python manage.py makemigrations --check --dry-run
pytest -v                          # все автоматизированные тесты
flake8 . --extend-exclude=venv
python manage.py findstatic homepage/img/logo.png
```

## 17. Git

Коммиты практических работ начинаются с метки `PR1:` … `PR15:`.
Метки `pr1`, `pr2`, `pr3`, `pr5`, `pr6`, `pr7`, `pr9`, `pr10`, `pr11`, `pr13`, `pr14`, `pr15` указывают на состояние проекта
после соответствующей работы.

## 18. План развития

- подтверждение почты при регистрации;
- разработка API;
- контейнеризация приложения;
- настройка CI/CD.
