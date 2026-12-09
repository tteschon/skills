from billing.tax import sales_tax


def test_sales_tax():
    assert sales_tax(10.0, 0.0625) == 0.63
