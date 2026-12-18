from django.urls import path
from . import web
urlpatterns = [
    path('products/', web.products, name='products'),
    path('products/<int:pk>/', web.detail, name='product'),
    path('favorites/', web.favorite_list, name='favorites'),
    path('favorites/<int:pk>/', web.favorite_action, name='favorite-action'),
    path('cart/', web.cart_page, name='cart'),
    path('cart/add/<int:pk>/', web.cart_add, name='cart-add'),
    path('cart/item/<int:pk>/', web.cart_update, name='cart-update'),
    path('checkout/', web.checkout_action, name='checkout'),
    path('orders/', web.order_list, name='orders'),
    path('orders/<uuid:pk>/', web.order_detail, name='order'),
    path('orders/<uuid:pk>/pay/', web.pay, name='pay'),
    path('outfit/', web.outfit, name='outfit'),
    path('accounts/signup/', web.signup, name='signup'),
]
