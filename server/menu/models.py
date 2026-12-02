from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class MenuItem(models.Model):
    class Category(models.TextChoices):
        COFFEE = "COFFEE", "Coffee"
        TEA = "TEA", "Tea & Others"
        PASTRY = "PASTRY", "Pastry"

    name = models.CharField(max_length=100, unique=True)
    category = models.CharField(max_length=10, choices=Category.choices, default=Category.COFFEE)
    description = models.CharField(max_length=255, blank=True)
    price = models.DecimalField(
        max_digits=7, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    stock_quantity = models.PositiveIntegerField(default=0)
    is_available = models.BooleanField(default=True)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return f"{self.name} (₱{self.price})"

    def can_order(self, quantity=1):
        """True if the item is switched on AND there is enough stock."""
        return self.is_available and self.stock_quantity >= quantity
