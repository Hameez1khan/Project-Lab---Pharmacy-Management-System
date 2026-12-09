from django.urls import path
from core import views
from core import inventory_views as inventory
from core import sales_views as sales
from core import purchasing_views as purchases
from core import report_views
from core import data_views

urlpatterns = [path("", report_views.dashboard, name="home"), path("login/", views.login_view, name="login"),
    path("data/jobs/",data_views.start_job,name="start_job"),
    path("data/jobs/<str:job_id>/",data_views.job_status,name="job_status"),
    path("data/jobs/<str:job_id>/download/",data_views.job_download,name="job_download"),
    path("logout/", views.logout_view, name="logout"), path("language/", views.language_view, name="language"),
    path("settings/", views.settings_view, name="settings"), path("users/", views.users_view, name="users"),
    path("users/<int:pk>/edit/", views.user_edit, name="user_edit"),
    path("users/<int:pk>/password/", views.user_password_reset, name="user_password_reset"),
    path("api/session/", views.session_view, name="session"),
    path("products/", inventory.products, name="products"),
    path("products/<int:pk>/", inventory.product_detail, name="product_detail"),
    path("products/new/", inventory.product_edit, name="product_new"),
    path("products/<int:pk>/edit/", inventory.product_edit, name="product_edit"),
    path("batches/", inventory.batches, name="batches"),
    path("batches/<int:pk>/", inventory.batch_detail, name="batch_detail"),
    path("batches/new/", inventory.batch_edit, name="batch_new"),
    path("batches/<int:pk>/edit/", inventory.batch_edit, name="batch_edit"),
    path("batches/<int:pk>/adjust/", inventory.adjustment, name="adjustment"),
    path("inventory/<str:kind>/<int:pk>/archive/", inventory.archive, name="archive"),
    path("audit/", inventory.audit_history, name="audit"),
    path("pos/",sales.pos,name="pos"), path("pos/cart/",sales.cart_update,name="cart_update"),
    path("pos/checkout/",sales.finalize,name="checkout"), path("sales/",sales.sales_history,name="sales"),
    path("sales/<int:pk>/delete/",sales.delete_sale,name="delete_sale"),
    path("sales/<int:pk>/receipt/",sales.receipt,name="receipt"),path("sales/<int:pk>/return/",sales.return_view,name="return_sale"),
    path("returns/",sales.returns_history,name="returns"),path("returns/<int:pk>/",sales.return_receipt,name="return_receipt"),
    path("prescriptions/",sales.prescriptions,name="prescriptions"),
    path("prescriptions/<int:pk>/download/",sales.prescription_download,name="prescription_download"),
    path("purchasing/",purchases.orders,name="orders"),
    path("purchasing/orders/new/",purchases.order_edit,name="order_new"),
    path("purchasing/orders/<int:pk>/",purchases.order_detail,name="order_detail"),
    path("purchasing/orders/<int:pk>/edit/",purchases.order_edit,name="order_edit"),
    path("purchasing/orders/<int:pk>/status/",purchases.order_status,name="order_status"),
    path("purchasing/orders/<int:order_id>/receive/",purchases.receive,name="order_receive"),
    path("purchasing/receive/",purchases.receive,name="receive"),
    path("purchasing/deliveries/",purchases.deliveries,name="deliveries"),
    path("purchasing/deliveries/<int:pk>/",purchases.delivery_detail,name="delivery_detail"),
    path("purchasing/suppliers/",purchases.suppliers,name="suppliers"),
    path("purchasing/suppliers/new/",purchases.supplier_edit,name="supplier_new"),
    path("purchasing/suppliers/<int:pk>/edit/",purchases.supplier_edit,name="supplier_edit"),
    path("purchasing/reorder/",purchases.reorder,name="reorder"),path("reports/",report_views.reports,name="reports")]
