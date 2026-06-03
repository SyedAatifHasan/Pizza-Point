from django.db import models
from django.contrib.auth.models import User
import uuid
from django.db.models import Sum, F
# Create your models here.
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    phone = models.CharField(max_length=15)
    address = models.TextField()
    email = models.EmailField()

    def __str__(self):
        return self.user.username

class BaseModel(models.Model):
    uid = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True)
    created_at = models.DateField(auto_now_add=True)
    updated_at = models.DateField(auto_now=True)

    class Meta:
        abstract = True

class DeliveryBoy(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    phone = models.CharField(max_length=15)
    is_active = models.BooleanField(default=True)
    def __str__(self):
        return self.user.username

class PizzaCategory(BaseModel):
    category_name = models.CharField(max_length=100)
    active = models.BooleanField(default=True)
    def __str__(self):
        return self.category_name

class Discount(models.Model):
    name = models.CharField(max_length=50)
    percentage = models.PositiveIntegerField(default=0)  # e.g., 20 for 20%
    active = models.BooleanField(default=True) 

    def __str__(self):
        return f"{self.name} - {self.percentage}%"


class Pizza(BaseModel):
    category = models.ForeignKey(PizzaCategory, on_delete=models.CASCADE, related_name="pizzas")
    pizza_name = models.CharField(max_length=100)
    description = models.TextField(blank=True, default='') 
    price = models.IntegerField(default=100)
    images = models.ImageField(upload_to='products/')
    discount = models.ForeignKey(
        'Discount', blank=True, null=True, on_delete=models.SET_NULL,
        help_text="Optional discount for this pizza"
    )
    active = models.BooleanField(default=True)
    def get_discounted_price(self):
        if self.discount and self.discount.active and self.discount.percentage > 0:
            return self.price - (self.price * self.discount.percentage / 100)
        return self.price
    def __str__(self):
        return f"{self.pizza_name} ({self.price}₹)"


class Cart(BaseModel):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    is_paid = models.BooleanField(default=False)
    total = models.FloatField(default=0)
    otp = models.CharField(max_length=6, blank=True, null=True)
    otp_verified = models.BooleanField(default=False)
    delivery_boy = models.ForeignKey(
        DeliveryBoy,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    def generate_otp(self):
        import random
        self.otp = str(random.randint(100000, 999999))
        self.save()
    @property
    def get_cart_total(self):
        total = 0
        for item in self.cart_items.filter(quantity__gt=0):  
            total += item.get_discounted_total()
        return total

class CartItems(BaseModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="cart_items")
    pizza = models.ForeignKey(Pizza, on_delete=models.CASCADE)
    quantity = models.IntegerField(default=1)

    def __str__(self):
        return f"{self.pizza.pizza_name} x {self.quantity}"
    
    def get_discounted_total(self):
        return self.pizza.get_discounted_price() * self.quantity
    
    def get_total_price(self):
        return self.pizza.price * self.quantity

STATUS_CHOICES = [
    ('PENDING', 'Pending'),
    ('OUT_FOR_DELIVERY', 'Out for Delivery'),
    ('DELIVERED', 'Delivered'),
]

PAYMENT_METHOD_CHOICES = [
    ('COD', 'Cash on Delivery'),
    ('ESEWA', 'eSewa'),
    ('KHALTI', 'Khalti'),
]

PAYMENT_STATUS_CHOICES = [
    ('PENDING', 'Pending'),
    ('COMPLETED', 'Completed'),
    ('FAILED', 'Failed'),
]

class Order(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)  # ADD THIS
    cart = models.ForeignKey(Cart, on_delete=models.SET_NULL, null=True)
    customer_name = models.CharField(max_length=255)
    address = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)
    cart_items_data = models.JSONField(default=list)
    total_after_discount = models.FloatField(default=0)
    is_paid = models.BooleanField(default=False)
    payment_method = models.CharField(max_length=10, choices=PAYMENT_METHOD_CHOICES, default='COD')
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS_CHOICES, default='PENDING')
    transaction_id = models.CharField(max_length=255, blank=True, null=True)
    paid_amount = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"Order {self.id} - {self.customer_name} [{self.payment_method}]"
    
    
class Wishlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist')
    pizza = models.ForeignKey(Pizza, on_delete=models.CASCADE, related_name='wishlisted_by')
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'pizza')  # prevents duplicate entries

    def __str__(self):
        return f"{self.user.username} → {self.pizza.pizza_name}"
    

class Review(models.Model):
    STAR_CHOICES = [(i, i) for i in range(1, 6)]
 
    pizza   = models.ForeignKey('Pizza',  on_delete=models.CASCADE, related_name='reviews')
    user    = models.ForeignKey(User,     on_delete=models.CASCADE, related_name='reviews')
    stars   = models.PositiveSmallIntegerField(choices=STAR_CHOICES, default=5)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
 
    class Meta:
        ordering = ['-created_at']
 
    def __str__(self):
        return f"{self.user.username} → {self.pizza.pizza_name} ({self.stars}★)"
 
 
class Notification(models.Model):
    NOTIF_TYPES = [
        ('order_placed', 'Order Placed'),
        ('delivered', 'Delivered'),
        ('info', 'Info'),
        ('payment', 'Payment'),
        ('assigned', 'Assigned'),
    ]
 
    user       = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notif_type = models.CharField(max_length=20, choices=NOTIF_TYPES, default='info')
    title      = models.CharField(max_length=200)
    message    = models.TextField()
    image_url  = models.CharField(max_length=500, blank=True)   # pizza image
    link       = models.CharField(max_length=200, blank=True)   # e.g. /user_orders/
    otp        = models.CharField(max_length=10,  blank=True)   # OTP if applicable
    is_read    = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
 
    class Meta:
        ordering = ['-created_at']
 
    def __str__(self):
        return f"[{self.notif_type}] {self.user.username}: {self.title}"
