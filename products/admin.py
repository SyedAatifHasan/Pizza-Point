from django.contrib import admin
from .models import *
# Register your models here.
from django.contrib import admin
from .models import (
    Profile,
    DeliveryBoy,
    PizzaCategory,
    Discount,
    Pizza,
    Cart,
    CartItems,
    Order,
    Notification,
    Review
)

# -------------------
# Profile Admin
# -------------------
@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'email')
    search_fields = ('user__username', 'phone', 'email')

# -------------------
# DeliveryBoy Admin
# -------------------
@admin.register(DeliveryBoy)
class DeliveryBoyAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('user__username', 'phone')

# -------------------
# Pizza Category Admin
# -------------------
@admin.register(PizzaCategory)
class PizzaCategoryAdmin(admin.ModelAdmin):
    list_display = ('category_name', 'active', 'created_at')
    list_filter = ('active',)
    search_fields = ('category_name',)

# -------------------
# Discount Admin
# -------------------
@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    list_display = ('name', 'percentage', 'active')
    list_filter = ('active',)
    search_fields = ('name',)

# -------------------
# Pizza Admin
# -------------------
@admin.register(Pizza)
class PizzaAdmin(admin.ModelAdmin):
    list_display = ('pizza_name', 'category', 'price', 'get_discounted_price', 'active')
    list_filter = ('category', 'active')
    search_fields = ('pizza_name',)

# -------------------
# Cart Admin
# -------------------
@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('uid', 'user', 'is_paid', 'otp_verified', 'delivery_boy', 'get_cart_total', 'created_at')
    list_filter = ('is_paid', 'otp_verified', 'delivery_boy')
    search_fields = ('uid', 'user__username')

# -------------------
# CartItems Admin
# -------------------
@admin.register(CartItems)
class CartItemsAdmin(admin.ModelAdmin):
    list_display = ('cart', 'pizza', 'quantity', 'get_discounted_total')
    search_fields = ('cart__uid', 'pizza__pizza_name')

# -------------------
# Order Admin
# -------------------
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('cart', 'customer_name', 'status', 'is_paid', 'total_after_discount', 'created_at')
    list_filter = ('status', 'is_paid')
    search_fields = ('customer_name', 'cart__uid')
    
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'notif_type', 'created_at')
    list_filter = ('notif_type',)
    search_fields = ('user__username', 'title')