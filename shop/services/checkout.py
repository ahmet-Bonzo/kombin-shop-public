from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone
from django.contrib.auth import get_user_model
from shop.models import *
from shop.exceptions import *
from decimal import Decimal

def create_order(user, checkout_key):
    '''
    GÖREV 04 + 07 — Girişsiz kullanıcıya PermissionDenied. Anahtar 1..100 karakter;
    boş/whitespace ise ValueError. transaction.atomic kullan.
    Kullanıcı satırını kilitle. Aynı user+checkout_key siparişi varsa onu döndür.
    Boş sepete ShopError. Varyantları id sırasıyla select_for_update ile kilitle.
    Tüm kalemlerin aktifliğini doğrula; yalnızca ayrılmamış eski sepet kalemlerinin stoğunu ayır.
    Bir kalem yetersizse OutOfStock ve TÜM işlemler rollback olmalı.
    Fiyatı DB'den al; OrderItem içinde ad/fiyat snapshot sakla. Decimal toplam kullan.
    pending Order ve tek pending OrderEvent oluştur, yalnızca bu sepeti temizle.
    Order döndür. Harici ödeme çağrısını bu transaction içine koyma.
    PostgreSQL'de iki kullanıcı son stoğu almaya çalışırsa yalnız biri başarmalı.
    '''
    # Kodunu bu açıklamanın ALTINA yaz; tamamlayınca raise satırını kaldır.

    if not user.is_authenticated:
        raise PermissionDenied("Sipariş olusturmak için yapmalısın.") 

    if not isinstance(checkout_key,str) or len(checkout_key)>100 or checkout_key.strip()=='' :
        raise ValueError("Sipariş anahtarı 1–100 karakter olmalı ve boş olmamalı.")

    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk) #kral bu kullanıcıyı kilitler
        existing_order = Order.objects.filter(
            user=user,
            checkout_key=checkout_key
        ).first()    
        if existing_order is not None:
            return existing_order
        cart_items = list(CartItem.objects.filter(user=user))
        if any(item.reserved_until and item.reserved_until <= timezone.now() for item in cart_items):
            raise ShopError("Sepet rezervasyonunun süresi doldu. Sepetini yeniden kontrol et.")
        if not cart_items:
            raise ShopError("Sepet boş.")
       
        variant_ids = []
        for item in cart_items:
            variant_ids.append(item.variant_id)

        variants = list(ProductVariant.objects.select_for_update().filter(id__in=variant_ids).order_by("id"))  # bu  varyantı yani  itemi kilitler

        variants_by_id = {}
        for variant in variants:
            variants_by_id[variant.id] = variant

        total = Decimal("0.00")
        for item in cart_items:
            variant = variants_by_id[item.variant_id]

            if not variant.product.active:
                raise ShopError("Ürün satışa kapalı.")

            if not item.stock_reserved and item.quantity > variant.stock:
                raise OutOfStock("Stokta yeterli ürün yok.")       
            total += variant.product.price * item.quantity
        order = Order.objects.create(
            user=user,
            checkout_key=checkout_key,
            total=total,
            status="pending"
        )

        for item in cart_items:
            variant = variants_by_id[item.variant_id]

            OrderItem.objects.create(
                order=order,
                variant=variant,
                product_name=variant.product.name,
                unit_price=variant.product.price,
                quantity=item.quantity
            )

            if not item.stock_reserved:
                variant.stock -= item.quantity
                variant.save(update_fields=["stock"])

        OrderEvent.objects.create(
            order=order,
            status="pending"
        )

        cart_item_ids = []
        for item in cart_items:
            cart_item_ids.append(item.id)

        CartItem.objects.filter(
            user=user,
            id__in=cart_item_ids
        ).delete()

        return order
