from decimal import Decimal
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from .fixtures import ShopFixture
from shop.models import CartItem, Order
from shop.exceptions import ShopError, OutOfStock
from shop.services.checkout import create_order

class CheckoutTests(ShopFixture):
    def test_snapshot_total_reserve_and_clear_only_own_cart(self):
        CartItem.objects.create(user=self.user, variant=self.variant, quantity=2)
        CartItem.objects.create(user=self.other, variant=self.variant, quantity=1)
        order = create_order(self.user, 'key-1')
        self.assertEqual(order.status, 'pending')
        self.assertEqual(order.total, Decimal('200.20'))
        line = order.items.get()
        self.assertEqual(line.product_name, 'Tişört')
        self.assertEqual(line.unit_price, Decimal('100.10'))
        self.assertEqual(line.quantity, 2)
        self.assertEqual(list(order.events.values_list('status', flat=True)), ['pending'])
        self.variant.refresh_from_db(); self.assertEqual(self.variant.stock, 3)
        self.assertFalse(CartItem.objects.filter(user=self.user).exists())
        self.assertTrue(CartItem.objects.filter(user=self.other).exists())
        self.product.price = Decimal('999'); self.product.save()
        line.refresh_from_db(); self.assertEqual(line.unit_price, Decimal('100.10'))

    def test_repeated_checkout_returns_same_order(self):
        CartItem.objects.create(user=self.user, variant=self.variant, quantity=2)
        a = create_order(self.user, 'same'); b = create_order(self.user, 'same')
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(Order.objects.count(), 1)
        self.variant.refresh_from_db(); self.assertEqual(self.variant.stock, 3)

    def test_key_scoped_to_user(self):
        for u in [self.user, self.other]:
            CartItem.objects.create(user=u, variant=self.variant, quantity=1)
        self.assertNotEqual(create_order(self.user, 'same').pk, create_order(self.other, 'same').pk)

    def test_empty_cart_rejected(self):
        with self.assertRaises(ShopError): create_order(self.user, 'empty')
        self.assertFalse(Order.objects.exists())

    def test_multiline_failure_rolls_everything_back(self):
        p = self.another_product(stock=0); v = p.variants.get()
        CartItem.objects.create(user=self.user, variant=self.variant, quantity=2)
        CartItem.objects.create(user=self.user, variant=v, quantity=1)
        with self.assertRaises(OutOfStock): create_order(self.user, 'rollback')
        self.variant.refresh_from_db(); self.assertEqual(self.variant.stock, 5)
        self.assertEqual(CartItem.objects.count(), 2)
        self.assertFalse(Order.objects.exists())

    def test_bad_key_and_anonymous(self):
        for key in ['', '   ', 'x' * 101]:
            with self.subTest(key=key), self.assertRaises(ValueError): create_order(self.user, key)
        with self.assertRaises(PermissionDenied): create_order(AnonymousUser(), 'key')

    def test_inactive_product(self):
        CartItem.objects.create(user=self.user, variant=self.variant, quantity=1)
        self.product.active = False; self.product.save()
        with self.assertRaises(ShopError): create_order(self.user, 'inactive')
        self.assertFalse(Order.objects.exists())
