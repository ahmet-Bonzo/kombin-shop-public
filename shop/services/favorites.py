from django.core.exceptions import PermissionDenied
from django.db import transaction

from shop.models import Favorite, Product


@transaction.atomic
def set_favorite(user, product_id, enabled, color=''):
    if not user.is_authenticated:
        raise PermissionDenied("Favoriler için giriş yapmalısın.")

    product = Product.objects.get(pk=product_id)
    if len(color) > 40:
        raise ValueError("Geçersiz renk.")
    if enabled:
        if color and not product.variants.filter(color=color).exists():
            raise ValueError("Geçersiz renk.")
        Favorite.objects.get_or_create(user=user, product=product, color=color)
        if color:
            Favorite.objects.filter(user=user, product=product, color="").delete()
        return True

    Favorite.objects.filter(user=user, product=product, color=color).delete()
    return False
