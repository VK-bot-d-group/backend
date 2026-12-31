from django.contrib import admin

from .models import FAQCategory, FAQItem, Message, Ticket


class MessageInline(admin.TabularInline):
    """История переписки внутри карточки - только чтение"""

    model = Message
    extra = 0
    can_delete = False
    fields = ('created_at', 'is_from_operator', 'text')
    readonly_fields = ('created_at', 'is_from_operator', 'text')
    ordering = ('created_at',)

    def has_add_permission(self, request, obj=None):
        """Запрещает добавлять новые Message через inline"""
        return False

    def has_change_permission(self, request, obj=None):
        """Запрещает редактировать существующие Message через inline"""
        return False


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    """Список тикетов"""

    list_display = ('id', 'client_nickname', 'status', 'operator', 'created_at')
    list_display_links = ('client_nickname',)
    list_filter = ('status', 'operator', 'created_at')
    list_select_related = ('client', 'operator')
    date_hierarchy = 'created_at'
    search_fields = ('client__nickname', 'client__vk_id')
    inlines = (MessageInline,)
    fields = ('client', 'operator', 'status', 'rating', 'created_at')

    @admin.display(description='клиент', ordering='client__nickname')
    def client_nickname(self, obj):
        return obj.client.nickname if obj.client else '—'


@admin.register(FAQCategory)
class FAQCategoryAdmin(admin.ModelAdmin):
    """Список категорий FAQ."""

    list_display = ('name', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name',)


@admin.register(FAQItem)
class FAQItemAdmin(admin.ModelAdmin):
    """Список вопросов FAQ."""

    list_display = (
        'id',
        'question_preview',
        'category',
        'is_published',
        'shown_count',
        'helpful_count',
        'not_helpful_count',
    )
    list_filter = ('is_published', 'category', 'category__is_active')
    search_fields = ('question', 'answer', 'keywords')
    list_select_related = ('category',)

    @admin.display(description='вопрос', ordering='question')
    def question_preview(self, obj):
        return obj.question[:80]
