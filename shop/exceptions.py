class ShopError(Exception):
    """Kullanıcıya güvenle gösterilebilen iş kuralı hatası."""

class OutOfStock(ShopError):
    pass

class PaymentUnavailable(ShopError):
    pass

class RecommendationUnavailable(ShopError):
    pass
