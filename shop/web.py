"""Hazır ekranlar: iş kuralları services içindeki öğrenci görevlerine gider."""
import uuid
from urllib.parse import urlencode
from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db.models import Prefetch, prefetch_related_objects
from django.http import Http404, HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_POST
from .models import *
from .exceptions import PaymentUnavailable, ShopError
from .services import catalog, favorites, cart, checkout, payments, orders, recommendations
from .integrations import PaymentGateway, OllamaClient


def task_errors(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        try: return view(request, *args, **kwargs)
        except NotImplementedError:
            return render(request, 'shop/message.html', {'message': 'Bu özelliğin görevi henüz tamamlanmadı. Görev rehberindeki adımla devam et.'}, status=501)
        except ObjectDoesNotExist: raise Http404
        except (ValueError, ValidationError):
            return render(request, 'shop/message.html', {'message': 'Geçersiz giriş.'}, status=400)
        except ShopError as exc:
            return render(request, 'shop/message.html', {'message': str(exc)}, status=400)
    return wrapped


def signup(request):
    form = UserCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('login')
    return render(request, 'registration/signup.html', {'form': form})


@task_errors
def products(request):
    cart.release_expired_reservations()
    category = request.GET.get('category')
    audience = request.GET.get('audience')
    color = request.GET.get('color')
    photos = ProductPhoto.objects.all()
    if color:
        photos = photos.filter(color=color)
    filters = {
        'category_id': int(category) if category else None,
        'size': request.GET.get('size') or None,
        'color': color or None,
    }
    if audience:
        filters['audience'] = audience
    query = request.GET.get('q', '').strip()[:120]
    sort = request.GET.get('sort', '')
    items = list(catalog.filter_products(**filters))
    if query:
        terms = query.casefold().replace('i̇', 'i').split()
        items = [
            item for item in items
            if all(term in item.name.casefold().replace('i̇', 'i') for term in terms)
        ]
    if sort in ('price-asc', 'price-desc'):
        items.sort(key=lambda item: item.price, reverse=sort == 'price-desc')
    prefetch_related_objects(items, 'category', Prefetch('photos', queryset=photos, to_attr='catalog_photos'))
    options = ProductVariant.objects.filter(product__active=True, stock__gt=0)
    categories = list(Category.objects.all())
    labels = {str(item.pk): item.name for item in categories}
    selected_filters = {
        'q': query,
        'audience': dict(Product.Audience.choices).get(audience),
        'category': labels.get(category),
        'size': request.GET.get('size'),
        'color': color,
    }
    chips = []
    for key, label in selected_filters.items():
        if label:
            remaining = request.GET.copy()
            remaining.pop(key, None)
            suffix = remaining.urlencode()
            chips.append({'label': label, 'url': reverse('products') + ('?' + suffix if suffix else '')})
    sizes = sorted(set(options.values_list('size', flat=True)), key=catalog.size_order)
    return render(request, 'shop/products.html', {
        'products': items,
        'categories': categories,
        'audiences': Product.Audience.choices,
        'sizes': [(size, 'shoe' if size.isdecimal() else 'clothing') for size in sizes],
        'category_kind': 'shoe' if labels.get(category) == 'Ayakkabı' else 'clothing' if category in labels else '',
        'chips': chips,
        'search_query': query,
        'colors': options.order_by('color').values_list('color', flat=True).distinct(),
    })


def detail(request, pk):
    cart.release_expired_reservations()
    product = get_object_or_404(Product, pk=pk, active=True)
    if request.user.is_authenticated:
        ProductView.objects.create(user=request.user, product=product)
    variants = sorted(product.variants.all(), key=lambda variant: catalog.size_order(variant.size))
    return render(request, 'shop/detail.html', {'product': product, 'variants': variants})


@login_required
@require_POST
@task_errors
def favorite_action(request, pk):
    favorites.set_favorite(
        request.user, pk, request.POST.get('enabled') == '1', request.POST.get('color', ''),
    )
    return redirect('favorites')


def first_photo(product, color):
    return next((photo for photo in product.photos.all() if not color or photo.color == color), None)


@login_required
def favorite_list(request):
    items = Favorite.objects.filter(user=request.user).select_related('product__category').prefetch_related('product__photos')
    for item in items:
        item.photo = first_photo(item.product, item.color)
    return render(request, 'shop/favorites.html', {'favorites': items})


@login_required
@require_POST
@task_errors
def cart_add(request, pk):
    cart.release_expired_reservations()
    item = cart.add_to_cart(request.user, pk, int(request.POST.get('quantity', '1')))
    if request.POST.get('return_to_product') == '1':
        messages.success(request, 'Ürün sepete eklendi.', extra_tags='cart-added')
        return redirect(reverse('product', args=[item.variant.product_id]) + '?' + urlencode({
            'color': item.variant.color, 'size': item.variant.size,
        }))
    return redirect('cart')


@login_required
@require_POST
@task_errors
def cart_update(request, pk):
    cart.release_expired_reservations()
    cart.set_quantity(request.user, pk, int(request.POST.get('quantity', '0')))
    return redirect('cart')


@login_required
def cart_page(request):
    cart.release_expired_reservations()
    items = list(CartItem.objects.filter(user=request.user)
                 .select_related('variant__product__category').prefetch_related('variant__product__photos'))
    for item in items:
        item.photo = first_photo(item.variant.product, item.variant.color)
        item.max_quantity = item.variant.stock + (item.quantity if item.stock_reserved else 0)
    key = request.session.setdefault('checkout_key', str(uuid.uuid4()))
    return render(request, 'shop/cart.html', {'items': items, 'checkout_key': key,
        'reservation_minutes': cart.RESERVATION_MINUTES,
        'total': sum(i.quantity * i.variant.product.price for i in items)})


@login_required
@require_POST
@task_errors
def checkout_action(request):
    cart.release_expired_reservations()
    order = checkout.create_order(request.user, request.POST.get('checkout_key', ''))
    request.session.pop('checkout_key', None)
    return redirect('order', pk=order.pk)


@login_required
def order_list(request):
    return render(request, 'shop/orders.html', {'orders': Order.objects.filter(user=request.user).order_by('-created_at')})


@login_required
@task_errors
def order_detail(request, pk):
    order = orders.get_order(request.user, pk)
    events = {event.status: event.created_at for event in order.events.order_by('created_at', 'pk')}
    steps = [('Sipariş oluşturuldu', order.created_at, 'complete')]
    if order.status == Order.Status.CANCELLED:
        steps.append(('Ödeme başarısız', events.get(Order.Status.CANCELLED), 'failed'))
    else:
        paid = order.status in (Order.Status.PAID, Order.Status.SHIPPED, Order.Status.DELIVERED)
        steps.append((order.payment_status_label, events.get(Order.Status.PAID), 'complete' if paid else 'current'))
        for status, is_complete in (
            (Order.Status.SHIPPED, order.status in (Order.Status.SHIPPED, Order.Status.DELIVERED)),
            (Order.Status.DELIVERED, order.status == Order.Status.DELIVERED),
        ):
            steps.append((status.label, events.get(status), 'complete' if is_complete else 'waiting'))
    return render(request, 'shop/order.html', {'order': order, 'tracking_steps': steps})


@login_required
@require_POST
@task_errors
def pay(request, pk):
    token = request.POST.get('token', 'approved')
    if token not in ('approved', 'declined'): raise ValueError()
    try:
        payments.pay_order(request.user, pk, PaymentGateway(token=token))
    except PaymentUnavailable:
        Order.objects.filter(pk=pk, user=request.user, status=Order.Status.PENDING).update(payment_unconfirmed=True)
        messages.warning(request, 'Ödeme sonucu doğrulanamadı. Aynı siparişten tekrar deneyebilirsin.')
    return redirect('order', pk=pk)


@login_required
@require_POST
@task_errors
def outfit(request):
    sonuc = recommendations.recommend_outfit(request.user, OllamaClient(), limit=4)
    prefetch_related_objects(
        sonuc['products'],
        Prefetch('photos', queryset=ProductPhoto.objects.all(), to_attr='catalog_photos'),
    )
    return render(request, 'shop/outfit.html', sonuc)
