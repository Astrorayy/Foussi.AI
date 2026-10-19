"""Graphiques Plotly interactifs, thémés selon le profil et le mode clair/sombre."""

from __future__ import annotations

from datetime import date
from typing import Sequence

import plotly.graph_objects as go

from services.finance_engine import BudgetStatus, CategoryAmount, CategoryChange, MonthTotals
from services.forecasting import KIND_OBSERVED, ForecastResult, ScenarioResult
from services.formatting import format_month_short, format_percent
from services.money import format_mad
from services.theme import Theme, build_theme

CHART_CONFIG = {"displayModeBar": False, "responsive": True}
DEFAULT_THEME = build_theme("student", "light", "profile")

FONT_STACK = "Inter, Segoe UI, sans-serif"


def _layout(fig: go.Figure, height: int, theme: Theme, *, legend: dict | None = None, showlegend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height,
        template="plotly_white" if not theme.is_dark else "plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=6, r=6, t=34, b=6),
        font=dict(family=FONT_STACK, size=12, color=theme.muted),
        legend={
            **(legend or dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)),
            "font": dict(color=theme.text, family=FONT_STACK, size=12),
        },
        showlegend=showlegend,
        hoverlabel=dict(
            bgcolor=theme.surface, bordercolor=theme.border,
            font=dict(color=theme.text, family=FONT_STACK, size=12),
        ),
    )
    fig.update_xaxes(showgrid=False, linecolor=theme.border, tickfont=dict(color=theme.muted))
    fig.update_yaxes(gridcolor=theme.grid, zerolinecolor=theme.border, tickfont=dict(color=theme.muted))
    return fig


def expense_donut(
    categories: Sequence[CategoryAmount], total_cents: int, theme: Theme | None = None
) -> go.Figure:
    theme = theme or DEFAULT_THEME
    fig = go.Figure(go.Pie(
        labels=[c.category for c in categories],
        values=[c.amount_cents for c in categories],
        hole=0.64,
        sort=False,
        direction="clockwise",
        marker=dict(colors=list(theme.chart_sequence[: len(categories)]), line=dict(color=theme.surface, width=2)),
        customdata=[[format_mad(c.amount_cents), format_percent(c.share * 100)] for c in categories],
        hovertemplate="<b>%{label}</b><br>%{customdata[0]}<br>%{customdata[1]}<extra></extra>",
        textinfo="none",
    ))
    fig.update_layout(annotations=[dict(
        text=f"<b>{format_mad(total_cents)}</b><br><span style='font-size:11px;color:{theme.muted}'>dépenses</span>",
        showarrow=False, font=dict(size=15, color=theme.text, family=FONT_STACK),
    )])
    return _layout(
        fig, 360, theme,
        legend=dict(orientation="h", yanchor="top", y=-0.02, xanchor="center", x=0.5),
    )


def income_expense_trend(months: Sequence[MonthTotals], theme: Theme | None = None) -> go.Figure:
    theme = theme or DEFAULT_THEME
    labels = [format_month_short(m.month) for m in months]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=labels, y=[m.income_cents / 100 for m in months], name="Revenus", mode="lines+markers",
        line=dict(color=theme.success, width=2.4), marker=dict(size=6),
        fill="tozeroy", fillcolor=f"rgba(6,118,71,{0.06 if not theme.is_dark else 0.12})",
        customdata=[format_mad(m.income_cents) for m in months],
        hovertemplate="%{x}<br>Revenus : %{customdata}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=labels, y=[m.expense_cents / 100 for m in months], name="Dépenses", mode="lines+markers",
        line=dict(color=theme.danger, width=2.4), marker=dict(size=6),
        customdata=[format_mad(m.expense_cents) for m in months],
        hovertemplate="%{x}<br>Dépenses : %{customdata}<extra></extra>",
    ))
    return _layout(fig, 320, theme)


def forecast_chart(
    baseline: ForecastResult, scenario: ScenarioResult | None = None, theme: Theme | None = None
) -> go.Figure:
    theme = theme or DEFAULT_THEME
    fig = go.Figure()
    observed = [p for p in baseline.points if p.kind == KIND_OBSERVED]
    projected = [p for p in baseline.points if p.kind != KIND_OBSERVED]
    if observed:
        fig.add_trace(go.Scatter(
            x=[p.day for p in observed], y=[p.balance_cents / 100 for p in observed],
            name="Solde observé", line=dict(color=theme.primary, width=2.6),
            customdata=[format_mad(p.balance_cents) for p in observed],
            hovertemplate="%{x|%d/%m/%Y}<br>Solde observé : %{customdata}<extra></extra>",
        ))
    fig.add_trace(go.Scatter(
        x=[p.day for p in projected], y=[p.balance_cents / 100 for p in projected],
        name="Projection (estimation)", line=dict(color=theme.secondary, width=2.4, dash="dash"),
        fill="tozeroy", fillcolor=f"rgba(37,99,235,{0.05 if not theme.is_dark else 0.10})",
        customdata=[format_mad(p.balance_cents) for p in projected],
        hovertemplate="%{x|%d/%m/%Y}<br>Projection : %{customdata}<extra></extra>",
    ))
    if scenario is not None:
        scenario_points = [p for p in scenario.scenario.points if p.kind != KIND_OBSERVED]
        fig.add_trace(go.Scatter(
            x=[p.day for p in scenario_points], y=[p.balance_cents / 100 for p in scenario_points],
            name="Avec la simulation", line=dict(color=theme.warning, width=2, dash="dot"),
            customdata=[format_mad(p.balance_cents) for p in scenario_points],
            hovertemplate="%{x|%d/%m/%Y}<br>Avec simulation : %{customdata}<extra></extra>",
        ))
    events = [f for f in baseline.flows if f.source == "planned"]
    if events:
        balance_by_day = {p.day: p.balance_cents for p in projected}
        fig.add_trace(go.Scatter(
            x=[f.on for f in events], y=[balance_by_day.get(f.on, 0) / 100 for f in events],
            mode="markers", name="Opérations planifiées",
            marker=dict(symbol="diamond", size=9, color=theme.warning, line=dict(color=theme.surface, width=1)),
            customdata=[[f.label, format_mad(f.signed_cents, sign=True)] for f in events],
            hovertemplate="%{x|%d/%m/%Y}<br>%{customdata[0]}<br>%{customdata[1]}<extra></extra>",
        ))
    fig.add_hline(y=0, line=dict(color=theme.danger, width=1, dash="dot"))
    return _layout(fig, 360, theme)


def budget_chart(statuses: Sequence[BudgetStatus], theme: Theme | None = None) -> go.Figure:
    theme = theme or DEFAULT_THEME
    categories = [s.category for s in statuses]
    spent_colors = [
        theme.danger if s.level == "over" else theme.warning if s.level == "warning" else theme.primary
        for s in statuses
    ]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="Budget prévu", y=categories, x=[s.planned_cents / 100 for s in statuses],
        orientation="h", marker_color=theme.grid,
        customdata=[format_mad(s.planned_cents) for s in statuses],
        hovertemplate="%{y}<br>Prévu : %{customdata}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        name="Dépenses réelles", y=categories, x=[s.spent_cents / 100 for s in statuses],
        orientation="h", marker_color=spent_colors,
        customdata=[format_mad(s.spent_cents) for s in statuses],
        hovertemplate="%{y}<br>Dépensé : %{customdata}<extra></extra>",
    ))
    fig.update_layout(barmode="group", bargap=0.28, bargroupgap=0.08)
    fig.update_yaxes(autorange="reversed")
    return _layout(fig, max(250, 58 * len(statuses) + 80), theme)


def savings_evolution(months: Sequence[MonthTotals], theme: Theme | None = None) -> go.Figure:
    """Épargne cumulée sur la période (revenus − dépenses)."""
    theme = theme or DEFAULT_THEME
    running = 0
    values, hovers = [], []
    for month in months:
        running += month.income_cents - month.expense_cents
        values.append(running / 100)
        hovers.append(format_mad(running))
    fig = go.Figure(go.Scatter(
        x=[format_month_short(m.month) for m in months],
        y=values, mode="lines+markers", name="Épargne cumulée",
        line=dict(color=theme.primary, width=2.6, shape="spline"),
        marker=dict(size=7), fill="tozeroy", fillcolor=f"rgba(37,99,235,{0.08 if not theme.is_dark else 0.14})",
        customdata=hovers,
        hovertemplate="%{x}<br>Épargne cumulée : %{customdata}<extra></extra>",
    ))
    fig.add_hline(y=0, line=dict(color=theme.border, width=1))
    return _layout(fig, 320, theme, showlegend=False)


def category_comparison(changes: Sequence[CategoryChange], theme: Theme | None = None) -> go.Figure:
    """Comparaison des dépenses par catégorie entre deux périodes."""
    theme = theme or DEFAULT_THEME
    filtered = [c for c in changes if c.current_cents or c.previous_cents][:8]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="Période précédente", y=[c.category for c in filtered],
        x=[c.previous_cents / 100 for c in filtered], orientation="h",
        marker_color=theme.grid, customdata=[format_mad(c.previous_cents) for c in filtered],
        hovertemplate="%{y}<br>Précédent : %{customdata}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        name="Période actuelle", y=[c.category for c in filtered],
        x=[c.current_cents / 100 for c in filtered], orientation="h",
        marker_color=theme.primary, customdata=[format_mad(c.current_cents) for c in filtered],
        hovertemplate="%{y}<br>Actuel : %{customdata}<extra></extra>",
    ))
    fig.update_layout(barmode="group", bargap=0.25)
    fig.update_yaxes(autorange="reversed")
    return _layout(fig, max(260, 55 * len(filtered) + 80), theme)


def spending_trend(points: Sequence[tuple[date, int]], theme: Theme | None = None) -> go.Figure:
    """Dépenses quotidiennes et moyenne glissante sur 7 jours."""
    theme = theme or DEFAULT_THEME
    if not points:
        return _layout(go.Figure(), 280, theme)
    dates = [p[0] for p in points]
    values = [p[1] / 100 for p in points]
    rolling = []
    for index in range(len(values)):
        window = values[max(0, index - 6): index + 1]
        rolling.append(sum(window) / len(window))
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=dates, y=values, name="Dépenses du jour", marker_color=theme.grid,
        customdata=[format_mad(p[1]) for p in points],
        hovertemplate="%{x|%d/%m/%Y}<br>Dépenses : %{customdata}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=dates, y=rolling, name="Moyenne 7 jours", mode="lines",
        line=dict(color=theme.primary, width=2.4, shape="spline"),
        hovertemplate="%{x|%d/%m/%Y}<br>Moyenne : %{y:.2f}<extra></extra>",
    ))
    return _layout(fig, 300, theme)


def budget_history(rows: Sequence[dict], theme: Theme | None = None) -> go.Figure:
    """Historique mensuel : budget prévu contre dépenses réelles."""
    theme = theme or DEFAULT_THEME
    labels = [format_month_short(row["month"]) for row in rows]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=labels, y=[row["planned_cents"] / 100 for row in rows], name="Budget prévu",
        marker_color=theme.grid, customdata=[format_mad(row["planned_cents"]) for row in rows],
        hovertemplate="%{x}<br>Prévu : %{customdata}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=labels, y=[row["spent_cents"] / 100 for row in rows], name="Dépenses réelles",
        marker_color=theme.primary, customdata=[format_mad(row["spent_cents"]) for row in rows],
        hovertemplate="%{x}<br>Dépensé : %{customdata}<extra></extra>",
    ))
    fig.update_layout(barmode="group", bargap=0.28)
    return _layout(fig, 300, theme)
