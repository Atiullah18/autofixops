from sample_app.calc import total, average_price, coupon_code


def test_total():
    assert total([10, 20]) == 30


def test_average():
    assert average_price(30, 3) == 10


def test_empty_cart():
    assert average_price(0, 0) == 0.0  # fails on purpose: demo bug


def test_coupon():
    assert coupon_code({"coupon": "save10"}) == "SAVE10"
