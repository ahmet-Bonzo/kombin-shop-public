from django.shortcuts import render

from .services.cart import release_expired_reservations
from .services.catalog import filter_products


def home(request):
    release_expired_reservations()
    categories = ['Üst', 'Alt', 'Ayakkabı']
    featured = {}
    for product in filter_products().filter(category__name__in=categories).select_related('category').prefetch_related('photos'):
        featured.setdefault(product.category.name, product)
    return render(request, 'shop/home.html', {
        'featured_products': [featured[category] for category in categories if category in featured],
    })
