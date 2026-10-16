"""Graphiques Plotly interactifs. Les montants sont affichés en MAD au survol."""

from __future__ import annotations

from typing import Sequence

import plotly.graph_objects as go

from services.finance_engine import BudgetStatus, CategoryAmount, MonthTotals
from services.forecasting import KIND_OBSERVED, ForecastResult, ScenarioResult
from services.formatting import format_month_short, format_percent
from services.money import format_mad

NAVY = "#1E2A44"
BLUE = "#4A6FA5"
LIGHT_BLUE = "#9DB7D5"
GREEN = "#2F7D5B"
RED = "#B4534A"
AMBER = "#B7791F"
GREY = "#9CA3AF"
GRID = "#EEF0F3"
PALETTE = [NAVY, BLUE, LIGHT_BLUE, GREEN, AMBER, RED, GREY, "#C9D6E8", "#6B8E7F", "#8C7A9B"]
CHART_CONFIG = {"displayModeBar": False, "responsive": True}


def _layout(fig: go.Figure, height: int, *, legend: dict | None = None, showlegend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height,
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=40, b=8),
        font=dict(family="Inter, Segoe UI, sans-serif", size=12, color="#374151"),
        legend=legend or dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        showlegend=showlegend,
        hoverlabel=dict(bgcolor="white", font_size=12),
    )
    fig.update_xaxes(showgrid=False, linecolor="#E5E7EB")
    fig.update_yaxes(gridcolor=GRID, zerolinecolor="#E5E7EB")
    return fig


def expense_donut(categories: Sequence[CategoryAmount], total_cents: int) -> go.Figure:
    fig = go.Figure(go.Pie(
        labels=[c.category for c in categories],
        values=[c.amount_cents for c in categories],
        hole=0.64,
        sort=False,
        direction="clockwise",
        marker=dict(colors=PALETTE[: len(categories)], line=dict(color="white", width=2)),
        customdata=[[format_mad(c.amount_cents), format_percent(c.share * 100)] for c in categories],
        hovertemplate="<b>%{label}</b><br>%{customdata[0]}<br>%{customdata[1]}<extra></extra>",
        textinfo="none",
    ))
    fig.update_layout(annotations=[dict(
        text=f"<b>{format_mad(total_cents)}</b><br><span style='font-size:11px;color:#6B7280'>dépenses</span>",
        showarrow=False,
        font=dict(size=15, color=NAVY),
    )])
    return _layout(fig, 340, legend=dict(orientation="v", x=1.0, y=0.5), showlegend=True)


def income_expense_trend(months: Sequence[MonthTotals]) -> go.Figure:
    labels = [format_month_short(m.month) for m in months]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=labels,
        y=[m.income_cents / 100 for m in months],
        name="Revenus",
        mode="lines+markers",
        line=dict(color=GREEN, width=2.5),
        marker=dict(size=7),
        customdata=[format_mad(m.income_cents) for m in months],
        hovertemplate="%{x}<br>Revenus : %{customdata}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=labels,
        y=[m.expense_cents / 100 for m in months],
        name="Dépenses",
        mode="lines+markers",
        line=dict(color=RED, width=2.5),
        marker=dict(size=7),
        customdata=[format_mad(m.expense_cents) for m in months],
        hovertemplate="%{x}<br>Dépenses : %{customdata}<extra></extra>",
    ))
    return _layout(fig, 340)


def forecast_chart(baseline: ForecastResult, scenario: ScenarioResult | None = None) -> go.Figure:
    fig = go.Figure()
    observed = [p for p in baseline.points if p.kind == KIND_OBSERVED]
    projected = [p for p in baseline.points if p.kind != KIND_OBSERVED]
    if observed:
        fig.add_trace(go.Scatter(
            x=[p.day for p in observed],
            y=[p.balance_cents / 100 for p in observed],
            name="Solde observé",
            line=dict(color=NAVY, width=2.5),
            customdata=[format_mad(p.balance_cents) for p in observed],
            hovertemplate="%{x|%d/%m/%Y}<br>Solde observé : %{customdata}<extra></extra>",
        ))
    fig.add_trace(go.Scatter(
        x=[p.day for p in projected],
        y=[p.balance_cents / 100 for p in projected],
        name="Projection (estimation)",
        line=dict(color=BLUE, width=2.5, dash="dash"),
        customdata=[format_mad(p.balance_cents) for p in projected],
        hovertemplate="%{x|%d/%m/%Y}<br>Projection : %{customdata}<extra></extra>",
    ))
    if scenario is not None:
        scenario_points = [p for p in scenario.scenario.points if p.kind != KIND_OBSERVED]
        fig.add_trace(go.Scatter(
            x=[p.day for p in scenario_points],
            y=[p.balance_cents / 100 for p in scenario_points],
            name="Avec la simulation",
            line=dict(color=AMBER, width=2, dash="dot"),
            customdata=[format_mad(p.balance_cents) for p in scenario_points],
            hovertemplate="%{x|%d/%m/%Y}<br>Avec simulation : %{customdata}<extra></extra>",
        ))
    events = [f for f in baseline.flows if f.source == "planned"]
    if events:
        balance_by_day = {p.day: p.balance_cents for p in projected}
        fig.add_trace(go.Scatter(
            x=[f.on for f in events],
            y=[balance_by_day.get(f.on, 0) / 100 for f in events],
            mode="markers",
            name="Opérations planifiées",
            marker=dict(symbol="diamond", size=10, color=AMBER, line=dict(color="white", width=1)),
            customdata=[[f.label, format_mad(f.signed_cents, sign=True)] for f in events],
            hovertemplate="%{x|%d/%m/%Y}<br>%{customdata[0]}<br>%{customdata[1]}<extra></extra>",
        ))
    fig.add_hline(y=0, line=dict(color=RED, width=1, dash="dot"))
    return _layout(fig, 380)


def budget_chart(statuses: Sequence[BudgetStatus]) -> go.Figure:
    categories = [s.category for s in statuses]
    spent_colors = [
        RED if s.level == "over" else AMBER if s.level == "warning" else GREEN for s in statuses
    ]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="Budget prévu",
        y=categories,
        x=[s.planned_cents / 100 for s in statuses],
        orientation="h",
        marker_color="#D1D5DB",
        customdata=[format_mad(s.planned_cents) for s in statuses],
        hovertemplate="%{y}<br>Prévu : %{customdata}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        name="Dépenses réelles",
        y=categories,
        x=[s.spent_cents / 100 for s in statuses],
        orientation="h",
        marker_color=spent_colors,
        customdata=[format_mad(s.spent_cents) for s in statuses],
        hovertemplate="%{y}<br>Dépensé : %{customdata}<extra></extra>",
    ))
    fig.update_layout(barmode="group", bargap=0.25)
    fig.update_yaxes(autorange="reversed")
    return _layout(fig, max(260, 64 * len(statuses) + 90))
