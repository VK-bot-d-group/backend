"""Команда загрузки первичных данных FAQ из JSON."""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from support.models import FAQCategory, FAQItem

PLACEHOLDER_PREFIX = '[ЗАГЛУШКА]'
DEFAULT_DATA_PATH = Path(settings.BASE_DIR) / 'support' / 'data' / 'faq.json'


def clear_placeholders() -> tuple[int, int]:
    """Удаляет категории и вопросы FAQ с меткой заглушки."""
    with transaction.atomic():
        items_deleted, _ = FAQItem.objects.filter(
            question__startswith=PLACEHOLDER_PREFIX
        ).delete()
        categories = FAQCategory.objects.filter(
            name__startswith=PLACEHOLDER_PREFIX,
            items__isnull=True,
        ).distinct()
        categories_deleted = categories.count()
        categories.delete()

    return categories_deleted, items_deleted


def load_faq(path: Path) -> tuple[int, int, int, int]:
    """Загружает категории и вопросы FAQ из JSON и возвращает счётчики."""
    try:
        with path.open(encoding='utf-8') as file:
            payload = json.load(file)
    except FileNotFoundError as exc:
        raise CommandError(f'Файл не найден: {path}') from exc
    except json.JSONDecodeError as exc:
        raise CommandError(f'Некорректный JSON в {path}: {exc}') from exc

    categories_total = 0
    categories_created = 0
    items_total = 0
    items_created = 0

    with transaction.atomic():
        for category_data in payload:
            category, created = FAQCategory.objects.update_or_create(
                name=category_data['category'],
                defaults={'is_active': category_data.get('is_active', True)},
            )
            categories_total += 1
            categories_created += int(created)

            for item_data in category_data.get('items', []):
                _, item_created = FAQItem.objects.update_or_create(
                    category=category,
                    question=item_data['question'],
                    defaults={
                        'answer': item_data['answer'],
                        'keywords': item_data.get('keywords', ''),
                        'is_published': item_data.get('is_published', False),
                    },
                )
                items_total += 1
                items_created += int(item_created)

    return categories_total, categories_created, items_total, items_created


class Command(BaseCommand):
    """Загружает первичные данные FAQ или удаляет заглушки."""

    help = (
        'Загружает категории и вопросы FAQ из JSON; '
        'с --clear удаляет только записи с меткой заглушки.'
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Только удалить категории и вопросы с меткой заглушки.',
        )
        parser.add_argument(
            'path',
            nargs='?',
            default=str(DEFAULT_DATA_PATH),
            help='Путь к JSON-файлу FAQ (по умолчанию support/data/faq.json).',
        )

    def handle(self, *args: object, **options: object) -> None:
        if options['clear']:
            categories_deleted, items_deleted = clear_placeholders()
            self.stdout.write(
                self.style.SUCCESS(
                    f'Удалено заглушек FAQ: категорий — {categories_deleted}, '
                    f'вопросов — {items_deleted}.'
                )
            )
            return

        categories_total, categories_created, items_total, items_created = load_faq(
            Path(options['path'])
        )
        self.stdout.write(
            self.style.SUCCESS(
                f'Загружено категорий: {categories_total} '
                f'(новых — {categories_created}), вопросов: {items_total} '
                f'(новых — {items_created}).'
            )
        )
