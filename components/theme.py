"""Thème visuel : palette sobre bleu nuit, vert et rouge discrets, typographie système."""

from __future__ import annotations

import streamlit as st

CSS = """
<style>
:root {
  --sb-navy: #1E2A44; --sb-blue: #4A6FA5; --sb-text: #1F2937; --sb-muted: #6B7280;
  --sb-border: #E5E7EB; --sb-card: #FFFFFF; --sb-bg: #F6F7F9;
  --sb-green: #2F7D5B; --sb-green-bg: #EAF5EF; --sb-red: #B4534A; --sb-red-bg: #FBEDEB;
  --sb-amber: #8A5A12; --sb-amber-bg: #FDF6E7; --sb-blue-bg: #EEF3F9;
}
html, body, [class*="css"], .stApp {
  font-family: Inter, "Segoe UI", system-ui, -apple-system, Roboto, sans-serif;
  color: var(--sb-text);
}
.block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1180px; }
h1, h2, h3, h4 { color: var(--sb-navy); letter-spacing: -0.01em; }
h1 { font-size: 1.7rem !important; font-weight: 700; }
h2 { font-size: 1.25rem !important; font-weight: 650; }
h3 { font-size: 1.05rem !important; font-weight: 650; }
.sb-header { margin-bottom: 1.1rem; }
.sb-header h1 { margin: 0; }
.sb-header p { color: var(--sb-muted); margin: .3rem 0 0; font-size: .95rem; }
.sb-section { margin: 1.6rem 0 .7rem; }
.sb-section h3 { margin: 0; }
.sb-section p { color: var(--sb-muted); font-size: .85rem; margin: .2rem 0 0; }
.sb-card {
  background: var(--sb-card); border: 1px solid var(--sb-border); border-radius: 14px;
  padding: 1.05rem 1.2rem; box-shadow: 0 1px 2px rgba(16,24,40,.04); min-height: 124px;
}
.sb-label { font-size: .82rem; color: var(--sb-muted); font-weight: 500; }
.sb-value {
  font-size: 1.55rem; font-weight: 650; color: var(--sb-navy); margin-top: .35rem;
  font-variant-numeric: tabular-nums; white-space: nowrap;
}
.sb-hint { font-size: .8rem; margin-top: .4rem; color: var(--sb-muted); }
.sb-hint.positive { color: var(--sb-green); }
.sb-hint.negative { color: var(--sb-red); }
.sb-alert {
  border-radius: 12px; padding: .75rem 1rem; margin-bottom: .6rem;
  border: 1px solid transparent; font-size: .92rem; line-height: 1.45;
}
.sb-alert strong { display: block; margin-bottom: .15rem; }
.sb-alert.danger { background: var(--sb-red-bg); border-color: #F1CBC6; color: #7A2E27; }
.sb-alert.warning { background: var(--sb-amber-bg); border-color: #F3DFB5; color: #6B4610; }
.sb-alert.success { background: var(--sb-green-bg); border-color: #CDE8DA; color: #1F5C41; }
.sb-alert.info { background: var(--sb-blue-bg); border-color: #D5E0EE; color: #2D4A70; }
.sb-empty {
  text-align: center; padding: 2.2rem 1rem; border: 1px dashed #D1D5DB; border-radius: 14px;
  background: var(--sb-card); color: var(--sb-muted);
}
.sb-empty strong { display: block; color: var(--sb-navy); font-size: 1rem; margin-bottom: .3rem; }
.sb-badge {
  display: inline-block; background: var(--sb-amber-bg); color: var(--sb-amber);
  border: 1px solid #F3DFB5; border-radius: 999px; padding: .15rem .6rem;
  font-size: .75rem; font-weight: 600;
}
.sb-muted { color: var(--sb-muted); font-size: .85rem; }
.sb-user { display: flex; gap: .7rem; align-items: center; margin: .25rem 0 .6rem; }
.sb-avatar {
  width: 36px; height: 36px; border-radius: 50%; background: var(--sb-navy); color: #fff;
  display: flex; align-items: center; justify-content: center; font-weight: 600; font-size: .9rem;
}
.sb-user-name { font-weight: 600; color: var(--sb-navy); font-size: .92rem; }
.sb-user-profile { font-size: .78rem; color: var(--sb-muted); }
.sb-brand { font-weight: 750; font-size: 1.1rem; color: var(--sb-navy); padding: .2rem 0 .9rem; }
.sb-brand span { color: var(--sb-blue); }
.sb-login-hero { text-align: center; margin: 1rem 0 1.6rem; }
.sb-login-hero h1 { margin: 0; font-size: 2rem !important; }
.sb-login-hero p { color: var(--sb-muted); margin-top: .4rem; }
.sb-right { text-align: right; font-weight: 650; color: var(--sb-navy); font-variant-numeric: tabular-nums; }
[data-testid="stSidebar"] { border-right: 1px solid var(--sb-border); }
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
  border-radius: 10px; font-weight: 600; padding: .45rem 1.1rem;
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
  background: var(--sb-navy); border-color: var(--sb-navy); color: #fff;
}
footer, [data-testid="stStatusWidget"], .stDeployButton, [data-testid="stToolbarActions"] { visibility: hidden; display: none; }
@media (max-width: 768px) {
  .block-container { padding: 1.2rem .8rem 2rem; }
  .sb-value { font-size: 1.25rem; }
  h1 { font-size: 1.4rem !important; }
  .sb-card { min-height: 0; }
}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
