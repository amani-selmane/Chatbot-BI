import sys
import os
import json
import base64
from pathlib import Path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pandas as pd
import streamlit as st
import requests
from datetime import datetime
from config.settings import settings
from services.session_store import delete_session as delete_session_record
import re


def _logo_b64() -> str:
    """Return logo as inline base64 data URI for use in HTML."""
    try:
        p = Path(__file__).parent / "logo.png"
        if p.exists():
            return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
    except Exception:
        pass
    return ""

st.set_page_config(
    page_title="Décisia — Assistant BI Intelligent",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── CSS ──────────────────────────────────────────────────────────────────────
def inject_custom_css():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Segoe+UI:wght@400;500;600;700&family=Inter:wght@400;500;600;700;800&display=swap');

    :root {
        /* ── Palette bleu marine Power BI / Microsoft ── */
        --navy:          #0a1628;
        --navy-mid:      #0d2145;
        --navy-surf:     #102a56;
        --navy-bord:     #1a3a6b;
        --navy-hover:    #163870;

        --sidebar-bg:    var(--navy);
        --sidebar-surf:  var(--navy-mid);
        --sidebar-bord:  var(--navy-bord);
        --sidebar-text:  #e8f0fe;
        --sidebar-muted: #7896c8;

        --main-bg:       #f0f4fa;
        --surface:       #ffffff;
        --text:          #0a1628;
        --text-muted:    #5a7299;
        --border:        #d0ddf0;

        --accent:        #1558d6;
        --accent-light:  #e8f0fe;
        --accent-dark:   #0d47c2;
        --accent-glow:   rgba(21,88,214,.18);

        --teal:          #00b4d8;
        --teal-light:    #e0f7fa;
        --green:         #00897b;
        --green-light:   #e0f2f1;
        --amber:         #f59e0b;
        --amber-light:   #fef3c7;

        --shadow:        0 4px 28px rgba(10,22,40,.10);
        --shadow-sm:     0 2px 10px rgba(10,22,40,.07);
        --shadow-navy:   0 8px 32px rgba(10,22,40,.22);
    }

    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    html, body, [data-testid="stAppViewContainer"] {
        background: var(--main-bg);
        font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
        color: var(--text);
    }

    /* ── Sidebar bleu marine ── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, var(--navy) 0%, #081228 100%) !important;
        border-right: 1px solid var(--navy-bord) !important;
    }
    [data-testid="stSidebar"] > [data-testid="stVerticalBlock"] {
        padding: 1.1rem 1rem 2rem 1rem;
        gap: 0;
    }
    [data-testid="stSidebarCollapseButton"] svg,
    [data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"] {
        color: var(--sidebar-muted) !important;
    }

    /* sidebar text overrides */
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] div { color: var(--sidebar-text) !important; }

    [data-testid="stSidebar"] input {
        background: var(--navy-surf) !important;
        border: 1px solid var(--navy-bord) !important;
        color: var(--sidebar-text) !important;
        border-radius: 8px !important;
    }

    /* ── Brand block ── */
    .brand-block {
        display: flex; align-items: center; gap: .75rem;
        padding: .5rem 0 1.2rem 0;
        border-bottom: 1px solid var(--navy-bord);
        margin-bottom: 1.1rem;
    }
    .brand-name  { font-size: 1rem; font-weight: 800; color: #e8f0fe !important; letter-spacing: -.02em; }
    .brand-tag   { font-size: .72rem; color: var(--sidebar-muted) !important; font-weight: 500; margin-top: .06rem; }

    /* ── Sidebar section label ── */
    .sb-section {
        font-size: .68rem; font-weight: 700; text-transform: uppercase;
        letter-spacing: .1em; color: #4a6fa5 !important;
        margin: 1rem 0 .45rem 0; display: block;
    }

    /* ── Sidebar stat row ── */
    .sb-stat {
        display: flex; align-items: center; justify-content: space-between;
        padding: .5rem .7rem; border-radius: 7px;
        background: var(--navy-surf); border: 1px solid var(--navy-bord);
        margin-bottom: .38rem;
    }
    .sb-stat-label { font-size: .78rem; color: var(--sidebar-muted) !important; font-weight: 500; }
    .sb-stat-value { font-size: .78rem; color: #e8f0fe !important; font-weight: 700; }

    /* ── Status badges ── */
    .badge-green {
        display: inline-flex; align-items: center; gap: .25rem;
        background: rgba(0,184,148,.18); color: #34d399 !important;
        padding: .2rem .55rem; border-radius: 5px;
        font-size: .7rem; font-weight: 700;
    }
    .badge-blue {
        display: inline-flex; align-items: center; gap: .25rem;
        background: rgba(21,88,214,.25); color: #93c5fd !important;
        padding: .2rem .55rem; border-radius: 5px;
        font-size: .7rem; font-weight: 700;
    }

    /* ── Sidebar info item ── */
    .sb-item {
        display: flex; align-items: center; gap: .6rem;
        padding: .45rem .65rem; border-radius: 7px;
        background: var(--navy-surf); border: 1px solid var(--navy-bord);
        margin-bottom: .32rem; font-size: .8rem;
    }
    .sb-item-icon { font-size: .88rem; flex-shrink: 0; }

    /* ── Session history cards ── */
    .sess-card-top {
        display: flex; align-items: flex-start; gap: .5rem;
        padding: .65rem .75rem .45rem .75rem;
        background: var(--navy-mid);
        border: 1px solid var(--navy-bord);
        border-bottom: none;
        border-radius: 10px 10px 0 0;
        border-left: 3px solid var(--accent);
        margin-top: .55rem;
    }
    .sess-card-body { flex: 1; min-width: 0; }
    .sess-card-name {
        font-size: .79rem; font-weight: 700; color: #e2e8f0 !important;
        white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
        line-height: 1.3;
    }
    .sess-card-meta {
        font-size: .69rem; color: #64748b !important;
        margin-top: .18rem; white-space: nowrap;
        overflow: hidden; text-overflow: ellipsis;
    }
    .sess-count {
        background: rgba(21,88,214,.3); color: #93c5fd !important;
        font-size: .67rem; font-weight: 700; padding: .18rem .5rem;
        border-radius: 999px; flex-shrink: 0; white-space: nowrap;
        margin-top: .1rem;
    }
    .sess-separator { margin-top: -3px; }

    /* Ouvrir button — bottom of card */
    div[class*="st-key-session_load_"] [data-testid="stBaseButton-secondary"] {
        background: var(--navy-surf) !important;
        border: 1px solid var(--navy-bord) !important;
        border-top: none !important; border-right: none !important;
        border-radius: 0 0 0 10px !important;
        color: #93c5fd !important; font-size: .77rem !important;
        font-weight: 600 !important; padding: .38rem .6rem !important;
        box-shadow: none !important; min-height: unset !important;
        text-align: center !important; width: 100% !important;
        transition: background .15s, color .15s !important;
    }
    div[class*="st-key-session_load_"] [data-testid="stBaseButton-secondary"]:hover {
        background: var(--accent) !important; color: #fff !important;
        border-color: var(--accent) !important;
    }

    /* ✕ delete button — bottom right */
    div[class*="st-key-session_delete_"] [data-testid="stBaseButton-secondary"] {
        background: var(--navy-surf) !important;
        border: 1px solid var(--navy-bord) !important;
        border-top: none !important; border-left: none !important;
        border-radius: 0 0 10px 0 !important;
        color: var(--sidebar-muted) !important; font-size: .8rem !important;
        padding: .38rem .4rem !important;
        box-shadow: none !important; min-height: unset !important;
        text-align: center !important;
        transition: background .15s, color .15s !important;
    }
    div[class*="st-key-session_delete_"] [data-testid="stBaseButton-secondary"]:hover {
        background: rgba(239,68,68,.18) !important; color: #f87171 !important;
    }

    /* ── New chat button ── */
    .st-key-new_chat [data-testid="stBaseButton-secondary"] {
        background: linear-gradient(135deg, #1558d6, #0d47c2) !important;
        border: none !important; border-radius: 9px !important;
        color: #ffffff !important; font-weight: 700 !important;
        font-size: .86rem !important; padding: .62rem 1rem !important;
        box-shadow: 0 4px 16px rgba(13,71,194,.45) !important;
        width: 100%; margin-bottom: .5rem; letter-spacing: .01em;
    }
    .st-key-new_chat [data-testid="stBaseButton-secondary"]:hover {
        background: linear-gradient(135deg, #0d47c2, #0a3a9e) !important;
        box-shadow: 0 6px 22px rgba(13,71,194,.55) !important;
        transform: translateY(-1px);
    }

    /* ── Generic sidebar buttons ── */
    [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
        background: var(--navy-surf) !important;
        border: 1px solid var(--navy-bord) !important;
        color: var(--sidebar-text) !important;
        border-radius: 7px !important;
        font-size: .8rem !important;
        padding: .42rem .65rem !important;
    }
    [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover {
        background: var(--navy-hover) !important;
        border-color: #2255a0 !important;
    }

    /* ── Main area ── */
    [data-testid="stHeader"] {
        background: rgba(240,244,252,.97);
        backdrop-filter: blur(12px);
        border-bottom: 2px solid rgba(21,88,214,.15);
    }
    [data-testid="stMainBlockContainer"] {
        padding: 2.5rem 2.5rem 9rem 2.5rem !important;
        max-width: 1100px; margin: 0 auto;
    }

    /* ── Top KPI bar ── */
    .kpi-bar {
        display: grid; grid-template-columns: repeat(4, 1fr); gap: .85rem;
        margin-bottom: 1.5rem;
    }
    .kpi-tile {
        background: var(--navy);
        border: 1px solid var(--navy-bord);
        border-top: 3px solid var(--accent);
        border-radius: 0 0 12px 12px;
        padding: 1rem 1.1rem;
        box-shadow: 0 4px 18px rgba(10,22,40,.22);
        transition: box-shadow .2s, border-top-color .2s, transform .2s;
    }
    .kpi-tile:hover {
        box-shadow: 0 8px 28px rgba(10,22,40,.35);
        border-top-color: var(--teal);
        transform: translateY(-2px);
    }
    .kpi-tile-icon  { font-size: 1.25rem; margin-bottom: .3rem; }
    .kpi-tile-label { font-size: .68rem; font-weight: 700; color: var(--sidebar-muted); text-transform: uppercase; letter-spacing: .07em; }
    .kpi-tile-value { font-size: 1.2rem; font-weight: 800; color: #e8f0fe; margin-top: .18rem; letter-spacing: -.025em; }
    .kpi-tile-sub   { font-size: .7rem; color: #4a6fa5; margin-top: .1rem; }

    /* ── Page title ── */
    .page-header {
        display: flex; align-items: center; gap: .9rem;
        margin-bottom: 1.5rem; padding-bottom: 1.25rem;
        border-bottom: 1px solid var(--border);
    }
    .page-header-icon {
        width: 48px; height: 48px; border-radius: 14px; flex-shrink: 0;
        background: linear-gradient(135deg, var(--accent), var(--accent-dark));
        display: flex; align-items: center; justify-content: center;
        font-size: 1.4rem;
        box-shadow: 0 4px 16px rgba(21,88,214,.35);
    }
    .page-title   { font-size: 1.7rem; font-weight: 800; color: var(--text); letter-spacing: -.04em; line-height: 1.1; }
    .page-subtitle{ font-size: .86rem; color: var(--text-muted); font-weight: 500; margin-top: .2rem; }

    /* ── Hero section (empty state, key-based) ── */
    div[class*="st-key-hero_section"] {
        background: linear-gradient(160deg, #eef3fc 0%, #f0f5ff 40%, #f8faff 100%);
        border: 1px solid rgba(21,88,214,.12);
        border-top: 4px solid var(--accent);
        border-radius: 0 0 22px 22px;
        box-shadow: 0 8px 36px rgba(21,88,214,.09);
        overflow: visible;
    }
    div[class*="st-key-hero_section"] > div[data-testid="stVerticalBlock"] {
        padding: .6rem 1.5rem .9rem !important;
    }
    /* Constrain logo image height inside hero */
    div[class*="st-key-hero_section"] [data-testid="stImage"] {
        margin-bottom: 0 !important;
        margin-top: 1rem !important;
    }
    div[class*="st-key-hero_section"] [data-testid="stImage"] img {
        max-height: 165px !important;
        width: auto !important;
        display: block;
        margin: 0 auto;
    }
    /* Center columns inside hero */
    div[class*="st-key-hero_section"] [data-testid="stHorizontalBlock"] {
        gap: 0 !important;
        justify-content: center !important;
        align-items: center !important;
    }
    div[class*="st-key-hero_section"] [data-testid="stHorizontalBlock"] > div {
        display: flex; justify-content: center;
    }
    .hero-divider {
        width: 40px; height: 3px; margin: .3rem auto .4rem;
        background: linear-gradient(90deg, var(--accent), var(--teal));
        border-radius: 999px;
    }
    .hero-tagline-main {
        font-size: 1.05rem; font-weight: 800; color: var(--text);
        letter-spacing: -.025em; line-height: 1.2; margin-bottom: .2rem;
    }
    .hero-tagline-sub {
        font-size: .8rem; color: var(--text-muted); line-height: 1.5;
    }
    .hero-pills {
        display: flex; justify-content: center; gap: .35rem;
        flex-wrap: wrap; margin-top: .35rem;
    }
    .hero-pill {
        background: var(--navy); color: #93c5fd;
        font-size: .71rem; font-weight: 700; padding: .26rem .7rem;
        border-radius: 999px; border: 1px solid var(--navy-bord);
        letter-spacing: .01em; box-shadow: 0 2px 8px rgba(10,22,40,.18);
    }
    .hero-pill.teal  { background: var(--navy); color: #67e8f9; border-color: rgba(0,180,216,.35); }
    .hero-pill.green { background: var(--navy); color: #6ee7b7; border-color: rgba(0,184,148,.35); }
    .hero-pill.amber { background: var(--navy); color: #fcd34d; border-color: rgba(245,158,11,.35); }

    /* ── Chat messages container ── */
    div[class*="st-key-chat_messages"] {
        background: var(--surface);
        border: 1px solid var(--border);
        border-top: 3px solid var(--accent);
        border-radius: 0 0 18px 18px;
        box-shadow: var(--shadow);
        min-height: 420px;
    }
    div[class*="st-key-chat_messages"] > div[data-testid="stVerticalBlock"] {
        padding: 1.5rem 1.75rem 1.25rem !important;
    }

    /* ── Suggestions section header ── */
    .sug-header {
        display: flex; align-items: center; gap: .6rem;
        font-size: .72rem; font-weight: 800; color: var(--accent);
        text-transform: uppercase; letter-spacing: .1em;
        margin: .65rem 0 .4rem;
    }
    .sug-header::before, .sug-header::after {
        content: ""; flex: 1; height: 1px;
        background: linear-gradient(90deg, transparent, rgba(21,88,214,.25));
    }
    .sug-header::after {
        background: linear-gradient(90deg, rgba(21,88,214,.25), transparent);
    }

    /* ── User message bubble ── */
    .user-row {
        display: flex; justify-content: flex-end;
        margin-bottom: 1rem; align-items: flex-end;
    }
    .user-bubble {
        background: linear-gradient(135deg, #0a1628, #0d2145);
        color: #e8f0fe; padding: .8rem 1.2rem;
        border-radius: 18px 18px 4px 18px;
        max-width: 65%; font-size: .92rem; line-height: 1.6;
        box-shadow: 0 4px 20px rgba(10,22,40,.35);
    }
    .user-ts { font-size: .65rem; color: rgba(255,255,255,.65); margin-top: .35rem; text-align: right; }

    /* ── Assistant response card (key-based) ── */
    div[class*="st-key-resp_"] > div[data-testid="stVerticalBlock"] {
        background: #ffffff !important;
        border: 1px solid #dde5f0 !important;
        border-left: 3px solid var(--accent) !important;
        border-radius: 0 12px 12px 0 !important;
        box-shadow: 0 2px 14px rgba(10,22,40,.07) !important;
        padding: .9rem 1.3rem 1rem !important;
        margin-bottom: .65rem !important;
        transition: box-shadow .2s !important;
    }
    div[class*="st-key-resp_"] > div[data-testid="stVerticalBlock"]:hover {
        box-shadow: 0 5px 26px rgba(10,22,40,.12) !important;
    }

    /* ── Card header: badge + timestamp ── */
    .resp-header {
        display: flex; align-items: center; justify-content: space-between;
        padding-bottom: .55rem; margin-bottom: .6rem;
        border-bottom: 1px solid rgba(21,88,214,.09);
    }
    .resp-ts { font-size: .67rem; color: #94a3b8; font-weight: 500; }

    /* ── Badge ── */
    .resp-badge {
        display: inline-flex; align-items: center; gap: .3rem;
        font-size: .68rem; font-weight: 700; text-transform: uppercase;
        letter-spacing: .06em; padding: .22rem .65rem; border-radius: 5px;
    }
    .resp-badge.bi    { background: var(--accent-light); color: var(--accent); }
    .resp-badge.sql   { background: #f0fdf4; color: #15803d; }
    .resp-badge.pine  { background: #fdf4ff; color: #7c3aed; }
    .resp-badge.schema{ background: var(--amber-light); color: var(--amber); }

    /* ── Hero card (empty state) ── */
    .hero-card {
        text-align: center; padding: 2.75rem 1.5rem 2rem;
        border: 1.5px dashed rgba(21,88,214,.2); border-radius: 16px;
        background: linear-gradient(135deg,#f0f4fb,#fafbff); margin-bottom: 1.25rem;
    }
    .hero-icon  { font-size: 2.8rem; margin-bottom: .8rem; }
    .hero-title { font-size: 1.2rem; font-weight: 800; color: var(--text); letter-spacing: -.02em; }
    .hero-sub   { font-size: .88rem; color: var(--text-muted); margin-top: .4rem; line-height: 1.6; max-width: 480px; margin-left: auto; margin-right: auto; }
    .hero-pills { display: flex; justify-content: center; gap: .5rem; flex-wrap: wrap; margin-top: 1rem; }
    .hero-pill  {
        background: var(--accent-light); color: var(--accent);
        font-size: .75rem; font-weight: 600; padding: .3rem .7rem;
        border-radius: 999px; border: 1px solid rgba(21,88,214,.18);
    }

    /* ── Suggestion chips ── */
    .sug-grid { display: grid; grid-template-columns: 1fr 1fr; gap: .6rem; margin-top: .85rem; }
    /* Suggestion buttons — ciblés par leur key Streamlit (st-key-sug_*) */
    div[class*="st-key-sug_"] button {
        width: 100%;
        background: var(--navy) !important;
        border: 1px solid var(--navy-bord) !important;
        border-radius: 10px !important;
        padding: .7rem 1rem !important;
        text-align: left !important; font-size: .83rem !important;
        font-weight: 600 !important; color: #c7d9f5 !important;
        box-shadow: 0 2px 10px rgba(10,22,40,.22) !important;
        min-height: 52px !important;
        transition: background .15s, border-color .15s, box-shadow .15s, transform .15s !important;
    }
    div[class*="st-key-sug_"] button:hover {
        background: var(--navy-surf) !important;
        border-color: var(--accent) !important;
        color: #ffffff !important;
        box-shadow: 0 4px 18px rgba(21,88,214,.32) !important;
        transform: translateY(-1px) !important;
    }

    /* ── Input row ── */
    div[data-testid="stHorizontalBlock"]:has(div[data-testid="stTextInput"]) {
        position: sticky; bottom: .75rem; z-index: 90;
        background: var(--surface); border: 1.5px solid var(--border);
        border-radius: 999px; padding: .25rem .35rem;
        box-shadow: 0 8px 28px rgba(15,23,42,.12);
        align-items: center;
    }
    .stTextInput > div > div > input {
        background: transparent !important;
        border: none !important;
        border-radius: 999px !important;
        font-size: .92rem !important; color: var(--text) !important;
        padding: .45rem 1.1rem !important;
        box-shadow: none !important;
    }
    .stTextInput > div > div > input:focus {
        box-shadow: none !important; border: none !important;
    }
    .stTextInput > div > div > input::placeholder { color: #94a3b8 !important; }
    /* Circular send button — scoped ONLY to chat input row */
    div[data-testid="stHorizontalBlock"]:has(div[data-testid="stTextInput"]) [data-testid="stFormSubmitButton"] > button {
        height: 34px !important; min-height: 34px !important;
        width: 34px !important; max-width: 34px !important;
        border-radius: 999px !important;
        background: var(--accent) !important;
        color: #fff !important; border: none !important;
        padding: 0 !important; font-size: 1rem !important;
        box-shadow: 0 4px 14px rgba(37,99,235,.3) !important;
    }
    div[data-testid="stHorizontalBlock"]:has(div[data-testid="stTextInput"]) [data-testid="stFormSubmitButton"] > button:hover {
        background: var(--accent-dark) !important;
    }

    /* ── Single-row KPI cards ── */
    .kv-block {
        display: flex; flex-wrap: wrap; gap: .7rem; margin-top: .4rem;
    }
    .kv-item {
        background: var(--accent-light);
        border: 1px solid rgba(21,88,214,.18);
        border-left: 3px solid var(--accent);
        border-radius: 8px;
        padding: .65rem 1.1rem;
        display: flex; flex-direction: column; gap: .2rem;
        min-width: 150px;
    }
    .kv-key {
        font-size: .67rem; font-weight: 700; color: var(--accent);
        text-transform: uppercase; letter-spacing: .07em;
    }
    .kv-val {
        font-size: 1.18rem; font-weight: 800; color: var(--navy);
        letter-spacing: -.02em; line-height: 1.2;
    }

    /* ── Dataframe label ── */
    .df-label {
        font-size: .7rem; font-weight: 700; color: var(--accent);
        text-transform: uppercase; letter-spacing: .08em;
        margin: .55rem 0 .3rem;
        display: flex; align-items: center; gap: .35rem;
    }

    /* ── Dataframe container ── */
    [data-testid="stDataFrame"] {
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        overflow: hidden !important;
        box-shadow: 0 2px 10px rgba(10,22,40,.07) !important;
    }
    /* Header row */
    [data-testid="stDataFrame"] [data-testid="glideDataEditor"] .dvn-stack {
        font-family: 'Inter', 'Segoe UI', sans-serif !important;
    }

    /* ── Power BI link button ── */
    .st-key-pbi_link a {
        background: linear-gradient(135deg, var(--accent), var(--accent-dark)) !important;
        color: #fff !important; border: none !important;
        border-radius: 9px !important; font-weight: 700 !important;
        padding: .6rem 1.25rem !important;
        box-shadow: 0 4px 14px rgba(21,88,214,.35) !important;
    }

    /* ── Scrollbar ── */
    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 999px; }

    /* ── Responsive ── */
    @media (max-width: 768px) {
        [data-testid="stMainBlockContainer"] { padding: 1rem 1rem 8rem 1rem !important; }
        .kpi-bar { grid-template-columns: repeat(2,1fr); }
        .user-bubble, .asst-row { max-width: 92%; }
    }
    </style>
    """, unsafe_allow_html=True)

inject_custom_css()
# Override browser favicon with blank to remove the colorful Streamlit icon
st.markdown('<link rel="shortcut icon" href="data:,">', unsafe_allow_html=True)

# ─── Auth ─────────────────────────────────────────────────────────────────────
VALID_CREDENTIALS = {
    "admin":    "Decisia2026",
    "analyste": "BI2026",
}

def _render_login_page():  # noqa: C901
    _logo_src = _logo_b64()

    st.markdown("""
    <style>
    /* ── Hide chrome ── */
    [data-testid="stHeader"],
    [data-testid="stToolbar"],
    [data-testid="stDecoration"],
    footer { display: none !important; }
    [data-testid="stSidebar"] { display: none !important; }

    /* ── Remove Streamlit oval / island shape ── */
    [data-testid="stApp"],
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    section[data-testid="stMain"] > div,
    [data-testid="stMainBlockContainer"] {
        border-radius: 0 !important;
        box-shadow: none !important;
    }

    /* ── White page ── */
    html, body, #root,
    [data-testid="stApp"],
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    section[data-testid="stMain"] > div,
    [data-testid="stMainBlockContainer"] {
        background: #f0f4f8 !important;
        min-height: 100vh !important;
    }
    [data-testid="stMainBlockContainer"] {
        padding: 2rem 1rem !important;
        max-width: 100% !important;
    }

    /* ── Card wrapper: vertical centering ── */
    div[class*="st-key-lp_card"] > div[data-testid="stVerticalBlock"] {
        display: flex !important;
        justify-content: center !important;
        align-items: center !important;
        min-height: calc(100vh - 4rem) !important;
        padding: 1rem 0 !important;
    }

    /* ── RECTANGLE: navy border, zero border-radius ── */
    div[class*="st-key-lp_card"] [data-testid="stHorizontalBlock"] {
        gap: 0 !important;
        align-items: stretch !important;
        border-radius: 0 !important;
        overflow: hidden !important;
        border: 2px solid #0a1628 !important;
        box-shadow: 0 8px 32px rgba(10,22,40,.15) !important;
    }

    /* ── Strip column padding so panels fill edge-to-edge ── */
    div[class*="st-key-lp_card"] [data-testid="stColumn"] {
        padding: 0 !important;
        overflow: hidden !important;
    }
    /* Make the stVerticalBlock inside each column fill height */
    div[class*="st-key-lp_card"] [data-testid="stColumn"] > div[data-testid="stVerticalBlock"] {
        height: 100% !important;
        padding: 0 !important;
    }

    /* ── LEFT column: navy background applied to stMarkdown wrapper ── */
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:first-child,
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:first-child > div,
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:first-child [data-testid="stMarkdown"],
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:first-child [data-testid="stMarkdown"] > div {
        background: #0a1628 !important;
        padding: 0 !important;
        margin: 0 !important;
        height: 100% !important;
    }

    /* ── RIGHT column: white background ── */
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:last-child,
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:last-child > div {
        background: #ffffff !important;
        border-left: 2px solid #0a1628 !important;
    }

    /* Right panel form container */
    div[class*="st-key-lp_right"],
    div[class*="st-key-lp_right"] > div[data-testid="stVerticalBlock"] {
        background: #ffffff !important;
        padding: 3rem 2.8rem !important;
        min-height: 480px !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: center !important;
    }

    /* ── Text inputs ── */
    div[class*="st-key-lp_right"] [data-testid="stTextInput"] label,
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:last-child [data-testid="stTextInput"] label {
        display: none !important;
    }
    div[class*="st-key-lp_right"] [data-testid="stTextInput"] > div > div > input,
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:last-child [data-testid="stTextInput"] > div > div > input {
        background: #f8faff !important;
        border: 1.5px solid #c5d3e8 !important;
        border-radius: 4px !important;
        color: #0a1628 !important;
        font-size: .9rem !important;
        padding: .7rem 1rem !important;
        height: auto !important;
        box-shadow: none !important;
    }
    div[class*="st-key-lp_right"] [data-testid="stTextInput"] > div > div > input:focus,
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:last-child [data-testid="stTextInput"] > div > div > input:focus {
        border-color: #1558d6 !important;
        background: #eef3ff !important;
        box-shadow: 0 0 0 3px rgba(21,88,214,.12) !important;
        outline: none !important;
    }
    div[class*="st-key-lp_right"] [data-testid="stTextInput"] > div > div > input::placeholder,
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:last-child [data-testid="stTextInput"] > div > div > input::placeholder {
        color: #94a3b8 !important;
    }

    /* ── Submit button — full-width navy (overrides global circular rule) ── */
    div[class*="st-key-lp_right"] [data-testid="stFormSubmitButton"] > button,
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:last-child [data-testid="stFormSubmitButton"] > button {
        background: #0a1628 !important;
        border: none !important;
        border-radius: 4px !important;
        color: #fff !important;
        font-weight: 700 !important;
        font-size: .9rem !important;
        padding: .75rem 1.5rem !important;
        width: 100% !important;
        max-width: 100% !important;
        min-width: 0 !important;
        margin-top: .6rem !important;
        height: auto !important;
        min-height: 44px !important;
        box-shadow: 0 4px 14px rgba(10,22,40,.3) !important;
        letter-spacing: .03em !important;
        white-space: nowrap !important;
    }
    div[class*="st-key-lp_right"] [data-testid="stFormSubmitButton"] > button:hover,
    div[class*="st-key-lp_card"] [data-testid="stColumn"]:last-child [data-testid="stFormSubmitButton"] > button:hover {
        background: #1558d6 !important;
        box-shadow: 0 6px 20px rgba(21,88,214,.4) !important;
    }

    /* ── Right content helpers ── */
    .lp-conn-head { font-size: 1.4rem; font-weight: 900; color: #0a1628; letter-spacing: -.02em; margin-bottom: .2rem; display: flex; align-items: center; gap: .5rem; }
    .lp-conn-sub  { font-size: .82rem; color: #5a7299; margin-bottom: 1.8rem; line-height: 1.5; }
    .lp-field-label { font-size: .72rem; font-weight: 700; color: #0a1628; text-transform: uppercase; letter-spacing: .07em; margin: .8rem 0 .25rem; display: block; }
    .lp-footer-r { font-size: .69rem; color: #94a3b8; margin-top: 1.6rem; }
    </style>
    """, unsafe_allow_html=True)

    # ── Outer narrow columns → horizontal centering ──
    _, mid, _ = st.columns([0.8, 4.4, 0.8])
    with mid:
        with st.container(key="lp_card"):
            col_l, col_r = st.columns([1, 1.2])

            # ── LEFT: pure HTML, inline style guarantees navy bg ──
            with col_l:
                logo_tag = f'<img src="{_logo_src}" style="width:115px;margin-bottom:.7rem;"/>' if _logo_src else '<div style="font-size:3.5rem;margin-bottom:.7rem;">📊</div>'
                feat = lambda icon, txt: f'<div style="display:flex;align-items:center;gap:.55rem;background:rgba(255,255,255,.06);border:1px solid #1a3a6b;padding:.42rem .85rem;width:100%;max-width:215px;"><span style="font-size:.88rem;flex-shrink:0;">{icon}</span><span style="font-size:.72rem;color:#c7d9f5;font-weight:600;">{txt}</span></div>'
                st.markdown(f"""
                <div style="background:#0a1628;min-height:490px;padding:3rem 2.5rem;
                            display:flex;flex-direction:column;align-items:center;
                            justify-content:center;gap:.6rem;width:100%;box-sizing:border-box;">
                    {logo_tag}
                    <div style="font-size:1.7rem;font-weight:900;color:#e8f0fe;letter-spacing:-.03em;text-align:center;">Décisia</div>
                    <div style="font-size:.82rem;color:#7896c8;">Assistant BI Intelligent</div>
                    <div style="font-size:.73rem;color:#93c5fd;border:1px solid #1a3a6b;border-radius:999px;padding:.22rem .85rem;font-style:italic;margin-bottom:.4rem;">Décision · Intelligence · Action</div>
                    {feat("🗄️","SQL Server DW — 12 tables")}
                    {feat("🔍","RAG Pinecone — 2 768 vecteurs")}
                    {feat("🤖","Llama 3.3 70B · Groq Cloud")}
                    {feat("📊","Power BI Integration")}
                </div>
                """, unsafe_allow_html=True)

            # ── RIGHT: white form panel ──
            with col_r:
                with st.container(key="lp_right"):
                    st.markdown("""
                    <div class="lp-conn-head">🔒 Connexion</div>
                    <div class="lp-conn-sub">Accédez à votre espace analytique sécurisé</div>
                    <span class="lp-field-label">Identifiant ou e-mail</span>
                    """, unsafe_allow_html=True)

                    with st.form("login_form"):
                        username = st.text_input(
                            "u", placeholder="Entrez votre identifiant",
                            label_visibility="collapsed")
                        st.markdown('<span class="lp-field-label">Mot de passe</span>', unsafe_allow_html=True)
                        password = st.text_input(
                            "p", placeholder="••••••••",
                            type="password", label_visibility="collapsed")
                        submitted = st.form_submit_button("Se connecter →")
                        if submitted:
                            if VALID_CREDENTIALS.get(username) == password:
                                st.session_state.logged_in = True
                                st.session_state.login_user = username
                                st.rerun()
                            else:
                                st.error("Identifiant ou mot de passe incorrect.")

                    st.markdown("""
                    <div class="lp-footer-r">© 2026 Décisia · PEM &amp; SAPEC — Groupe B2M</div>
                    """, unsafe_allow_html=True)


# ─── Constants ────────────────────────────────────────────────────────────────
API_URL      = f"http://127.0.0.1:{settings.API_PORT}/api/chat"
SESSION_URL  = f"http://127.0.0.1:{settings.API_PORT}/api/session"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SESSIONS_DIR = PROJECT_ROOT / "data" / "sessions"

SUGGESTIONS = [
    ("📈", "Quel est le chiffre d'affaires total 2024 ?", "sug_ca2024"),
    ("🏆", "Quels sont les top 10 clients ?",             "sug_top10"),
    ("📦", "Stock par catégorie",                         "sug_stock"),
    ("🏭", "Top 5 fournisseurs",                          "sug_vendors"),
    ("🗓️", "Quel est le CA par mois ?",                  "sug_camois"),
    ("💰", "Total des achats 2024",                       "sug_achats"),
]

# ─── Session state init ────────────────────────────────────────────────────────
for key, default in [
    ("logged_in",               False),
    ("login_user",              ""),
    ("session_id",              None),
    ("messages",                []),
    ("session_name",            None),
    ("selected_session_id",     None),
    ("rename_target_session_id",None),
    ("session_rename_text",     ""),
    ("sql_expanded",            {}),
    ("user_suggestion",         None),
    ("pending_prompt",          None),
]:
    if key not in st.session_state:
        st.session_state[key] = default

# ─── Login gate ───────────────────────────────────────────────────────────────
if not st.session_state.logged_in:
    _render_login_page()
    st.stop()

# ─── Helpers ──────────────────────────────────────────────────────────────────
def _session_display_name(session_id, session_name=None, interactions=None):
    """Use first question as name if no custom name set."""
    name = (session_name or "").strip()
    # If name is generic (auto-generated), try first question
    generic = name.lower().startswith("session ") or not name
    if generic and interactions:
        first_q = interactions[0].get("question", "").strip() if interactions else ""
        if first_q:
            return first_q[:32] + ("…" if len(first_q) > 32 else "")
    if generic and not name:
        return f"Session {session_id[:8]}"
    return name

def _session_file_path(session_id):
    return SESSIONS_DIR / f"{session_id}.json"

def _read_session_record(session_id):
    session_file = _session_file_path(session_id)
    if not session_file.exists():
        return {}
    try:
        with open(session_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        interactions = data.get("interactions", []) if isinstance(data, dict) else []
        session_name = data.get("session_name") if isinstance(data, dict) else None
        if not session_name or not str(session_name).strip():
            session_name = f"Session {session_id[:8]}"
        return {
            "session_id":        session_id,
            "session_name":      session_name,
            "created_at":        data.get("created_at") if isinstance(data, dict) else None,
            "updated_at":        data.get("updated_at") if isinstance(data, dict) else None,
            "interaction_count": data.get("interaction_count", len(interactions)) if isinstance(data, dict) else len(interactions),
            "interactions":      interactions,
        }
    except Exception:
        return {}

def _message_pairs_from_history(history_items):
    messages = []
    for item in history_items:
        ts       = item.get("timestamp", "")
        question = item.get("question", "")
        response = item.get("response", "")
        sql_q    = item.get("sql") or item.get("sql_generated", "")
        messages.append({"role": "user",      "content": question, "timestamp": ts})
        messages.append({"role": "assistant", "content": response, "timestamp": ts, "sql": sql_q})
    return messages

def fetch_sessions_catalog():
    try:
        sessions = []
        if SESSIONS_DIR.exists():
            for sf in SESSIONS_DIR.glob("*.json"):
                rec = _read_session_record(sf.stem)
                if rec:
                    sessions.append(rec)
        sessions.sort(key=lambda x: x.get("updated_at") or x.get("created_at") or "", reverse=True)
        return sessions
    except Exception:
        return []

def load_session_history(session_id):
    try:
        data = _read_session_record(session_id)
        if not data:
            return False, "Session introuvable ou fichier invalide."
        interactions = data.get("interactions", [])
        st.session_state.session_id               = session_id
        st.session_state.selected_session_id      = session_id
        st.session_state.session_name             = data.get("session_name") or _session_display_name(session_id)
        st.session_state.rename_target_session_id = None  # force sidebar to re-sync rename text on next rerun
        st.session_state.messages                 = _message_pairs_from_history(interactions)
        return True, None
    except Exception as e:
        return False, str(e)

def rename_current_session(session_id, new_name):
    try:
        rec = _read_session_record(session_id)
        if not rec:
            return False
        rec["session_name"] = new_name.strip()
        rec["updated_at"]   = datetime.now().isoformat()
        with open(_session_file_path(session_id), "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=2, default=str, ensure_ascii=False)
        st.session_state.session_name         = new_name.strip()
        st.session_state.session_rename_text  = new_name.strip()
        return True
    except Exception:
        return False

def _create_new_session_state():
    resp = requests.post(SESSION_URL, timeout=5)
    if not resp.ok:
        return False
    sid = resp.json()["session_id"]
    st.session_state.session_id              = sid
    st.session_state.selected_session_id     = sid
    st.session_state.session_name            = f"Session {sid[:8]}"
    st.session_state.session_rename_text     = st.session_state.session_name
    st.session_state.rename_target_session_id = sid
    st.session_state.messages                = []
    return True

def delete_current_session(session_id):
    try:
        if not delete_session_record(session_id):
            return False
        if st.session_state.session_id == session_id or st.session_state.selected_session_id == session_id:
            if not _create_new_session_state():
                for k in ["session_id","selected_session_id","session_name","session_rename_text","rename_target_session_id"]:
                    st.session_state[k] = None if k != "session_rename_text" else ""
                st.session_state.messages = []
        elif st.session_state.rename_target_session_id == session_id:
            st.session_state.rename_target_session_id = st.session_state.session_id
        return True
    except Exception:
        return False

def queue_chat_prompt():
    val = st.session_state.get("chat_input_text", "").strip()
    if val and val != st.session_state.get("pending_prompt"):
        st.session_state.pending_prompt = val
    st.session_state.chat_input_text = ""

_EUR_RATE = 656.0  # 1 EUR ≈ 656 FCFA (taux fixe franc CFA XOF)

def _fmt_fcfa(val: float) -> str:
    """Format a FCFA value with milliards/millions + EUR equivalent."""
    if val >= 1_000_000_000:
        b   = val / 1_000_000_000
        eur = val / _EUR_RATE / 1_000_000
        return f"**{b:,.2f} milliard{'s' if b >= 2 else ''} FCFA** *(≈ {eur:,.0f} M€)*"
    elif val >= 1_000_000:
        m   = val / 1_000_000
        eur = val / _EUR_RATE / 1_000
        return f"**{m:,.1f} millions FCFA** *(≈ {eur:,.0f} K€)*"
    elif val > 0:
        return f"**{val:,.0f} FCFA**"
    return f"**{val:,.0f}**"

def _smart_single_row(row: dict) -> str:
    """Turn a single SQL result row into clear, intelligent French sentences."""
    year_val     = None
    money_items  = []   # (col_clean, val)
    count_items  = []   # (col, int_val)
    other_items  = []   # (col, val)

    for col, val in row.items():
        cl = col.lower()
        is_year = (
            any(t in cl for t in ['ann', 'year', 'annee'])
            or (isinstance(val, (int, float)) and 1990 <= float(val) <= 2030)
        )
        if is_year and year_val is None:
            year_val = int(val)
            continue

        if isinstance(val, (int, float)) and val is not None:
            is_money = (
                'fcfa' in cl
                or any(t in cl for t in ['chiffre', 'montant', 'ca'])
                or (
                    any(t in cl for t in ['vente', 'achat', 'encaissement', 'paiement', 'sales', 'purchase', 'amount'])
                    and 'quantite' not in cl and 'quantity' not in cl
                )
            )
            is_count = cl.startswith('nb') or any(t in cl for t in ['count', 'nombre', 'nb_', 'nb '])

            if is_money and val >= 1000:
                col_clean = re.sub(r'\bFCFA\b', '', col, flags=re.IGNORECASE).strip()
                col_clean = re.sub(r'\s+', ' ', col_clean).strip(' _-')
                money_items.append((col_clean, val))
            elif is_count:
                count_items.append((col, int(val)))
            else:
                other_items.append((col, val))
        elif val is not None:
            other_items.append((col, val))

    period = f"pour l'année **{year_val}**" if year_val else ""
    lines  = []

    for col_clean, val in money_items:
        amount_str = _fmt_fcfa(val)
        if period:
            lines.append(f"Le **{col_clean}** {period} s'élève à {amount_str}.")
        else:
            lines.append(f"**{col_clean}** : {amount_str}.")

    for col, cnt in count_items:
        col_disp = re.sub(r'\b(Nb|Nombre|Count)\b', '', col, flags=re.IGNORECASE).strip(' _-')
        lines.append(f"Nombre de **{col_disp}** : **{cnt:,}**.")

    for col, val in other_items:
        if isinstance(val, (int, float)):
            lines.append(f"**{col}** : **{val:,.0f}**.")
        else:
            lines.append(f"**{col}** : **{val}**.")

    # Add FCFA note if monetary values are present
    if money_items and any(v >= 1_000_000 for _, v in money_items):
        lines.append("*(FCFA = Franc CFA — monnaie commune de l'Afrique de l'Ouest, 1 € ≈ 656 FCFA)*")

    return "\n\n".join(lines) if lines else ""


def _resp_badge(data_type: str) -> str:
    mapping = {
        "bi_result":     ("bi",     "📊 KPI Direct"),
        "sql_result":    ("sql",    "🗄️ SQL Datawarehouse"),
        "pinecone_result":("pine",  "🔍 Recherche RAG"),
        "schema_result": ("schema", "📋 Schéma"),
        "no_data":       ("schema", "⚠️ Hors périmètre"),
    }
    cls, label = mapping.get(data_type, ("pine", data_type))
    return f'<span class="resp-badge {cls}">{label}</span>'

def _render_response(message: dict, idx: int = 0):
    data      = message.get("data", {}) or {}
    data_type = data.get("type", "pinecone_result") if isinstance(data, dict) else "pinecone_result"
    content   = message.get("content", "")
    ts        = message.get("timestamp", "")

    with st.container(key=f"resp_{idx}"):
        # ── Card header: badge + timestamp ──
        st.markdown(f"""
        <div class="resp-header">
            {_resp_badge(data_type)}
            <span class="resp-ts">🕐 {ts}</span>
        </div>
        """, unsafe_allow_html=True)

        # ── Content ──
        if data_type == "bi_result":
            kpi_result     = data.get("kpi_result", content)
            dashboard_link = data.get("dashboard_link", "")
            st.markdown(kpi_result)
            if dashboard_link:
                st.link_button("📊 Ouvrir Power BI Dashboard", dashboard_link, key=f"pbi_{idx}")

        elif data_type == "sql_result":
            rows = data.get("rows", [])
            n    = len(rows) if isinstance(rows, list) else 0

            # Clean summary: skip markdown headers (#) and table lines (| -)
            summary = next(
                (ln.strip() for ln in content.splitlines()
                 if ln.strip()
                 and not ln.strip().startswith("#")
                 and not ln.strip().startswith("|")
                 and not ln.strip().startswith("-")),
                ""
            )

            if n == 0:
                # No data — just show the text answer
                st.markdown(summary or content)

            elif n == 1:
                # Single row → smart natural-language response
                try:
                    text = _smart_single_row(rows[0])
                    st.markdown(text if text else (summary or content))
                except Exception:
                    st.markdown(summary or content)

            else:
                # Multiple rows → summary + scrollable table
                if summary:
                    st.markdown(summary)
                try:
                    df = pd.DataFrame(rows)
                    for col in df.columns:
                        if df[col].dtype in ["float64", "int64"]:
                            col_l = col.lower()
                            is_year_col = (
                                any(t in col_l for t in ['ann', 'year', 'annee'])
                                or (df[col].between(1990, 2030).all())
                            )
                            if is_year_col:
                                df[col] = df[col].apply(lambda x: str(int(x)) if pd.notna(x) else "—")
                            else:
                                df[col] = df[col].apply(lambda x: f"{x:,.0f}" if pd.notna(x) else "—")
                    st.markdown(
                        f'<div class="df-label">📋 {n} ligne{"s" if n > 1 else ""}</div>',
                        unsafe_allow_html=True,
                    )
                    # Auto-height for small tables, scrollable for large ones
                    height = min(42 + 36 * n, 340) if n <= 7 else 340
                    st.dataframe(df, use_container_width=True, hide_index=True, height=height)
                except Exception:
                    st.markdown(content)

        else:
            st.markdown(content)


# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    # Brand
    sb_logo = Path(__file__).parent / "logo.png"
    sb_col1, sb_col2 = st.columns([1, 3])
    with sb_col1:
        if sb_logo.exists():
            st.image(str(sb_logo), use_container_width=True)
    with sb_col2:
        st.markdown("""
        <div style="padding:.2rem 0 .2rem .1rem;">
            <div class="brand-name">Décisia</div>
            <div class="brand-tag">Assistant BI Intelligent</div>
        </div>
        """, unsafe_allow_html=True)
    st.markdown('<div style="border-bottom:1px solid var(--navy-bord);margin:.6rem 0 1rem;"></div>', unsafe_allow_html=True)

    # New session
    st.button("＋  Nouvelle Analyse", use_container_width=True, key="new_chat",
              help="Créer une nouvelle conversation",
              on_click=lambda: _create_new_session_state() and st.rerun())

    # System status
    st.markdown('<span class="sb-section">Statut Système</span>', unsafe_allow_html=True)
    st.markdown(f"""
    <div class="sb-stat">
        <span class="sb-stat-label">Connexion DB</span>
        <span class="badge-green">● Actif</span>
    </div>
    <div class="sb-stat">
        <span class="sb-stat-label">LLM</span>
        <span class="badge-blue">Groq / Llama 3.3</span>
    </div>
    <div class="sb-stat">
        <span class="sb-stat-label">Vecteurs Pinecone</span>
        <span class="sb-stat-value">~2 768</span>
    </div>
    <div class="sb-stat">
        <span class="sb-stat-label">Tables DW</span>
        <span class="sb-stat-value">12 tables</span>
    </div>
    <div class="sb-stat">
        <span class="sb-stat-label">Messages</span>
        <span class="sb-stat-value">{len(st.session_state.messages)}</span>
    </div>
    """, unsafe_allow_html=True)

    # Active session
    if st.session_state.session_id:
        st.markdown('<span class="sb-section">Session Active</span>', unsafe_allow_html=True)
        current_name = st.session_state.session_name or _session_display_name(st.session_state.session_id)
        if st.session_state.rename_target_session_id != st.session_state.session_id:
            st.session_state.rename_target_session_id = st.session_state.session_id
            st.session_state.session_rename_text      = current_name
        rename_value = st.text_input(
            "Renommer", key="session_rename_text",
            placeholder="Nom de la session", label_visibility="collapsed",
        )
        rc, dc = st.columns(2)
        with rc:
            if st.button("Renommer", key="rename_session_btn", use_container_width=True):
                if rename_value.strip():
                    rename_current_session(st.session_state.session_id, rename_value.strip())
                    st.rerun()
        with dc:
            if st.button("🗑️ Suppr.", key="delete_active_session_btn", use_container_width=True):
                if delete_current_session(st.session_state.session_id):
                    st.rerun()

    # Session history
    st.markdown('<span class="sb-section">Historique des Analyses</span>', unsafe_allow_html=True)
    catalog = fetch_sessions_catalog()
    if catalog:
        visible = [
            s for s in catalog
            if s.get("session_id") != st.session_state.session_id
            and s.get("interaction_count", 0) > 0
        ][:10]
        for item in visible:
            sid          = item.get("session_id")
            interactions = item.get("interactions", [])
            name         = _session_display_name(sid, item.get("session_name"), interactions)
            count        = item.get("interaction_count", 0)
            second_q     = interactions[1].get("question", "") if len(interactions) > 1 else ""
            subtitle     = (second_q[:34] + "…") if second_q and len(second_q) > 34 else second_q
            disp_name    = (name[:26] + "…") if len(name) > 26 else name

            # Card top (name + badge)
            st.markdown(f"""
            <div class="sess-card-top">
                <div class="sess-card-body">
                    <div class="sess-card-name">💬 {disp_name}</div>
                    {f'<div class="sess-card-meta">{subtitle}</div>' if subtitle else '<div class="sess-card-meta">—</div>'}
                </div>
                <span class="sess-count">{count} msg</span>
            </div>
            """, unsafe_allow_html=True)

            # Buttons fused to card bottom
            l, r = st.columns([5, 1])
            with l:
                if st.button("Ouvrir", key=f"session_load_{sid}", use_container_width=True):
                    ok, err = load_session_history(sid)
                    if ok:
                        st.toast("Session chargée !", icon="✅")
                        st.rerun()
                    else:
                        st.error(f"Erreur : {err}")
            with r:
                if st.button("✕", key=f"session_delete_{sid}", use_container_width=True):
                    if delete_current_session(sid):
                        st.rerun()

            # Card bottom border separator
            st.markdown('<div class="sess-separator"></div>', unsafe_allow_html=True)
    else:
        st.markdown('<div style="font-size:.78rem;color:#475569;padding:.4rem 0 .2rem;">Aucune session sauvegardée.</div>', unsafe_allow_html=True)

    # Capabilities
    st.markdown('<span class="sb-section">Fonctionnalités</span>', unsafe_allow_html=True)
    for icon, label in [
        ("🗄️", "SQL Server DW — 12 tables"),
        ("🔍", "RAG Pinecone — 2 768 vecteurs"),
        ("📊", "Lien Power BI direct"),
        ("🧠", "Mémoire conversationnelle"),
        ("⚡", "Cache LRU 7 min"),
    ]:
        st.markdown(f"""
        <div class="sb-item">
            <span class="sb-item-icon">{icon}</span>
            <span style="font-size:.8rem;color:#94a3b8!important;">{label}</span>
        </div>
        """, unsafe_allow_html=True)

    # Actions
    st.markdown('<span class="sb-section">Actions</span>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("🗑️ Effacer", use_container_width=True, key="clear_chat"):
            st.session_state.messages = []
            st.rerun()
    with c2:
        if st.button("🔄 Refresh", use_container_width=True, key="refresh_sessions"):
            st.rerun()

    # Logged-in user + logout
    user = st.session_state.get("login_user", "")
    st.markdown(f"""
    <div class="sb-stat" style="margin-top:.6rem;">
        <span class="sb-stat-label">👤 {user}</span>
        <span class="badge-green">● Connecté</span>
    </div>
    """, unsafe_allow_html=True)
    if st.button("🚪 Déconnexion", use_container_width=True, key="logout_btn"):
        st.session_state.logged_in = False
        st.session_state.login_user = ""
        st.rerun()


# ─── Main area ────────────────────────────────────────────────────────────────
# Page header with logo
now_str = datetime.now().strftime("%d %b %Y · %H:%M")
_logo_src = _logo_b64()
_icon_html = (
    f'<img src="{_logo_src}" style="width:48px;height:48px;object-fit:contain;border-radius:12px;box-shadow:0 4px 16px rgba(21,88,214,.2);">'
    if _logo_src else
    '<div class="page-header-icon">📊</div>'
)
st.markdown(f"""
<div class="page-header">
    {_icon_html}
    <div>
        <div class="page-title">Décisia</div>
        <div class="page-subtitle">Assistant BI Intelligent — Interrogez vos données en langage naturel &nbsp;·&nbsp; {now_str}</div>
    </div>
</div>
""", unsafe_allow_html=True)

# KPI tiles
st.markdown("""
<div class="kpi-bar">
    <div class="kpi-tile">
        <div class="kpi-tile-icon">🗄️</div>
        <div class="kpi-tile-label">Entrepôt de données</div>
        <div class="kpi-tile-value">12 Tables DW</div>
        <div class="kpi-tile-sub">SQL Server — DW_DEMARRAGE</div>
    </div>
    <div class="kpi-tile">
        <div class="kpi-tile-icon">💰</div>
        <div class="kpi-tile-label">CA réel 2024</div>
        <div class="kpi-tile-value">69,1 Mrd FCFA</div>
        <div class="kpi-tile-sub">Source : Fact_Sales</div>
    </div>
    <div class="kpi-tile">
        <div class="kpi-tile-icon">🔍</div>
        <div class="kpi-tile-label">Vecteurs indexés</div>
        <div class="kpi-tile-value">~2 768</div>
        <div class="kpi-tile-sub">Pinecone — decisia-vectors</div>
    </div>
    <div class="kpi-tile">
        <div class="kpi-tile-icon">🤖</div>
        <div class="kpi-tile-label">Modèle LLM</div>
        <div class="kpi-tile-value">Llama 3.3 70B</div>
        <div class="kpi-tile-sub">Groq Cloud API</div>
    </div>
</div>
""", unsafe_allow_html=True)

# ─── Hero or Chat ─────────────────────────────────────────────────────────────
logo_path = Path(__file__).parent / "logo.png"

if len(st.session_state.messages) == 0:
    # ── Hero section (Streamlit container, no broken HTML wrapper) ──
    with st.container(key="hero_section"):
        col_l, col_c, col_r = st.columns([1.5, 1, 1.5])
        with col_c:
            if logo_path.exists():
                st.image(str(logo_path), use_container_width=True)
        st.markdown("""
        <div style="text-align:center; padding:.05rem 0 .25rem;">
            <div class="hero-divider"></div>
            <div class="hero-tagline-main">Décision. Intelligence. Action.</div>
            <div class="hero-tagline-sub">
                Posez votre question en <strong>français ou en anglais</strong><br>
                sur vos données métier — réponse en temps réel depuis votre DW.
            </div>
            <div class="hero-pills">
                <span class="hero-pill">🗄️ SQL Datawarehouse</span>
                <span class="hero-pill teal">🔍 RAG Pinecone</span>
                <span class="hero-pill green">📊 Power BI</span>
                <span class="hero-pill amber">🤖 Llama 3.3 70B</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ── Suggestion chips ──
    st.markdown('<div class="sug-header">Exemples de questions</div>', unsafe_allow_html=True)
    rows = [SUGGESTIONS[:3], SUGGESTIONS[3:]]
    for row in rows:
        cols = st.columns(3)
        for col, (icon, text, key) in zip(cols, row):
            with col:
                st.markdown('<div class="suggestion-card-wrap">', unsafe_allow_html=True)
                if st.button(f"{icon}  {text}", use_container_width=True, key=key):
                    st.session_state.user_suggestion = text
                    st.rerun()
                st.markdown('</div>', unsafe_allow_html=True)

else:
    # ── Chat messages (Streamlit container with key, styled via CSS) ──
    with st.container(key="chat_messages"):
        asst_idx = 0
        for msg in st.session_state.messages:
            if msg["role"] == "user":
                ts = msg.get("timestamp", "")
                st.markdown(f"""
                <div class="user-row">
                    <div class="user-bubble">
                        {msg["content"]}
                        <div class="user-ts">🕐 {ts}</div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                _render_response(msg, asst_idx)
                asst_idx += 1

# ─── Input form ───────────────────────────────────────────────────────────────
with st.form("chat_input_form", clear_on_submit=False):
    input_col, send_col = st.columns([12, 1])
    with input_col:
        st.text_input(
            "Question", value="",
            placeholder="Posez votre question sur les données...",
            key="chat_input_text", label_visibility="collapsed",
        )
    with send_col:
        st.form_submit_button("➤", on_click=queue_chat_prompt)

# ─── Process prompt ───────────────────────────────────────────────────────────
if st.session_state.pending_prompt:
    actual_prompt = st.session_state.pending_prompt
    st.session_state.pending_prompt = None
elif st.session_state.user_suggestion:
    actual_prompt = st.session_state.user_suggestion
    st.session_state.user_suggestion = None
else:
    actual_prompt = None

if actual_prompt:
    if not st.session_state.session_id:
        try:
            resp = requests.post(SESSION_URL, timeout=5)
            if resp.ok:
                st.session_state.session_id = resp.json()["session_id"]
        except Exception as e:
            st.error(f"Impossible de créer une session : {e}")
            st.stop()

    ts = datetime.now().strftime("%H:%M:%S")
    st.session_state.messages.append({
        "role": "user", "content": actual_prompt, "timestamp": ts
    })

    with st.spinner("⏳ Analyse en cours..."):
        try:
            response = requests.post(
                API_URL,
                json={"question": actual_prompt, "session_id": st.session_state.session_id},
                timeout=60,
            )
            if response.status_code == 200:
                data = response.json()
                if data.get("session_id"):
                    st.session_state.session_id = data["session_id"]
                st.session_state.messages.append({
                    "role":      "assistant",
                    "content":   data.get("insight", "Pas de réponse"),
                    "sql":       data.get("sql_query"),
                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                    "data":      data.get("data", {}),
                })
            else:
                detail = response.json().get("detail", "Erreur serveur")
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": f"❌ Erreur {response.status_code} : {detail}",
                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                })
        except requests.exceptions.Timeout:
            st.session_state.messages.append({
                "role": "assistant",
                "content": "❌ Timeout : la requête a pris trop de temps. Réessayez.",
                "timestamp": datetime.now().strftime("%H:%M:%S"),
            })
        except Exception as e:
            st.session_state.messages.append({
                "role": "assistant",
                "content": f"❌ Erreur : {e}",
                "timestamp": datetime.now().strftime("%H:%M:%S"),
            })

    st.rerun()
