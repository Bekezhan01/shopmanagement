from datetime import timedelta
from django.utils import timezone
from django.db.models import Sum

from shop.models.products import Product
from shop.models.sale import Sale
from warehouse.models import Zone, Shelf, Placement


def build_forecast_map(lookback=30, alpha=0.4):
    """
    ML-baseline: EMA (Exponential Moving Average) арқылы
    әр product үшін күндік сұранысты болжайды.
    Return: {product_id: daily_forecast_float}
    """
    end = timezone.now().date()
    start = end - timedelta(days=lookback)

    # күн-күн бойынша qty жинаймыз
    # created_at DateTimeField болса, __date арқылы күнге түсіреміз
    qs = (
        Sale.objects
        .filter(created_at__date__gte=start)
        .values("product_id", "created_at__date")
        .annotate(qty=Sum("quantity"))
        .order_by("product_id", "created_at__date")
    )

    series = {}
    for row in qs:
        pid = row["product_id"]
        series.setdefault(pid, []).append(float(row["qty"] or 0))

    def ema(values):
        if not values:
            return 0.0
        s = values[0]
        for v in values[1:]:
            s = alpha * v + (1 - alpha) * s
        return float(s)

    return {pid: round(ema(vals), 3) for pid, vals in series.items()}

def run_slotting(days=14):

    end = timezone.now().date()
    start = end - timedelta(days=days)

    # соңғы N күндегі сатылым
    sales = (
        Sale.objects
        .filter(created_at__date__gte=start)
        .values("product")
        .annotate(total_qty=Sum("quantity"))
    )

    sales_map = {s["product"]: s["total_qty"] for s in sales}

    products = Product.objects.all()
    forecast_map = build_forecast_map(lookback=30, alpha=0.4)

    zoneA = Zone.objects.get(code="A")
    zoneB = Zone.objects.get(code="B")
    zoneC = Zone.objects.get(code="C")

    shelvesA = list(Shelf.objects.filter(zone=zoneA).order_by("distance"))
    shelvesB = list(Shelf.objects.filter(zone=zoneB).order_by("distance"))
    shelvesC = list(Shelf.objects.filter(zone=zoneC).order_by("distance"))

    Placement.objects.all().delete()

    # сатылым бойынша сұрыптау
    sorted_products = sorted(
        products,
        key=lambda p: forecast_map.get(p.id, 0.0),
        reverse=True
    )

    for i, product in enumerate(sorted_products):
        idxA = 0
        idxB = 0
        idxC = 0
        if i < len(sorted_products) * 0.2:
            target_shelves = shelvesA
            if target_shelves:
                shelf = target_shelves[idxA % len(target_shelves)]
                idxA += 1
            else:
                continue

        elif i < len(sorted_products) * 0.5:
            target_shelves = shelvesB
            if target_shelves:
                shelf = target_shelves[idxB % len(target_shelves)]
                idxB += 1
            else:
                continue

        else:
            target_shelves = shelvesC
            if target_shelves:
                shelf = target_shelves[idxC % len(target_shelves)]
                idxC += 1
            else:
                continue

        Placement.objects.create(
            product=product,
            shelf=shelf,
            status="RECOMMENDED"
        )

    return {"status": "Slotting completed"}