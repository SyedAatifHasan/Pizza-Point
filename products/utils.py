from django.core.mail import send_mail
from django.conf import settings


def _site_url():
    return getattr(settings, 'SITE_URL', 'http://127.0.0.1:8000')


def send_order_otp_email(cart):
    """Send OTP to customer after order is placed."""
    user_email = cart.user.email if cart.user else None
    if not user_email:
        return

    order = cart.order_set.first()
    order_id = f'#{order.id}' if order else ''
    orders_url = f'{_site_url()}/user_orders/'

    subject = f"Order Placed {order_id} — Your Delivery OTP"
    message = (
        f"Hi {cart.user.username},\n\n"
        f"Your order {order_id} has been placed successfully! 🍕\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"  DELIVERY OTP:  {cart.otp}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"Share this OTP with the delivery person when your order arrives.\n"
        f"Do NOT share it with anyone else.\n\n"
        f"View your orders: {orders_url}\n\n"
        f"Thank you for ordering with Pizza Point!"
    )
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [user_email],
        fail_silently=False,
    )


def send_delivery_completed_email(order, cart, delivery_boy):
    """Notify admin staff when a delivery is completed."""
    from django.contrib.auth.models import User

    admin_emails = list(
        User.objects.filter(is_staff=True, email__isnull=False)
        .exclude(email='')
        .values_list('email', flat=True)
    )
    if not admin_emails:
        return

    customer_name  = order.customer_name or (cart.user.username if cart.user else 'Unknown')
    delivery_name  = delivery_boy.user.username if delivery_boy else 'Unknown'
    paid_amount    = f"Rs. {order.paid_amount}" if order.paid_amount is not None else 'N/A'
    admin_url      = f'{_site_url()}/admin-panel/order/'

    subject = f"✅ Order #{order.id} Delivered — {customer_name}"
    message = (
        f"Order Delivery Confirmed\n"
        f"{'─' * 40}\n\n"
        f"Order ID         : #{order.id}\n"
        f"Customer         : {customer_name}\n"
        f"Address          : {order.address}\n"
        f"Delivery Person  : {delivery_name}\n"
        f"Payment Method   : {order.payment_method}\n"
        f"Expected Total   : Rs. {order.total_after_discount}\n"
        f"Amount Collected : {paid_amount}\n"
        f"OTP Verified     : ✅ Yes\n\n"
        f"{'─' * 40}\n"
        f"View in admin panel:\n{admin_url}\n"
    )
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        admin_emails,
        fail_silently=True,
    )

