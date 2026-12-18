from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.contrib.auth import get_user_model
from shop.models import *
from shop.exceptions import *

def get_order(user, order_id):
    '''
    GÖREV 06A — Girişsiz kullanıcıya PermissionDenied.
    Yalnızca kullanıcının siparişini döndür; yok/başkasınınsa Order.DoesNotExist.
    '''
    # Kodunu bu açıklamanın ALTINA yaz; tamamlayınca raise satırını kaldır.

    if not user.is_authenticated:
        raise PermissionDenied("Sipariş gormek için yapmalısın.") 
       

    return Order.objects.get(id=order_id,user=user)
    


def advance_order(actor, order_id, target_status, tracking_code=""):
    '''
    GÖREV 06B — Yalnız is_staff kullanıcı; diğerlerine PermissionDenied.
    Siparişi atomic içinde kilitle. Sadece paid->shipped ve shipped->delivered.
    Diğer geçişlere ShopError. shipped için boş olmayan tracking_code gerekli.
    Durumu/kargo kodunu kaydet, bir OrderEvent oluştur ve Order döndür.
    '''
    # Kodunu bu açıklamanın ALTINA yaz; tamamlayınca raise satırını kaldır.

    if not actor.is_authenticated or not actor.is_staff:
        raise PermissionDenied("Bu işlem için yetkili olmalısın.")

    with transaction.atomic():
        order = Order.objects.select_for_update().get(id=order_id)

        allowed_transitions = {
            "paid": "shipped",
            "shipped": "delivered"
        }

        if (
            order.status not in allowed_transitions
            or allowed_transitions.get(order.status) != target_status
        ):
            raise ShopError("Geçersiz sipariş durumu geçişi.")

        if target_status == "shipped":
            if not isinstance(tracking_code, str) or not tracking_code.strip():
                raise ShopError("Kargo takip kodu gerekli.")

            order.tracking_code = tracking_code.strip()

        order.status = target_status
        order.save()

        OrderEvent.objects.create(
            order=order,
            status=target_status
        )

        return order

