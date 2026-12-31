from django.db import models


class FAQCategory(models.Model):
    """Категория вопросов и ответов FAQ."""

    name = models.CharField(max_length=128, verbose_name='Название')
    is_active = models.BooleanField(default=True, verbose_name='Активна')

    class Meta:
        verbose_name = 'Категория FAQ'
        verbose_name_plural = 'Категории FAQ'
        ordering = ('name',)

    def __str__(self):
        return self.name
