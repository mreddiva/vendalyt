from decimal import Decimal, ROUND_HALF_UP


CENT = Decimal("0.01")
HUNDRED = Decimal("100")


def money(value):
    return format(Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP), ".2f")


def sale_financials(sale):
    fee = (sale.sale_price * sale.fee_percentage / HUNDRED).quantize(CENT, rounding=ROUND_HALF_UP)
    profit = sale.sale_price - sale.item.purchase_price - fee - sale.shipping_cost
    margin = profit / sale.sale_price * HUNDRED if sale.sale_price else Decimal("0")
    return {"platform_fee": money(fee), "net_profit": money(profit), "profit_margin": money(margin)}
