from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from .fixtures import ShopFixture
from shop.models import Favorite, Product
from shop.services.favorites import set_favorite

class FavoriteTests(ShopFixture):
    def test_add_is_idempotent(self):
        self.assertTrue(set_favorite(self.user, self.product.id, True))
        self.assertTrue(set_favorite(self.user, self.product.id, True))
        self.assertEqual(Favorite.objects.filter(user=self.user).count(), 1)

    def test_remove_only_own_and_repeat(self):
        Favorite.objects.create(user=self.user, product=self.product)
        Favorite.objects.create(user=self.other, product=self.product)
        self.assertFalse(set_favorite(self.user, self.product.id, False))
        self.assertFalse(set_favorite(self.user, self.product.id, False))
        self.assertEqual(Favorite.objects.get().user, self.other)

    def test_requires_login(self):
        with self.assertRaises(PermissionDenied): set_favorite(AnonymousUser(), self.product.id, True)

    def test_unknown_product(self):
        with self.assertRaises(Product.DoesNotExist): set_favorite(self.user, 99999, True)
