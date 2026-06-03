from .models import Cart

def cart_items_count(request):
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user, is_paid=False).first()
        if cart:
            return {'cart_items_count': cart.cart_items.count()}
    return {'cart_items_count': 0}

from .models import Notification

def notification_count(request):

    if request.user.is_authenticated:

        unread = Notification.objects.filter(
            user=request.user,
            is_read=False
        ).count()

        return {
            'unread_notifications_count': unread
        }

    return {
        'unread_notifications_count': 0
    }