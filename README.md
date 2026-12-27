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

## Настройка VK Callback API для локальной разработки

Этот раздел описывает настройку тестового сообщества ВКонтакте и подключение его к локально запущенному backend через публичный HTTP-туннель.

### 1. Создание тестового сообщества ВКонтакте

Для разработки рекомендуется создать отдельное тестовое сообщество, не используя рабочую группу проекта.

1. Откройте [ВКонтакте](https://vk.com/) и создайте новое сообщество.
2. Перейдите в управление сообществом.
3. Включите возможность отправки сообщений сообществу.
4. В настройках сообщества откройте раздел «Работа с API» → «Ключи доступа».
5. Создайте ключ доступа сообщества с необходимыми разрешениями.
6. Сохраните полученный токен в `.env` в переменную `VK_GROUP_TOKEN`.

**Важно:** токены и секреты нельзя публиковать в репозитории или передавать в открытом виде.

### 2. Настройка Callback API

1. В управлении сообществом откройте раздел «Работа с API» → «Callback API».
2. Добавьте сервер.
3. Укажите версию API, используемую проектом.
4. Скопируйте строку подтверждения, выданную ВКонтакте, и сохраните её в `VK_CONFIRMATION_TOKEN`.
5. Задайте секретный ключ сервера и сохраните его в `VK_CALLBACK_SECRET`.
6. Включите необходимые типы событий, которые обрабатывает backend.

Адрес сервера необходимо указать после настройки публичного туннеля. Он должен включать путь webhook, а не только домен.

### 3. Переменные окружения

Перед запуском backend скопируйте `.env.example` в `.env` и заполните необходимые значения:

```env
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1,your-tunnel-host

VK_GROUP_TOKEN=your_group_token
VK_CONFIRMATION_TOKEN=your_confirmation_token
VK_CALLBACK_SECRET=your_callback_secret
```

- `SECRET_KEY` — секретный ключ Django.
- `DEBUG` — режим разработки.
- `ALLOWED_HOSTS` — список разрешённых доменов, включая домен туннеля.
- `VK_GROUP_TOKEN` — ключ доступа сообщества.
- `VK_CONFIRMATION_TOKEN` — строка подтверждения Callback API.
- `VK_CALLBACK_SECRET` — секретный ключ Callback API.

В `ALLOWED_HOSTS` указывается только hostname: без `https://` и завершающего `/`.

### 4. Запуск локального сервера

Активируйте виртуальное окружение, установите зависимости и примените миграции согласно разделу «Локальный запуск».

Запустите Django на локальном адресе и порту 8000:

```bash
python manage.py runserver 127.0.0.1:8000
```

### 5. Проброс порта через CloudPub

CloudPub позволяет предоставить доступ к локальному серверу через публичный HTTPS-адрес.

1. Установите настольное приложение CloudPub и авторизуйтесь.
2. Создайте новую публикацию.
3. В качестве протокола выберите HTTP.
4. В качестве локального адреса укажите `127.0.0.1`.
5. Укажите порт `8000`.
6. Выберите доступные агент и компьютер.
7. Сохраните публикацию и скопируйте выданный публичный HTTPS-адрес.

Например:

```text
https://your-subdomain.cloudpub.ru
```

Добавьте hostname в `ALLOWED_HOSTS` файла `.env` и перезапустите Django, если настройки окружения уже были загружены.

В настройках Callback API ВКонтакте укажите полный адрес webhook:

```text
https://your-subdomain.cloudpub.ru/api/vk-callback/
```

Вместо `your-subdomain.cloudpub.ru` используйте домен, выданный CloudPub.

### 6. Альтернативный способ: Tuna

Если CloudPub недоступен, для проброса локального порта можно использовать [Tuna](https://tuna.am/).

#### Установка и авторизация

Установите Tuna в зависимости от операционной системы.

**Linux:**

```bash
sh -c "$(curl -sSLf https://releases.tuna.am/tuna/get.sh)"
```

**Windows (PowerShell):**

```powershell
winget install --id yuccastream.tuna
```

**macOS:**

```bash
brew install yuccastream/tap/tuna
```

После установки авторизуйтесь:

```bash
tuna login
```

Следуйте инструкциям в терминале для входа в аккаунт.

#### Запуск HTTP-туннеля

1. Запустите Django-сервер в первом терминале:

```bash
python manage.py runserver 127.0.0.1:8000
```

2. Откройте второй терминал и запустите туннель:

```bash
tuna http 127.0.0.1:8000
```

3. После запуска Tuna отобразит публичный HTTPS-адрес. Скопируйте его.

Например:

```text
https://your-subdomain.a.2na.am
```

#### Настройка Callback API

1. Добавьте hostname полученного адреса в `ALLOWED_HOSTS` файла `.env`, без `https://` и завершающего `/`.
2. Укажите в настройках Callback API ВКонтакте полный адрес webhook:

```text
https://your-subdomain.a.2na.am/api/vk-callback/
```

3. Убедитесь, что Django-сервер и Tuna продолжают работать.

Если при следующем запуске Tuna выдала новый публичный адрес, обновите hostname в `ALLOWED_HOSTS` и URL сервера в настройках Callback API ВКонтакте.

Для остановки туннеля нажмите `Ctrl+C` в терминале, где запущена Tuna.

Официальная документация: [HTTP-туннели Tuna](https://tuna.am/docs/tunnels/http/).

### 7. Локальная проверка webhook через cURL

После подключения маршрута Callback API отправьте тестовый POST-запрос:

```bash
curl -X POST http://127.0.0.1:8000/api/vk-callback/ \
  -H "Content-Type: application/json" \
  -d '{"type":"confirmation","group_id":123456789,"secret":"your_callback_secret"}'
```

Замените:

- `123456789` на ID тестового сообщества;
- `your_callback_secret` на значение `VK_CALLBACK_SECRET` из `.env`.

При успешной обработке события `confirmation` сервер должен вернуть значение `VK_CONFIRMATION_TOKEN`.

Для проверки через публичный адрес CloudPub замените `http://127.0.0.1:8000` на выданный HTTPS-адрес.

### 8. Возможные проблемы

- **DisallowedHost:** проверьте, что hostname туннеля добавлен в `ALLOWED_HOSTS`.
- **404 Not Found:** проверьте подключение маршрутов приложения `support` в корневом `urls.py` и правильность пути webhook.
- **Connection refused:** убедитесь, что Django запущен на `127.0.0.1:8000`.
- **Неверный ответ на confirmation:** проверьте `VK_CONFIRMATION_TOKEN`, `VK_CALLBACK_SECRET` и ID сообщества.

**Важно:** `.env` содержит секретные данные и не должен попадать в Git.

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
