from decimal import Decimal

from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.db import transaction

from .models import Category, Product, Comment, Order, OrderProduct, ShippingAddress


def _get_cart(session):
    cart = session.get('cart')
    if not isinstance(cart, dict):
        cart = {}
    # Ensure all values are ints >= 0
    normalized = {}
    for k, v in cart.items():
        try:
            qty = int(v)
        except (TypeError, ValueError):
            qty = 0
        if qty > 0:
            normalized[str(k)] = qty
    session['cart'] = normalized
    session.modified = True
    return normalized


def _cart_count(cart: dict) -> int:
    return sum(int(qty) for qty in cart.values())


def _cart_totals(cart: dict):
    product_ids = [int(pid) for pid in cart.keys()] if cart else []
    products_by_id = {p.id: p for p in Product.objects.filter(id__in=product_ids)}
    items = []
    total = Decimal('0.00')

    for pid_str, qty in cart.items():
        pid = int(pid_str)
        product = products_by_id.get(pid)
        if not product:
            continue
        line_total = product.price * qty
        total += line_total
        items.append({
            'product': product,
            'qty': qty,
            'line_total': line_total,
        })

    return items, total


def _get_sorted_products(queryset, sort_value):
    if sort_value == 'price_asc':
        return queryset.order_by('price', '-id')
    if sort_value == 'price_desc':
        return queryset.order_by('-price', '-id')
    return queryset.order_by('-id')


def index(request):
    categories = Category.objects.all()
    sort_value = request.GET.get('sort', '')
    products = _get_sorted_products(Product.objects.all(), sort_value)
    context = {
        'categories': categories,
        'products': products,
        'selected_sort': sort_value,
    }
    return render(request, 'shop/index.html', context)


def product_by_category(request, category_slug):
    categories = Category.objects.all()
    category = Category.objects.get(slug=category_slug)
    sort_value = request.GET.get('sort', '')
    products = _get_sorted_products(Product.objects.filter(category=category), sort_value)
    context = {
        'categories': categories,
        'products': products,
        'selected_sort': sort_value,
    }
    return render(request, 'shop/index.html', context)


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug)

    # Comments are displayed under product details and can be posted from this page.
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('login')

        text = (request.POST.get('text') or '').strip()
        rate_raw = request.POST.get('rate')
        try:
            rate = int(rate_raw) if rate_raw is not None else 0
        except (TypeError, ValueError):
            rate = 0

        if 0 <= rate <= 5 and text:
            Comment.objects.create(
                product=product,
                text=text,
                rate=rate,
                user=request.user,
            )
            return redirect('product_detail', slug=product.slug)

        comment_error = 'Iltimos, matn kiriting va bahoni 0 dan 5 gacha kiriting.'
    else:
        comment_error = None

    comments = Comment.objects.filter(product=product).order_by('-time')
    context = {
        'product': product,
        'comments': comments,
        'comment_error': comment_error,
    }
    return render(request, 'shop/detail.html', context)


def about(request):
    return render(request, 'shop/about.html', {})


def cart_view(request):
    cart = _get_cart(request.session)
    cart_items, cart_total = _cart_totals(cart)
    context = {
        'cart_items': cart_items,
        'cart_total': cart_total,
    }
    return render(request, 'shop/cart.html', context)


@require_POST
def cart_add(request):
    cart = _get_cart(request.session)
    product_id = request.POST.get('product_id')
    qty_raw = request.POST.get('qty', '1')
    try:
        pid = int(product_id)
        qty = int(qty_raw)
    except (TypeError, ValueError):
        return JsonResponse({'ok': False, 'error': 'invalid_input'}, status=400)
    if qty <= 0:
        qty = 1

    # Validate product exists
    if not Product.objects.filter(id=pid).exists():
        return JsonResponse({'ok': False, 'error': 'product_not_found'}, status=404)

    key = str(pid)
    cart[key] = int(cart.get(key, 0)) + qty
    request.session['cart'] = cart
    request.session.modified = True
    return JsonResponse({'ok': True, 'count': _cart_count(cart)})


@require_POST
def cart_update(request):
    cart = _get_cart(request.session)
    product_id = request.POST.get('product_id')
    qty_raw = request.POST.get('qty')
    try:
        pid = int(product_id)
        qty = int(qty_raw)
    except (TypeError, ValueError):
        return JsonResponse({'ok': False, 'error': 'invalid_input'}, status=400)

    key = str(pid)
    if qty <= 0:
        cart.pop(key, None)
    else:
        cart[key] = qty
    request.session['cart'] = cart
    request.session.modified = True
    return JsonResponse({'ok': True, 'count': _cart_count(cart)})


@require_POST
def cart_clear(request):
    request.session['cart'] = {}
    request.session.modified = True
    return JsonResponse({'ok': True, 'count': 0})


def checkout(request):
    if not request.user.is_authenticated:
        return redirect('login')

    cart = _get_cart(request.session)
    cart_items, cart_total = _cart_totals(cart)

    if request.method == 'POST':
        payment = request.POST.get('payment', 'card')

        first_name = (request.POST.get('first_name') or '').strip()
        phone = (request.POST.get('phone') or '').strip()
        address = (request.POST.get('address') or '').strip()

        if address:
            ShippingAddress.objects.create(user=request.user, address=address)

        if cart_items:
            with transaction.atomic():
                order = Order.objects.create(
                    user=request.user,
                    created=timezone.now(),
                    payment_type='card' if payment == 'card' else 'cash',
                    delivery=False,
                )

                for item in cart_items:
                    OrderProduct.objects.create(
                        order=order,
                        product=item['product'],
                        quantity=item['qty'],
                        price=item['product'].price,
                    )

            # Clear cart after creating order.
            request.session['cart'] = {}
            request.session.modified = True

        if payment == 'cash':
            return redirect('checkout_success')
        return redirect('card_payment')

    context = {
        'cart_items': cart_items,
        'cart_total': cart_total,
    }
    return render(request, 'shop/checkout.html', context)


def checkout_success(request):
    return render(request, 'shop/checkout_success.html', {})


def card_payment(request):
    if request.method == 'POST':
        return redirect('checkout_success')
    return render(request, 'shop/card_payment.html', {})


