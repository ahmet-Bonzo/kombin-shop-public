from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from .fixtures import ShopFixture
from shop.models import CartItem
from shop.exceptions import OutOfStock, ShopError
from shop.services.cart import add_to_cart, set_quantity

class CartTests(ShopFixture):
    def test_add_and_increment_reserve_stock(self):
        a = add_to_cart(self.user, self.variant.id, 2)
        b = add_to_cart(self.user, self.variant.id, 1)
        self.assertEqual(a.id, b.id)
        self.assertEqual(b.quantity, 3)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 2)

    def test_invalid_quantities(self):
        for q in [0, -1, 1.5, True, '2']:
            with self.subTest(q=q), self.assertRaises(ValueError): add_to_cart(self.user, self.variant.id, q)
        self.assertFalse(CartItem.objects.exists())

    def test_overstock_does_not_modify(self):
        i = CartItem.objects.create(user=self.user, variant=self.variant, quantity=4)
        with self.assertRaises(OutOfStock): add_to_cart(self.user, self.variant.id, 2)
        i.refresh_from_db()
        self.assertEqual(i.quantity, 4)

    def test_set_quantity_and_remove(self):
        i = CartItem.objects.create(user=self.user, variant=self.variant, quantity=1)
        self.assertEqual(set_quantity(self.user, i.id, 5).quantity, 5)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 0)
        self.assertEqual(set_quantity(self.user, i.id, 2).quantity, 2)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 3)
        self.assertIsNone(set_quantity(self.user, i.id, 0))
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 5)
        self.assertFalse(CartItem.objects.exists())

    def test_update_validation(self):
        i = CartItem.objects.create(user=self.user, variant=self.variant, quantity=1)
        for q in [-1, True, 1.2]:
            with self.subTest(q=q), self.assertRaises(ValueError): set_quantity(self.user, i.id, q)
        with self.assertRaises(OutOfStock): set_quantity(self.user, i.id, 6)
        i.refresh_from_db()
        self.assertEqual(i.quantity, 1)

    def test_other_users_item_is_hidden(self):
        i = CartItem.objects.create(user=self.other, variant=self.variant, quantity=2)
        with self.assertRaises(CartItem.DoesNotExist): set_quantity(self.user, i.id, 0)
        self.assertTrue(CartItem.objects.filter(id=i.id).exists())

    def test_login_required(self):
        with self.assertRaises(PermissionDenied): add_to_cart(AnonymousUser(), self.variant.id, 1)
        with self.assertRaises(PermissionDenied): set_quantity(AnonymousUser(), 1, 0)

    def test_inactive_product_rejected(self):
        self.product.active = False; self.product.save()
        with self.assertRaises(ShopError): add_to_cart(self.user, self.variant.id, 1)
