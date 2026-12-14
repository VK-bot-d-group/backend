# VK Bot — Backend

Чат-бот поддержки ВКонтакте для АНБО «Д.груп».

## Технологический стек

- Python 3.12
- Django 5.2.20 LTS
- SQLite (локальная разработка)
- python-dotenv
- ruff + pre-commit (качество кода)

## Локальный запуск

### 1. Клонирование репозитория

```bash
git clone https://github.com/VK-bot-d-group/backend.git
cd backend
git switch dev
```

### 2. Создание виртуального окружения

```bash
python -m venv .venv
```

Активация в Windows (Git Bash):

```bash
source .venv/Scripts/activate
```

Активация в Linux / macOS:

```bash
source .venv/bin/activate
```

### 3. Установка зависимостей

Для запуска проекта достаточно основного файла зависимостей:

```bash
pip install -r requirements.txt
```

Для разработки нужно установить requirements-dev.txt с дополнительными инструментами разработки — линтером Ruff и pre-commit:

```bash
pip install -r requirements-dev.txt
```

requirements-dev.txt используется локально и в CI; на продакшн не устанавливается — там достаточно `requirements.txt`.

### 4. Настройка окружения

```bash
cp .env.example .env
```

Сгенерируйте секретный ключ:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Укажите полученный ключ в переменной `SECRET_KEY` файла `.env`, заключив его в одинарные кавычки.

### 5. Применение миграций

```bash
python manage.py migrate
```

### 6. Запуск сервера

```bash
python manage.py runserver
```

- Приложение: <http://127.0.0.1:8000/>
- Административная панель: <http://127.0.0.1:8000/admin/>

### 7. Запуск тестов

```bash
python manage.py test
```

## Линтинг

Стиль кода проверяется Ruff (конфигурация в `pyproject.toml`; папки
`migrations/` и `.venv/` исключены). Хуки pre-commit запускаются автоматически
перед каждым коммитом.

Полезные команды:

```bash
ruff check .                 # прогнать линтер по проекту
ruff check . --fix           # прогнать с автоисправлением
pre-commit run --all-files   # прогнать все хуки по всем файлам
```

## Работа с Git

- Основная рабочая ветка — `dev`.
- Новая функциональность — `feature/`.
- Исправления — `fix/`.
- Документация — `docs/`.
- В названии ветки указывается номер задачи.
- Перед созданием Pull Request необходимо влить актуальные изменения `dev` в свою рабочую ветку.
- Pull Request создаётся в ветку `dev`.
- Для слияния необходимы два одобрения коллег.

### 8. Настройка линтера и pre-commit

```bash
pre-commit install
```

Файл requirements-dev.txt подключает основной requirements.txt и добавляет инструменты разработки: Ruff (линтер) и pre-commit.
Команда pre-commit install выполняется один раз после клонирования — без неё хуки не активируются и коммиты проходят без проверок.


## Известные ограничения

### Псевдонимы клиентов (issue #11)

Псевдоним `Гость #XXXXXX` — это первые 6 hex-символов HMAC-SHA256
от `vk_id` и `NICKNAME_HMAC_KEY`. Это даёт ~16.7 млн комбинаций.

При десятках тысяч пользователей теоретически возможны коллизии
(два разных `vk_id` → одинаковый код). Если это станет проблемой,
варианты решения:

- увеличить длину до 8 hex-символов (4.3 млрд комбинаций);
- хранить полный HMAC в БД и проверять коллизии при генерации;
- добавить в `Client` поле `nickname_hash` с уникальным индексом.
