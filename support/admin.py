from django import forms
from django.contrib import admin, messages

from .models import Message, Ticket
from .services.vk_sender import VKBotService

ANSWER_TEXT_MAX_LENGTH = 9000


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


class TicketWithOperatorAnswerForm(forms.ModelForm):
    """Изменяет форму TicketAdmin.

    Добавляя в форму поле для ответа оператора,
    не предусмотенное моделью Ticket.
    """

    class Meta:
        model = Ticket
        fields = '__all__'

    answer_text = forms.CharField(
        max_length=ANSWER_TEXT_MAX_LENGTH,
        widget=forms.Textarea(attrs={'rows': '10'}),
        required=False,
        label='Ответ оператора',
    )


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
    fields = ('client', 'operator', 'status', 'created_at', 'answer_text')
    readonly_fields = ('created_at',)
    form = TicketWithOperatorAnswerForm

    @admin.display(description='клиент', ordering='client__nickname')
    def client_nickname(self, obj):
        return obj.client.nickname if obj.client else '—'

    def save_model(self, request, obj, form, change):
        """Переопределяет метод save_model.
        Сохраняет объект модели Ticket.
        Отправляет ответ оператора клиенту в ВК.
        При удачной отправке:
        - ответ оператора сохраняется в качестве объекта модели Message,
        - если статус тикет OPEN, то статус тикета автоматически меняется на
        IN PROGRESS,
        - если модератор не назначил оператора, а решил ответить сам,
        оператором назначается пользователь-модератор.
        При ошибке:
        - оператор видит предупреждение,
        - сообщение не сохраняется,
        - автоизменение статуса и оператора не происходит.
        """
        super().save_model(request, obj, form, change)
        text = form.cleaned_data['answer_text']
        if not text:
            return
        if VKBotService().send_vk_message(obj.client.vk_id, text):
            obj.messages.create(
                text=text,
                is_from_operator=True,
            )
            update_fields = []
            if obj.status == Ticket.Status.OPEN:
                obj.status = Ticket.Status.IN_PROGRESS
                update_fields.append('status')
            if not obj.operator:
                obj.operator = request.user
                update_fields.append('operator')
            if update_fields:
                obj.save(update_fields=update_fields)
            self.message_user(request, 'Ответ отправлен')
        else:
            self.message_user(
                request, 'Не удалось отправить ответ в ВК.', level=messages.WARNING
            )
