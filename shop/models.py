from decimal import Decimal
import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    def __str__(self):
        return self.name


class Product(models.Model):
    class Audience(models.TextChoices):
        WOMEN = 'women', 'Kadın'
        MEN = 'men', 'Erkek'
        UNISEX = 'unisex', 'Unisex'

    audience = models.CharField(max_length=8, choices=Audience.choices, default=Audience.UNISEX)
    name = models.CharField(max_length=200)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    price = models.DecimalField(max_digits=10, decimal_places=2)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(price__gte=0), name='product_price_nonnegative')]
    def __str__(self):
        return self.name


class ProductPhoto(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='photos')
    color = models.CharField(max_length=40)
    image_path = models.CharField(max_length=200)
    caption = models.CharField(max_length=100)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['position', 'pk']
        constraints = [
            models.UniqueConstraint(fields=['product', 'color', 'position'], name='unique_product_photo_position'),
        ]


class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
    size = models.CharField(max_length=20)
    color = models.CharField(max_length=40)
    stock = models.PositiveIntegerField(default=0)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['product', 'size', 'color'], name='unique_variant')]
    def __str__(self):
        return f'{self.product} / {self.color} / {self.size}'


class Favorite(models.Model):
    color = models.CharField(max_length=40, blank=True, default='')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'product', 'color'], name='unique_favorite_color')]


class CartItem(models.Model):
    stock_reserved = models.BooleanField(default=False)
    reserved_until = models.DateTimeField(null=True, blank=True, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'variant'], name='unique_cart_item'),
            models.CheckConstraint(condition=Q(quantity__gte=1), name='cart_quantity_positive'),
        ]


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Ödeme bekliyor'
        PAID = 'paid', 'Ödendi'
        SHIPPED = 'shipped', 'Kargoya verildi'
        DELIVERED = 'delivered', 'Teslim edildi'
        CANCELLED = 'cancelled', 'İptal edildi'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    checkout_key = models.CharField(max_length=100)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    payment_unconfirmed = models.BooleanField(default=False)
    payment_reference = models.CharField(max_length=100, blank=True)
    tracking_code = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'checkout_key'], name='unique_checkout')]

    @property
    def payment_status_label(self):
        if self.status == self.Status.CANCELLED:
            return 'Ödeme başarısız'
        if self.status == self.Status.PENDING:
            return 'Ödeme doğrulanamadı' if self.payment_unconfirmed else 'Ödeme bekleniyor'
        return 'Ödeme başarılı'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    variant = models.ForeignKey(ProductVariant, on_delete=models.PROTECT)
    product_name = models.CharField(max_length=200)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(quantity__gte=1), name='order_quantity_positive')]


class OrderEvent(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='events')
    status = models.CharField(max_length=20, choices=Order.Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)


class ProductView(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
