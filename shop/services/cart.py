from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from shop.exceptions import OutOfStock, ShopError
from shop.models import CartItem, ProductVariant


RESERVATION_MINUTES = 20


@transaction.atomic
def add_to_cart(user, variant_id, quantity):
    if not user.is_authenticated:
        raise PermissionDenied("Sepete eklemek için giriş yapmalısın.")
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("Adet pozitif bir tam sayı olmalı.")

    get_user_model().objects.select_for_update().get(pk=user.pk)
    item = CartItem.objects.filter(user=user, variant_id=variant_id).first()
    variant = ProductVariant.objects.select_for_update().get(pk=variant_id)
    if item is not None and item.reserved_until and item.reserved_until <= timezone.now():
        reserve_quantity(item, variant, 0)
        item = None
    if item is None:
        item = CartItem(user=user, variant=variant)
    current_quantity = item.quantity if item.pk else 0
    return reserve_quantity(item, variant, current_quantity + quantity)


@transaction.atomic
def set_quantity(user, item_id, quantity):
    if not user.is_authenticated:
        raise PermissionDenied("Sepeti düzenlemek için giriş yapmalısın.")
    if type(quantity) is not int or quantity < 0:
        raise ValueError("Adet sıfır veya pozitif bir tam sayı olmalı.")

    get_user_model().objects.select_for_update().get(pk=user.pk)
    item = CartItem.objects.get(pk=item_id, user=user)
    variant = ProductVariant.objects.select_for_update().get(pk=item.variant_id)
    if quantity and item.reserved_until and item.reserved_until <= timezone.now():
        raise ShopError("Sepet rezervasyonunun s?resi doldu. Sepetini yeniden kontrol et.")
    return reserve_quantity(item, variant, quantity)


def reserve_quantity(item, variant, quantity):
    reserved = item.quantity if item.stock_reserved else 0
    difference = quantity - reserved
    if difference > 0:
        if not variant.product.active:
            raise ShopError("Ürün satışa kapalı.")
        if difference > variant.stock:
            raise OutOfStock("Stokta yeterli ürün yok.")

    if difference:
        variant.stock -= difference
        variant.save(update_fields=['stock'])
    if quantity == 0:
        item.delete()
        return None
    if difference > 0 or item.reserved_until is None:
        item.reserved_until = timezone.now() + timedelta(minutes=RESERVATION_MINUTES)
    item.quantity = quantity
    item.stock_reserved = True
    item.save()
    return item


def release_expired_reservations():
    cutoff = timezone.now()
    expired = CartItem.objects.filter(stock_reserved=True, reserved_until__lte=cutoff)
    user_ids = list(expired.order_by('user_id').values_list('user_id', flat=True).distinct())
    released = 0
    for user_id in user_ids:
        with transaction.atomic():
            if not get_user_model().objects.select_for_update().filter(pk=user_id).exists():
                continue
            items = list(expired.filter(user_id=user_id).order_by('variant_id'))
            for item in items:
                ProductVariant.objects.filter(pk=item.variant_id).update(stock=F('stock') + item.quantity)
                item.delete()
            released += len(items)
    return released
