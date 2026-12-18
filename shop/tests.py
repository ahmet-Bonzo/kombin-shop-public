from django.test import SimpleTestCase, TestCase
from shop.models import Product

class HomePageTests(TestCase):
    def test_homepage_displays_store_name(self):
        response = self.client.get("/")

        self.assertContains(response, "Kombin Shop", status_code=200)

class ProductTests(SimpleTestCase):
    def test_product_string_representation_is_its_name(self):
        product = Product(name="Siyah tişört")

        self.assertEqual(str(product), "Siyah tişört")

class DemoCatalogueTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.core.management import call_command

        call_command('seed_demo', verbosity=0)

    def test_home_features_product_links(self):
        from django.urls import reverse

        response = self.client.get('/')
        for name in ['Basic tişört', 'Jean', 'Sneaker']:
            product = Product.objects.get(name=name)
            self.assertContains(response, reverse('product', args=[product.pk]))

    def test_audience_and_size_filters_work_together(self):
        women = self.client.get('/products/', {'audience': 'women', 'size': '4XL'})
        self.assertEqual({p.name for p in women.context['products']}, {'Basic tişört', 'Kadın Jean'})
        men = self.client.get('/products/', {'audience': 'men', 'size': '41', 'color': 'Beyaz'})
        self.assertEqual([p.name for p in men.context['products']], ['Sneaker'])
        self.assertContains(men, 'sneaker-white-1.jpg')

    def test_shoe_has_eu_sizes_and_photos_for_both_colors(self):
        from django.contrib.staticfiles import finders
        from django.urls import reverse

        shoe = Product.objects.get(name='Sneaker')
        self.assertEqual(set(shoe.variants.values_list('size', flat=True)), set(map(str, range(35, 47))))
        self.assertContains(self.client.get(reverse('product', args=[shoe.pk])), 'Numara (EU)')
        for product in Product.objects.all():
            for color in ['Siyah', 'Beyaz']:
                photos = list(product.photos.filter(color=color))
                self.assertGreaterEqual(len(photos), 2)
                self.assertTrue(all(finders.find(photo.image_path) for photo in photos))

class ShoppingFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth import get_user_model
        from django.core.management import call_command

        call_command('seed_demo', verbosity=0)
        cls.user = get_user_model().objects.create_user(username='shopping-flow')
        cls.product = Product.objects.get(name='Sneaker')
        cls.variant = cls.product.variants.get(size='41', color='Siyah')

    def setUp(self):
        self.client.force_login(self.user)

    def test_cart_reserves_on_add_and_returns_stock_on_remove(self):
        from django.urls import reverse
        from shop.models import CartItem

        self.client.post(reverse('cart-add', args=[self.variant.pk]), {'quantity': 2})
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 3)
        item = CartItem.objects.get(user=self.user)
        self.assertContains(self.client.get(reverse('cart')), 'Sepetten kaldır')
        self.client.post(reverse('cart-update', args=[item.pk]), {'quantity': 0})
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 5)
        self.assertFalse(CartItem.objects.filter(pk=item.pk).exists())

    def test_color_favorites_show_separate_up_to_date_photos(self):
        from django.urls import reverse
        from shop.models import Favorite

        url = reverse('favorite-action', args=[self.product.pk])
        for color in ['Siyah', 'Beyaz', 'Siyah']:
            self.client.post(url, {'enabled': '1', 'color': color})
        response = self.client.get(reverse('favorites'))
        self.assertContains(response, 'sneaker-black-1.jpg')
        self.assertContains(response, 'sneaker-white-1.jpg')
        self.assertEqual(Favorite.objects.filter(user=self.user).count(), 2)
        self.client.post(url, {'enabled': '0', 'color': 'Beyaz'})
        self.assertEqual(Favorite.objects.get(user=self.user).color, 'Siyah')

    def test_declined_order_is_visible_and_releases_reserved_stock(self):
        from unittest.mock import patch
        from django.urls import reverse
        from shop.models import Order

        self.client.post(reverse('cart-add', args=[self.variant.pk]), {'quantity': 2})
        self.client.post(reverse('checkout'), {'checkout_key': 'test-checkout'})
        order = Order.objects.get(user=self.user)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 3)
        self.assertContains(self.client.get(reverse('orders')), 'Ödeme bekleniyor')

        with patch('shop.web.PaymentGateway.charge', return_value={'status': 'declined'}):
            response = self.client.post(reverse('pay', args=[order.pk]), {'token': 'declined'}, follow=True)
        self.assertContains(response, 'Ödeme başarısız')
        self.assertContains(self.client.get(reverse('orders')), 'Ödeme başarısız')
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 5)

    def test_unconfirmed_payment_is_visible_after_returning_to_orders(self):
        from unittest.mock import patch
        from django.urls import reverse
        from shop.exceptions import PaymentUnavailable
        from shop.models import Order

        self.client.post(reverse('cart-add', args=[self.variant.pk]), {'quantity': 1})
        self.client.post(reverse('checkout'), {'checkout_key': 'unconfirmed-checkout'})
        order = Order.objects.get(user=self.user)
        with patch('shop.web.PaymentGateway.charge', side_effect=PaymentUnavailable):
            self.client.post(reverse('pay', args=[order.pk]), {'token': 'approved'})
        self.assertContains(self.client.get(reverse('orders')), 'Ödeme doğrulanamadı')
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 4)

        with patch('shop.web.PaymentGateway.charge', return_value={'status': 'succeeded', 'reference': 'demo-ref'}):
            self.client.post(reverse('pay', args=[order.pk]), {'token': 'approved'})
        self.assertContains(self.client.get(reverse('orders')), 'Ödeme başarılı')
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 4)

    def test_expiry_returns_cart_stock_and_leaves_order_stock_reserved(self):
        from datetime import timedelta
        from django.urls import reverse
        from django.utils import timezone
        from shop.models import CartItem, Order
        from shop.services.cart import release_expired_reservations

        self.client.post(reverse('cart-add', args=[self.variant.pk]), {'quantity': 1})
        self.client.post(reverse('checkout'), {'checkout_key': 'still-pending'})
        Order.objects.filter(user=self.user).update(payment_unconfirmed=True)
        self.client.post(reverse('cart-add', args=[self.variant.pk]), {'quantity': 2})
        line = CartItem.objects.get(user=self.user)
        self.assertGreaterEqual(line.reserved_until, timezone.now() + timedelta(minutes=19))
        CartItem.objects.filter(pk=line.pk).update(reserved_until=timezone.now() - timedelta(seconds=1))

        self.assertEqual(release_expired_reservations(), 1)
        self.assertEqual(release_expired_reservations(), 0)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 4)
        self.assertTrue(Order.objects.get(user=self.user).payment_unconfirmed)

    def test_catalogue_search_price_sort_and_shoe_sizes(self):
        from django.urls import reverse

        catalogue = reverse('products')
        response = self.client.get(catalogue, {'q': 'JEAN', 'sort': 'price-desc'})
        self.assertEqual({product.name for product in response.context['products']}, {'Jean', 'Kadın Jean'})
        self.assertContains(response, 'JEAN filtresini kaldır')
        response = self.client.get(catalogue, {'sort': 'price-desc'})
        self.assertEqual(response.context['products'][0].name, 'Sneaker')
        response = self.client.get(catalogue, {'category': self.product.category_id})
        self.assertEqual(response.context['category_kind'], 'shoe')
        self.assertContains(response, 'data-kind="clothing" hidden disabled')

    def test_detail_add_keeps_selected_variant_and_shows_feedback(self):
        from django.urls import reverse

        response = self.client.post(reverse('cart-add', args=[self.variant.pk]), {
            'quantity': 1, 'return_to_product': '1',
        }, follow=True)
        self.assertContains(response, 'Ürün sepete eklendi.')
        self.assertContains(response, 'data-mobile-buy')
        self.assertEqual(response.wsgi_request.GET.get('size'), self.variant.size)

    def test_tracking_timeline_shows_carrier_progress_and_payment_retry(self):
        from django.urls import reverse
        from shop.models import Order, OrderEvent

        order = Order.objects.create(user=self.user, checkout_key='tracking', status=Order.Status.PENDING,
                                     payment_unconfirmed=True)
        url = reverse('order', args=[order.pk])
        self.assertContains(self.client.get(reverse('orders')), url + '#payment')
        self.assertContains(self.client.get(url), 'Ödemeyi tekrar dene')
        order.status = Order.Status.SHIPPED
        order.tracking_code = 'TEST-KARGO-42'
        order.save(update_fields=['status', 'tracking_code'])
        OrderEvent.objects.create(order=order, status=Order.Status.PAID)
        event = OrderEvent.objects.create(order=order, status=Order.Status.SHIPPED)
        response = self.client.get(url)
        self.assertEqual(response.context['tracking_steps'][2], ('Kargoya verildi', event.created_at, 'complete'))
        self.assertContains(response, 'TEST-KARGO-42')
        self.assertContains(response, 'Teslim edildi')
