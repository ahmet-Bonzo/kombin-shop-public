from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless
from django.db import connection, close_old_connections
from django.test import TransactionTestCase
from django.contrib.auth import get_user_model
from shop.models import Category, Product, ProductVariant, CartItem, Order
from shop.exceptions import OutOfStock
from shop.services.cart import add_to_cart
from shop.services.checkout import create_order

@skipUnless(connection.vendor == 'postgresql', 'Gerçek kilitleme testi PostgreSQL gerektirir; SQLite sonucu yeterli değildir.')
class ConcurrencyTests(TransactionTestCase):
    def setUp(self):
        U = get_user_model()
        self.users = [U.objects.create_user(username=n) for n in ['one', 'two']]
        c = Category.objects.create(name='Üst')
        p = Product.objects.create(name='Son ürün', category=c, price='100')
        self.v = ProductVariant.objects.create(product=p, size='M', color='Siyah', stock=1)

    def race(self, user_ids, keys, operation=create_order):
        gate = Barrier(2)
        def buy(uid, key):
            close_old_connections()
            try:
                user = get_user_model().objects.get(pk=uid)
                gate.wait(timeout=10)
                try: return str(operation(user, key).pk)
                except OutOfStock: return 'out-of-stock'
            finally: close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(buy, uid, key) for uid, key in zip(user_ids, keys)]
            return [job.result(timeout=20) for job in jobs]

    def test_two_users_only_one_gets_last_stock(self):
        for u in self.users: CartItem.objects.create(user=u, variant=self.v, quantity=1)
        result = self.race([u.pk for u in self.users], ['one', 'two'])
        self.assertEqual(result.count('out-of-stock'), 1)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(CartItem.objects.count(), 1)
        self.v.refresh_from_db(); self.assertEqual(self.v.stock, 0)

    def test_same_user_same_key_only_one_order(self):
        u = self.users[0]
        CartItem.objects.create(user=u, variant=self.v, quantity=1)
        result = self.race([u.pk, u.pk], ['same', 'same'])
        self.assertEqual(result[0], result[1])
        self.assertNotEqual(result[0], 'out-of-stock')
        self.assertEqual(Order.objects.count(), 1)
        self.v.refresh_from_db(); self.assertEqual(self.v.stock, 0)

    def test_only_one_user_can_reserve_last_item_in_cart(self):
        def reserve(user, _key):
            return add_to_cart(user, self.v.pk, 1)

        result = self.race([user.pk for user in self.users], ['one', 'two'], reserve)
        self.assertEqual(result.count('out-of-stock'), 1)
        self.assertEqual(CartItem.objects.filter(stock_reserved=True).count(), 1)
        self.v.refresh_from_db()
        self.assertEqual(self.v.stock, 0)
