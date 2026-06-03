import hmac
import hashlib
import base64
import json
import uuid
import requests

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.conf import settings
from .utils import send_order_otp_email
from .models import *


# ─────────────────────────────────────────────
#  SHARED HELPER — only used post-payment-success
# ─────────────────────────────────────────────
def _get_or_create_order(cart, payment_method):
    total = sum(
        item.pizza.get_discounted_price() * item.quantity
        for item in cart.cart_items.filter(quantity__gt=0)
    )
    order, created = Order.objects.get_or_create(
        cart=cart,
        defaults={
            'customer_name': cart.user.get_full_name() or cart.user.username,
            'address': cart.user.profile.address if hasattr(cart.user, 'profile') else '',
            'total_after_discount': total,
            'payment_method': payment_method,
            'payment_status': 'PENDING',
        }
    )
    if not created:
        order.payment_method = payment_method
        order.total_after_discount = total
        order.save()
    return order


# ─────────────────────────────────────────────
#  HELPER — pending draft (for gateway initiation only)
# ─────────────────────────────────────────────
def _get_or_create_pending_draft(cart, payment_method):
    """
    Creates a DRAFT order only for storing transaction_id before redirect.
    These are cleaned up if payment never completes.
    Uses payment_status='FAILED' as draft marker so they stay hidden.
    """
    total = sum(
        item.pizza.get_discounted_price() * item.quantity
        for item in cart.cart_items.filter(quantity__gt=0)
    )
    order, created = Order.objects.get_or_create(
        cart=cart,
        defaults={
            'customer_name': cart.user.get_full_name() or cart.user.username,
            'address': cart.user.profile.address if hasattr(cart.user, 'profile') else '',
            'total_after_discount': total,
            'payment_method': payment_method,
            'payment_status': 'FAILED',   # draft — hidden until confirmed
        }
    )
    if not created:
        order.payment_method = payment_method
        order.total_after_discount = total
        order.payment_status = 'FAILED'   # reset draft if user retries
        order.save()
    return order

def _send_order_notifications(cart, order):
    """Create in-app notifications for customer + all admins after any successful payment."""
    from django.contrib.auth.models import User
    from .models import Notification

    # ── Customer notification ──────────────────────────────────────────
    try:
        first_item = cart.cart_items.filter(quantity__gt=0).first()
        image_url = ''
        if first_item and first_item.pizza and first_item.pizza.images:
            try:
                image_url = first_item.pizza.images.url
            except Exception:
                pass

        Notification.objects.create(
            user=cart.user,
            notif_type='order_placed',
            title=f'Order #{order.id} Placed Successfully! 🍕',
            message=f'Your order is confirmed. Show OTP {cart.otp} to delivery person.',
            image_url=image_url,
            link='/user_orders/',
            otp=cart.otp or '',
        )
    except Exception as e:
        print(f"Customer notification failed: {e}")

    # ── Admin notifications ────────────────────────────────────────────
    try:
        customer_phone = getattr(getattr(cart.user, 'profile', None), 'phone', '')
        items_summary = ', '.join([
            f"{item.pizza.pizza_name} x{item.quantity}"
            for item in cart.cart_items.filter(quantity__gt=0)
        ])
        for admin in User.objects.filter(is_staff=True):
            Notification.objects.create(
                user=admin,
                notif_type='order_placed',
                title='🍕 New Order — Please Assign Delivery!',
                message=(
                    f'Customer: {cart.user.username}'
                    f'{" | Phone: " + customer_phone if customer_phone else ""} | '
                    f'Order #{order.id} | Rs. {order.total_after_discount} | '
                    f'Items: {items_summary} | '
                    f'Address: {order.address} — ⚠️ Assign a delivery person now.'
                ),
                link='/admin-panel/order/',
            )
    except Exception as e:
        print(f"Admin notifications failed: {e}")
        
# ─────────────────────────────────────────────
#  COD — unchanged, order only on POST success
# ─────────────────────────────────────────────
@login_required(login_url='/login/')
def cod_place_order(request, cart_uid):
    if request.method != 'POST':
        return redirect('cart')

    cart = get_object_or_404(Cart, uid=cart_uid, user=request.user, is_paid=False)

    if not cart.cart_items.filter(quantity__gt=0).exists():
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    # COD order is confirmed immediately on form submission
    order = _get_or_create_order(cart, 'COD')
    order.payment_status = 'PENDING'
    order.save()

    cart.is_paid = True
    cart.generate_otp()
    cart.save()
    
    _send_order_notifications(cart, order) 
    
    try:
        send_order_otp_email(cart)
    except Exception as e:
        print(f"Email sending failed: {e}")

    messages.success(request, "Order placed! Pay cash on delivery. OTP sent to your email.")
    return redirect('orders')


# ─────────────────────────────────────────────
#  eSEWA — INITIATE (use draft, not real order)
# ─────────────────────────────────────────────
@login_required(login_url='/login/')
def esewa_initiate(request, cart_uid):
    cart = get_object_or_404(Cart, uid=cart_uid, user=request.user, is_paid=False)

    # Draft order — only to store transaction_id, hidden from admin/delivery
    order = _get_or_create_pending_draft(cart, 'ESEWA')

    amount = int(order.total_after_discount)
    transaction_uuid = str(uuid.uuid4())

    order.transaction_id = transaction_uuid
    order.save()

    secret_key = settings.ESEWA_SECRET_KEY
    message = f"total_amount={amount},transaction_uuid={transaction_uuid},product_code={settings.ESEWA_MERCHANT_CODE}"
    signature = base64.b64encode(
        hmac.new(secret_key.encode(), message.encode(), digestmod=hashlib.sha256).digest()
    ).decode()

    success_url = f"{settings.SITE_URL}/payment/esewa/verify/"
    failure_url = f"{settings.SITE_URL}/payment/failed/"

    context = {
        'amount': amount,
        'transaction_uuid': transaction_uuid,
        'product_code': settings.ESEWA_MERCHANT_CODE,
        'signature': signature,
        'success_url': success_url,
        'failure_url': failure_url,
        'esewa_url': settings.ESEWA_PAYMENT_URL,
    }
    return render(request, 'payment/esewa_redirect.html', context)


# ─────────────────────────────────────────────
#  eSEWA — VERIFY (confirm order here)
# ─────────────────────────────────────────────
@csrf_exempt
def esewa_verify(request):
    encoded_data = request.GET.get('data')
    if not encoded_data:
        messages.error(request, "eSewa verification failed: no data received.")
        return redirect('payment_failed')

    try:
        decoded = base64.b64decode(encoded_data).decode('utf-8')
        data = json.loads(decoded)
    except Exception:
        messages.error(request, "Invalid eSewa response.")
        return redirect('payment_failed')

    transaction_uuid = data.get('transaction_uuid')
    status = data.get('status')
    total_amount = data.get('total_amount', '0').replace(',', '')

    if status != 'COMPLETE':
        # Mark draft as FAILED and bail — don't show in admin/delivery
        try:
            order = Order.objects.get(transaction_id=transaction_uuid)
            order.payment_status = 'FAILED'
            order.save()
        except Order.DoesNotExist:
            pass
        messages.error(request, f"eSewa payment {status}.")
        return redirect('payment_failed')

    try:
        order = Order.objects.get(transaction_id=transaction_uuid)
    except Order.DoesNotExist:
        messages.error(request, "Order not found.")
        return redirect('payment_failed')

    if float(total_amount) < order.total_after_discount:
        order.payment_status = 'FAILED'
        order.save()
        messages.error(request, "Amount mismatch. Contact support.")
        return redirect('payment_failed')

    # NOW confirm the order — becomes visible everywhere
    order.is_paid = True
    order.payment_status = 'COMPLETED'
    order.save()

    cart = order.cart
    cart.is_paid = True
    cart.generate_otp()
    cart.save()
    _send_order_notifications(cart, order) 
    try:
        send_order_otp_email(cart)
    except Exception as e:
        print(f"Email sending failed: {e}")

    messages.success(request, "Payment successful via eSewa! OTP sent to your email.")
    return redirect('orders')


# ─────────────────────────────────────────────
#  KHALTI — INITIATE (use draft, not real order)
# ─────────────────────────────────────────────
@login_required(login_url='/login/')
def khalti_initiate(request, cart_uid):
    cart = get_object_or_404(Cart, uid=cart_uid, user=request.user, is_paid=False)

    # Draft order — hidden until Khalti confirms
    order = _get_or_create_pending_draft(cart, 'KHALTI')

    amount_paisa = int(order.total_after_discount * 100)

    payload = {
        "return_url": f"{settings.SITE_URL}/payment/khalti/verify/",
        "website_url": settings.SITE_URL,
        "amount": amount_paisa,
        "purchase_order_id": str(order.id),
        "purchase_order_name": f"Pizza Order #{order.id}",
        "customer_info": {
            "name": order.customer_name,
            "email": cart.user.email,
            "phone": cart.user.profile.phone if hasattr(cart.user, 'profile') else "9800000000",
        },
    }

    headers = {
        "Authorization": f"Key {settings.KHALTI_SECRET_KEY}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(settings.KHALTI_INITIATE_URL, json=payload, headers=headers, timeout=10)
        resp_data = response.json()
    except Exception:
        # Khalti unreachable — delete the draft so it doesn't linger
        order.delete()
        messages.error(request, "Could not connect to Khalti. Try again.")
        return redirect('payment_select', cart_uid=cart_uid)

    if response.status_code == 200 and 'payment_url' in resp_data:
        order.transaction_id = resp_data['pidx']
        order.save()
        return redirect(resp_data['payment_url'])
    else:
        # Khalti rejected — delete draft
        order.delete()
        error_msg = resp_data.get('detail', 'Khalti initiation failed.')
        messages.error(request, error_msg)
        return redirect('payment_select', cart_uid=cart_uid)


# ─────────────────────────────────────────────
#  KHALTI — VERIFY (confirm order here)
# ─────────────────────────────────────────────
def khalti_verify(request):
    pidx = request.GET.get('pidx')
    status = request.GET.get('status')

    if not pidx or status != 'Completed':
        # Mark draft as FAILED
        if pidx:
            try:
                order = Order.objects.get(transaction_id=pidx)
                order.payment_status = 'FAILED'
                order.save()
            except Order.DoesNotExist:
                pass
        messages.error(request, f"Khalti payment {status or 'failed'}.")
        return redirect('payment_failed')

    headers = {
        "Authorization": f"Key {settings.KHALTI_SECRET_KEY}",
        "Content-Type": "application/json",
    }
    try:
        response = requests.post(settings.KHALTI_VERIFY_URL, json={"pidx": pidx}, headers=headers, timeout=10)
        data = response.json()
    except Exception:
        messages.error(request, "Khalti verification error.")
        return redirect('payment_failed')

    if data.get('status') != 'Completed':
        try:
            order = Order.objects.get(transaction_id=pidx)
            order.payment_status = 'FAILED'
            order.save()
        except Order.DoesNotExist:
            pass
        messages.error(request, "Khalti payment not confirmed.")
        return redirect('payment_failed')

    try:
        order = Order.objects.get(transaction_id=pidx)
    except Order.DoesNotExist:
        messages.error(request, "Order not found.")
        return redirect('payment_failed')

    paid_paisa = data.get('total_amount', 0)
    expected_paisa = int(order.total_after_discount * 100)
    if paid_paisa < expected_paisa:
        order.payment_status = 'FAILED'
        order.save()
        messages.error(request, "Amount mismatch. Contact support.")
        return redirect('payment_failed')

    # NOW confirm — becomes visible everywhere
    order.is_paid = True
    order.payment_status = 'COMPLETED'
    order.save()

    cart = order.cart
    cart.is_paid = True
    cart.generate_otp()
    cart.save()
    _send_order_notifications(cart, order) 
    try:
        send_order_otp_email(cart)
    except Exception as e:
        print(f"Email sending failed: {e}")

    messages.success(request, "Payment successful via Khalti! OTP sent to your email.")
    return redirect('orders')

# ─────────────────────────────────────────────
#  PAYMENT SELECTION PAGE
# ─────────────────────────────────────────────
@login_required(login_url='/login/')
def payment_select(request, cart_uid):
    cart = get_object_or_404(Cart, uid=cart_uid, user=request.user, is_paid=False)

    if not cart.cart_items.filter(quantity__gt=0).exists():
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    total = sum(
        item.pizza.get_discounted_price() * item.quantity
        for item in cart.cart_items.filter(quantity__gt=0)
    )
    context = {
        'cart': cart,
        'cart_items': cart.cart_items.filter(quantity__gt=0),
        'total': total,
        'page': 'Select Payment',
    }
    return render(request, 'payment/select_payment.html', context)


# ─────────────────────────────────────────────
#  FAILURE PAGE
# ─────────────────────────────────────────────
def payment_failed(request):
    return render(request, 'payment/payment_failed.html')