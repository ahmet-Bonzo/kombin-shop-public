from decimal import Decimal
from threading import Thread
from unittest.mock import patch, Mock
import requests
from django.test import TestCase, SimpleTestCase, Client, override_settings
from django.db import IntegrityError, transaction
from django.urls import reverse
from shop.exercises.fixtures import ShopFixture
from shop.models import ProductVariant, CartItem, Favorite, Order
from shop.integrations import PaymentGateway, OllamaClient
from shop.exceptions import PaymentUnavailable, RecommendationUnavailable
from shop.management.commands.mock_payment import make_server

class ModelTests(ShopFixture):
    def test_product_name(self): self.assertEqual(str(self.product), 'Tişört')

    def test_database_constraints(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductVariant.objects.create(product=self.product, size='M', color='Siyah', stock=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CartItem.objects.create(user=self.user, variant=self.variant, quantity=0)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.variant.stock = -1; self.variant.save()

    def test_favorite_unique_per_user(self):
        Favorite.objects.create(user=self.user, product=self.product)
        Favorite.objects.create(user=self.other, product=self.product)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Favorite.objects.create(user=self.user, product=self.product)

class WebTests(ShopFixture):
    def test_home_signup_login_pages(self):
        for url in ['/', '/accounts/signup/', '/accounts/login/']:
            with self.subTest(url=url): self.assertEqual(self.client.get(url).status_code, 200)

    def test_private_pages_require_login(self):
        for url in ['/cart/', '/favorites/', '/orders/']:
            with self.subTest(url=url): self.assertEqual(self.client.get(url).status_code, 302)

    def test_mutation_requires_post_and_csrf(self):
        c = Client(enforce_csrf_checks=True); c.force_login(self.user)
        url = reverse('cart-add', args=[self.variant.pk])
        self.assertEqual(c.get(url).status_code, 405)
        self.assertEqual(c.post(url, {'quantity': 1}).status_code, 403)

    def test_detail_records_only_logged_in_history(self):
        from shop.models import ProductView
        self.client.get(reverse('product', args=[self.product.pk]))
        self.assertEqual(ProductView.objects.count(), 0)
        self.client.force_login(self.user)
        self.client.get(reverse('product', args=[self.product.pk]))
        self.assertEqual(ProductView.objects.get().user, self.user)

    def test_unfinished_task_returns_explicit_501(self):
        with patch('shop.web.catalog.filter_products', side_effect=NotImplementedError):
            self.assertContains(self.client.get('/products/'), 'henüz tamamlanmadı', status_code=501)

    def test_catalog_view_wires_filters(self):
        with patch('shop.web.catalog.filter_products', return_value=[self.product]) as service:
            r = self.client.get('/products/', {'category': self.category.pk, 'size': 'M', 'color': 'Siyah'})
            self.assertContains(r, 'Tişört')
            service.assert_called_once_with(category_id=self.category.pk, size='M', color='Siyah')

    def test_storefront_fulfillment_routes_removed(self):
        self.client.force_login(self.staff)
        order = self.pending()
        self.assertEqual(self.client.get('/staff/orders/').status_code, 404)
        self.assertEqual(self.client.post(f'/orders/{order.pk}/advance/').status_code, 404)

    def test_admin_fulfillment_requires_order_change_permission(self):
        order = self.pending()
        url = reverse('admin:shop_order_fulfillment', args=[order.pk])
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(url, {'target': 'shipped'}).status_code, 403)

    def test_admin_ships_and_delivers_order_with_tracking_history(self):
        from django.contrib.auth.models import Permission

        self.staff.user_permissions.add(Permission.objects.get(content_type__app_label='shop', codename='change_order'))
        self.client.force_login(self.staff)
        order = self.pending()
        order.status = Order.Status.PAID
        order.save(update_fields=['status'])
        url = reverse('admin:shop_order_fulfillment', args=[order.pk])
        change = reverse('admin:shop_order_change', args=[order.pk])
        self.assertContains(self.client.get(change), url)
        self.assertContains(self.client.post(url, {'target': 'shipped'}), 'name="tracking_code"')
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertRedirects(self.client.post(url, {'target': 'shipped', 'tracking_code': 'KARGO-123'}), change)
        self.assertEqual(self.client.post(url, {'target': 'shipped', 'tracking_code': 'KARGO-123'}).status_code, 200)
        self.assertRedirects(self.client.post(url, {'target': 'delivered'}), change)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.DELIVERED)
        self.assertEqual(order.tracking_code, 'KARGO-123')
        self.assertEqual(list(order.events.values_list('status', flat=True)), ['pending', 'shipped', 'delivered'])

    def test_cart_and_orders_scoped_to_current_user(self):
        CartItem.objects.create(user=self.other, variant=self.variant, quantity=1)
        self.client.force_login(self.user)
        self.assertContains(self.client.get('/cart/'), 'Sepetin boş')
        self.assertContains(self.client.get('/orders/'), 'Sipariş yok')

    def test_service_missing_object_maps_to_404(self):
        import uuid
        self.client.force_login(self.user)
        with patch('shop.web.orders.get_order', side_effect=Order.DoesNotExist):
            self.assertEqual(self.client.get(reverse('order', args=[uuid.uuid4()])).status_code, 404)

class AdapterTests(SimpleTestCase):
    @patch('shop.integrations.requests.post')
    def test_payment_request_contract(self, post):
        post.return_value.json.return_value = {'status': 'succeeded', 'reference': 'r'}
        result = PaymentGateway().charge(order_id='order', amount=Decimal('100.10'), idempotency_key='key')
        self.assertEqual(result['reference'], 'r')
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs['json']['amount'], '100.10')
        self.assertEqual(kwargs['headers']['Idempotency-Key'], 'key')
        self.assertEqual(kwargs['timeout'], 5)

    @patch('shop.integrations.requests.post', side_effect=requests.Timeout)
    def test_timeout_normalized(self, post):
        with self.assertRaises(PaymentUnavailable):
            PaymentGateway().charge(order_id='o', amount=Decimal('1'), idempotency_key='k')

    @override_settings(OLLAMA_MODEL='test-model')
    @patch('shop.integrations.requests.post')
    def test_ollama_json_contract(self, post):
        post.return_value.json.return_value = {'message': {'content': '{"product_ids": [1]}'}}
        self.assertEqual(OllamaClient().suggest(history=[1], candidates=[], limit=3), {'product_ids': [1]})
        self.assertFalse(post.call_args.kwargs['json']['stream'])
        self.assertEqual(post.call_args.kwargs['json']['format'], 'json')

    @override_settings(OLLAMA_MODEL='test-model')
    @patch('shop.integrations.requests.post')
    def test_bad_llm_json_normalized(self, post):
        post.return_value.json.return_value = {'message': {'content': 'invalid'}}
        with self.assertRaises(RecommendationUnavailable): OllamaClient().suggest(history=[], candidates=[], limit=3)

    @override_settings(OLLAMA_MODEL='')
    def test_llm_not_configured(self):
        with self.assertRaises(RecommendationUnavailable): OllamaClient().suggest(history=[], candidates=[], limit=3)

class MockGatewayHTTPTests(SimpleTestCase):
    def setUp(self):
        self.server = make_server(0)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f'http://127.0.0.1:{self.server.server_port}/charge'
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=3)

    def test_real_http_roundtrip_and_idempotency(self):
        g = PaymentGateway(url=self.url)
        args = dict(order_id='o', amount=Decimal('2'), idempotency_key='key')
        a = g.charge(**args); b = g.charge(**args)
        self.assertEqual(a, b); self.assertEqual(a['status'], 'succeeded')
        with self.assertRaises(PaymentUnavailable): g.charge(**{**args, 'amount': Decimal('3')})

    def test_decline(self):
        g = PaymentGateway(url=self.url, token='declined')
        self.assertEqual(g.charge(order_id='o', amount=Decimal('2'), idempotency_key='k')['status'], 'declined')
