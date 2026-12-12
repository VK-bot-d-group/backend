from django.contrib import admin

from .models import Ticket, Message


class MessageInline(admin.TabularInline):
    """История переписки внутри карточки - только чтение"""

    model = Message
    extra = 0
    can_delete = False
    fields = ('created_at', 'author', 'text')
    readonly_fields = ('created_at', 'author', 'text')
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

    list_display = ('id', 'client_alias', 'status', 'operator', 'created_at')
    list_display_links = ('client_alias',)
    list_filter = ('status', 'operator', 'created_at')
    list_select_related = ('client', 'operator')
    date_hierarchy = 'created_at'
    search_fields = (
        'client__username',
        'client__first_name',
        'client__last_name'
    )
    inlines = (MessageInline,)
    fields = ('client', 'operator', 'status', 'created_at')
    autocomplete_fields = ('client', 'operator')
    readonly_fields = ('created_at',)

    @admin.display(description='клиент', ordering='client__username')
    def client_alias(self, obj):
        """Возвращает псевдоним клиента для отображения в списке тикетов."""
        user = obj.client
        if not user:
            return '—'
        return user.get_full_name() or user.get_username()
