from django.urls import path
from . import views

urlpatterns = [
    path("", views.root_redirect, name="root"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("transactions/", views.transactions_view, name="transactions"),
    path("transactions/export/", views.export_csv_view, name="export_csv"),
    path("transactions/add/", views.add_transaction_view, name="add_transaction"),
    path("transactions/edit/<int:txn_id>/", views.edit_transaction_view, name="edit_transaction"),
    path("transactions/delete/<int:txn_id>/", views.delete_transaction_view, name="delete_transaction"),
    path("api/summary/", views.api_summary_view, name="api_summary"),
]
