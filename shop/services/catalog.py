from shop.models import Product


CLOTHING_SIZES = ('XXS', 'XS', 'S', 'M', 'L', 'XL', 'XXL', '3XL', '4XL')


def size_order(size):
    if size in CLOTHING_SIZES:
        return 0, CLOTHING_SIZES.index(size), ''
    if size.isdecimal():
        return 1, int(size), ''
    return 2, 0, size.casefold()


def filter_products(*, category_id=None, size=None, color=None, audience=None):
    """Return active products with at least one in-stock matching variant."""
    conditions = {'active': True, 'variants__stock__gt': 0}
    if size is not None:
        conditions['variants__size'] = size
    if color is not None:
        conditions['variants__color'] = color
    if category_id is not None:
        conditions['category_id'] = category_id
    if audience in (Product.Audience.WOMEN, Product.Audience.MEN):
        conditions['audience__in'] = [audience, Product.Audience.UNISEX]
    elif audience:
        conditions['audience'] = audience
    return Product.objects.filter(**conditions).distinct().order_by('id')
