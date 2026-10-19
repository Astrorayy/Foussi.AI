"""Composants de mise en page : en-têtes, indicateurs, panneaux, tableaux, alertes."""

from __future__ import annotations

from html import escape
from typing import Iterable, Sequence

import streamlit as st

from components.icons import icon
from services.money import format_mad


def page_head(title: str, subtitle: str | None = None) -> None:
    subtitle_html = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    st.markdown(
        f'<div class="sb-page-head"><h1>{escape(title)}</h1>{subtitle_html}</div>',
        unsafe_allow_html=True,
    )


def hero(title: str, subtitle: str, badge: str | None = None, icon_name: str = "dashboard") -> None:
    badge_html = f'<span class="sb-profile-pill">{escape(badge)}</span>' if badge else ""
    st.markdown(
        f'<div class="sb-hero"><div><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>'
        f'<div style="display:flex;align-items:center;gap:.6rem">{badge_html}'
        f'<div class="sb-hero-icon">{icon(icon_name, 22)}</div></div></div>',
        unsafe_allow_html=True,
    )


def section(title: str, subtitle: str | None = None) -> None:
    subtitle_html = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    st.markdown(
        f'<div class="sb-section-head"><div><h3>{escape(title)}</h3>{subtitle_html}</div></div>',
        unsafe_allow_html=True,
    )


def kpi_grid(items: Sequence[dict]) -> None:
    """Grille responsive de cartes. Chaque item : label, value, hint, tone, icon."""
    cards = []
    for item in items:
        hint = item.get("hint") or ""
        tone = item.get("tone") or ""
        hint_html = (
            f'<div class="sb-kpi-hint {escape(tone)}">{escape(hint)}</div>' if hint else ""
        )
        cards.append(
            '<div class="sb-kpi">'
            f'<div class="sb-kpi-top"><span class="sb-kpi-label">{escape(str(item.get("label", "")))}</span>'
            f'<span class="sb-kpi-icon">{icon(item.get("icon", "wallet"), 16)}</span></div>'
            f'<div class="sb-kpi-value">{escape(str(item.get("value", "")))}</div>'
            f'{hint_html}</div>'
        )
    st.markdown(f'<div class="sb-kpi-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def badge(text: str, tone: str = "neutral") -> str:
    return f'<span class="sb-badge {escape(tone)}">{escape(text)}</span>'


def notice(level: str, title: str, message: str, icon_name: str | None = None) -> None:
    icons = {"danger": "alert", "warning": "alert", "success": "check", "info": "info"}
    name = icon_name or icons.get(level, "info")
    st.markdown(
        f'<div class="sb-notice {escape(level)}"><span class="sb-notice-icon">{icon(name, 17)}</span>'
        f"<div><strong>{escape(title)}</strong>{escape(message)}</div></div>",
        unsafe_allow_html=True,
    )


def empty_state(title: str, text: str, icon_name: str = "info") -> None:
    st.markdown(
        f'<div class="sb-empty"><div class="sb-empty-icon">{icon(icon_name, 26)}</div>'
        f"<strong>{escape(title)}</strong><p>{escape(text)}</p></div>",
        unsafe_allow_html=True,
    )


def progress_bar(percent: float, tone: str = "") -> str:
    value = max(0.0, min(100.0, percent))
    return f'<div class="sb-bar {escape(tone)}"><span style="width:{value:.1f}%"></span></div>'


def panel(title: str, body_html: str, subtitle: str | None = None) -> None:
    """Panneau de contenu HTML (texte, listes, barres de progression)."""
    subtitle_html = f"<span>{escape(subtitle)}</span>" if subtitle else ""
    st.markdown(
        f'<div class="sb-panel"><div class="sb-panel-title"><h3>{escape(title)}</h3>{subtitle_html}</div>'
        f"{body_html}</div>",
        unsafe_allow_html=True,
    )


def progress_list(items: Sequence[dict], footer: str | None = None) -> str:
    """Construit le corps HTML d'un panneau listant des progressions.

    Chaque item porte : label, sub, value, percent, tone et badge (texte, ton).
    """
    rows = []
    for item in items:
        badge_html = ""
        if item.get("badge"):
            text, tone = item["badge"]
            badge_html = badge(str(text), str(tone))
        rows.append(
            '<div style="padding:.45rem 0;border-bottom:1px solid var(--sb-border)">'
            '<div style="display:flex;justify-content:space-between;gap:.6rem;align-items:center">'
            f'<span class="sb-strong" style="font-size:.86rem">{escape(str(item.get("label", "")))}</span>'
            f'{badge_html}</div>'
            f'{progress_bar(float(item.get("percent", 0)), str(item.get("tone", "")))}'
            '<div style="display:flex;justify-content:space-between;gap:.6rem">'
            f'<span class="sb-muted">{escape(str(item.get("sub", "")))}</span>'
            f'<span class="sb-muted">{escape(str(item.get("value", "")))}</span></div></div>'
        )
    footer_html = f'<div class="sb-muted" style="margin-top:.5rem">{escape(footer)}</div>' if footer else ""
    return "".join(rows) + footer_html


def help_popover(title: str, body_markdown: str, label: str = "Aide") -> None:
    """Aide contextuelle discrète, accessible depuis l'en-tête de page."""
    with st.popover(label, icon=":material/help_outline:"):
        st.markdown(f"**{title}**")
        st.markdown(body_markdown)


def _cell_html(cell) -> tuple[str, str]:
    """Retourne (contenu, classe de colonne)."""
    if isinstance(cell, str):
        return escape(cell), ""
    if not isinstance(cell, dict):
        return escape(str(cell)), ""
    classes = []
    if cell.get("num"):
        classes.append("num")
    if cell.get("mono"):
        classes.append("mono")
    parts = []
    if cell.get("badge"):
        text, tone = cell["badge"]
        parts.append(badge(str(text), str(tone)))
    if cell.get("amount") is not None:
        cents, kind = cell["amount"]
        css = {"income": "pos", "expense": "neg", "transfer": "transfer"}.get(kind, "")
        shown = cents if kind != "expense" else -abs(cents)
        parts.append(f'<span class="sb-amount {css}">{escape(format_mad(shown, sign=True))}</span>')
    if cell.get("text") is not None:
        text = escape(str(cell["text"]))
        if cell.get("strong"):
            text = f"<strong>{text}</strong>"
        parts.append(text)
    if cell.get("sub"):
        parts.append(f'<span class="sub">{escape(str(cell["sub"]))}</span>')
    if cell.get("tags"):
        tags = "".join(f'<span class="sb-tag">{escape(str(tag))}</span>' for tag in cell["tags"][:4])
        parts.append(f"<span>{tags}</span>")
    if cell.get("html"):
        parts.append(str(cell["html"]))
    return "".join(parts), " ".join(classes)


def table(
    headers: Sequence[str],
    rows: Iterable[Sequence],
    *,
    aligns: Sequence[str] | None = None,
    footer: str | None = None,
    min_width: int = 680,
) -> None:
    """Tableau HTML stylé, compatible thème clair/sombre. Les valeurs sont échappées."""
    align_classes = [("num" if align == "right" else "") for align in (aligns or [])]
    head = "".join(
        f'<th class="{align_classes[i] if i < len(align_classes) else ""}">{escape(str(header))}</th>'
        for i, header in enumerate(headers)
    )
    body_rows = []
    for row in rows:
        cells = []
        for index, cell in enumerate(row):
            content, classes = _cell_html(cell)
            if index < len(align_classes) and align_classes[index]:
                classes = f"{classes} {align_classes[index]}".strip()
            cells.append(f'<td class="{classes}">{content}</td>')
        body_rows.append(f"<tr>{''.join(cells)}</tr>")
    footer_html = f'<div class="sb-table-foot">{escape(footer)}</div>' if footer else ""
    st.markdown(
        f'<div class="sb-table-wrap"><table class="sb-table" style="min-width:{int(min_width)}px">'
        f"<thead><tr>{head}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>{footer_html}</div>",
        unsafe_allow_html=True,
    )


def swatches(colors: Iterable[str]) -> str:
    return (
        '<div class="sb-palette">'
        + "".join(f'<span class="sb-swatch" style="background:{escape(color)}"></span>' for color in colors)
        + "</div>"
    )
