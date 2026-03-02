from django.db import models
from django.conf import settings
from shop.models.products import Product
from django.utils import timezone


class Zone(models.Model):
    code = models.CharField(max_length=2)  # A, B, C
    name = models.CharField(max_length=50, blank=True)

    def __str__(self):
        return self.code


class Shelf(models.Model):
    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, related_name="shelves")
    code = models.CharField(max_length=20)  # A1, A2, B1...
    level = models.PositiveSmallIntegerField(default=1)  # 1 төмен, 2 орта, 3 жоғары
    capacity_units = models.PositiveIntegerField(default=50)
    distance = models.PositiveIntegerField(default=10)  # кассаға дейінгі шартты қашықтық

    def __str__(self):
        return f"{self.zone.code}-{self.code}"


class Placement(models.Model):
    RECOMMENDED = "RECOMMENDED"
    CONFIRMED = "CONFIRMED"

    STATUS_CHOICES = [
        (RECOMMENDED, "Recommended"),
        (CONFIRMED, "Confirmed"),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    shelf = models.ForeignKey(Shelf, on_delete=models.CASCADE)
    qty = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=RECOMMENDED
    )

    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    confirmed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)


    def __str__(self):
        return f"{self.product.name} -> {self.shelf}"

    def save(self, *args, **kwargs):
        # егер Confirmed болса, confirmed_at бос тұрса — автомат қоямыз
        if self.status == self.CONFIRMED and not self.confirmed_at:
            self.confirmed_at = timezone.now()
        super().save(*args, **kwargs)