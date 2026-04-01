from django.urls import path

from .views import (
    index,
    product_by_category,
    product_detail,
    about,
    cart_view,
    cart_add,
    cart_update,
    cart_clear,
    checkout,
    checkout_success,
    card_payment,
)

urlpatterns = [
    path('', index, name='index'),
    path('category/<slug:category_slug>/', product_by_category, name='by_category'),
    path('product/<slug:slug>/', product_detail, name='product_detail'),
    path('about/', about, name='about'),
    path('cart/', cart_view, name='cart'),
    path('cart/add/', cart_add, name='cart_add'),
    path('cart/update/', cart_update, name='cart_update'),
    path('cart/clear/', cart_clear, name='cart_clear'),
    path('checkout/', checkout, name='checkout'),
    path('checkout/success/', checkout_success, name='checkout_success'),
    path('checkout/card/', card_payment, name='card_payment'),
]
