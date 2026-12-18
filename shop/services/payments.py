from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.contrib.auth import get_user_model
from shop.models import *
from shop.exceptions import *

def pay_order(user, order_id, gateway):
    '''
    GÖREV 05 — Order kaydını user ile bul; başkası/yoksa Order.DoesNotExist.
    Girişsiz kullanıcıya PermissionDenied. Siparişi atomic içinde kilitle.
    paid/shipped/delivered ise gateway çağırmadan aynı siparişi döndür.
    cancelled ise ShopError. pending için gateway.charge(order_id=str(order.id),
    amount=order.total, idempotency_key=str(order.id)) çağır.
    Bu eğitim sürümünde order kilidi çağrı boyunca tutulabilir (5sn timeout).
    Timeout/PaymentUnavailable olursa pending ve rezervasyon KALSIN; aynı anahtarla tekrar dene.
    succeeded: paid, payment_reference ve tek event kaydet.
    declined: cancelled ve event; varyantları id sırasıyla kilitleyip stoğu bir kez iade et.
    Bilinmeyen sonuç -> PaymentUnavailable; yerel durum değişmesin. Order döndür.
    Üretimde uzun transaction yerine outbox/webhook tasarımı gerekir.
    '''
    # Kodunu bu açıklamanın ALTINA yaz; tamamlayınca raise satırını kaldır.

    if not user.is_authenticated:
        raise PermissionDenied("Odeme yapmak için giriş yapmalısın.") 

    with transaction.atomic():
        order = Order.objects.select_for_update().get(id=order_id,user=user)

        if order.status in("paid","shipped","delivered"):
            return order

        if order.status ==("cancelled"):
            raise ShopError("İptal edilne siparişten odeme alınamaz.")

        result = gateway.charge(order_id=str(order.id),amount=order.total,idempotency_key=str(order.id))


        if result.get("status") == "succeeded":
            order.status ="paid"
            order.payment_reference=result["reference"]
            order.payment_unconfirmed = False
            order.save()
            OrderEvent.objects.create(
                order=order,
                status="paid"
            )
            return order
        if result.get("status") == "declined":
            order_items = list(order.items.all())
            variant_ids = []
            for item in order_items:
                variant_ids.append(item.variant_id)
            variants = list(ProductVariant.objects.select_for_update().filter(id__in=variant_ids).order_by("id"))
            variants_by_id = {}
            for variant in variants:
                variants_by_id[variant.id] = variant

            for item in order_items:
                variant = variants_by_id[item.variant_id]
                variant.stock += item.quantity
                variant.save(update_fields=["stock"])
            
            order.status = "cancelled"
            order.payment_unconfirmed = False
            order.save(update_fields=["status", "payment_unconfirmed"])
            OrderEvent.objects.create(order=order,status="cancelled")

            return order
        raise PaymentUnavailable("Ödeme servisinden bilinmeyen sonuç geldi.")
            
