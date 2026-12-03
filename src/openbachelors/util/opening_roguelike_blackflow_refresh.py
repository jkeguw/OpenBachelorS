from .opening_roguelike_shop_refresh import shop_refresh_cost, shop_refresh_goods


BLACKFLOW_REFRESH = "blackflowRefresh"
BLACKFLOW_REFRESH_RULE = {"base": 4, "step": 4, "limit": 4}
MERCHANT_SURCHARGE = 4
MERCHANT_SURCHARGE_GRADE = 16


def blackflow_merchant_surcharge(grade):
    return MERCHANT_SURCHARGE if grade >= MERCHANT_SURCHARGE_GRADE else 0


def blackflow_refresh_cost(done, *, surcharge=0, discount=0):
    return shop_refresh_cost(done, surcharge=surcharge, discount=discount, **BLACKFLOW_REFRESH_RULE)


blackflow_refresh_goods = shop_refresh_goods
