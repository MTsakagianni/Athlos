from .cart import Cart


def cart_counter(request):
    cart = Cart(request)

    return {
        "cart_quantity": len(cart),
    }

def mini_cart(request):
    cart = Cart(request)
    rows = cart.get_rows()

    return {
        "mini_cart_rows": rows,
        "mini_cart_total": cart.get_total(rows),
    }