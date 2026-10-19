"""Feuille de style SmartBudget AI : design system piloté par le thème du profil.

Un seul point d'injection, des variables CSS pour toutes les couleurs, et des
règles pour les composants natifs Streamlit comme pour les blocs personnalisés.
Aucune couleur financière n'est calculée ici.
"""

from __future__ import annotations

import streamlit as st

from services.theme import Theme, build_theme

_CSS = """
<style>
:root { __VARS__ }
html, body, [class*="css"], .stApp {
  font-family: Inter, "Segoe UI", system-ui, -apple-system, Roboto, sans-serif;
  color: var(--sb-text);
}
.stApp { background: var(--sb-bg); }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"], .stDeployButton, [data-testid="stAppDeployButton"], [data-testid="stStatusWidget"], [data-testid="stToolbarActions"] { display: none !important; }
footer { visibility: hidden; }
.block-container { padding: 1.9rem 1.6rem 3.2rem; max-width: 1280px; }
h1, h2, h3, h4, h5 { color: var(--sb-text); letter-spacing: -0.015em; }
h1 { font-size: 1.65rem !important; font-weight: 700; }
h2 { font-size: 1.22rem !important; font-weight: 650; }
h3 { font-size: 1.02rem !important; font-weight: 650; }
p, li, span, label { color: var(--sb-text); }
a { color: var(--sb-accent); text-decoration: none; }
a:hover { text-decoration: underline; }
hr { border-color: var(--sb-border); }

/* ---------- Barre latérale ---------- */
[data-testid="stSidebar"] {
  background: var(--sb-sidebar);
  border-right: 1px solid var(--sb-border);
}
[data-testid="stSidebar"] > div:first-child { padding-top: .4rem; }
[data-testid="stSidebarNav"] { padding-top: .25rem; }
[data-testid="stSidebarNav"] a {
  border-radius: 10px; margin: 1px .45rem; padding: .42rem .55rem;
  color: var(--sb-muted); font-weight: 550; font-size: .9rem;
}
[data-testid="stSidebarNav"] a:hover { background: var(--sb-tint); color: var(--sb-accent); text-decoration: none; }
[data-testid="stSidebarNav"] a[aria-current="page"] {
  background: var(--sb-tint); color: var(--sb-accent); font-weight: 650;
}
[data-testid="stSidebarNav"] a[aria-current="page"]::before {
  content: ""; display: inline-block; width: 3px; height: 16px; border-radius: 2px;
  background: var(--sb-primary); margin-right: 8px; vertical-align: -3px;
}
[data-testid="stSidebarNav"] span { color: inherit; }
[data-testid="stSidebarNav"] [data-testid="stSidebarNavSeparator"] {
  padding: .85rem .95rem .2rem; font-size: .68rem; letter-spacing: .09em;
  text-transform: uppercase; color: var(--sb-muted); font-weight: 700;
}
[data-testid="stSidebar"] .stButton > button { width: 100%; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: var(--sb-muted); }

/* ---------- Boutons ---------- */
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
  border-radius: 10px; font-weight: 600; font-size: .88rem;
  border: 1px solid var(--sb-border); background: var(--sb-surface); color: var(--sb-text);
  padding: .42rem 1rem; box-shadow: none; transition: background .15s ease, border-color .15s ease;
}
.stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover {
  border-color: var(--sb-accent); color: var(--sb-accent); background: var(--sb-tint);
}
.stButton > button[kind^="primary"], .stFormSubmitButton > button[kind^="primary"],
[data-testid^="stBaseButton-primary"] {
  background: var(--sb-primary) !important; border-color: var(--sb-accent) !important;
  color: var(--sb-on-primary) !important;
}
.stButton > button[kind^="primary"]:hover, .stFormSubmitButton > button[kind^="primary"]:hover {
  filter: brightness(1.08);
}
.stButton > button:focus-visible, .stFormSubmitButton > button:focus-visible {
  box-shadow: 0 0 0 3px var(--sb-tint); outline: none;
}

/* ---------- Champs ---------- */
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"] {
  background: var(--sb-surface) !important; border-color: var(--sb-border) !important;
  border-radius: 9px !important; color: var(--sb-text) !important;
}
[data-baseweb="input"]:focus-within, [data-baseweb="textarea"]:focus-within {
  border-color: var(--sb-accent) !important; box-shadow: 0 0 0 3px var(--sb-tint) !important;
}
[data-baseweb="select"] > div {
  background: var(--sb-surface) !important; border-color: var(--sb-border) !important;
  border-radius: 9px !important; color: var(--sb-text) !important;
}
[data-baseweb="select"] > div:hover { border-color: var(--sb-accent) !important; }
[data-baseweb="select"] div, [data-baseweb="select"] input, [data-baseweb="select"] svg {
  background-color: transparent; color: var(--sb-text) !important;
}
[data-testid="stPopover"] button, [data-testid="stPopoverButton"],
[data-testid="stDateInput"] input, [data-testid="stNumberInput"] input {
  background: var(--sb-surface) !important; color: var(--sb-text) !important;
  border-color: var(--sb-border) !important;
}
[data-testid="stPopover"] button:hover { border-color: var(--sb-primary) !important; color: var(--sb-accent) !important; }
[data-testid="stPopover"] button p, [data-testid="stPopover"] button span { color: inherit !important; }
[data-baseweb="menu"] li, [role="option"] { color: var(--sb-text) !important; }
/* Streamlit >= 1.60 : sélecteurs construits avec React Aria */
[data-rac][role="group"] {
  background: var(--sb-surface) !important; border-color: var(--sb-border) !important;
  border-radius: 9px !important; color: var(--sb-text) !important;
}
[data-rac][role="group"]:hover, [data-rac][role="group"][data-focus-within] { border-color: var(--sb-primary) !important; }
[data-rac][role="group"] input, [data-rac][role="group"] button, [data-rac][role="group"] svg {
  color: var(--sb-text) !important; background: transparent !important;
}
[role="listbox"], [data-rac][role="dialog"], [data-rac].react-aria-Popover {
  background: var(--sb-surface) !important; color: var(--sb-text) !important; border-color: var(--sb-border) !important;
}
[role="option"][data-focused], [role="option"][data-hovered], [role="option"]:hover { background: var(--sb-tint) !important; }
[role="option"][aria-selected="true"] { color: var(--sb-accent) !important; }
[data-testid="stSegmentedControl"] button { background: var(--sb-surface); color: var(--sb-text); border-color: var(--sb-border); }
[data-testid="stSegmentedControl"] button[aria-checked="true"], [data-testid="stSegmentedControl"] button[kind$="Active"] {
  background: var(--sb-tint) !important; color: var(--sb-accent) !important; border-color: var(--sb-primary) !important;
}
[data-testid="stFileUploaderDropzone"] { background: var(--sb-surface-alt); border-color: var(--sb-border); }
[data-baseweb="menu"], [data-baseweb="popover"] > div {
  background: var(--sb-surface) !important; color: var(--sb-text) !important;
  border-color: var(--sb-border) !important;
}
[data-baseweb="menu"] li:hover { background: var(--sb-tint) !important; }
input, textarea { color: var(--sb-text) !important; }
input::placeholder, textarea::placeholder { color: var(--sb-muted) !important; }
[data-testid="stWidgetLabel"] p, label p { color: var(--sb-text) !important; font-size: .84rem; font-weight: 550; }
[data-testid="stCaptionContainer"] p, .stCaption p { color: var(--sb-muted) !important; font-size: .78rem; }
[data-testid="stForm"] { border: 0; padding: 0; }

/* ---------- Onglets ---------- */
.stTabs [data-baseweb="tab-list"] { gap: .25rem; border-bottom: 1px solid var(--sb-border); }
.stTabs [data-baseweb="tab"] {
  color: var(--sb-muted); font-weight: 600; font-size: .88rem; padding: .5rem .8rem;
}
.stTabs [aria-selected="true"] { color: var(--sb-accent) !important; }
.stTabs [data-baseweb="tab-highlight"] { background: var(--sb-primary) !important; }

/* ---------- Conteneurs ---------- */
[data-testid="stExpander"] details {
  border: 1px solid var(--sb-border) !important; border-radius: 12px !important;
  background: var(--sb-surface); overflow: hidden;
}
[data-testid="stExpander"] summary { font-weight: 600; color: var(--sb-text); }
[data-testid="stExpander"] summary:hover { color: var(--sb-accent); }
[data-testid="stVerticalBlockBorderWrapper"] {
  border-color: var(--sb-border) !important; border-radius: 14px !important;
  background: var(--sb-surface);
}
[data-testid="stPopover"] > div { border-radius: 12px; }
[data-testid="stPopoverBody"] { background: var(--sb-surface); border: 1px solid var(--sb-border); border-radius: 12px; }
[data-testid="stAlert"] { border-radius: 11px; border: 1px solid var(--sb-border); }
[data-testid="stDataFrame"] { border: 1px solid var(--sb-border); border-radius: 12px; }
.stProgress > div > div > div > div { background: var(--sb-primary); }
.stProgress > div > div { background: var(--sb-grid); }

/* ---------- Chat ---------- */
[data-testid="stChatMessage"] {
  background: var(--sb-surface); border: 1px solid var(--sb-border);
  border-radius: 14px; padding: .9rem 1rem;
}
[data-testid="stChatInput"] textarea { background: var(--sb-surface) !important; }
[data-testid="stChatInput"] { border-color: var(--sb-border) !important; background: var(--sb-surface) !important; }

/* ---------- Cartes d'indicateurs ---------- */
.sb-kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: .85rem; margin: .3rem 0 .4rem; }
.sb-kpi {
  background: var(--sb-surface); border: 1px solid var(--sb-border); border-radius: 14px;
  padding: 1rem 1.05rem; box-shadow: var(--sb-shadow); position: relative; overflow: hidden;
}
.sb-kpi::after {
  content: ""; position: absolute; inset: 0 auto 0 0; width: 3px; background: var(--sb-primary); opacity: .9;
}
.sb-kpi-top { display: flex; align-items: center; justify-content: space-between; gap: .6rem; }
.sb-kpi-label { color: var(--sb-muted); font-size: .78rem; font-weight: 600; letter-spacing: .01em; }
.sb-kpi-icon {
  width: 30px; height: 30px; border-radius: 9px; display: inline-flex; align-items: center;
  justify-content: center; background: var(--sb-tint); color: var(--sb-accent); flex: none;
}
.sb-kpi-value {
  font-size: 1.42rem; font-weight: 700; color: var(--sb-text); margin-top: .45rem;
  font-variant-numeric: tabular-nums; letter-spacing: -.02em;
}
.sb-kpi-hint { margin-top: .3rem; font-size: .76rem; color: var(--sb-muted); display: flex; align-items: center; gap: .25rem; }
.sb-kpi-hint.positive { color: var(--sb-success); }
.sb-kpi-hint.negative { color: var(--sb-danger); }
.sb-kpi-hint.warning { color: var(--sb-warning); }

/* ---------- Panneaux et sections ---------- */
.sb-panel {
  background: var(--sb-surface); border: 1px solid var(--sb-border); border-radius: 14px;
  padding: 1rem 1.1rem; box-shadow: var(--sb-shadow); height: 100%;
}
.sb-panel-title { display: flex; align-items: center; justify-content: space-between; margin-bottom: .55rem; }
.sb-panel-title h3 { margin: 0; font-size: .96rem !important; }
.sb-panel-title span { color: var(--sb-muted); font-size: .78rem; }
.sb-section-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 1rem; margin: 1.45rem 0 .55rem; }
.sb-section-head h3 { margin: 0; font-size: 1.02rem !important; }
.sb-section-head p { margin: .12rem 0 0; color: var(--sb-muted); font-size: .8rem; }
.sb-hero {
  background: linear-gradient(135deg, var(--sb-tint) 0%, var(--sb-surface) 62%);
  border: 1px solid var(--sb-border); border-radius: 18px; padding: 1.2rem 1.35rem;
  display: flex; align-items: center; justify-content: space-between; gap: 1rem; margin-bottom: 1rem;
}
.sb-hero h1 { margin: 0; font-size: 1.55rem !important; }
.sb-hero p { margin: .25rem 0 0; color: var(--sb-muted); font-size: .88rem; }
.sb-hero-icon {
  width: 46px; height: 46px; border-radius: 13px; background: var(--sb-primary); color: var(--sb-on-primary);
  display: flex; align-items: center; justify-content: center; flex: none;
}
.sb-page-head { margin: 0 0 .9rem; }
.sb-page-head h1 { margin: 0; }
.sb-page-head p { margin: .22rem 0 0; color: var(--sb-muted); font-size: .87rem; }
.sb-head-row { display: flex; align-items: flex-start; justify-content: space-between; gap: 1rem; }
.sb-profile-pill {
  display: inline-flex; align-items: center; gap: .35rem; background: var(--sb-tint);
  color: var(--sb-accent); border-radius: 999px; padding: .18rem .62rem;
  font-size: .72rem; font-weight: 700; letter-spacing: .02em;
}
.sb-muted { color: var(--sb-muted); font-size: .8rem; }
.sb-right { text-align: right; font-variant-numeric: tabular-nums; font-weight: 650; color: var(--sb-text); }
.sb-strong { font-weight: 650; color: var(--sb-text); }

/* ---------- Badges ---------- */
.sb-badge {
  display: inline-flex; align-items: center; gap: .25rem; border-radius: 999px;
  padding: .12rem .55rem; font-size: .7rem; font-weight: 700; white-space: nowrap;
}
.sb-badge.neutral { background: var(--sb-surface-alt); color: var(--sb-muted); border: 1px solid var(--sb-border); }
.sb-badge.positive { background: color-mix(in srgb, var(--sb-success) 14%, transparent); color: var(--sb-success); }
.sb-badge.negative { background: color-mix(in srgb, var(--sb-danger) 14%, transparent); color: var(--sb-danger); }
.sb-badge.warning { background: color-mix(in srgb, var(--sb-warning) 16%, transparent); color: var(--sb-warning); }
.sb-badge.accent { background: var(--sb-tint); color: var(--sb-accent); }

/* ---------- Alertes ---------- */
.sb-notice {
  border-radius: 12px; padding: .72rem .9rem; margin-bottom: .55rem;
  border: 1px solid var(--sb-border); font-size: .86rem; line-height: 1.45;
  display: flex; gap: .6rem; align-items: flex-start; background: var(--sb-surface);
}
.sb-notice strong { display: block; margin-bottom: .1rem; color: inherit; }
.sb-notice.danger { background: color-mix(in srgb, var(--sb-danger) 8%, var(--sb-surface)); border-color: color-mix(in srgb, var(--sb-danger) 25%, var(--sb-border)); color: var(--sb-danger); }
.sb-notice.warning { background: color-mix(in srgb, var(--sb-warning) 9%, var(--sb-surface)); border-color: color-mix(in srgb, var(--sb-warning) 25%, var(--sb-border)); color: var(--sb-warning); }
.sb-notice.success { background: color-mix(in srgb, var(--sb-success) 8%, var(--sb-surface)); border-color: color-mix(in srgb, var(--sb-success) 22%, var(--sb-border)); color: var(--sb-success); }
.sb-notice.info { background: var(--sb-tint); border-color: color-mix(in srgb, var(--sb-primary) 18%, var(--sb-border)); color: var(--sb-accent); }
.sb-notice-icon { flex: none; margin-top: 1px; }

/* ---------- Tableaux ---------- */
.sb-table-wrap {
  border: 1px solid var(--sb-border); border-radius: 13px; overflow: auto;
  background: var(--sb-surface); box-shadow: var(--sb-shadow);
}
table.sb-table { width: 100%; border-collapse: collapse; font-size: .82rem; min-width: 680px; }
table.sb-table th {
  text-align: left; font-size: .68rem; letter-spacing: .06em; text-transform: uppercase;
  color: var(--sb-muted); font-weight: 700; padding: .62rem .8rem;
  background: var(--sb-surface-alt); border-bottom: 1px solid var(--sb-border); white-space: nowrap;
}
table.sb-table td { padding: .58rem .8rem; border-bottom: 1px solid var(--sb-border); color: var(--sb-text); vertical-align: middle; }
table.sb-table tr:last-child td { border-bottom: 0; }
table.sb-table tbody tr:hover td { background: var(--sb-tint); }
table.sb-table td.num, table.sb-table th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
table.sb-table td.mono { font-variant-numeric: tabular-nums; white-space: nowrap; }
table.sb-table .sub { display: block; color: var(--sb-muted); font-size: .72rem; margin-top: .05rem; }
.sb-table-foot { padding: .55rem .8rem; border-top: 1px solid var(--sb-border); color: var(--sb-muted); font-size: .76rem; background: var(--sb-surface-alt); }
.sb-tag {
  display: inline-block; background: var(--sb-surface-alt); border: 1px solid var(--sb-border);
  border-radius: 6px; padding: 0 .35rem; font-size: .68rem; color: var(--sb-muted); margin-right: .2rem;
}
.sb-amount.pos { color: var(--sb-success); font-weight: 650; }
.sb-amount.neg { color: var(--sb-danger); font-weight: 650; }
.sb-amount.transfer { color: var(--sb-muted); font-weight: 650; }

/* ---------- Progression ---------- */
.sb-bar { height: 6px; border-radius: 999px; background: var(--sb-grid); overflow: hidden; margin: .35rem 0; }
.sb-bar > span { display: block; height: 100%; border-radius: 999px; background: var(--sb-primary); }
.sb-bar.warning > span { background: var(--sb-warning); }
.sb-bar.negative > span { background: var(--sb-danger); }
.sb-bar.positive > span { background: var(--sb-success); }

/* ---------- États vides ---------- */
.sb-empty {
  text-align: center; padding: 1.9rem 1.2rem; border: 1px dashed var(--sb-border);
  border-radius: 14px; background: var(--sb-surface); color: var(--sb-muted);
}
.sb-empty-icon { color: var(--sb-accent); margin-bottom: .45rem; opacity: .85; }
.sb-empty strong { display: block; color: var(--sb-text); font-size: .95rem; margin-bottom: .2rem; }
.sb-empty p { margin: 0; font-size: .82rem; }

/* ---------- Connexion / onboarding ---------- */
.sb-auth { max-width: 1020px; margin: 1.2rem auto 0; }
.sb-auth-card {
  display: grid; grid-template-columns: 1.05fr 1fr; border-radius: 20px; overflow: hidden;
  border: 1px solid var(--sb-border); background: var(--sb-surface); box-shadow: 0 12px 36px rgba(16,24,40,.08);
}
.sb-auth-brand {
  padding: 2.3rem 2rem; background: linear-gradient(150deg, var(--sb-primary) 0%, color-mix(in srgb, var(--sb-primary) 68%, #0B1220) 100%);
  color: var(--sb-on-primary); display: flex; flex-direction: column; justify-content: space-between; gap: 2rem;
}
.sb-auth-brand h1, .sb-auth-brand div, .sb-auth-brand span { color: var(--sb-on-primary) !important; }
.sb-auth-brand h1 { font-size: 1.9rem !important; margin: 0; }
.sb-auth-brand p { color: color-mix(in srgb, var(--sb-on-primary) 82%, transparent) !important; font-size: .9rem; margin: .6rem 0 0; line-height: 1.5; }
.sb-auth-logo {
  width: 44px; height: 44px; border-radius: 12px; display: flex; align-items: center; justify-content: center;
  background: color-mix(in srgb, var(--sb-on-primary) 16%, transparent); margin-bottom: 1.2rem;
}
.sb-auth-points { display: grid; gap: .55rem; font-size: .8rem; color: color-mix(in srgb, var(--sb-on-primary) 88%, transparent); }
.sb-auth-points div { display: flex; align-items: center; gap: .45rem; }
.sb-auth-form { padding: 1.8rem 1.9rem; }
.sb-auth-form h2 { margin: 0 0 .3rem; }
.sb-auth-form .sb-muted { margin-bottom: 1rem; }

.sb-stepper { display: flex; gap: .35rem; margin: .6rem 0 1.4rem; flex-wrap: wrap; }
.sb-step {
  flex: 1; min-width: 100px; border-top: 3px solid var(--sb-border); padding-top: .4rem;
  font-size: .7rem; color: var(--sb-muted); font-weight: 600;
}
.sb-step.done { border-color: var(--sb-success); color: var(--sb-success); }
.sb-step.current { border-color: var(--sb-accent); color: var(--sb-accent); }

/* ---------- Divers ---------- */
.sb-user { display: flex; gap: .65rem; align-items: center; padding: .2rem .2rem .5rem; }
.sb-avatar {
  width: 34px; height: 34px; border-radius: 50%; background: var(--sb-primary); color: var(--sb-on-primary);
  display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: .82rem; flex: none;
}
.sb-user-name { font-weight: 650; color: var(--sb-text); font-size: .85rem; line-height: 1.2; }
.sb-user-profile { font-size: .72rem; color: var(--sb-muted); }
.sb-brand { display: flex; align-items: center; gap: .55rem; padding: .55rem .35rem .8rem; }
.sb-brand-mark {
  width: 32px; height: 32px; border-radius: 9px; background: var(--sb-primary); color: var(--sb-on-primary);
  display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: .75rem; letter-spacing: -.02em;
}
.sb-brand-name { font-weight: 750; color: var(--sb-text); font-size: .98rem; letter-spacing: -.02em; }
.sb-brand-name span { color: var(--sb-accent); }
.sb-divider { height: 1px; background: var(--sb-border); margin: .7rem 0; }
.sb-split { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
.sb-palette { display: flex; gap: .35rem; margin-top: .5rem; }
.sb-swatch { width: 26px; height: 26px; border-radius: 8px; border: 1px solid rgba(0,0,0,.08); }
.sb-kbd {
  background: var(--sb-surface-alt); border: 1px solid var(--sb-border); border-radius: 5px;
  padding: 0 .3rem; font-size: .7rem; color: var(--sb-muted);
}
.sb-help-body { font-size: .84rem; line-height: 1.55; }
.sb-help-body h4 { margin: .6rem 0 .25rem; font-size: .86rem; }

@media (max-width: 900px) {
  .sb-auth-card { grid-template-columns: 1fr; }
  .sb-auth-brand { padding: 1.5rem; }
  .sb-auth-brand .sb-auth-points { display: none; }
  .sb-hero { flex-direction: column; align-items: flex-start; }
}
@media (max-width: 768px) {
  .block-container { padding: 1rem .75rem 2.2rem; }
  .sb-kpi-value { font-size: 1.22rem; }
  .sb-kpi-grid { grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); }
  h1 { font-size: 1.35rem !important; }
  .sb-split { grid-template-columns: 1fr; }
  .sb-hero h1 { font-size: 1.3rem !important; }
  .sb-section-head { flex-direction: column; gap: .2rem; }
  .sb-auth-form { padding: 1.2rem 1.1rem; }
}
</style>
"""


def inject_css(theme: Theme | None = None) -> Theme:
    """Injecte le thème une fois par exécution de page."""
    theme = theme or build_theme("student", "light", "profile")
    st.markdown(_CSS.replace("__VARS__", theme.css_variables()), unsafe_allow_html=True)
    return theme


def resolve_theme(user) -> "Theme":
    """Reconstruit le thème depuis les préférences enregistrées de l'utilisateur."""
    from database import repositories as repo  # import local : évite un cycle au chargement

    prefs = repo.get_preferences(user.id)
    return build_theme(user.profile, prefs.theme_mode, prefs.theme_preset, prefs.primary_color)
