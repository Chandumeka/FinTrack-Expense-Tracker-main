from django.contrib import admin
from .models import Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("user", "type", "category", "amount", "txn_date")
    list_filter = ("type", "category")
    search_fields = ("note", "user__email")
    date_hierarchy = "txn_date"
