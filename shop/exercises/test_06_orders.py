from django.core.exceptions import PermissionDenied
from .fixtures import ShopFixture
from shop.models import Order
from shop.exceptions import ShopError
from shop.services.orders import get_order, advance_order

class OrderTests(ShopFixture):
    def test_owner_can_track_but_other_user_cannot(self):
        o = self.pending()
        self.assertEqual(get_order(self.user, o.id).pk, o.pk)
        with self.assertRaises(Order.DoesNotExist): get_order(self.other, o.id)

    def test_staff_shipping_then_delivery(self):
        o = self.pending(); o.status='paid'; o.save()
        result = advance_order(self.staff, o.id, 'shipped', 'TR123')
        self.assertEqual(result.tracking_code, 'TR123')
        self.assertEqual(result.status, 'shipped')
        self.assertEqual(advance_order(self.staff, o.id, 'delivered').status, 'delivered')
        self.assertEqual(list(o.events.values_list('status', flat=True)), ['pending', 'shipped', 'delivered'])

    def test_customer_cannot_advance(self):
        o = self.pending()
        with self.assertRaises(PermissionDenied): advance_order(self.user, o.id, 'shipped', 'TR')

    def test_invalid_transition(self):
        o = self.pending()
        for status in ['shipped', 'delivered', 'paid', 'cancelled']:
            with self.subTest(status=status), self.assertRaises(ShopError): advance_order(self.staff, o.id, status, 'TR')

    def test_shipping_requires_tracking(self):
        o = self.pending(); o.status='paid'; o.save()
        with self.assertRaises(ShopError): advance_order(self.staff, o.id, 'shipped')
        o.refresh_from_db(); self.assertEqual(o.status, 'paid')

    def test_anonymous_cannot_read_or_advance(self):
        from django.contrib.auth.models import AnonymousUser
        o = self.pending()
        with self.assertRaises(PermissionDenied): get_order(AnonymousUser(), o.id)
        with self.assertRaises(PermissionDenied): advance_order(AnonymousUser(), o.id, 'shipped', 'TR')
