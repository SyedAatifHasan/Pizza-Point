from django.http import JsonResponse
from django.core.paginator import Paginator
from django.shortcuts import redirect, render, get_object_or_404
from django.contrib.auth.models import User
from django.contrib import messages
from products.models import *
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate, logout
from django.db.models import Q, Sum, F, Count, Avg
from django.contrib.admin.views.decorators import staff_member_required
from .forms import *
from .utils import send_order_otp_email

# ─────────────────────────────────────────────
#  ADMIN PANEL
# ─────────────────────────────────────────────
@staff_member_required
def manage_products(request):
    pizzas = Pizza.objects.all()
    categories = PizzaCategory.objects.all()
    context = {"pizzas": pizzas, "categories": categories, "page": "Manage Products"}
    return render(request, "admin-panel/manage_products.html", context)


@login_required(login_url='login')
def admin_users(request):
    if not request.user.is_staff:
        messages.error(request, "You are not authorized.")
        return redirect('home')

    role = request.GET.get('role', 'all')
    users = User.objects.filter(is_staff=False).order_by('-date_joined')

    if role == 'delivery':
        users = users.filter(deliveryboy__isnull=False)
    elif role == 'customer':
        users = users.filter(deliveryboy__isnull=True)

    context = {
        'users': users,
        'role': role,
        'total_users': users.count()
    }
    return render(request, 'admin-panel/admin_users.html', context)


@staff_member_required
def add_pizza(request):
    if request.method == "POST":
        form = PizzaForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Pizza added successfully!")
            return redirect('manage_products')
    else:
        form = PizzaForm()
        form.fields['category'].queryset = PizzaCategory.objects.filter(active=True)
        form.fields['discount'].queryset = Discount.objects.filter(active=True)
    return render(request, "admin-panel/add_edit_pizza.html", {"form": form, "action": "Add"})


def manage_categories(request):
    categories = PizzaCategory.objects.all()
    if request.method == "POST":
        form = PizzaCategoryForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Category added successfully!")
            return redirect('/admin-panel/categories/')
    else:
        form = PizzaCategoryForm()
    return render(request, "admin-panel/manage_categories.html", {
        "categories": categories, "form": form, "page": "Manage Categories"
    })


@staff_member_required
def toggle_category_status(request, pk):
    category = get_object_or_404(PizzaCategory, uid=pk)
    category.active = not category.active
    category.save()
    messages.success(request, f"Category '{category.category_name}' status updated!")
    return redirect('manage_category')


def edit_category(request, pk):
    category = get_object_or_404(PizzaCategory, uid=pk)
    if request.method == "POST":
        form = PizzaCategoryForm(request.POST, instance=category)
        if form.is_valid():
            form.save()
            messages.success(request, "Category updated successfully!")
            return redirect('manage_category')
    else:
        form = PizzaCategoryForm(instance=category)
    return render(request, "admin-panel/edit_category.html", {"form": form, "category": category})


def manage_discounts(request):
    discounts = Discount.objects.all()
    if request.method == "POST":
        form = DiscountForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Discount added successfully!")
            return redirect('/admin-panel/discounts/')
    else:
        form = DiscountForm()
    return render(request, "admin-panel/manage_discounts.html", {"discounts": discounts, "form": form})


@staff_member_required
def toggle_discount_status(request, pk):
    discount = get_object_or_404(Discount, id=pk)
    discount.active = not discount.active
    discount.save()
    messages.success(request, f"Discount '{discount.name}' status updated!")
    return redirect('manage_discounts')


def edit_discount(request, pk):
    discount = get_object_or_404(Discount, id=pk)
    if request.method == "POST":
        form = DiscountForm(request.POST, instance=discount)
        if form.is_valid():
            form.save()
            messages.success(request, "Discount updated successfully!")
            return redirect('manage_discounts')
    else:
        form = DiscountForm(instance=discount)
    return render(request, "admin-panel/edit_discount.html", {"form": form, "discount": discount})


@staff_member_required
def edit_pizza(request, pizza_uid):
    pizza = get_object_or_404(Pizza, uid=pizza_uid)
    if request.method == "POST":
        form = PizzaForm(request.POST, request.FILES, instance=pizza)
        if form.is_valid():
            form.save()
            messages.success(request, "Pizza updated successfully!")
            return redirect('manage_products')
    else:
        form = PizzaForm(instance=pizza)
        form.fields['category'].queryset = PizzaCategory.objects.filter(active=True)
        form.fields['discount'].queryset = Discount.objects.filter(active=True)
    return render(request, "admin-panel/add_edit_pizza.html", {"form": form, "action": "Edit"})


@staff_member_required
def toggle_pizza_status(request, uid):
    pizza = get_object_or_404(Pizza, uid=uid)
    pizza.active = not pizza.active
    pizza.save()
    status = "activated" if pizza.active else "deactivated"
    messages.success(request, f"Pizza '{pizza.pizza_name}' has been {status}.")
    return redirect('manage_products')

@staff_member_required(login_url='admin-panel/login/')
def admin_dashboard(request):
    from django.utils import timezone
    from datetime import timedelta
    import json
    from django.core.serializers.json import DjangoJSONEncoder
    from django.db.models.functions import TruncDate

    today = timezone.now().date()
    this_month_start = today.replace(day=1)

    # ── ORDER STATS ───────────────────────────────────────────────────────────
    total_orders            = Order.objects.count()
    pending_orders          = Order.objects.filter(status='PENDING').count()
    out_for_delivery_orders = Order.objects.filter(status='OUT_FOR_DELIVERY').count()
    delivered_orders        = Order.objects.filter(status='DELIVERED').count()
    orders_this_month       = Order.objects.filter(created_at__date__gte=this_month_start).count()
    orders_today            = Order.objects.filter(created_at__date=today).count()

    # ── REVENUE ───────────────────────────────────────────────────────────────
    total_revenue = Order.objects.filter(
        payment_status='COMPLETED'
    ).aggregate(total=Sum('total_after_discount'))['total'] or 0

    revenue_this_month = Order.objects.filter(
        payment_status='COMPLETED',
        created_at__date__gte=this_month_start
    ).aggregate(total=Sum('total_after_discount'))['total'] or 0

    revenue_today = Order.objects.filter(
        payment_status='COMPLETED',
        created_at__date=today
    ).aggregate(total=Sum('total_after_discount'))['total'] or 0

    paid_order_count = Order.objects.filter(payment_status='COMPLETED').count()
    avg_order_value  = (total_revenue / paid_order_count) if paid_order_count else 0

    # ── USER / DELIVERY STATS ─────────────────────────────────────────────────
    total_users            = User.objects.filter(is_superuser=False, is_staff=False).count()
    assigned_orders        = Cart.objects.filter(delivery_boy__isnull=False).count()
    unassigned_orders      = Cart.objects.filter(delivery_boy__isnull=True, is_paid=True).count()
    total_delivery_boys    = DeliveryBoy.objects.filter(is_active=True).count()
    otp_verified_count     = Cart.objects.filter(otp_verified=True).count()
    pending_delivery_count = Cart.objects.filter(is_paid=True, otp_verified=False).count()

    # ── COD STATS ─────────────────────────────────────────────────────────────
    cod_orders_qs    = Order.objects.filter(payment_method='COD', status='DELIVERED')
    cod_orders_count = cod_orders_qs.count()
    cod_pending      = cod_orders_qs.filter(payment_status='PENDING').count()

    cod_collected_total = (
        cod_orders_qs
        .filter(payment_status='COMPLETED')
        .aggregate(total=Sum('paid_amount'))['total'] or 0
    )
    cod_expected_total = (
        cod_orders_qs
        .filter(payment_status='COMPLETED')
        .aggregate(total=Sum('total_after_discount'))['total'] or 0
    )
    cod_variance_amount = cod_collected_total - cod_expected_total

    cod_pending_orders = (
        Order.objects
        .filter(payment_method='COD', status='DELIVERED')
        .select_related('cart', 'cart__delivery_boy', 'cart__delivery_boy__user')
        .order_by('-created_at')
    )

    # ── CATALOGUE HEALTH ──────────────────────────────────────────────────────
    total_products    = Pizza.objects.count()
    active_products   = Pizza.objects.filter(active=True).count()
    inactive_products = Pizza.objects.filter(active=False).count()
    total_categories  = PizzaCategory.objects.count()
    active_discounts  = Discount.objects.filter(active=True).count()
    expired_discounts = Discount.objects.filter(active=False).count()

    # ── RIDER LEADERBOARD ─────────────────────────────────────────────────────
    # Count delivered carts per delivery boy and sum COD collected
    rider_stats = (
        DeliveryBoy.objects
        .filter(is_active=True)
        .annotate(
            total_delivered=Count(
                'cart',
                filter=Q(cart__otp_verified=True)
            ),
            cod_collected=Sum(
                'cart__order__paid_amount',
                filter=Q(
                    cart__otp_verified=True,
                    cart__order__payment_method='COD',
                    cart__order__payment_status='COMPLETED'
                )
            )
        )
        .select_related('user')
        .order_by('-total_delivered')[:8]
    )

    # Build a plain list with simple key names (dicts don't support dot-access for __ keys)
    rider_stats_list = [
        {
            'username': r.user.username,
            'total_delivered': r.total_delivered,
            'cod_collected': r.cod_collected or 0,
        }
        for r in rider_stats
    ]

    # ── DISCOUNT USAGE ────────────────────────────────────────────────────────
    # For each discount, count how many pizzas using it were sold and total savings
    discount_usage = []
    for discount in Discount.objects.all().order_by('-active'):
        pizzas_with_discount = Pizza.objects.filter(discount=discount)
        usage_count = (
            CartItems.objects
            .filter(cart__is_paid=True, pizza__discount=discount, quantity__gt=0)
            .aggregate(total=Sum('quantity'))['total'] or 0
        )
        # Savings = (original price - discounted price) * qty sold
        total_saved = 0
        for pizza in pizzas_with_discount:
            qty_sold = (
                CartItems.objects
                .filter(cart__is_paid=True, pizza=pizza, quantity__gt=0)
                .aggregate(total=Sum('quantity'))['total'] or 0
            )
            saving_per_unit = pizza.price - pizza.get_discounted_price()
            total_saved += saving_per_unit * qty_sold

        discount_usage.append({
            'code': getattr(discount, 'code', None) or discount.name,
            'name': discount.name,
            'is_active': discount.active,
            'usage_count': usage_count,
            'total_saved': round(total_saved, 2),
        })

    # ── PAYMENT METHOD BREAKDOWN ──────────────────────────────────────────────
    payment_qs = (
        Order.objects
        .filter(payment_status='COMPLETED')
        .values('payment_method')
        .annotate(count=Count('id'), revenue=Sum('total_after_discount'))
        .order_by('-count')
    )
    payment_data = list(payment_qs)

    # Add share percentage to each row
    total_completed = sum(p['count'] for p in payment_data) or 1
    for p in payment_data:
        p['share_pct'] = round((p['count'] / total_completed) * 100)

    # ── SALES DATA ────────────────────────────────────────────────────────────
    item_sales = (
        CartItems.objects
        .filter(cart__is_paid=True, quantity__gt=0)
        .values('pizza__pizza_name', 'pizza__price')
        .annotate(
            total_qty=Sum('quantity'),
            total_revenue=Sum(F('quantity') * F('pizza__price'))
        )
        .order_by('-total_qty')
    )

    # Add revenue_pct for progress bars (relative to top item)
    item_sales_list = list(item_sales)
    max_revenue = max((i['total_revenue'] or 0 for i in item_sales_list), default=1) or 1
    for item in item_sales_list:
        item['revenue_pct'] = round(((item['total_revenue'] or 0) / max_revenue) * 100)

    category_sales = (
        CartItems.objects
        .filter(cart__is_paid=True, quantity__gt=0)
        .values('pizza__category__category_name')
        .annotate(
            total_qty=Sum('quantity'),
            total_revenue=Sum(F('quantity') * F('pizza__price'))
        )
        .order_by('-total_revenue')
    )
    category_data = list(category_sales)

    # ── TOP CUSTOMERS ─────────────────────────────────────────────────────────
    loyal_users = (
        Order.objects.values('customer_name')
        .annotate(total_orders=Count('id'), total_spent=Sum('total_after_discount'))
        .order_by('-total_orders')[:8]
    )
    top_spenders = (
        Order.objects.values('customer_name')
        .annotate(total_orders=Count('id'), total_spent=Sum('total_after_discount'))
        .order_by('-total_spent')[:8]
    )

    # ── DAILY CHART ───────────────────────────────────────────────────────────
    daily = (
        Order.objects
        .filter(created_at__date__gte=this_month_start)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(count=Count('id'))
        .order_by('day')
    )
    daily_data = list(daily)

    # ── LATEST ORDERS ─────────────────────────────────────────────────────────
    latest_orders = Order.objects.select_related('cart').order_by('-created_at')[:5]
    latest_order_details = []
    for order in latest_orders:
        cart = order.cart
        cart_items = cart.cart_items.filter(quantity__gt=0) if cart else []
        for item in cart_items:
            latest_order_details.append({
                'order': order,
                'cart': cart,
                'pizza_name': item.pizza.pizza_name,
                'pizza_image': item.pizza.images.url if item.pizza.images else None,
                'quantity': item.quantity,
                'discounted_price': item.pizza.get_discounted_price(),
                'is_paid': cart.is_paid if cart else False,
                'otp_verified': cart.otp_verified if cart else False,
                'delivery_boy': cart.delivery_boy if cart else None,
            })

    context = {
        "page": "Admin Dashboard",
        # order stats
        "total_orders": total_orders,
        "pending_orders": pending_orders,
        "out_for_delivery_orders": out_for_delivery_orders,
        "delivered_orders": delivered_orders,
        "orders_this_month": orders_this_month,
        "orders_today": orders_today,
        # revenue
        "total_revenue": total_revenue,
        "revenue_this_month": revenue_this_month,
        "revenue_today": revenue_today,
        "avg_order_value": round(avg_order_value, 2),
        # delivery
        "total_users": total_users,
        "assigned_orders": assigned_orders,
        "unassigned_orders": unassigned_orders,
        "total_delivery_boys": total_delivery_boys,
        "otp_verified_count": otp_verified_count,
        "pending_delivery_count": pending_delivery_count,
        # COD
        "cod_orders_count": cod_orders_count,
        "cod_pending": cod_pending,
        "cod_collected_total": cod_collected_total,
        "cod_variance_amount": cod_variance_amount,
        "cod_pending_orders": cod_pending_orders,
        # catalogue health  ← NEW
        "total_products": total_products,
        "active_products": active_products,
        "inactive_products": inactive_products,
        "total_categories": total_categories,
        "active_discounts": active_discounts,
        "expired_discounts": expired_discounts,
        # rider leaderboard  ← NEW
        "rider_stats": rider_stats_list,
        # discount usage  ← NEW
        "discount_usage": discount_usage,
        # payment breakdown with share %  ← NEW
        "payment_breakdown": payment_data,
        # sales tables
        "latest_orders": latest_order_details,
        "item_sales": item_sales_list,
        "category_sales": category_sales,
        "loyal_users": loyal_users,
        "top_spenders": top_spenders,
        # chart JSON
        "daily_json": json.dumps(daily_data, cls=DjangoJSONEncoder),
        "category_json": json.dumps(category_data, cls=DjangoJSONEncoder),
        "payment_json": json.dumps(payment_data, cls=DjangoJSONEncoder),
    }
    return render(request, "admin-panel/admin_dashboard.html", context)
# ────────────────
#  COD COLLECTION 
# ────────────────
@staff_member_required
def toggle_cod_collected(request, order_id):
    from django.http import JsonResponse

    order = get_object_or_404(Order, id=order_id, payment_method='COD')

    if request.method == 'POST':
        new_state = not (order.payment_status == 'COMPLETED')
        order.payment_status = 'COMPLETED' if new_state else 'PENDING'
        order.is_paid = new_state  # ← add this line
        order.save()

        if order.cart:
            order.cart.is_paid = new_state
            order.cart.save()

        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'success': True, 'is_paid': new_state})

    return redirect('admin_dashboard')
@staff_member_required
def manage_delivery(request):
    delivery_persons = DeliveryBoy.objects.select_related('user')
    return render(request, 'admin-panel/manage_delivery.html', {
        'delivery_persons': delivery_persons, "page": "Manage Delivery"
    })


@staff_member_required
def assign_delivery(request, cart_uid):
    cart = get_object_or_404(Cart, uid=cart_uid)
    if request.method == "POST":
        form = AssignDeliveryForm(request.POST, instance=cart)
        if form.is_valid():
            cart = form.save()
            total = sum(
                item.pizza.get_discounted_price() * item.quantity
                for item in cart.cart_items.filter(quantity__gt=0)
            )
            items_snapshot = [
                {
                    'pizza_name': item.pizza.pizza_name,
                    'quantity': item.quantity,
                    'price': item.pizza.price,
                    'discounted_price': item.pizza.get_discounted_price(),
                }
                for item in cart.cart_items.filter(quantity__gt=0)
            ]
            order, created = Order.objects.get_or_create(
                cart_id=cart.uid,
                defaults={
                    'user': cart.user,
                    'customer_name': cart.user.username if cart.user else "Guest",
                    'address': cart.user.profile.address if cart.user and hasattr(cart.user, 'profile') else "N/A",
                    'status': 'OUT_FOR_DELIVERY',
                    'total_after_discount': total,
                    'cart_items_data': items_snapshot,
                    'payment_method': 'COD',
                }
            )
            if not created:
                order.status = 'OUT_FOR_DELIVERY'
                order.total_after_discount = total
                if not order.cart_items_data:
                    order.cart_items_data = items_snapshot
                order.save()
            # notify delivery boy
            if cart.delivery_boy and cart.delivery_boy.user:

                Notification.objects.create(
                    user=cart.delivery_boy.user,
                    notif_type='info',
                    title='New Delivery Assigned 🚴',
                    message=(
                        f'Order #{order.id} for {order.customer_name} at {order.address}. '
                        f'Total: Rs. {order.total_after_discount}'
                    ),
                    link='/delivery/delivery_dashboard/',
                )

                # Email the delivery boy
                try:
                    from django.core.mail import send_mail
                    from django.conf import settings
                    delivery_email = cart.delivery_boy.user.email
                    if delivery_email:
                        send_mail(
                            subject=f'New Delivery Assigned — {order.customer_name}',
                            message=(
                                f'Hi {cart.delivery_boy.user.username},\n\n'
                                f'You have been assigned a new delivery.\n\n'
                                f'━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
                                f'  Customer : {order.customer_name}\n'
                                f'  Address  : {order.address}\n'
                                f'  Total    : Rs. {order.total_after_discount}\n'
                                f'━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n'
                                f'Check your dashboard:\n'
                                f'http://127.0.0.1:8000/delivery/delivery_dashboard/\n\n'
                                f'Pizza Point Team'
                            ),
                            from_email=settings.DEFAULT_FROM_EMAIL,
                            recipient_list=[delivery_email],
                            fail_silently=True,
                        )
                except Exception as e:
                    print(f"Delivery assignment email failed: {e}")

            # ── Notify the customer that delivery has been assigned ──
            if cart.user:
                delivery_boy_phone = ''
                try:
                    delivery_boy_phone = cart.delivery_boy.phone if cart.delivery_boy else ''
                except Exception:
                    pass

                Notification.objects.create(
                    user=cart.user,
                    notif_type='info',
                    title='🚴 Delivery Person Assigned!',
                    message=(
                        f'Your order #{order.id} is out for delivery! '
                        f'Delivery person: {cart.delivery_boy.user.username}'
                        f'{" | Contact: " + delivery_boy_phone if delivery_boy_phone else ""}. '
                        f'Please keep your OTP ready.'
                    ),
                    otp=cart.otp or '',
                    link='/orders/',
                )

            messages.success(request, "Delivery person assigned and order updated!")
            return redirect('/admin-panel/order/')
    else:
        form = AssignDeliveryForm(instance=cart)
    return render(request, "admin-panel/assign_delivery.html", {"form": form, "cart": cart})

# ─────────────────────────────────────────────
#  NOTIFICATIONS
# ─────────────────────────────────────────────

@login_required
def notifications_json(request):
    notifications = Notification.objects.filter(
        user=request.user
    ).order_by('-created_at')[:15]

    data = [{
        'id': n.id,
        'title': n.title,
        'message': n.message,
        'notif_type': n.notif_type,
        'is_read': n.is_read,
        'otp': n.otp,
        'link': n.link,
        'image_url': n.image_url,
        'created_at': n.created_at.isoformat(),
    } for n in notifications]

    return JsonResponse({'notifications': data})


def _notifications_view(request, base_template):
    """Shared logic used by all three role-specific notification views."""
    notifications = Notification.objects.filter(user=request.user)

    active_tab = request.GET.get('tab', 'all')
    if active_tab != 'all':
        notifications = notifications.filter(notif_type=active_tab)

    if request.GET.get('mark_all_read'):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        # preserve tab when redirecting
        redirect_url = request.path + (f'?tab={active_tab}' if active_tab != 'all' else '')
        return redirect(redirect_url)

    if request.GET.get('clear_all'):
        Notification.objects.filter(user=request.user).delete()
        return redirect(request.path)

    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()

    paginator = Paginator(notifications, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    

    return render(request, 'notifications.html', {
        'notifications': page_obj,
        'page_obj': page_obj,
        'is_paginated': page_obj.has_other_pages(),
        'unread_count': unread_count,
        'active_tab': active_tab,
        'base_template': base_template,
        'notif_page_url': request.path,
    })


@login_required
def notifications_view(request):
    """Customer notifications page."""
    return _notifications_view(request, base_template='base.html')


@staff_member_required
def admin_notifications(request):
    """Admin notifications page."""
    return _notifications_view(request, base_template='admin-panel/adminbase.html')


@login_required
def delivery_notifications(request):
    """Delivery boy notifications page."""
    # Only allow delivery boys
    if not DeliveryBoy.objects.filter(user=request.user, is_active=True).exists():
        messages.error(request, "Access denied.")
        return redirect('home')
    return _notifications_view(request, base_template='deliverybase.html')


@login_required
def dismiss_notification(request, notif_id):
    if request.method == 'POST':
        notif = get_object_or_404(Notification, id=notif_id, user=request.user)
        notif.delete()
        return JsonResponse({'success': True})
    return JsonResponse({'success': False})


@login_required
def mark_notifications_read(request):
    if request.method == 'POST':
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return JsonResponse({'success': True})
    return JsonResponse({'success': False})
    
@staff_member_required
def add_delivery_person(request):
    if request.method == "POST":
        username = request.POST.get("username")
        email = request.POST.get("email")
        password = request.POST.get("password")
        confirm_password = request.POST.get("confirm_password")
        phone = request.POST.get("phone")

        if password != confirm_password:
            messages.error(request, "Passwords do not match!")
            return redirect("add_delivery_person")

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists!")
            return redirect("add_delivery_person")

        user = User.objects.create_user(username=username, email=email, password=password)
        DeliveryBoy.objects.create(user=user, phone=phone, is_active=True)
        messages.success(request, f"Delivery person '{username}' added successfully!")
        return redirect("add_delivery_person")

    return render(request, "admin-panel/add_delivery_person.html")


@login_required(login_url='login')
@staff_member_required
def toggle_delivery_status(request, pk):
    delivery = DeliveryBoy.objects.get(id=pk)
    delivery.is_active = not delivery.is_active
    delivery.save()
    return redirect('manage_delivery')


@login_required(login_url='login')
def update_delivery_phone(request, pk):
    delivery = DeliveryBoy.objects.get(id=pk)
    if request.method == "POST":
        delivery.phone = request.POST.get('phone')
        delivery.save()
        return redirect('manage_delivery')
    return render(request, 'admin-panel/update_delivery.html', {'delivery': delivery})


# ─────────────────────────────────────────────
#  ADMIN ORDERS
# ─────────────────────────────────────────────
@staff_member_required(login_url='admin-panel/login/')
def admin_orders(request):
    from django.utils import timezone

    orders = Order.objects.select_related('cart').exclude(payment_status='FAILED').order_by('-created_at')

    status_filter   = request.GET.get('status')
    payment_filter  = request.GET.get('payment')
    assigned        = request.GET.get('assigned')
    otp_filter      = request.GET.get('otp')
    period_filter   = request.GET.get('period')
    search_query    = request.GET.get('q', '').strip()

    # ── Status ────────────────────────────────────────────────────────────────
    if status_filter in ['PENDING', 'OUT_FOR_DELIVERY', 'DELIVERED']:
        orders = orders.filter(status=status_filter)

    # ── Payment ───────────────────────────────────────────────────────────────
    if payment_filter == 'PAID':
        orders = orders.filter(payment_status='COMPLETED')
    elif payment_filter == 'UNPAID':
        orders = orders.filter(payment_status='PENDING')
    elif payment_filter in ['COD', 'ESEWA', 'KHALTI']:
        orders = orders.filter(payment_method=payment_filter)

    # ── Assignment ────────────────────────────────────────────────────────────
    if assigned == '1':
        orders = orders.filter(cart__delivery_boy__isnull=False)
    elif assigned == '0':
        orders = orders.filter(cart__delivery_boy__isnull=True)

    # ── OTP ───────────────────────────────────────────────────────────────────
    if otp_filter == 'verified':
        orders = orders.filter(cart__otp_verified=True)
    elif otp_filter == 'pending':
        orders = orders.filter(cart__otp_verified=False)

    # ── Period ────────────────────────────────────────────────────────────────
    today = timezone.now().date()
    if period_filter == 'today':
        orders = orders.filter(created_at__date=today)
    elif period_filter == 'month':
        orders = orders.filter(created_at__date__gte=today.replace(day=1))

    # ── Search ────────────────────────────────────────────────────────────────
    if search_query:
        orders = orders.filter(
            Q(customer_name__icontains=search_query) |
            Q(address__icontains=search_query) |
            Q(cart__user__profile__phone__icontains=search_query) |
            Q(cart__user__email__icontains=search_query)
        )

    # ── Build detail list ─────────────────────────────────────────────────────
    order_details = []
    counter = 1
    for order in orders:
        cart = order.cart
        if cart:
            total_after_discount = sum(
                item.pizza.get_discounted_price() * item.quantity
                for item in cart.cart_items.filter(quantity__gt=0)
            )
        else:
            total_after_discount = order.total_after_discount or 0

        order_details.append({
            'counter': counter,
            'order': order,
            'cart': cart,
            'customer_name': order.customer_name,
            'customer_phone': (
                cart.user.profile.phone
                if cart and cart.user and hasattr(cart.user, 'profile')
                else '-'
            ),
            'customer_address': order.address,
            'is_paid': order.is_paid,
            'otp_verified': cart.otp_verified if cart else False,
            'delivery_boy': cart.delivery_boy if cart else None,
            'total_after_discount': total_after_discount,
        })
        counter += 1

    context = {"orders": order_details, "page": "Orders"}
    return render(request, "admin-panel/order.html", context)

# ─────────────────────────────────────────────
#  PUBLIC / CUSTOMER VIEWS
# ─────────────────────────────────────────────
def home(request):
    cart_items_count = 0
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user, is_paid=False).first()
        if cart:
            cart_items_count = cart.cart_items.filter(quantity__gt=0).count()

    query = request.GET.get('q', '').strip()
    category_filter = request.GET.get('category', '')
    sort_by = request.GET.get('sort', '')
    pizzas = Pizza.objects.filter(active=True).annotate(
        avg_rating=Avg('reviews__stars')
    )
    user_wishlist_pks = []
    if request.user.is_authenticated:
        user_wishlist_pks = list(
            Wishlist.objects.filter(user=request.user).values_list('pizza__uid', flat=True)
        )
        
        if query:
            pizzas = pizzas.filter(
                Q(pizza_name__icontains=query) |
                Q(category__category_name__iexact=query) |
                Q(category__category_name__istartswith=query)
            )

        if category_filter:
            pizzas = pizzas.filter(category__uid=category_filter)

        if sort_by == 'price_asc':
            pizzas = pizzas.order_by('price')
        elif sort_by == 'price_desc':
            pizzas = pizzas.order_by('-price')

    categories = PizzaCategory.objects.filter(active=True)
    discount = Discount.objects.filter(active=True).first()

    context = {
        'page': 'Home',
        'pizzas': pizzas,
        'query': query,
        'discount': discount,
        'cart_items_count': cart_items_count,
        'categories': categories,
        'category_filter': category_filter,
        'user_wishlist_pks': user_wishlist_pks,
        'sort_by': sort_by,
    }
    return render(request, 'home.html', context)
@login_required
def delete_review(request, uid):
    # uid here is the review id, not pizza uid
    review = get_object_or_404(Review, id=uid, user=request.user)
    pizza_uid = review.pizza.uid
    review.delete()
    return redirect('pizza_detail', pizza_uid=pizza_uid)

def admin_login_page(request):
    if request.method == "POST":
        try:
            username = request.POST.get('username')
            password = request.POST.get('password')
            user = authenticate(request, username=username, password=password)

            if user is None:
                messages.error(request, "Invalid username or password")
                return redirect('/admin-panel/login/')
            if not user.is_staff:
                messages.error(request, "You are not authorized as admin")
                return redirect('/admin-panel/login/')

            login(request, user)
            messages.success(request, "Welcome Admin!")
            return redirect('/admin-panel/admin_dashboard/')
        except Exception:
            messages.error(request, "Something went wrong")
            return redirect('/admin-panel/login/')

    return render(request, 'admin-panel/login.html', {"page": "Admin Login"})


def login_page(request):
    if request.method == "POST":
        try:
            username = request.POST.get('username')
            password = request.POST.get('password')

            if not User.objects.filter(username=username).exists():
                messages.warning(request, "Username not found.")
                return redirect('/login/')

            user_obj = authenticate(username=username, password=password)
            if user_obj:
                login(request, user_obj)
                return redirect('/')

            messages.warning(request, "Invalid credentials.")
            return redirect('/login/')
        except Exception:
            messages.error(request, "An error occurred.")
            return redirect('/register/')

    return render(request, 'login.html', {"page": "Login"})

def pizza_detail(request, pizza_uid):
    pizza = get_object_or_404(Pizza, uid=pizza_uid, active=True)
    reviews = pizza.reviews.select_related('user').all()
    avg_stars = reviews.aggregate(avg=models.Avg('stars'))['avg'] or 0

    user_wishlist_pks = []
    cart_items_count = 0

    if request.user.is_authenticated:
        user_wishlist_pks = list(
            Wishlist.objects.filter(user=request.user).values_list('pizza__uid', flat=True)
        )
        cart = Cart.objects.filter(user=request.user, is_paid=False).first()
        if cart:
            cart_items_count = cart.cart_items.filter(quantity__gt=0).count()

    if request.method == 'POST' and request.user.is_authenticated:
        from .forms import ReviewForm
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.pizza = pizza
            review.user = request.user
            review.save()
            messages.success(request, 'Review submitted!')
            return redirect('pizza_detail', pizza_uid=pizza_uid)
    else:
        from .forms import ReviewForm
        form = ReviewForm()

    context = {
        'pizza': pizza,
        'reviews': reviews,
        'avg_stars': round(avg_stars, 1),
        'total_reviews': reviews.count(),
        'form': form,
        'user_wishlist_pks': user_wishlist_pks,
        'cart_items_count': cart_items_count,
        'page': pizza.pizza_name,
    }
    return render(request, 'pizza_detail.html', context)

def logout_page(request):
    logout(request)
    next_url = request.GET.get('next', '/login/')
    return redirect(next_url)


def register_page(request):
    if request.method == "POST":
        username = request.POST.get('username')
        password = request.POST.get('password')
        full_name = request.POST.get('full_name')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        address = request.POST.get('address')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return redirect('/register/')
        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already exists.")
            return redirect('/register/')

        user_obj = User.objects.create(username=username, email=email, first_name=full_name)
        user_obj.set_password(password)
        user_obj.save()

        Profile.objects.create(user=user_obj, phone=phone, address=address, email=email)
        messages.success(request, "Registration successful! Please login.")
        return redirect('/login/')

    return render(request, 'register.html', {"page": "Register"})


@login_required
def profile_page(request):
    orders = Cart.objects.filter(user=request.user, is_paid=True)
    return render(request, "profile.html", {"orders": orders})


@login_required(login_url='/login/')
def profile_view(request):
    profile, created = Profile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        profile.phone = request.POST.get("phone")
        profile.address = request.POST.get("address")
        profile.email = request.POST.get("email")
        profile.save()
        messages.success(request, "Profile updated successfully!")
        return redirect('user_profile')

    return render(request, 'user_profile.html', {"page": "Profile", "profile": profile})


# ─────────────────────────────────────────────
#  CART
# ─────────────────────────────────────────────
@login_required(login_url='/login/')
def add_cart(request, pizza_uid):
    pizza_obj = Pizza.objects.get(uid=pizza_uid)
    cart, _ = Cart.objects.get_or_create(user=request.user, is_paid=False)
    cart_item, created = CartItems.objects.get_or_create(pizza=pizza_obj, cart=cart)
    if not created:
        cart_item.quantity += 1
        cart_item.save()

    # ← Buy Now: skip cart, go straight to payment
    if request.GET.get('buynow'):
        return redirect('payment_select', cart_uid=cart.uid)

    return redirect('/')


@login_required(login_url='/login/')
def cart(request):
    Profile.objects.get_or_create(user=request.user)
    cart, _ = Cart.objects.get_or_create(user=request.user, is_paid=False)
    return render(request, "cart.html", {"page": "Cart", "cart": cart})


@login_required(login_url='/login/')
def increase_cart_item(request, cart_item_uid):
    try:
        cart_item = CartItems.objects.get(uid=cart_item_uid)
        cart_item.quantity += 1
        cart_item.save()
    except Exception as e:
        messages.error(request, f"An error occurred: {e}")
    return redirect('/cart/')


@login_required(login_url='/login/')
def remove_cart_items(request, cart_item_uid):
    from django.db import transaction
    try:
        with transaction.atomic():
            cart_item = CartItems.objects.select_for_update().get(uid=cart_item_uid)
            if cart_item.quantity <= 1:
                cart_item.delete()
            else:
                cart_item.quantity -= 1
                cart_item.save()
    except CartItems.DoesNotExist:
        messages.error(request, "Cart item not found.")
    except Exception as e:
        messages.error(request, f"An error occurred: {e}")

    return redirect('/cart/')


def order_success(request):
    return render(request, "order_success.html")


@login_required
def order_now(request):
    cart = Cart.objects.filter(user=request.user, is_paid=False).first()
    if cart and cart.cart_items.exists():
        cart.is_paid = True
        cart.save()
        Order.objects.create(
            cart=cart,
            user=request.user,
            customer_name=request.user.username,
            address=request.user.profile.address,
            status='PENDING'
        )
    return redirect('order_success')


# ─────────────────────────────────────────────
#  ORDERS
# ─────────────────────────────────────────────

@login_required(login_url='/login/')
def orders(request):
    orders_qs = Order.objects.filter(
        cart__user=request.user
    ).exclude(payment_status='FAILED').order_by('-created_at')

    status_filter  = request.GET.get('status')
    date_from      = request.GET.get('date_from')
    date_to        = request.GET.get('date_to')
    payment_filter = request.GET.get('payment')   # new
    item_filter    = request.GET.get('item')       # new
    min_total      = request.GET.get('min_total')  # new
    max_total      = request.GET.get('max_total')  # new

    if status_filter:
        orders_qs = orders_qs.filter(status=status_filter)
    if date_from:
        orders_qs = orders_qs.filter(created_at__date__gte=date_from)
    if date_to:
        orders_qs = orders_qs.filter(created_at__date__lte=date_to)
    if payment_filter:
        orders_qs = orders_qs.filter(payment_method=payment_filter)
    if min_total:
        orders_qs = orders_qs.filter(total_after_discount__gte=float(min_total))
    if max_total:
        orders_qs = orders_qs.filter(total_after_discount__lte=float(max_total))

    # Build detail list (same as before)
    order_details = []
    for order in orders_qs:
        cart = Cart.objects.filter(uid=order.cart.uid).first() if order.cart else None
        if not cart:
            continue

        items = []
        for item in cart.cart_items.filter(quantity__gt=0):
            pizza = item.pizza
            # item name filter applied here in Python after DB fetch
            if item_filter and item_filter.lower() not in pizza.pizza_name.lower():
                continue
            discounted_price = pizza.get_discounted_price()
            items.append({
                'name': pizza.pizza_name,
                'images': pizza.images.url if pizza.images else None,
                'quantity': item.quantity,
                'price': pizza.price,
                'discounted_price': discounted_price,
                'total_item_price': pizza.price * item.quantity,
                'total_discounted': discounted_price * item.quantity,
                'discount_amount': (pizza.price - discounted_price) * item.quantity,
                'has_discount': pizza.discount and pizza.discount.active,
                'discount_pct': pizza.discount.percentage if pizza.discount and pizza.discount.active else 0,
            })
        if not items:
            continue

        order_details.append({
            'order_id': order.id,
            'created_at': order.created_at,
            'status': order.status,
            'payment_method': order.payment_method,
            'payment_status': order.payment_status,
            'items': items,
            'original_total': sum(i['total_item_price'] for i in items),
            'discount_total': sum(i['discount_amount'] for i in items),
            'total_after_discount': sum(i['total_discounted'] for i in items),
            'otp': cart.otp if cart else None,
        })

    context = {
        'orders': order_details,
        'status_filter': status_filter or '',
        'date_from': date_from or '',
        'date_to': date_to or '',
    }
    
    return render(request, 'user_orders.html', context)


# ─────────────────────────────────────────────
#  DELIVERY
# ─────────────────────────────────────────────
@login_required
def verify_order_otp(request, cart_uid):
    cart = Cart.objects.get(uid=cart_uid)
    if request.method == "POST":
        entered_otp = request.POST.get("otp")
        if entered_otp == cart.otp:
            cart.otp_verified = True
            cart.save()
            messages.success(request, "Order delivered successfully!")
        else:
            messages.error(request, "Invalid OTP")
    return redirect('delivery_dashboard')


def delivery_login(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        user = authenticate(username=username, password=password)

        if user is None:
            messages.error(request, "Invalid credentials")
            return redirect("delivery_login")

        if not DeliveryBoy.objects.filter(user=user, is_active=True).exists():
            messages.error(request, "Access denied")
            return redirect("delivery_login")

        login(request, user)
        return redirect("delivery_dashboard")

    return render(request, "delivery/login.html")


@login_required(login_url='delivery_login')
def delivery_dashboard(request):
    try:
        delivery_boy = DeliveryBoy.objects.get(user=request.user)
    except DeliveryBoy.DoesNotExist:
        delivery_boy = None

    if delivery_boy:
        carts = Cart.objects.filter(delivery_boy=delivery_boy).select_related('user', 'user__profile')

        # existing: customer name / phone search
        search = request.GET.get('search', '')
        if search:
            carts = carts.filter(
                Q(user__first_name__icontains=search) |
                Q(user__username__icontains=search) |
                Q(user__profile__phone__icontains=search)
            )

        # existing: delivery status
        status = request.GET.get('status', '')
        if status == 'pending':
            carts = carts.filter(otp_verified=False)
        elif status == 'delivered':
            carts = carts.filter(otp_verified=True)

        # new: item name
        item = request.GET.get('item', '')
        if item:
            carts = carts.filter(cart_items__pizza__pizza_name__icontains=item)

        # new: payment method
        payment = request.GET.get('payment', '')
        if payment:
            carts = carts.filter(order__payment_method=payment)

        # new: date range
        date_from = request.GET.get('date_from', '')
        date_to = request.GET.get('date_to', '')
        if date_from:
            carts = carts.filter(created_at__gte=date_from)
        if date_to:
            carts = carts.filter(created_at__lte=date_to)

        # new: total range
        min_total = request.GET.get('min_total', '')
        max_total = request.GET.get('max_total', '')
        if min_total:
            carts = carts.filter(order__total_after_discount__gte=float(min_total))
        if max_total:
            carts = carts.filter(order__total_after_discount__lte=float(max_total))

        carts = carts.distinct().order_by('-created_at')
    else:
        carts = Cart.objects.none()

    return render(request, "delivery/delivery_dashboard.html", {
        "orders": carts,
        "total_orders": carts.count(),
        "pending_count": carts.filter(otp_verified=False).count(),
        "delivered_count": carts.filter(otp_verified=True).count(),
        "page": "Delivery Dashboard",
    })
    
def mark_delivered(request, cart_uid):
    try:
        cart = Cart.objects.get(uid=cart_uid, delivery_boy__user=request.user)
    except Cart.DoesNotExist:
        messages.error(request, "Order not found or not assigned to you!")
        return redirect('delivery_dashboard')

    if request.method == "POST":
        entered_otp = request.POST.get("otp", "").strip()
        paid_amount_str = request.POST.get("paid_amount", "").strip()

        if entered_otp == cart.otp:
            cart.otp_verified = True
            cart.save()
            try:
                order = Order.objects.get(cart_id=cart.uid)
                order.status = 'DELIVERED'
                if order.payment_method == 'COD' and paid_amount_str:
                    try:
                        order.paid_amount = float(paid_amount_str)
                    except ValueError:
                        pass
                order.save()
                # customer notification
                Notification.objects.create(
                    user=cart.user,
                    notif_type='delivered',
                    title='Pizza Delivered Successfully ✅',
                    message='Your pizza order has been delivered.',
                    link='/user_orders/',
                )

                # admin notifications
                admin_users = User.objects.filter(is_staff=True)

                for admin in admin_users:
                    Notification.objects.create(
                        user=admin,
                        notif_type='delivered',
                        title='Order Delivered ✅',
                        message=f'Order #{order.id} delivered by {request.user.username} to {order.customer_name}.',
                        link='/admin-panel/order/',
                    )

                # send delivery completed email to admins
                try:
                    from .utils import send_delivery_completed_email
                    send_delivery_completed_email(order, cart, cart.delivery_boy)
                except Exception as e:
                    print(f"Delivery email failed: {e}")

                # send confirmation email to delivery boy
                try:
                    from django.core.mail import send_mail
                    from django.conf import settings
                    if cart.delivery_boy and cart.delivery_boy.user.email:
                        send_mail(
                            subject=f'✅ Delivery Confirmed — Order #{order.id}',
                            message=(
                                f'Hi {cart.delivery_boy.user.username},\n\n'
                                f'You have successfully delivered order #{order.id}.\n\n'
                                f'━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n'
                                f'  Customer : {order.customer_name}\n'
                                f'  Address  : {order.address}\n'
                                f'  Expected : Rs. {order.total_after_discount}\n'
                                f'  Collected: Rs. {order.paid_amount or "N/A"}\n'
                                f'━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n'
                                f'Great work! Keep it up.\n\n'
                                f'Pizza Point Team'
                            ),
                            from_email=settings.DEFAULT_FROM_EMAIL,
                            recipient_list=[cart.delivery_boy.user.email],
                            fail_silently=True,
                        )
                except Exception as e:
                    print(f"Delivery boy confirmation email failed: {e}")

            except Order.DoesNotExist:
                pass

            messages.success(request, "Order marked as delivered successfully!")
        else:
            messages.error(request, "Invalid OTP. Please try again.")

    return redirect('delivery_dashboard')
# ─────────────────────────────────────────────
#  WISHLIST
# ─────────────────────────────────────────────
@login_required(login_url='/login/')
def toggle_wishlist(request, pizza_uid):
    """Add to wishlist if not present, remove if already there."""
    pizza = get_object_or_404(Pizza, uid=pizza_uid)
    wishlist_item = Wishlist.objects.filter(user=request.user, pizza=pizza).first()

    if wishlist_item:
        wishlist_item.delete()
        messages.success(request, f"'{pizza.pizza_name}' removed from wishlist.")
    else:
        Wishlist.objects.create(user=request.user, pizza=pizza)
        messages.success(request, f"'{pizza.pizza_name}' added to wishlist.")

    # Return to the page the user came from
    return redirect(request.META.get('HTTP_REFERER', '/'))


@login_required(login_url='/login/')
def wishlist_page(request):
    """Display all wishlist items for the logged-in user."""
    wishlist_items = Wishlist.objects.filter(
        user=request.user
    ).select_related('pizza', 'pizza__category', 'pizza__discount').order_by('-added_at')

    context = {
        'page': 'My Wishlist',
        'wishlist_items': wishlist_items,
    }
    return render(request, 'wishlist.html', context)


@login_required(login_url='/login/')
def move_to_cart(request, pizza_uid):
    """Move a wishlist item directly into the cart."""
    pizza = get_object_or_404(Pizza, uid=pizza_uid)

    # Add to cart
    cart, _ = Cart.objects.get_or_create(user=request.user, is_paid=False)
    cart_item, created = CartItems.objects.get_or_create(pizza=pizza, cart=cart)
    if not created:
        cart_item.quantity += 1
        cart_item.save()

    # Remove from wishlist
    Wishlist.objects.filter(user=request.user, pizza=pizza).delete()

    messages.success(request, f"'{pizza.pizza_name}' moved to cart!")
    return redirect('wishlist_page')