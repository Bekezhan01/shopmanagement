from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from warehouse.models import Placement
from django.utils import timezone
from rest_framework import status
from datetime import timedelta
from django.db.models import Sum
from django.db.models.functions import TruncDate
from .services import run_slotting
from shop.models import Sale  # импортың сенде қалай болса, соған сай түзет
# кейде: from shop.models.sale import Sale
from audit.utils import log_action
from .permissions import IsAdminOrManager, IsWarehouseOrManager
from .services import build_forecast_map
from shop.models.products import Product

class RunSlottingView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        days = int(request.data.get("days", 14))
        result = run_slotting(days=days)
        log_action(request, action="SLOTTING_RUN", resource=f"days={days}", status="OK")
        return Response(result)



    def build_forecast_map(lookback=30, alpha=0.4):
        end = timezone.now()
        start = end - timedelta(days=lookback)

        qs = (
            Sale.objects.filter(created_at__gte=start, created_at__lte=end)
            .annotate(d=TruncDate("created_at"))
            .values("product_id", "d")
            .annotate(qty=Sum("quantity"))
            .order_by("product_id", "d")
        )


        series = {}
        for row in qs:
            series.setdefault(row["product_id"], []).append(float(row["qty"] or 0))


        def ema(values):
            if not values:
                return 0.0
            s = values[0]
            for v in values[1:]:
                s = alpha * v + (1 - alpha) * s
            return float(s)

        # daily forecast
        return {pid: ema(vals) for pid, vals in series.items()}

class SlottingRecommendationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        recs = (Placement.objects
                .filter(status="RECOMMENDED")
                .select_related("product", "shelf", "shelf__zone")
                .order_by("shelf__zone__code", "shelf__distance"))
        data = [{
            "id": r.id,
            "product": r.product.name,
            "zone": r.shelf.zone.code,
            "shelf": r.shelf.code,
            "distance": r.shelf.distance,
            "status": r.status,
        } for r in recs]
        return Response({"recommendations": data})

        lookback = int(request.GET.get("lookback", 30))
        alpha = float(request.GET.get("alpha", 0.4))
        data = build_forecast_map(lookback=lookback, alpha=alpha)
        return Response({"lookback": lookback, "alpha": alpha, "forecast": data})

class ConfirmPlacementView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, placement_id: int):
        try:
            p = Placement.objects.select_related("product", "shelf", "shelf__zone").get(id=placement_id)
        except Placement.DoesNotExist:
            return Response({"detail": "Placement табылмады"}, status=status.HTTP_404_NOT_FOUND)

        # статус ауыстыру
        p.status = "CONFIRMED"

        # модельде бар болса толтырамыз (сенің админ скринде бар сияқты)
        if hasattr(p, "confirmed_by"):
            p.confirmed_by = request.user
        if hasattr(p, "confirmed_at"):
            p.confirmed_at = timezone.now()

        p.save()

        log_action(request, action="PLACEMENT_CONFIRM", resource=f"placement_id={placement_id}", status="OK")

        return Response({
            "status": "confirmed",
            "id": p.id,
            "product": getattr(p.product, "name", ""),
            "zone": getattr(getattr(p.shelf, "zone", None), "code", ""),
            "shelf": getattr(p.shelf, "code", ""),
        })
class SKUForecastView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrManager]

    def get(self, request):
        days = int(request.GET.get("days", 7))
        lookback = int(request.GET.get("lookback", 30))

        end = timezone.now()
        start = end - timedelta(days=lookback)

        qs = (
            Sale.objects.filter(created_at__gte=start, created_at__lte=end)
            .annotate(d=TruncDate("created_at"))
            .values("product_id", "product__name", "d")
            .annotate(qty=Sum("quantity"))
            .order_by("product_id", "d")
        )

        # product -> list of (date, qty)
        series = {}
        for row in qs:
            pid = row["product_id"]
            series.setdefault(pid, {"name": row["product__name"], "points": []})
            series[pid]["points"].append((row["d"], float(row["qty"] or 0)))

        def ema(values, alpha=0.4):
            if not values:
                return 0.0
            s = values[0]
            for v in values[1:]:
                s = alpha * v + (1 - alpha) * s
            return float(s)

        out = []
        for pid, item in series.items():
            vals = [q for _, q in item["points"]]
            daily_ema = ema(vals, alpha=0.4)
            out.append({
                "product_id": pid,
                "product": item["name"],
                "daily_forecast": round(daily_ema, 3),
                "forecast_days": days,
                "forecast_qty": round(daily_ema * days, 3),
                "data_points": len(vals),
            })

        # сату жоқ өнімдер де керек болса: Products арқылы нөл қылып қосып береміз
        out.sort(key=lambda x: x["forecast_qty"], reverse=True)
        return Response({"lookback_days": lookback, "items": out})

class SlottingForecastView(APIView):
    def get(self, request):
        lookback = int(request.GET.get("lookback", 30))
        alpha = float(request.GET.get("alpha", 0.4))
        days = int(request.GET.get("days", 7))

        forecast = build_forecast_map(lookback=lookback, alpha=alpha)

        # ---- МЫНА ЖЕРДЕ PRODUCT NAME ҚОСАМЫЗ ----
        product_ids = [int(pid) for pid in forecast.keys()]
        products = Product.objects.filter(id__in=product_ids)
        name_map = {p.id: p.name for p in products}

        items = []

        for pid_str, daily in forecast.items():
            pid = int(pid_str)
            items.append({
                "product_id": pid,
                "product": name_map.get(pid, f"Product {pid}"),
                "daily_forecast": round(float(daily), 3),
                "forecast_days": days,
                "forecast_qty": round(float(daily) * days, 3),
            })

        items.sort(key=lambda x: x["daily_forecast"], reverse=True)

        return Response({
            "lookback": lookback,
            "alpha": alpha,
            "days": days,
            "items": items
        })