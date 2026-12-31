from django.db import models

from .faq_category import FAQCategory


class FAQItem(models.Model):
    """Вопрос и ответ из базы FAQ."""

    category = models.ForeignKey(
        FAQCategory,
        on_delete=models.PROTECT,
        related_name='items',
        verbose_name='Категория',
    )
    question = models.TextField(verbose_name='Вопрос')
    answer = models.TextField(verbose_name='Ответ')
    keywords = models.CharField(
        max_length=256,
        blank=True,
        default='',
        verbose_name='Ключевые слова',
    )
    is_published = models.BooleanField(default=False, verbose_name='Опубликован')
    shown_count = models.PositiveIntegerField(default=0, verbose_name='Показов')
    helpful_count = models.PositiveIntegerField(default=0, verbose_name='Помогло')
    not_helpful_count = models.PositiveIntegerField(
        default=0, verbose_name='Не помогло'
    )

    class Meta:
        verbose_name = 'Вопрос FAQ'
        verbose_name_plural = 'Вопросы FAQ'
        ordering = ('id',)

    def __str__(self):
        return self.question
