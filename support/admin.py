from django.contrib import admin
# from .models import Tiket, Messege


class MessegeAdmin(admin.ModelAdmin):
    pass


@admin.register(Tiket)
class TicketAdmin(admin.ModelAdmin):
    # Список: псевдоним клиента, статус, оператор, дата
    list_display = ('id', 'client_alias', 'status', 'data', 'created_at')
    list_display_links = ('client_alias',)
    list_filter = ('status', 'operator', 'created_at')

    pass
