from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from shop.models import *

class ShopFixture(TestCase):
    def setUp(self):
        U = get_user_model()
        self.user = U.objects.create_user(username='ahmet', password='test-only')
        self.other = U.objects.create_user(username='other', password='test-only')
        self.staff = U.objects.create_user(username='staff', is_staff=True)
        self.category = Category.objects.create(name='Üst')
        self.product = Product.objects.create(name='Tişört', category=self.category, price=Decimal('100.10'))
        self.variant = ProductVariant.objects.create(product=self.product, size='M', color='Siyah', stock=5)

    def another_product(self, name='Jean', category=None, stock=3, active=True):
        c = category or Category.objects.create(name=name)
        p = Product.objects.create(name=name, category=c, price=Decimal('200.20'), active=active)
        ProductVariant.objects.create(product=p, size='L', color='Mavi', stock=stock)
        return p

    def pending(self, user=None, quantity=2):
        # Reserve stock directly: payment/order exercises do NOT depend on task 04.
        o = Order.objects.create(user=user or self.user, checkout_key='fixture', total=self.product.price * quantity)
        OrderItem.objects.create(order=o, variant=self.variant, product_name=self.product.name,
                                 unit_price=self.product.price, quantity=quantity)
        OrderEvent.objects.create(order=o, status='pending')
        self.variant.stock -= quantity
        self.variant.save()
        return o
