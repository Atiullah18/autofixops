def total(prices):
    return sum(prices)


def average_price(total, qty):
    return total / qty


def coupon_code(order):
    return order['coupon'].upper()
