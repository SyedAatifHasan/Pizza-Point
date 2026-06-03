"""
URL configuration for foododering project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.views.generic import RedirectView

from products.views import *
from products.payment_views import (
    payment_select, cod_place_order,
    esewa_initiate, esewa_verify,
    khalti_initiate, khalti_verify,
    payment_failed,
)

urlpatterns = [
    path('accounts/login/', RedirectView.as_view(url='/login/', permanent=False)),
    path('accounts/signup/', RedirectView.as_view(url='/register/', permanent=False)),
    path('admin/', admin.site.urls),
    path('accounts/', include('allauth.urls')),
    path('', home, name='home'),
    # Customer notifications (existing — unchanged URL)
    path('notifications/', notifications_view, name='notifications'),
    path('notifications/dismiss/<int:notif_id>/', dismiss_notification, name='dismiss_notification'),
    path('notifications/json/', notifications_json, name='notifications_json'),
    path('notifications/mark-read/', mark_notifications_read, name='mark_notifications_read'),

    # Admin notifications (new)
    path('admin-panel/notifications/', admin_notifications, name='admin_notifications'),

    # Delivery notifications (new)
    path('delivery/notifications/', delivery_notifications, name='delivery_notifications'),
    path('pizza/<uuid:pizza_uid>/', pizza_detail, name='pizza_detail'),
    path('review/delete/<int:uid>/', delete_review, name='delete_review'),
    path('add-cart/<pizza_uid>/', add_cart, name='add_cart'),
    path('cart/', cart, name='cart'),
    path('remove-cart/<cart_item_uid>/', remove_cart_items, name='remove_cart_items'),
    path('increase-cart/<cart_item_uid>/', increase_cart_item, name='increase_cart_item'),
    path('order-now/', order_now, name='order_now'),
    path('order/success/', order_success, name='order_success'),
    path('profile/', profile_page, name='profile'),
    path('user_profile/', profile_view, name='user_profile'),
    path('user_orders/', orders, name='orders'),
    path('verify-order/<uuid:cart_uid>/', verify_order_otp, name='verify_order'),
    path('payment/select/<uuid:cart_uid>/', payment_select, name='payment_select'),
    path('payment/cod/<uuid:cart_uid>/', cod_place_order, name='cod_place_order'),
    path('payment/esewa/initiate/<uuid:cart_uid>/', esewa_initiate, name='esewa_initiate'),
    path('payment/esewa/verify/', esewa_verify, name='esewa_verify'),
    path('payment/khalti/initiate/<uuid:cart_uid>/', khalti_initiate, name='khalti_initiate'),
    path('payment/khalti/verify/', khalti_verify, name='khalti_verify'),
    path('admin-panel/cod/toggle/<int:order_id>/', toggle_cod_collected, name='toggle_cod_collected'),
    path('payment/failed/', payment_failed, name='payment_failed'),
    path('delivery/login/', delivery_login, name='delivery_login'),
    path('delivery/delivery_dashboard/', delivery_dashboard, name='delivery_dashboard'),
    path('delivery/mark-delivered/<str:cart_uid>/', mark_delivered, name='mark_delivered'),
    path('admin-panel/login/', admin_login_page, name='admin_login'),
    path('admin-panel/admin_dashboard/', admin_dashboard, name='admin_dashboard'),
    path('admin-panel/manage-delivery/', manage_delivery, name='manage_delivery'),
    path('admin-panel/toggle-delivery/<int:pk>/', toggle_delivery_status, name='toggle_delivery'),
    path('admin-panel/update-delivery/<int:pk>/', update_delivery_phone, name='update_delivery'),
    path('admin-users/', admin_users, name='admin_users'),
    path('admin-panel/products/', manage_products, name='manage_products'),
    path('admin-panel/add-pizza/', add_pizza, name='add_pizza'),
    path('admin-panel/edit-pizza/<uuid:pizza_uid>/', edit_pizza, name='edit_pizza'),
    path('admin-panel/toggle/<uuid:uid>/', toggle_pizza_status, name='toggle_pizza_status'),
    path('admin-panel/categories/', manage_categories, name='manage_category'),
    path('admin-panel/categories/edit/<uuid:pk>/', edit_category, name='edit_category'),
    path('admin-panel/category/toggle/<uuid:pk>/', toggle_category_status, name='toggle_category_status'),
    path('admin-panel/discounts/', manage_discounts, name='manage_discounts'),
    path('admin-panel/discounts/edit/<int:pk>/', edit_discount, name='edit_discount'),
    path('admin-panel/discounts/toggle/<int:pk>/', toggle_discount_status, name='toggle_discount_status'),
    path('admin-panel/assign-delivery/<uuid:cart_uid>/', assign_delivery, name='assign_delivery'),
    path('admin-panel/order/', admin_orders, name='admin_orders'),
    path('admin-panel/add_delivery_person/', add_delivery_person, name='add_delivery_person'),
    path('verify-otp/<cart_uid>/', verify_order_otp, name='verify_order_otp'),
    path('wishlist/', wishlist_page, name='wishlist_page'),
    path('wishlist/toggle/<uuid:pizza_uid>/', toggle_wishlist, name='toggle_wishlist'),
    path('wishlist/move-to-cart/<uuid:pizza_uid>/', move_to_cart, name='move_to_cart'),
    path('login/', login_page, name='login'),
    path('register/', register_page, name='register'),
    path('logout/', logout_page, name='logout'),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns += staticfiles_urlpatterns()
