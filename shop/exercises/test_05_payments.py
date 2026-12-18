from unittest.mock import Mock
from .fixtures import ShopFixture
from shop.models import Order
from shop.exceptions import PaymentUnavailable, ShopError
from shop.services.payments import pay_order

class PaymentTests(ShopFixture):
    def test_success_and_repeated_payment(self):
        o = self.pending(); g = Mock()
        g.charge.return_value = {'status': 'succeeded', 'reference': 'ref-1'}
        result = pay_order(self.user, o.id, g)
        self.assertEqual(result.status, 'paid')
        self.assertEqual(result.payment_reference, 'ref-1')
        pay_order(self.user, o.id, g)
        g.charge.assert_called_once_with(order_id=str(o.id), amount=o.total, idempotency_key=str(o.id))
        self.assertEqual(o.events.filter(status='paid').count(), 1)
        self.variant.refresh_from_db(); self.assertEqual(self.variant.stock, 3)

    def test_decline_returns_stock_once(self):
        o = self.pending(); g = Mock()
        g.charge.return_value = {'status': 'declined', 'reference': ''}
        self.assertEqual(pay_order(self.user, o.id, g).status, 'cancelled')
        with self.assertRaises(ShopError): pay_order(self.user, o.id, g)
        self.variant.refresh_from_db(); self.assertEqual(self.variant.stock, 5)
        self.assertEqual(g.charge.call_count, 1)
        self.assertEqual(o.events.filter(status='cancelled').count(), 1)

    def test_timeout_keeps_reservation_and_retry_uses_same_key(self):
        o = self.pending(); g = Mock()
        g.charge.side_effect = [PaymentUnavailable('timeout'), {'status': 'succeeded', 'reference': 'r'}]
        with self.assertRaises(PaymentUnavailable): pay_order(self.user, o.id, g)
        o.refresh_from_db(); self.assertEqual(o.status, 'pending')
        self.variant.refresh_from_db(); self.assertEqual(self.variant.stock, 3)
        pay_order(self.user, o.id, g)
        self.assertEqual(g.charge.call_args_list[0], g.charge.call_args_list[1])

    def test_other_users_order_never_calls_gateway(self):
        o = self.pending(user=self.other); g = Mock()
        with self.assertRaises(Order.DoesNotExist): pay_order(self.user, o.id, g)
        g.charge.assert_not_called()

    def test_unknown_result_preserves_pending(self):
        o = self.pending(); g = Mock(); g.charge.return_value = {'status': 'mystery'}
        with self.assertRaises(PaymentUnavailable): pay_order(self.user, o.id, g)
        o.refresh_from_db(); self.assertEqual(o.status, 'pending')
        self.variant.refresh_from_db(); self.assertEqual(self.variant.stock, 3)

    def test_anonymous_cannot_pay(self):
        from django.contrib.auth.models import AnonymousUser
        from django.core.exceptions import PermissionDenied
        o = self.pending(); g = Mock()
        with self.assertRaises(PermissionDenied): pay_order(AnonymousUser(), o.id, g)
        g.charge.assert_not_called()

    def test_shipped_order_does_not_charge_again(self):
        o = self.pending(); o.status = 'shipped'; o.save()
        g = Mock()
        self.assertEqual(pay_order(self.user, o.id, g).status, 'shipped')
        g.charge.assert_not_called()
