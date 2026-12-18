from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse

from .exceptions import ShopError
from .services.orders import advance_order
from .models import Category, Product, ProductVariant, Favorite, CartItem, Order, OrderItem, OrderEvent, ProductView
admin.site.register([Category, Product, Favorite, CartItem, ProductView])


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ("product", "color", "size", "stock")
    list_editable = ("stock",)
    ordering = ("product__name", "color", "size")

    def get_queryset(self, request):
        return super().get_queryset(request).filter(product__active=True)


class FulfillmentForm(forms.Form):
    target = forms.CharField(widget=forms.HiddenInput)
    tracking_code = forms.CharField(label='Kargo takip kodu', max_length=100, required=False)

    def __init__(self, *args, target, **kwargs):
        super().__init__(*args, initial={'target': target}, **kwargs)
        self.target = target
        if target == Order.Status.SHIPPED:
            self.fields['tracking_code'].required = True
        else:
            del self.fields['tracking_code']

    def clean_target(self):
        if self.cleaned_data['target'] != self.target:
            raise forms.ValidationError('Siparişin durumu değişti. Güncel işlemi kontrol edip tekrar gönder.')
        return self.target


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'status', 'tracking_code', 'total']
    list_filter = ['status']
    readonly_fields = [field.name for field in Order._meta.fields]
    change_form_template = 'admin/shop/order/change_form.html'
    fulfillment_steps = {
        Order.Status.PAID: (Order.Status.SHIPPED, 'Kargoya ver'),
        Order.Status.SHIPPED: (Order.Status.DELIVERED, 'Teslim edildi olarak işaretle'),
    }

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        return [
            path('<uuid:object_id>/fulfillment/', self.admin_site.admin_view(self.fulfillment_view),
                 name='shop_order_fulfillment'),
        ] + super().get_urls()

    def change_view(self, request, object_id, form_url='', extra_context=None):
        order = self.get_object(request, object_id)
        context = dict(extra_context or {})
        if order and self.has_change_permission(request, order):
            step = self.fulfillment_steps.get(order.status)
            if step:
                context['fulfillment_label'] = step[1]
                context['fulfillment_url'] = reverse('admin:shop_order_fulfillment', args=[order.pk])
        return super().change_view(request, object_id, form_url, context)

    def fulfillment_view(self, request, object_id):
        order = self.get_object(request, str(object_id))
        if order is None:
            raise Http404
        if not self.has_change_permission(request, order):
            raise PermissionDenied

        change_url = reverse('admin:shop_order_change', args=[order.pk])
        step = self.fulfillment_steps.get(order.status)
        if step is None:
            self.message_user(request, 'Bu sipariş için bekleyen kargo işlemi yok.', messages.WARNING)
            return redirect(change_url)

        target, title = step
        form = FulfillmentForm(request.POST if request.method == 'POST' else None, target=target)
        if request.method == 'POST' and form.is_valid():
            try:
                updated = advance_order(request.user, order.pk, form.cleaned_data['target'],
                                        form.cleaned_data.get('tracking_code', ''))
            except ShopError as exc:
                form.add_error(None, str(exc))
            else:
                self.log_change(request, updated, f'Kargo durumu: {updated.get_status_display()}')
                self.message_user(request, f'Sipariş durumu güncellendi: {updated.get_status_display()}.')
                return redirect(change_url)
        return TemplateResponse(request, 'admin/shop/order/fulfillment.html', {
            **self.admin_site.each_context(request),
            'title': title,
            'opts': self.model._meta,
            'order': order,
            'change_url': change_url,
            'form': form,
        })


@admin.register(OrderItem, OrderEvent)
class ImmutableOrderDataAdmin(admin.ModelAdmin):
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
