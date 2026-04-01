def cart_count(request):
    cart = request.session.get('cart')
    if not isinstance(cart, dict):
        return {'cart_count': 0}
    total = 0
    for v in cart.values():
        try:
            qty = int(v)
        except (TypeError, ValueError):
            qty = 0
        if qty > 0:
            total += qty
    return {'cart_count': total}

