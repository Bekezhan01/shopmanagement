from django.urls import path
from .views import RunSlottingView, SlottingRecommendationsView, ConfirmPlacementView
from .views import SKUForecastView
from .views import SlottingForecastView

urlpatterns = [
    path("run/", RunSlottingView.as_view()),
    path("recommendations/", SlottingRecommendationsView.as_view()),
    path("confirm/<int:placement_id>/", ConfirmPlacementView.as_view()),
    path("forecast/sku/", SKUForecastView.as_view()),
    path("forecast/", SlottingForecastView.as_view()),
]