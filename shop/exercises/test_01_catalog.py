from .fixtures import ShopFixture
from shop.models import ProductVariant
from shop.services.catalog import filter_products

class CatalogTests(ShopFixture):
    def test_available_active_products_only(self):
        self.another_product(name='Stoksuz', stock=0)
        self.another_product(name='Pasif', active=False)
        self.assertEqual(list(filter_products()), [self.product])

    def test_filters_on_same_variant(self):
        ProductVariant.objects.create(product=self.product, size='L', color='Beyaz', stock=3)
        self.assertEqual(list(filter_products(size='M', color='Beyaz')), [])
        self.assertEqual(list(filter_products(size='M', color='Siyah')), [self.product])

    def test_category_and_no_duplicates(self):
        self.another_product()
        ProductVariant.objects.create(product=self.product, size='S', color='Siyah', stock=3)
        self.assertEqual(list(filter_products(category_id=self.category.id, color='Siyah')), [self.product])

    def test_no_match(self):
        self.assertEqual(list(filter_products(size='XXXL')), [])

    def test_zero_stock_matching_variant_not_included(self):
        ProductVariant.objects.create(product=self.product, size='S', color='Beyaz', stock=0)
        self.assertEqual(list(filter_products(size='S')), [])
