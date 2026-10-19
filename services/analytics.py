"""Alertes et recommandations à partir des résultats du moteur.

Chaque message distingue les faits (calculés sur les données enregistrées)
des hypothèses (projections) et des recommandations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from services.categories import BUSINESS
from services.finance_engine import (
    GOAL_STATUS_OVERDUE,
    BudgetStatus,
    CategoryAmount,
    GoalProgress,
    Totals,
)
from services.forecasting import ForecastResult
from services.formatting import format_date, format_percent
from services.money import format_mad

EXPENSE_ALERT_THRESHOLD_PCT = 20.0
MAX_RECOMMENDATIONS = 4
TOP_CATEGORY_SHARE = 0.4


@dataclass(frozen=True)
class Alert:
    level: str
    title: str
    message: str


def build_alerts(
    profile: str,
    forecast: ForecastResult,
    budgets: Sequence[BudgetStatus],
    goals: Sequence[GoalProgress],
    expense_variation: float | None,
    expense_threshold_pct: float = EXPENSE_ALERT_THRESHOLD_PCT,
) -> list[Alert]:
    alerts: list[Alert] = []
    if forecast.first_negative_date is not None:
        title = "Risque de trésorerie insuffisante" if profile == BUSINESS else "Risque de solde négatif"
        alerts.append(Alert(
            "danger",
            title,
            f"Projection (hypothèse) : le solde pourrait passer sous zéro le "
            f"{format_date(forecast.first_negative_date)}. Point le plus bas : "
            f"{format_mad(forecast.min_balance_cents)}.",
        ))
    for budget in budgets:
        if budget.level == "over":
            alerts.append(Alert(
                "danger",
                f"Budget dépassé : {budget.category}",
                f"Fait : {format_mad(budget.spent_cents)} dépensés pour un budget de "
                f"{format_mad(budget.planned_cents)} (+{format_mad(-budget.remaining_cents)}).",
            ))
        elif budget.level == "warning":
            alerts.append(Alert(
                "warning",
                f"Budget proche de la limite : {budget.category}",
                f"Fait : {format_percent(budget.rate)} du budget consommé, "
                f"il reste {format_mad(budget.remaining_cents)}.",
            ))
    for goal in goals:
        if goal.status == GOAL_STATUS_OVERDUE:
            alerts.append(Alert(
                "warning",
                f"Objectif en retard : {goal.name}",
                f"L'échéance du {format_date(goal.deadline)} est passée. "
                f"Reste à épargner : {format_mad(goal.remaining_cents)}.",
            ))
    if expense_variation is not None and expense_variation >= expense_threshold_pct:
        alerts.append(Alert(
            "warning",
            "Dépenses en hausse",
            f"Fait : vos dépenses ont augmenté de {format_percent(expense_variation)} "
            "par rapport à la période précédente.",
        ))
    if not alerts:
        alerts.append(Alert(
            "success",
            "Aucun risque détecté",
            "Votre situation ne présente pas d'alerte pour le moment.",
        ))
    return alerts


def build_recommendations(
    profile: str,
    totals: Totals,
    categories: Sequence[CategoryAmount],
    goals: Sequence[GoalProgress],
    forecast: ForecastResult,
) -> list[str]:
    recommendations: list[str] = []
    if totals.income_cents > 0 and totals.expense_cents > totals.income_cents:
        gap = totals.expense_cents - totals.income_cents
        top = categories[0].category if categories else None
        suffix = f" Commencez par la catégorie « {top} »." if top else ""
        recommendations.append(
            f"Sur cette période, vos dépenses dépassent vos revenus de {format_mad(gap)}.{suffix}"
        )
    elif totals.net_cents > 0:
        recommendations.append(
            f"Vous avez mis de côté {format_mad(totals.net_cents)} sur cette période."
        )
    if categories and categories[0].share >= TOP_CATEGORY_SHARE:
        top = categories[0]
        recommendations.append(
            f"« {top.category} » représente {format_percent(top.share * 100)} de vos dépenses : "
            "c'est le levier le plus efficace pour les réduire."
        )
    for goal in goals:
        if goal.status == "in_progress" and goal.monthly_needed_cents > 0:
            recommendations.append(
                f"Pour atteindre « {goal.name} » d'ici le {format_date(goal.deadline)}, "
                f"mettez de côté {format_mad(goal.monthly_needed_cents)} par mois."
            )
            break
    if forecast.first_negative_date is not None:
        recommendations.append(
            f"Pour éviter un solde négatif (hypothèse), reportez une dépense ou prévoyez un revenu "
            f"avant le {format_date(forecast.first_negative_date)}."
        )
    if not recommendations:
        recommendations.append(
            "Continuez à enregistrer vos opérations : les recommandations seront plus précises."
        )
    return recommendations[:MAX_RECOMMENDATIONS]
