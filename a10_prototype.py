# a10_prototype.py
# EDI Validator — Prototype
# Usage : streamlit run a10_prototype.py

import re
import html
import json as _json
import time
import os
import tempfile
import streamlit as st
from pathlib import Path
from pipeline.validator import validate_document, validate_invoice
from profiles.detector import detect_document
from profiles.models import DocumentType, ProfileStatus, SyntaxType
from profiles.registry import get_profile
from profiles.resolution_context import ValidationTargetContext

# ------------------------------------------------------------------ #
#  Session state
# ------------------------------------------------------------------ #
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0
if "rapport" not in st.session_state:
    st.session_state.rapport = None

# ------------------------------------------------------------------ #
#  Configuration page
# ------------------------------------------------------------------ #
st.set_page_config(
    page_title="EDI Validator — Prototype",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ------------------------------------------------------------------ #
#  CSS
# ------------------------------------------------------------------ #
st.markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

/* ====== BASE ====== */
html, body,
[data-testid="stAppViewContainer"],
[class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont,
                 'Segoe UI', sans-serif !important;
}

[data-testid="stAppViewContainer"] {
    background: linear-gradient(
        160deg,
        #E8EFF8 0%, #EEF2F9 30%,
        #F0F4FA 65%, #E9EFF7 100%
    );
    min-height: 100vh;
}
[data-testid="stHeader"]  { background: transparent !important; }
[data-testid="stToolbar"] { display: none !important; }

[data-testid="stMainBlockContainer"] {
    max-width: 100% !important;
    padding: 1.8rem 3rem 3rem 3rem !important;
}
@media (min-width: 1600px) {
    [data-testid="stMainBlockContainer"] {
        max-width: 1600px !important;
        margin: 0 auto !important;
        padding: 1.8rem 3.5rem 3rem 3.5rem !important;
    }
}

.stMarkdown p,
.stMarkdown li {
    font-size: 14px !important;
    line-height: 1.72 !important;
    color: #1E293B !important;
}
/* Spans hors viewer JSON uniquement — exclut les classes de
   coloration syntaxique .jk/.jstr/.jnum/.jbool/.jnull/.jp
   que Streamlit écrasait avec color:#1E293B !important       */
.stMarkdown span:not(.jk):not(.jstr):not(.jnum):not(.jbool):not(.jnull):not(.jp) {
    font-size: 14px !important;
    line-height: 1.72 !important;
    color: #1E293B !important;
}

/* ====== HEADER ====== */
.app-header {
    background: linear-gradient(
        135deg,
        #08213A 0%, #0D2F4A 30%,
        #123B6E 72%, #1749A0 100%
    );
    padding: 36px 48px 32px 48px;
    border-radius: 14px;
    margin-bottom: 32px;
    box-shadow:
        0 2px 4px  rgba(8,33,58,.14),
        0 8px 24px rgba(8,33,58,.22),
        0 22px 52px rgba(8,33,58,.16),
        inset 0 1px 0 rgba(255,255,255,.08);
    border: 1px solid rgba(255,255,255,.07);
    position: relative;
    overflow: hidden;
}
.app-header::after {
    content: '';
    position: absolute;
    top: -50%; right: -8%;
    width: 360px; height: 360px;
    background: radial-gradient(
        circle, rgba(99,152,255,.11) 0%, transparent 65%
    );
    pointer-events: none;
}
.app-header h1 {
    color: #FFFFFF;
    font-size: 30px;
    font-weight: 800;
    margin: 0 0 8px 0;
    letter-spacing: -.6px;
    line-height: 1.15;
    position: relative;
}
.app-header p {
    color: #93C5FD;
    font-size: 13px;
    margin: 0 0 16px 0;
    line-height: 1.72;
    font-weight: 400;
    opacity: .88;
    position: relative;
}
.pipeline-pill {
    display: inline-block;
    background: rgba(255,255,255,.09);
    border: 1px solid rgba(255,255,255,.14);
    border-radius: 24px;
    padding: 6px 18px;
    font-size: 11px;
    color: #BAD7FF;
    font-weight: 500;
    letter-spacing: .35px;
    position: relative;
}

/* ====== SECTION BLOCK ====== */
.section-block {
    background: rgba(255,255,255,.60);
    border: 1px solid rgba(210,222,236,.75);
    border-radius: 13px;
    padding: 24px 28px;
    margin-bottom: 20px;
    box-shadow:
        0 1px 3px rgba(0,0,0,.04),
        0 4px 12px rgba(0,0,0,.05);
}

/* ====== UPLOAD ZONE ====== */
[data-testid="stFileUploader"] {
    background: #FFFFFF !important;
    border: 2px dashed #C2D4E8 !important;
    border-radius: 12px !important;
    padding: 14px 22px !important;
    transition:
        border-color 0.22s ease,
        background   0.22s ease,
        box-shadow   0.22s ease !important;
    box-shadow: 0 1px 4px rgba(0,0,0,.06) !important;
}
[data-testid="stFileUploader"]:hover {
    border-color: #1D4ED8 !important;
    background: #F4F8FF !important;
    box-shadow: 0 3px 14px rgba(29,78,216,.11) !important;
}
[data-testid="stFileUploader"] label {
    font-size: 14px !important;
    font-weight: 500 !important;
    color: #334155 !important;
}

/* ====== SECTION LABEL ====== */
.section-label {
    font-size: 11px;
    font-weight: 700;
    color: #5E7A94;
    text-transform: uppercase;
    letter-spacing: 1.3px;
    margin-bottom: 14px;
}

/* ====== STATUS BANNER ====== */
.status-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-radius: 12px;
    padding: 20px 28px;
    margin-bottom: 6px;
    gap: 16px;
}
.status-banner.ok {
    background: linear-gradient(135deg, #F0FDF4 0%, #DCFCE7 100%);
    border: 1.5px solid #86EFAC;
    box-shadow: 0 2px 12px rgba(22,163,74,.10);
}
.status-banner.ko {
    background: linear-gradient(135deg, #FFF1F2 0%, #FFE4E6 100%);
    border: 1.5px solid #FCA5A5;
    box-shadow: 0 2px 12px rgba(220,38,38,.10);
}
.status-left {
    display: flex;
    align-items: center;
    gap: 14px;
}
.status-dot {
    width: 13px; height: 13px;
    border-radius: 50%;
    flex-shrink: 0;
}
.status-banner.ok .status-dot {
    background: #16A34A;
    box-shadow: 0 0 0 4px rgba(22,163,74,.18);
}
.status-banner.ko .status-dot {
    background: #DC2626;
    box-shadow: 0 0 0 4px rgba(220,38,38,.18);
}
.status-label {
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1.1px;
    opacity: .6;
    margin-bottom: 3px;
}
.status-banner.ok .status-label { color: #166534; }
.status-banner.ko .status-label { color: #9F1239; }
.status-value {
    font-size: 18px;
    font-weight: 800;
    letter-spacing: -.4px;
    line-height: 1.1;
}
.status-banner.ok .status-value { color: #166534; }
.status-banner.ko .status-value { color: #DC2626; }
.status-center {
    font-size: 14px;
    font-weight: 500;
    opacity: .72;
    text-align: center;
    flex: 1;
    line-height: 1.5;
}
.status-banner.ok .status-center { color: #166534; }
.status-banner.ko .status-center { color: #9F1239; }
.status-right {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 4px;
}
.status-code {
    font-size: 14px;
    font-weight: 800;
    opacity: .88;
    letter-spacing: -.2px;
}
.status-banner.ok .status-code { color: #166534; }
.status-banner.ko .status-code { color: #9F1239; }
.status-errors {
    font-size: 12px;
    font-weight: 500;
    opacity: .62;
}
.status-banner.ok .status-errors { color: #166534; }
.status-banner.ko .status-errors { color: #9F1239; }

/* ====== KPI CARDS ====== */
.kpi-row {
    display: flex;
    gap: 16px;
    margin: 22px 0 32px 0;
}
.kpi {
    flex: 1;
    background: #FFFFFF;
    border: 1px solid #D8E4EF;
    border-radius: 13px;
    padding: 22px 18px 20px 18px;
    text-align: center;
    box-shadow:
        0 1px 3px rgba(0,0,0,.04),
        0 4px 12px rgba(0,0,0,.07);
    transition: all 0.22s ease;
    position: relative;
    overflow: hidden;
}
.kpi::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3px;
    background: linear-gradient(90deg, #1D4ED8, #3B82F6);
    border-radius: 13px 13px 0 0;
}
.kpi.red::before    { background: linear-gradient(90deg,#DC2626,#EF4444); }
.kpi.green::before  { background: linear-gradient(90deg,#16A34A,#22C55E); }
.kpi.indigo::before { background: linear-gradient(90deg,#4F46E5,#818CF8); }
.kpi.cyan::before   { background: linear-gradient(90deg,#0891B2,#22D3EE); }
.kpi::after {
    content: '';
    position: absolute;
    bottom: 0; left: 0; right: 0;
    height: 36px;
    background: linear-gradient(to top,rgba(245,249,255,.5),transparent);
    pointer-events: none;
}
.kpi:hover {
    box-shadow:
        0 4px 10px rgba(0,0,0,.08),
        0 14px 30px rgba(29,78,216,.12);
    transform: translateY(-3px);
    border-color: #B8CDE4;
}
.kpi-icon {
    margin-bottom: 8px;
    opacity: .38;
    display: block;
    line-height: 1;
}
.kpi-label {
    font-size: 10px;
    color: #5E7A94;
    text-transform: uppercase;
    letter-spacing: 1.2px;
    margin-bottom: 8px;
    font-weight: 700;
}
.kpi-val {
    font-size: 19px;
    font-weight: 800;
    color: #0C1A2E;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    letter-spacing: -.4px;
}

/* ====== TITRES COLONNES ====== */
.col-title {
    font-size: 11px;
    font-weight: 700;
    color: #5E7A94;
    text-transform: uppercase;
    letter-spacing: 1.3px;
    padding-bottom: 12px;
    border-bottom: 2px solid #DDE8F0;
    margin-bottom: 22px;
}

/* ====== BADGES ====== */
.badge {
    display: inline-block;
    padding: 3px 11px;
    border-radius: 5px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: .65px;
    text-transform: uppercase;
    margin-right: 10px;
    vertical-align: middle;
}
.badge-xsd    { background:#FEE2E2; color:#7F1D1D; border:1px solid #FECACA; }
.badge-metier { background:#FFF3E0; color:#9A3412; border:1px solid #FED7AA; }
.badge-ia     { background:#F3E8FF; color:#581C87; border:1px solid #E9D5FF; }
.badge-input  { background:#F1F5F9; color:#475569; border:1px solid #E2E8F0; }

/* ====== ERROR CARD ====== */
.err-card {
    background: #FFFFFF;
    border: 1px solid #D8E4EF;
    border-left: none;
    border-radius: 11px 11px 0 0;
    padding: 20px 24px 16px 24px;
    box-shadow:
        -5px 0 18px rgba(234,88,12,.10),
        0 2px 4px rgba(0,0,0,.04),
        0 6px 18px rgba(0,0,0,.07);
    transition: all 0.20s ease;
    word-break: break-word;
    white-space: normal;
    overflow-wrap: anywhere;
    position: relative;
}
.err-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; bottom: 0;
    width: 5px;
    background: linear-gradient(180deg, #F97316, #EA580C);
    border-radius: 11px 0 0 0;
}
.err-card.xsd {
    box-shadow:
        -5px 0 18px rgba(220,38,38,.11),
        0 2px 4px rgba(0,0,0,.04),
        0 6px 18px rgba(0,0,0,.07);
}
.err-card.xsd::before {
    background: linear-gradient(180deg, #EF4444, #DC2626);
}
.err-card.ia {
    box-shadow:
        -5px 0 18px rgba(168,85,247,.11),
        0 2px 4px rgba(0,0,0,.04),
        0 6px 18px rgba(0,0,0,.07);
}
.err-card.ia::before {
    background: linear-gradient(180deg, #C084FC, #A855F7);
}
.err-card.input::before {
    background: linear-gradient(180deg, #94A3B8, #64748B);
}
.err-card:hover {
    transform: translateY(-2px);
    box-shadow:
        -6px 0 24px rgba(234,88,12,.17),
        0 4px 10px rgba(0,0,0,.08),
        0 16px 32px rgba(0,0,0,.10);
}
.err-card.xsd:hover {
    box-shadow:
        -6px 0 24px rgba(220,38,38,.18),
        0 4px 10px rgba(0,0,0,.08),
        0 16px 32px rgba(0,0,0,.10);
}
.err-card.ia:hover {
    box-shadow:
        -6px 0 24px rgba(168,85,247,.18),
        0 4px 10px rgba(0,0,0,.08),
        0 16px 32px rgba(0,0,0,.10);
}
.err-counter {
    font-size: 10px;
    color: #7A93AE;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: .9px;
    margin-bottom: 8px;
}
.err-title {
    font-size: 16px;
    font-weight: 800;
    color: #0C1A2E;
    margin-bottom: 14px;
    word-break: break-word;
    letter-spacing: -.3px;
    line-height: 1.3;
}

/* ====== CHIPS ====== */
.field-grid {
    display: flex;
    gap: 10px;
    margin-bottom: 14px;
    flex-wrap: wrap;
}
.field-chip {
    background: #F2F7FC;
    border: 1px solid #D8E4EF;
    border-radius: 6px;
    padding: 5px 13px;
    font-size: 12px;
    color: #374151;
    font-weight: 500;
    word-break: break-word;
}
.field-chip b { color: #0C1A2E; font-weight: 700; }

/* ====== VALEURS ====== */
.val-row {
    display: flex;
    gap: 20px;
    margin-bottom: 12px;
    flex-wrap: wrap;
}
.val-item {
    font-size: 13px;
    color: #374151;
    word-break: break-word;
    font-weight: 500;
}
.val-item code {
    background: #FEF2F2;
    border: 1px solid #FECACA;
    border-radius: 4px;
    padding: 2px 9px;
    color: #DC2626;
    font-family: 'JetBrains Mono','Fira Code','Courier New',monospace;
    font-size: 12px;
    font-weight: 700;
}

/* ====== SECTION DESC ====== */
.section-desc {
    background: #FAFBFD;
    border: 1px solid #D8E4EF;
    border-left: none;
    border-top: 1px solid #EDF2F8;
    padding: 14px 24px 16px 28px;
    word-break: break-word;
    white-space: normal;
    overflow-wrap: anywhere;
    position: relative;
}
.section-desc::before {
    content: '';
    position: absolute;
    top: 0; left: 0; bottom: 0;
    width: 5px;
    background: #EA580C;
    opacity: .22;
}
.section-desc.xsd::before   { background: #DC2626; }
.section-desc.ia::before    { background: #A855F7; }
.section-desc.input::before { background: #64748B; }

.desc-label {
    font-size: 11px;
    font-weight: 700;
    color: #4A6A84;
    text-transform: uppercase;
    letter-spacing: .7px;
    margin-bottom: 7px;
}
.desc-block {
    font-size: 14px;
    color: #2D3E50;
    line-height: 1.72;
    word-break: break-word;
    white-space: normal;
    overflow-wrap: anywhere;
    font-weight: 400;
}

/* ====== ACTION CORRECTIVE ====== */
.section-action {
    background: linear-gradient(135deg, #EFF6FF 0%, #ECF3FF 100%);
    border: 1px solid #BFDBFE;
    border-left: none;
    border-top: none;
    border-radius: 0 0 11px 11px;
    padding: 14px 24px 22px 28px;
    margin-bottom: 4px;
    word-break: break-word;
    white-space: normal;
    overflow-wrap: anywhere;
    position: relative;
    box-shadow: inset 0 1px 0 rgba(29,78,216,.04);
}
.section-action::before {
    content: '';
    position: absolute;
    top: 0; left: 0; bottom: 0;
    width: 5px;
    background: linear-gradient(180deg, #2563EB, #1D4ED8);
    border-radius: 0 0 0 11px;
}
.action-label {
    font-size: 11px;
    font-weight: 700;
    color: #1D4ED8;
    text-transform: uppercase;
    letter-spacing: .7px;
    margin-bottom: 7px;
}
.action-block {
    font-size: 14px;
    color: #1E40AF;
    line-height: 1.72;
    word-break: break-word;
    white-space: normal;
    overflow-wrap: anywhere;
    font-weight: 500;
}

/* ====== NO ERROR ====== */
.no-error {
    background: linear-gradient(135deg, #F0FDF4 0%, #DCFCE7 100%);
    border: 1.5px solid #86EFAC;
    border-radius: 11px;
    padding: 32px 24px;
    color: #166534;
    font-size: 15px;
    text-align: center;
    font-weight: 600;
    box-shadow: 0 2px 12px rgba(22,163,74,.08);
}

/* ====== JSON PANEL — developer console dark theme ====== */
.jv {
    background: #0A1929;
    border: 1.5px solid #16324F;
    border-radius: 13px;
    overflow: visible;       /* pas de coupure verticale du contenu  */
    display: flex;
    flex-direction: column;
    /* max-height retiré — le viewer s'étend avec le contenu          */
    box-shadow:
        0 4px 10px rgba(0,0,0,.28),
        0 20px 50px rgba(0,0,0,.38),
        inset 0 1px 0 rgba(255,255,255,.04);
}
.jv-hdr {
    background: #071420;
    border-bottom: 1px solid #122030;
    padding: 12px 20px;
    display: flex;
    align-items: center;
    gap: 7px;
    flex-shrink: 0;
}
.jdot { width:11px; height:11px; border-radius:50%; display:inline-block; }
.jdot-r { background:#FF5F57; }
.jdot-y { background:#FEBC2E; }
.jdot-g { background:#28C840; }
.jfname {
    font-size: 11px; color: #2E5070; font-weight: 600;
    letter-spacing: .5px; margin-left: 6px;
    font-family: 'JetBrains Mono', monospace;
}
.jv-tb {
    background: #0C1F33;
    border-bottom: 1px solid #122030;
    padding: 7px 20px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-shrink: 0;
}
.jtl {
    font-size: 10px; color: #1E3F5A;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 600; letter-spacing: .6px; text-transform: uppercase;
}
.jtr {
    font-size: 10px; color: #1A3650;
    font-family: 'JetBrains Mono', monospace;
}
.jsep {
    height: 3px; flex-shrink: 0;
    background: linear-gradient(
        90deg, #0A1929 0%, #1D4ED8 35%, #2563EB 65%, #0A1929 100%
    );
}
.jv-body {
    background: #07111F !important;
    flex: 1;
    overflow-y: visible !important;  /* plus de scroll interne vertical  */
    overflow-x: auto !important;
    padding: 20px 24px;
    max-height: none !important;     /* s'étend avec le contenu          */
    height: auto !important;
    opacity: 1 !important;
}
.jv-body::-webkit-scrollbar { width: 5px; height: 5px; }
.jv-body::-webkit-scrollbar-track { background: #071420; }
.jv-body::-webkit-scrollbar-thumb {
    background: #1E3F5A; border-radius: 3px;
}
.jv-body::-webkit-scrollbar-thumb:hover { background: #2563EB; }

/* =====================================================================
   JSON viewer — coloration syntaxique, contraste maximum
   Spécificité renforcée : .jv-body .jk > [class*="css"] span
   filter:none + text-shadow:none neutralisent tout override Streamlit
   ===================================================================== */
.jv-body pre,
.jv-body code {
    margin: 0 !important;
    font-family: 'JetBrains Mono','Fira Code','Courier New',monospace !important;
    font-size: 13px !important;
    line-height: 1.85 !important;
    color: #E5E7EB !important;
    white-space: pre-wrap !important;
    word-break: normal !important;
    overflow-x: auto !important;
    background: transparent !important;
    opacity: 1 !important;
    filter: none !important;
    text-shadow: none !important;
    max-height: none !important;
    height: auto !important;
}
.jv-body pre,
.jv-body code,
.jv-body span {
    opacity: 1 !important;
    filter: none !important;
    text-shadow: none !important;
}
/* Spécificité .jv-body .jXX — gagne contre [class*="css"] span  */
.jv-body .jk    { color: #38BDF8 !important; font-weight: 600 !important; opacity: 1 !important; }
.jv-body .jstr  { color: #FCD34D !important; opacity: 1 !important; }
.jv-body .jnum  { color: #6EE7B7 !important; font-weight: 500 !important; opacity: 1 !important; }
.jv-body .jbool { color: #F472B6 !important; font-weight: 600 !important; opacity: 1 !important; }
.jv-body .jnull { color: #C084FC !important; font-style: italic !important; opacity: 1 !important; }
.jv-body .jp    { color: #E5E7EB !important; opacity: 1 !important; }

/* ====== SAVE BLOCK ====== */
.save-block {
    background: #FFFFFF;
    border: 1px solid #D8E4EF;
    border-radius: 9px;
    padding: 14px 20px;
    font-family: 'JetBrains Mono','Fira Code','Courier New',monospace;
    font-size: 12px;
    color: #4A6A88;
    word-break: break-all;
    box-shadow: 0 1px 4px rgba(0,0,0,.05);
}
.save-caption {
    font-size: 12px;
    color: #7A93AE;
    margin-top: 8px;
}

/* ====== BOUTONS ====== */
div[data-testid="stButton"] > button[kind="primary"] {
    background: linear-gradient(
        135deg, #1D4ED8 0%, #2563EB 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 9px !important;
    font-size: 14px !important;
    font-weight: 700 !important;
    padding: 11px 24px !important;
    box-shadow:
        0 1px 3px rgba(29,78,216,.2),
        0 4px 14px rgba(29,78,216,.26) !important;
    transition: all 0.20s ease !important;
    letter-spacing: .2px !important;
    font-family: 'Inter', sans-serif !important;
}
div[data-testid="stButton"] > button[kind="primary"]:hover {
    background: linear-gradient(
        135deg, #1A44C4 0%, #1D4ED8 100%) !important;
    box-shadow:
        0 4px 8px  rgba(29,78,216,.26),
        0 10px 26px rgba(29,78,216,.32) !important;
    transform: translateY(-1px) !important;
}
div[data-testid="stButton"] > button[kind="secondary"] {
    background: #FFFFFF !important;
    color: #334155 !important;
    border: 1px solid #C2D0DE !important;
    border-radius: 9px !important;
    font-size: 14px !important;
    font-weight: 600 !important;
    padding: 11px 24px !important;
    transition: all 0.20s ease !important;
    font-family: 'Inter', sans-serif !important;
    box-shadow: 0 1px 3px rgba(0,0,0,.05) !important;
}
div[data-testid="stButton"] > button[kind="secondary"]:hover {
    background: #F6F9FC !important;
    border-color: #8EA5BC !important;
    color: #1E293B !important;
    box-shadow:
        0 2px 6px rgba(0,0,0,.08),
        0 1px 2px rgba(0,0,0,.04) !important;
}

/* ====== PROGRESS ====== */
.progress-msg {
    background: linear-gradient(135deg, #EFF6FF 0%, #ECF3FF 100%);
    border: 1px solid #BFDBFE;
    border-left: 4px solid #2563EB;
    border-radius: 9px;
    padding: 13px 20px;
    font-size: 14px;
    color: #1E40AF;
    margin-bottom: 10px;
    font-weight: 600;
    box-shadow: 0 2px 8px rgba(29,78,216,.07);
}

/* ====== DIVIDER ====== */
hr {
    margin: 26px 0 !important;
    border: none !important;
    border-top: 1px solid #D8E4EF !important;
    opacity: 1 !important;
}

/* ====== FOOTER ====== */
.app-footer {
    margin-top: 40px;
    padding-top: 18px;
    border-top: 1px solid #D8E4EF;
    text-align: center;
    font-size: 12px;
    color: #7A93AE;
    letter-spacing: .4px;
    font-weight: 500;
}

/* ====== EMPTY STATE ====== */
.empty-state {
    background: #FFFFFF;
    border: 2px dashed #C2D4E8;
    border-radius: 14px;
    padding: 56px 32px;
    text-align: center;
    color: #7A93AE;
    font-size: 14px;
    line-height: 2.6;
    box-shadow: 0 1px 5px rgba(0,0,0,.05);
    transition: border-color 0.22s ease, box-shadow 0.22s ease;
}
.empty-state:hover {
    border-color: #93C5FD;
    box-shadow: 0 4px 18px rgba(29,78,216,.07);
}
.empty-state strong {
    color: #4A6A88;
    font-weight: 700;
    font-size: 15px;
}
.empty-state code {
    background: #EEF4FB;
    border: 1px solid #D8E4EF;
    border-radius: 4px;
    padding: 2px 9px;
    color: #4A6A88;
    font-size: 12px;
    font-family: monospace;
}

/* ====== JSON REPORT VIEWER — light SaaS enterprise ===============
   .json-card         card englobante, border-left statut
   .json-card-header  header light terminal (dots + filename + dl)
   .json-card-toolbar badges pills + breathing space
   [data-testid="stCode"] viewer natif Streamlit connecté
   =============================================================== */

/* ── st.code() : typo + wrap ───────────────────────────────────── */
[data-testid="stCode"] pre,
[data-testid="stCode"] code {
    font-family: 'JetBrains Mono', 'Fira Code', 'Courier New',
                 monospace !important;
    font-size: 13.5px !important;
    line-height: 1.8 !important;
    white-space: pre-wrap !important;
    word-break: break-word !important;
    overflow-x: hidden !important;
}
[data-testid="stCode"] {
    border-radius: 0 0 14px 14px !important;
    border: 1px solid #E5E7EB !important;
    border-top: none !important;
    box-shadow: none !important;
    margin-top: 0 !important;
    background: #FCFCFD !important;
}

/* ── Card englobante ───────────────────────────────────────────── */
.json-card {
    background: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-left: 3px solid #E5E7EB;
    border-radius: 14px;
    overflow: hidden;
    box-shadow:
        0 1px 3px rgba(0,0,0,.04),
        0 6px 18px rgba(0,0,0,.06);
    margin-top: 4px;
}
.json-card.status-ko { border-left-color: #F87171; }
.json-card.status-ok { border-left-color: #4ADE80; }

/* ── Header : gradient subtil light terminal ───────────────────── */
.json-card-header {
    background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%);
    border-bottom: 1px solid #EEF0F4;
    padding: 13px 18px 12px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    flex-wrap: wrap;
}
.json-header-left {
    display: flex;
    align-items: center;
    gap: 11px;
}
.json-dots {
    display: flex;
    gap: 5px;
    align-items: center;
    opacity: .70;
    flex-shrink: 0;
}
.json-dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    display: inline-block;
}
.json-dot-r { background: #FCA5A5; }
.json-dot-y { background: #FDE68A; }
.json-dot-g { background: #86EFAC; }

.json-fname {
    font-size: 13px;
    font-weight: 600;
    color: #111827;
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    letter-spacing: -.2px;
    line-height: 1;
}

/* ── Bouton download — pill gradient bleu/cyan premium ─────────── */
.json-dl-btn {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 7px 18px;
    background: linear-gradient(135deg, #1D4ED8 0%, #0EA5E9 100%);
    border: none;
    border-radius: 100px;
    font-size: 12px;
    font-weight: 700;
    color: #FFFFFF !important;
    text-decoration: none !important;
    letter-spacing: .3px;
    white-space: nowrap;
    cursor: pointer;
    box-shadow:
        0 2px 6px rgba(14,165,233,.30),
        0 1px 2px rgba(0,0,0,.08);
    transition:
        opacity .16s ease,
        box-shadow .16s ease,
        transform .12s ease;
}
.json-dl-btn:hover {
    opacity: .90;
    box-shadow:
        0 4px 14px rgba(14,165,233,.40),
        0 2px 4px rgba(0,0,0,.10);
    transform: translateY(-1px);
    text-decoration: none !important;
    color: #FFFFFF !important;
}

/* ── Toolbar : badges + breathing space ────────────────────────── */
.json-card-toolbar {
    background: #F9FAFB;
    border-bottom: 1px solid #EEF0F4;
    padding: 10px 18px;
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: wrap;
}

/* ── Badges pills pastel — discrets / utiles légèrement visibles── */
.jbadge {
    display: inline-block;
    padding: 3px 11px;
    border-radius: 100px;
    font-size: 11px;
    font-weight: 500;
    letter-spacing: .15px;
    line-height: 1.85;
    white-space: nowrap;
}
/* Discrets — JSON, UTF-8, champs */
.jbadge-json   { background:#F0F9FF; color:#0369A1; border:1px solid #BAE6FD; }
.jbadge-utf    { background:#F5F3FF; color:#6D28D9; border:1px solid #DDD6FE; }
.jbadge-fields { background:#F8FAFC; color:#475569; border:1px solid #E2E8F0; }
/* Plus visibles — erreurs + statut */
.jbadge-err {
    background: #FFF7ED;
    color: #C2410C;
    border: 1px solid #FDBA74;
    font-weight: 600;
}
.jbadge-ok {
    background: #F0FDF4;
    color: #15803D;
    border: 1px solid #86EFAC;
    font-weight: 600;
}
.jbadge-ko {
    background: #FFF1F2;
    color: #BE123C;
    border: 1px solid #FCA5A5;
    font-weight: 600;
}

</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ #
#  JSON coloration syntaxique — dark theme
#
#  FIX : les lignes sont rejointes avec <br> au lieu de \n.
#  Raison : Streamlit injecte le HTML via innerHTML — dans ce contexte,
#  les \n Python dans une string ne sont PAS interprétés comme sauts de
#  ligne HTML par le navigateur, même à l'intérieur d'un <pre>.
#  Utiliser <br> garantit un saut de ligne explicite et visible,
#  indépendamment du mode de rendu Streamlit.
#  html.escape() est appliqué en premier sur chaque ligne brute —
#  les espaces d'indentation sont donc préservés comme &nbsp; implicites
#  grâce à white-space: pre-wrap dans le CSS.
# ------------------------------------------------------------------ #

def colorize_json(s: str) -> str:
    """
    Coloration syntaxique JSON ligne par ligne — styles inline.
    ORDRE CRITIQUE :
      1. Regex sur la ligne brute (guillemets natifs, pas encore échappés)
      2. html.escape() appliqué uniquement sur le texte des captures,
         pas sur la ligne entière, pour ne pas casser les patterns.
    Styles inline : aucun CSS Streamlit ne peut les overrider.
    Lignes rejointes par <br> — saut de ligne explicite HTML.
    """
    C_KEY  = "color:#38BDF8;font-weight:600"
    C_STR  = "color:#FCD34D"
    C_NUM  = "color:#6EE7B7;font-weight:500"
    C_BOOL = "color:#F472B6;font-weight:600"
    C_NULL = "color:#C084FC;font-style:italic"
    C_PUNC = "color:#94A3B8"
    C_TXT  = "color:#E2E8F0"

    def sp(style, text):
        return f'<span style="{style}">{html.escape(text)}</span>'

    result = []
    for line in s.split('\n'):
        # Extraire indentation (espaces) — on l'échappe séparément
        stripped = line.lstrip(' ')
        indent = line[:len(line) - len(stripped)]
        indent_html = html.escape(indent)

        # ── Ligne : clé + valeur  "key": VALUE ──────────────────────
        m = re.match(
            r'^(\s*)"((?:[^"\\]|\\.)*)"\s*:\s*(.*?)\s*$',
            line
        )
        if m:
            key    = m.group(2)
            raw_val = m.group(3).rstrip(',')
            comma  = ',' if m.group(3).endswith(',') else ''

            key_html = sp(C_KEY, f'"{key}"') + sp(C_PUNC, ': ')

            # Déterminer le type de valeur
            if raw_val.startswith('"') and raw_val.endswith('"'):
                inner = raw_val[1:-1]
                val_html = sp(C_STR, f'"{inner}"')
            elif raw_val == 'null':
                val_html = sp(C_NULL, 'null')
            elif raw_val in ('true', 'false'):
                val_html = sp(C_BOOL, raw_val)
            elif re.match(r'^-?\d+(\.\d+)?$', raw_val):
                val_html = sp(C_NUM, raw_val)
            elif raw_val in ('', '[', '{'):
                val_html = sp(C_PUNC, raw_val) if raw_val else ''
            else:
                val_html = sp(C_TXT, raw_val)

            comma_html = sp(C_PUNC, comma) if comma else ''
            result.append(indent_html + key_html + val_html + comma_html)
            continue

        # ── Ligne : ponctuation seule  { } [ ] }, ], ────────────────
        m2 = re.match(r'^(\s*)([{\[\]},]+)\s*$', line)
        if m2:
            result.append(
                html.escape(m2.group(1)) + sp(C_PUNC, m2.group(2))
            )
            continue

        # ── Autre ligne (fallback) ───────────────────────────────────
        result.append(sp(C_TXT, line))

    return '<br>'.join(result)


# ------------------------------------------------------------------ #
#  Nettoyage du rapport pour l'affichage uniquement
#  Ne modifie PAS le rapport original en mémoire
#  Ne modifie PAS le fichier JSON sauvegardé sur disque
# ------------------------------------------------------------------ #

def clean_rapport_for_display(rapport: dict) -> dict:
    """
    Copie profonde du rapport pour l'affichage JSON uniquement.
    Supprime 'colonne' si None dans chaque erreur — champ optionnel
    qui pollue visuellement quand non disponible.
    Tous les autres champs sont préservés intégralement.
    """
    import copy
    r = copy.deepcopy(rapport)
    for err in r.get("erreurs", []):
        if err.get("colonne") is None:
            err.pop("colonne", None)
    return r


# ------------------------------------------------------------------ #
#  Données affichées : toujours du texte, jamais du balisage
# ------------------------------------------------------------------ #
# Le prototype assemble du HTML (unsafe_allow_html). Toute valeur venue d'un
# document, d'un rapport ou d'un nom de fichier est donc protégée au point de
# rendu ; seules les balises écrites par le programme sont interprétées. Le
# rapport JSON et les messages du moteur ne sont jamais modifiés.
_LINE_BREAKS = re.compile(r"\s*[\r\n]+\s*")
_MARKDOWN_MARKS = re.compile(r"[*_\[\]()`\\!~$:|]")


def display_text(value) -> str:
    """Valeur placée dans le texte d'un bloc HTML. Un saut de ligne devient une
    espace : une ligne vide venue des données terminerait le bloc affiché."""
    return html.escape(_LINE_BREAKS.sub(" ", str(value)), quote=False)


def display_attribute(value) -> str:
    """Valeur placée dans un attribut HTML entre guillemets."""
    return html.escape(_LINE_BREAKS.sub(" ", str(value)), quote=True)


def display_inline(value) -> str:
    """Valeur placée dans une phrase (hors bloc HTML) : les marques de mise en
    forme y seraient interprétées ; elles sont écrites en références de caractère."""
    return _MARKDOWN_MARKS.sub(lambda mark: f"&#{ord(mark.group())};", display_attribute(value))


def selected_file_html(name) -> str:
    """Ligne « Fichier sélectionné » : le nom du fichier est affiché tel quel."""
    return ("<span style='font-size:14px;color:#334155;font-weight:500;'>"
            "Fichier sélectionné : "
            f"<b style='color:#0C1A2E;'>{display_inline(name)}</b></span>")


# ------------------------------------------------------------------ #
#  Helpers
# ------------------------------------------------------------------ #

def get_badge_info(niveau: str) -> tuple[str, str]:
    n = (niveau or "").upper()
    if "XSD" in n or "SYNTAXIQUE" in n or "DETECTION" in n:
        return '<span class="badge badge-xsd">XSD</span>', "xsd"
    if "METIER" in n or "REGLE" in n:
        return '<span class="badge badge-metier">Règle métier</span>', "metier"
    if "ANOMALIE" in n or "IA" in n:
        return '<span class="badge badge-ia">Anomalie IA</span>', "ia"
    return '<span class="badge badge-input">Contrôle entrée</span>', "input"


def render_error_card(err: dict, index: int, total: int, credit_note: bool = False) -> None:
    niveau      = err.get("niveau", "")
    regle       = err.get("regle", "")
    code_err    = err.get("code", "")
    message     = err.get("message", "")
    reco        = err.get("recommandation", "")
    # ── Mise en forme visuelle locale — BR-S-9 uniquement ──────────
    # Texte du moteur protégé d'abord ; les retours à la ligne ci-dessous sont
    # ceux du programme.
    message_display = display_text(message)
    reco_display    = display_text(reco)
    if regle == "BR-S-9":
        message_display = (
            message_display
            .replace(". Valeur déclarée",  ".<br>Valeur déclarée")
            .replace(". Valeur calculée",  ".<br>Valeur calculée")
            .replace(". Base taxable",     ".<br>Base taxable")
            .replace(". Taux de TVA",      ".<br>Taux de TVA")
        )
        reco_display = (
            reco_display
            .replace("formule : BT-117",       "formule :<br>BT-117")
            .replace("/ 100. Calcul détaillé", "/ 100.<br>Calcul détaillé")
        )
    elif code_err == "IRR_SYNTAX" and "XSD" in (niveau or "").upper():
        message_display = (
            message_display
            .replace(". Balise attendue",  ".<br><br>Balise attendue")
            .replace(". Balise trouvée",   ".<br>Balise trouvée")
            .replace(". Bloc concerné",    ".<br><br>Bloc concerné")
            .replace(". Chemin",           ".<br>Chemin")
        )
    elif regle == "G1.01":
        reco_display = (
            reco_display
            .replace(". Codes courants :", ".<br><br>Codes courants :")
            .replace(" \u2022 380", "<br>\u2022 380")
            .replace(" \u2022 381", "<br>\u2022 381")
            .replace(" \u2022 384", "<br>\u2022 384")
            .replace(" \u2022 386", "<br>\u2022 386")
            .replace(" La liste complète", "<br><br>La liste complète")
        )
    # ───────────────────────────────────────────────────────────────
    champ_bt    = err.get("champ_bt", "")
    nom_champ   = err.get("nom_champ", "")
    balise_xml  = err.get("balise_xml", "")
    val_recue   = err.get("valeur_recue")
    val_att     = err.get("valeur_attendue")
    occurrences = err.get("occurrences", 1)
    ligne       = err.get("ligne")
    colonne     = err.get("colonne")

    badge_html, css_class = get_badge_info(niveau)

    # Avoir : titre en français, codes techniques conservés dans les détails.
    title = f"{code_err} — {regle}"
    xml_label = "Balise XML"
    chips = ""
    field_named_in_title = False
    if credit_note:
        title, technical = credit_note_error_title(err)
        field_named_in_title = bool(nom_champ) and title == nom_champ
        xml_label = "Emplacement XML"
        chips += f'<span class="field-chip"><b>Référence technique :</b> {html.escape(technical)}</span>'
        if code_err == "TECHNICAL_FAILURE":
            chips += f'<span class="field-chip"><b>Détail technique :</b> {html.escape(message)}</span>'
            message_display = CREDIT_NOTE_TECHNICAL_FAILURE_TEXT
    if champ_bt:
        # Avoir : le nom du champ est déjà le titre de la carte.
        label = f"{champ_bt} — {nom_champ}" if nom_champ and not field_named_in_title else champ_bt
        chips += f'<span class="field-chip"><b>Champ :</b> {display_text(label)}</span>'
    if balise_xml:
        chips += (f'<span class="field-chip">'
                  f'<b>{xml_label} :</b> {display_text(balise_xml)}</span>')
    if ligne is not None:
        chips += f'<span class="field-chip"><b>Ligne :</b> {display_text(ligne)}</span>'
    if colonne is not None:
        chips += f'<span class="field-chip"><b>Colonne :</b> {display_text(colonne)}</span>'
    if occurrences > 1:
        chips += (f'<span class="field-chip">'
                  f'<b>Occurrences :</b> {display_text(occurrences)}</span>')
    field_grid = f'<div class="field-grid">{chips}</div>' if chips else ""

    val_html = ""
    if val_recue is not None or val_att is not None:
        val_html = '<div class="val-row">'
        if val_recue is not None:
            val_html += (f'<span class="val-item">Valeur reçue : '
                         f'<code>{display_text(val_recue)}</code></span>')
        if val_att is not None:
            val_html += (f'<span class="val-item">Valeur attendue : '
                         f'<code>{display_text(val_att)}</code></span>')
        val_html += "</div>"

    st.markdown(f"""
    <div class="err-card {css_class}">
        <div class="err-counter">Erreur {index}&nbsp;/&nbsp;{total}</div>
        <div class="err-title">{badge_html}{display_text(title)}</div>
        {field_grid}
        {val_html}
    </div>
    """, unsafe_allow_html=True)

    if message:
        st.markdown(f"""
        <div class="section-desc {css_class}">
            <div class="desc-label">Description</div>
            <div class="desc-block">{message_display}</div>
        </div>
        """, unsafe_allow_html=True)

    if reco:
        st.markdown(f"""
        <div class="section-action">
            <div class="action-label">Action corrective</div>
            <div class="action-block">{reco_display}</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown('<div style="margin-bottom:26px;"></div>',
                unsafe_allow_html=True)


# ------------------------------------------------------------------ #
#  Routage des documents (banc d'essai multiprofil)
# ------------------------------------------------------------------ #
# Le prototype ne contient aucune règle : il choisit seulement le point
# d'entrée du moteur unique. Facture (et tout document qui n'est pas un avoir
# UBL) : service historique AIFE, inchangé. Avoir UBL : moteur multiprofil en
# détection automatique — seuls les profils réellement activés sont reconnus,
# aucun profil n'est imposé ni choisi par l'interface.
# Facture d'un autre profil (EN 16931) : les factures AIFE du projet portent le
# même identifiant de profil que les factures EN 16931 ; la détection seule ne
# peut donc pas les départager. La détection automatique d'une facture est une
# option explicite de l'écran, décochée par défaut : sans elle, le parcours
# historique AIFE est suivi à l'identique. L'option ne choisit aucun profil :
# c'est le moteur qui l'identifie à partir du document.
# Facture d'un profil que la détection départage (Peppol BIS) : son identification
# n'est portée par aucune facture AIFE du projet. Une facture reste sur le
# service AIFE sauf si la détection reconnaît, sans ambiguïté, un profil activé
# autre qu'AIFE : elle est alors confiée d'office au moteur multiprofil, sans
# case à cocher, et présentée comme une facture en détection automatique.

def is_ubl_credit_note(path: str) -> bool:
    """True si la détection du moteur reconnaît un avoir UBL (racine CreditNote)."""
    try:
        return detect_document(Path(path)).document_type is DocumentType.CREDIT_NOTE
    except Exception:
        return False


# Liste fermée des profils de facture dont l'identification est aussi portée par
# les factures AIFE du projet : pour eux, rien ne change (parcours historique
# par défaut, option explicite de l'écran).
PROFILES_SHARING_THE_AIFE_MARKER = frozenset({"EN16931_CORE_UBL_INVOICE"})
ACTIVATED_PROFILE_STATUSES = (ProfileStatus.PARTIALLY_SUPPORTED, ProfileStatus.SUPPORTED)


def is_invoice_of_another_recognised_profile(path: str) -> bool:
    """True si la détection du moteur (lecture seule) reconnaît sans ambiguïté,
    pour une facture, un profil activé dont l'identification n'est pas portée
    par les factures AIFE. Dans tous les autres cas — profil non reconnu,
    identification incomplète ou ambiguë, document illisible, incident — la
    réponse est False : la facture reste sur le service historique AIFE."""
    try:
        detection = detect_document(Path(path))
        profile_id = detection.resolved_profile_id
        if detection.document_type is not DocumentType.INVOICE or profile_id is None:
            return False
        if profile_id in PROFILES_SHARING_THE_AIFE_MARKER:
            return False
        return get_profile(profile_id).profile_status in ACTIVATED_PROFILE_STATUSES
    except Exception:
        return False


# R17 — facture CII. Le format CII existe en plusieurs versions (D16B, D22B) que
# rien, dans le fichier, ne permet de départager : le moteur ne reconnaît donc
# jamais seul une facture CII D16B. Lorsqu'un fichier CII est choisi — et dans ce
# seul cas — l'écran propose de confirmer que le document doit être contrôlé
# comme une facture CII D16B. Non confirmé (défaut) : rien ne change, le document
# suit le parcours d'avant. Confirmé : le document est confié au moteur
# multiprofil avec cette seule demande, fermée (aucune valeur libre, aucun autre
# profil). Le prototype ne décide rien : le moteur vérifie que le document
# indique bien la spécification attendue, puis contrôle sa structure.
CII_D16B_PROFILE_ID = "CII_D16B_INVOICE"
CII_CONFIRMATION_LABEL = "Contrôler ce document comme une facture CII D16B (EN 16931)"
# Avenant A4 du 20/11/2026 : la case n'est plus nécessaire lorsque le moteur
# choisit lui-même le profil de validation par compatibilité structurelle — le
# document indique la spécification EN 16931 et sa structure est compatible avec
# le format CII D16B (la version du document reste non établie). Un fichier CII
# est donc confié d'office au moteur multiprofil, sans demande. La case reste
# proposée comme demande explicite : elle donne le détail des écarts de structure
# d'un document dont la structure n'est pas compatible.
CII_CONFIRMATION_HELP = (
    "Ce fichier est une facture au format CII. La version de ce format utilisée par l'émetteur "
    "ne peut pas être établie à partir du fichier. "
    "Option décochée : si le document indique la norme EN 16931 et que sa structure est compatible "
    "avec le format CII D16B, il est contrôlé selon ce format ; sinon il n'est pas contrôlé. "
    "Option cochée : vous demandez son contrôle selon le format CII D16B, ce qui détaille les "
    "écarts de structure éventuels. Dans les deux cas, le contrôle des règles métier est partiel."
)


def is_cii_document(path: str) -> bool:
    """True si la détection du moteur (lecture seule) reconnaît un document CII
    (racine CrossIndustryInvoice). Document illisible, autre format, incident :
    False — l'écran ne propose alors aucune confirmation."""
    try:
        return detect_document(Path(path)).syntax is SyntaxType.CII
    except Exception:
        return False


def is_cii_upload(data: bytes) -> bool:
    """Même question pour le fichier choisi à l'écran, avant la validation : ses
    octets sont écrits dans un fichier temporaire, soumis à la détection, puis
    le fichier est supprimé. En cas d'incident : False."""
    path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xml", mode="wb") as tmp:
            tmp.write(data)
            path = tmp.name
        return is_cii_document(path)
    except Exception:
        return False
    finally:
        if path is not None:
            try:
                os.unlink(path)
            except OSError:
                pass


def uploaded_signature(uploaded) -> tuple:
    """Identité du fichier choisi : nom et empreinte SHA-256 du contenu."""
    import hashlib
    return (uploaded.name, hashlib.sha256(uploaded.getvalue()).hexdigest())


def run_validation(tmp_path: str, output_dir: str, auto_detection: bool = False,
                   cii_d16b: bool = False) -> dict:
    """Rapport JSON canonique du moteur unique pour le fichier transmis.
    `auto_detection` : option explicite de l'écran — le document est confié au
    moteur multiprofil, qui identifie lui-même son profil.
    `cii_d16b` : confirmation explicite de l'écran pour un fichier CII — le
    document est confié au moteur multiprofil, qui le contrôle comme une facture
    CII D16B si le document l'indique ; sans elle, aucune demande n'est faite."""
    if cii_d16b or auto_detection or is_ubl_credit_note(tmp_path):
        demande = ValidationTargetContext(profile_id=CII_D16B_PROFILE_ID) if cii_d16b else None
        return validate_document(tmp_path, output_dir=output_dir, service_context=demande).report
    return validate_invoice(tmp_path, output_dir=output_dir)


def result_labels(rapport: dict, credit_note: bool = False, auto_invoice: bool = False) -> dict:
    """Libellés d'affichage du résultat. Facture : libellés historiques, à
    l'identique. Avoir : libellés tirés des statuts réels du rapport (conforme,
    non conforme, non évalué) et de sa mention de portée partielle.
    `credit_note` : le fichier transmis a été reconnu comme un avoir UBL au
    routage (un rapport de refus précoce ne publie pas le type du document).
    `auto_invoice` : facture contrôlée en détection automatique (option de
    l'écran) — mêmes libellés que l'avoir, accordés à « la facture »."""
    labels = {
        "document": "Facture",
        "ok_value": "ACCEPTÉE",
        "ok_center": "Facture acceptée — aucune non-conformité détectée",
        "ko_value": "REJETÉE",
        "ko_center": "Facture non conforme — corrections requises",
        "no_error_caption": (
            "Facture acceptée : aucune non-conformité détectée selon les "
            "contrôles AIFE v3.1 appliqués."
        ),
        "scope": None,
    }
    is_credit_note = credit_note or rapport.get("document_type") == "CreditNote"
    if not is_credit_note and not auto_invoice:
        return labels
    if is_credit_note:
        document, accepted, of_document, rejected = "Avoir", "Avoir accepté", "de l'avoir", "Avoir non conforme"
    else:
        document, accepted, of_document, rejected = (
            "Facture", "Facture acceptée", "de la facture", "Facture non conforme")
    scope = rapport.get("portee_validation")
    labels["document"] = document
    labels["scope"] = scope
    if scope is not None:
        # Contrôle partiel : le résultat positif ne vaut pas conformité complète.
        labels["ok_value"] = "AUCUNE ANOMALIE"
        labels["ok_center"] = (
            "Aucune anomalie détectée dans le périmètre contrôlé — contrôle partiel : "
            f"la conformité complète à {scope['referentiel']} n'est pas établie"
        )
        labels["no_error_caption"] = scope["mention"]
    else:
        labels["ok_center"] = f"{accepted} — aucune non-conformité détectée"
        labels["no_error_caption"] = (
            f"{accepted} : aucune non-conformité détectée selon les contrôles appliqués."
        )
    if rapport.get("compliance_status") == "NOT_EVALUATED":
        labels["ko_value"] = "NON ÉVALUÉ"
        labels["ko_center"] = f"Contrôle non conclu — la conformité {of_document} n'a pas été évaluée"
    else:
        labels["ko_center"] = f"{rejected} — corrections requises"
    return labels


# Présentation des avoirs : libellés français affichés à la place des codes du
# rapport. Le rapport JSON n'est pas modifié ; les codes restent consultables
# (détails de chaque message, ligne « Profil », rapport JSON complet).
# Même présentation pour une facture contrôlée en détection automatique.
CREDIT_NOTE_PROFILE_LABELS = {
    "EN16931_CORE_UBL_CREDITNOTE": "Avoir EN 16931",
    "EN16931_CORE_UBL_INVOICE": "Facture EN 16931",
    "PEPPOL_BIS_UBL_INVOICE": "Facture Peppol BIS",
    "CII_D16B_INVOICE": "Facture CII D16B",
    # R19 : avoir Peppol BIS Billing 3.0 (présentation seulement ; un avoir
    # passe toujours par le moteur multiprofil, routage inchangé).
    "PEPPOL_BIS_UBL_CREDITNOTE": "Avoir Peppol BIS",
}
AUTO_DETECTION_LABEL = "Identifier automatiquement le profil de la facture"
AUTO_DETECTION_HELP = (
    "Option décochée : la facture est contrôlée selon AIFE BASE (parcours historique). "
    "Option cochée : le profil est identifié à partir de la facture elle-même ; "
    "à utiliser pour une facture EN 16931. "
    "Un avoir est toujours contrôlé selon le profil qu'il déclare."
)
CREDIT_NOTE_ENGINE_TITLES = {
    "UNKNOWN_PROFILE": "Profil de facturation non reconnu",
    "PROFILE_MARKERS_INSUFFICIENT": "Profil de facturation mal identifié",
    "SYNTAX_VERSION_UNKNOWN": "Version du document non acceptée",
    "UNSUPPORTED_PROFILE": "Profil ou version non pris en charge",
    "RULESET_INCOMPATIBLE": "Règles métier non contrôlées",
    "TECHNICAL_FAILURE": "Contrôle interrompu",
    # R17 : document dont la structure a été contrôlée et qui a été lu, pour un
    # profil dont les règles métier ne sont pas encore livrées (facture CII D16B).
    "MAX_VALIDATION_LEVEL_REACHED": "Structure contrôlée — règles métier non contrôlées",
    # Refus du contrôle d'entrée (facture confiée au moteur en détection automatique).
    "IRR_EMPTY_FILE": "Fichier vide",
    "IRR_TYPE": "Fichier non accepté",
    "IRR_TAILLE": "Fichier trop volumineux",
    "IRR_NOT_XML": "Fichier qui n'est pas un document XML",
    "IRR_XML_MALFORMED": "Document XML illisible",
    "IRR_XML_INVALID_CHAR": "Caractère non autorisé dans le document XML",
}
CREDIT_NOTE_TECHNICAL_FAILURE_TEXT = (
    "Le contrôle de ce document a été interrompu par un incident technique. "
    "Sa conformité n'a pas été évaluée."
)
CREDIT_NOTE_RULE_FALLBACK_TITLE = "Règle métier non respectée"
CREDIT_NOTE_RULES_NOT_RUN = "Règles métier (non exécutées)"


def credit_note_error_title(err: dict) -> tuple[str, str]:
    """(titre affiché, référence technique) d'un message concernant un avoir,
    en texte brut (protégé au point de rendu). Règle métier : le titre est le
    nom du champ concerné, publié par le moteur ; le code de la règle reste
    dans la référence technique."""
    code, regle = err.get("code", ""), err.get("regle", "")
    niveau = (err.get("niveau") or "").upper()
    technical = code if code == regle or not regle else f"{code} — {regle}"
    if "METIER" in niveau:
        return err.get("nom_champ") or CREDIT_NOTE_RULE_FALLBACK_TITLE, technical
    if "XSD" in niveau:
        return "Structure du document", technical
    return CREDIT_NOTE_ENGINE_TITLES.get(code, f"{code} — {regle}"), technical


def credit_note_presentation(rapport: dict, credit_note: bool = False, auto_invoice: bool = False,
                             requested_profile: bool = False):
    """Éléments d'affichage propres aux avoirs — et aux factures contrôlées en
    détection automatique (`auto_invoice`) ; None pour une facture du parcours
    historique (rendu inchangé). Aucun statut n'est calculé ici : seuls les
    libellés des valeurs publiées par le rapport sont traduits.
    `requested_profile` (R17) : le profil a été demandé à l'écran (facture CII
    D16B confirmée) — il est présenté comme « demandé », jamais comme détecté
    ni comme indiqué par le document."""
    if not credit_note and not auto_invoice and rapport.get("document_type") != "CreditNote":
        return None
    profil, profile_id = rapport.get("profil", "—"), rapport.get("profile_id")
    name = CREDIT_NOTE_PROFILE_LABELS.get(profile_id, profile_id)
    if profile_id is not None and profil == profile_id:
        label = name
        line = f"Profil appliqué : {name} — identifiant technique : {profile_id}"
        if requested_profile:
            line = f"Profil demandé et appliqué : {name} — identifiant technique : {profile_id}"
    elif profile_id is not None and requested_profile:
        label = "Non appliqué"
        line = (f"Profil demandé : {name} (identifiant technique : {profile_id}) — "
                "ce profil n'a pas été appliqué : voir le message ci-dessous.")
    elif profile_id is not None:
        label = "Non pris en charge"
        line = (f"Profil indiqué par le document : {name} (identifiant technique : {profile_id}) — "
                "ce profil n'a pas été appliqué : voir le message ci-dessous.")
    elif rapport.get("processing_status") == "TECHNICAL_FAILURE":
        # Avenant A4 du 20/11/2026 : un incident technique survenu avant tout choix
        # de profil (compatibilité structurelle non établie) n'est jamais présenté
        # comme un profil « non reconnu ».
        label = "Non déterminé"
        line = ("Profil : non déterminé — un incident technique a interrompu le contrôle avant le choix "
                "du profil : voir le message ci-dessous.")
    else:
        label = "Non reconnu"
        line = "Profil : non reconnu — aucun profil pris en charge n'a été identifié dans le document."
    not_evaluated = rapport.get("compliance_status") == "NOT_EVALUATED"
    nb = rapport.get("nb_erreurs", 0)
    if rapport.get("code_statut") == 250 and rapport.get("portee_validation") is not None:
        badge = '<span class="jbadge jbadge-ok">✓ Aucune anomalie — contrôle partiel</span>'
    elif not_evaluated:
        badge = '<span class="jbadge jbadge-ko">✕ Non évalué</span>'
    else:
        badge = None
    # Étape « règles métier » du bandeau du parcours : ce que le rapport publie.
    scope = rapport.get("portee_validation")
    if rapport.get("ruleset_used") and scope is not None:
        rules_step = f"Règles métier {scope['referentiel']} ({scope['regles_appelees']})"
    else:
        rules_step = CREDIT_NOTE_RULES_NOT_RUN
    return {
        "rules_step": rules_step,
        "profile_label": label,
        "profile_line": line,
        "count_label": "Nb messages" if not_evaluated else "Nb erreurs",
        "count_text": f"{nb} message(s) — contrôle non conclu" if not_evaluated else None,
        "json_badge": badge,
        "undetermined": "Non déterminé",
    }


def run_validation_with_progress(tmp_path: str, output_dir: str, auto_detection: bool = False,
                                 cii_d16b: bool = False) -> dict:
    placeholder = st.empty()
    steps = [
        "Analyse du fichier XML...",
        "Validation de la structure XSD...",
        "Vérification des règles métier...",
        "Génération du rapport...",
    ]
    for step in steps:
        placeholder.markdown(
            f'<div class="progress-msg">{step}</div>',
            unsafe_allow_html=True
        )
        time.sleep(0.30)
    try:
        if cii_d16b:
            rapport = run_validation(tmp_path, output_dir, cii_d16b=True)
        elif auto_detection:
            rapport = run_validation(tmp_path, output_dir, auto_detection=True)
        else:
            rapport = run_validation(tmp_path, output_dir)
    finally:
        placeholder.empty()
    return rapport


def run_validation_contained(tmp_path: str, output_dir: str, credit_note: bool, runner=None):
    """(rapport, incident). Avoir (et facture en détection automatique) : un
    incident technique du moteur est contenu, aucune trace technique n'est
    affichée et aucun rapport n'est présenté. Facture du parcours historique :
    comportement historique, l'incident n'est pas intercepté."""
    runner = runner or run_validation_with_progress
    try:
        return runner(tmp_path, output_dir), False
    except Exception:
        if not credit_note:
            raise
        return None, True


# ------------------------------------------------------------------ #
#  Icônes SVG inline
# ------------------------------------------------------------------ #
SVG = {
    "file": (
        '<svg width="15" height="15" fill="none" stroke="currentColor" '
        'stroke-width="2" viewBox="0 0 24 24">'
        '<path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>'
        '<polyline points="14 2 14 8 20 8"/></svg>'),
    "layers": (
        '<svg width="15" height="15" fill="none" stroke="currentColor" '
        'stroke-width="2" viewBox="0 0 24 24">'
        '<polygon points="12 2 2 7 12 12 22 7 12 2"/>'
        '<polyline points="2 17 12 22 22 17"/>'
        '<polyline points="2 12 12 17 22 12"/></svg>'),
    "tag": (
        '<svg width="15" height="15" fill="none" stroke="currentColor" '
        'stroke-width="2" viewBox="0 0 24 24">'
        '<path d="M20.59 13.41l-7.17 7.17a2 2 0 01-2.83 0L2 12V2h10'
        'l8.59 8.59a2 2 0 010 2.82z"/>'
        '<line x1="7" y1="7" x2="7.01" y2="7"/></svg>'),
    "alert": (
        '<svg width="15" height="15" fill="none" stroke="currentColor" '
        'stroke-width="2" viewBox="0 0 24 24">'
        '<circle cx="12" cy="12" r="10"/>'
        '<line x1="12" y1="8" x2="12" y2="12"/>'
        '<line x1="12" y1="16" x2="12.01" y2="16"/></svg>'),
    "check": (
        '<svg width="15" height="15" fill="none" stroke="currentColor" '
        'stroke-width="2" viewBox="0 0 24 24">'
        '<path d="M22 11.08V12a10 10 0 11-5.93-9.14"/>'
        '<polyline points="22 4 12 14.01 9 11.01"/></svg>'),
}

# ------------------------------------------------------------------ #
#  Header
# ------------------------------------------------------------------ #
HEADER_HTML = """
<div class="app-header">
  <h1>EDI Validator &#8212; Prototype</h1>
  <p>Validation UBL 2.1 &nbsp;&bull;&nbsp;
     Spécifications AIFE v3.1 &nbsp;&bull;&nbsp;
     EN16931 (CEN, 2017)</p>
  <div class="pipeline-pill">
    Input Handler &nbsp;&rarr;&nbsp;
    Format Detector &nbsp;&rarr;&nbsp;
    Validation XSD &nbsp;&rarr;&nbsp;
    Parser UBL &nbsp;&rarr;&nbsp;
    Règles métier (19) &nbsp;&rarr;&nbsp;
    Rapport JSON
  </div>
</div>
"""
# Facture AIFE : bandeau historique, tel quel. Avoir : l'étape des règles est
# réécrite après la validation, d'après le rapport (jamais « 19 »).
PIPELINE_RULES_STEP = "Règles métier (19)"
header_slot = st.empty()
header_slot.markdown(HEADER_HTML, unsafe_allow_html=True)

# ------------------------------------------------------------------ #
#  Upload
# ------------------------------------------------------------------ #
st.markdown('<div class="section-block">', unsafe_allow_html=True)
st.markdown('<div class="section-label">Sélection du fichier</div>',
            unsafe_allow_html=True)
uploaded_file = st.file_uploader(
    label="Fichier XML (UBL 2.1 ou CII)",
    type=["xml"],
    key=f"uploader_{st.session_state.uploader_key}",
    help="data/a10_tests/valid/ | data/a10_tests/invalid/ | data/a10_tests/external/"
)
st.markdown('</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ #
#  Actions
# ------------------------------------------------------------------ #
if uploaded_file is not None:
    st.markdown('<div style="margin-top:14px;"></div>',
                unsafe_allow_html=True)
    col_name, col_btn, col_reset = st.columns([4, 1, 1])
    with col_name:
        st.markdown(selected_file_html(uploaded_file.name), unsafe_allow_html=True)
        # Option explicite, décochée par défaut : sans elle, une facture suit le
        # parcours historique AIFE. Placée sous le nom du fichier, avant les boutons.
        detection_auto = st.checkbox(
            AUTO_DETECTION_LABEL,
            key=f"detection_auto_option_{st.session_state.uploader_key}",
            help=AUTO_DETECTION_HELP,
        )
        # R17 : confirmation proposée uniquement pour un fichier CII, décochée
        # par défaut. Pour tout autre fichier, elle n'est pas affichée.
        cii_confirme = False
        if is_cii_upload(uploaded_file.getvalue()):
            cii_confirme = st.checkbox(
                CII_CONFIRMATION_LABEL,
                key=f"cii_d16b_option_{st.session_state.uploader_key}",
                help=CII_CONFIRMATION_HELP,
            )
    with col_btn:
        lancer = st.button("Lancer la validation", type="primary",
                           use_container_width=True)
    with col_reset:
        if st.button("Réinitialiser", use_container_width=True):
            st.session_state.uploader_key += 1
            st.session_state.rapport = None
            st.session_state.avoir = False
            st.session_state.detection_auto = False
            st.session_state.cible_cii = False
            st.session_state.incident = False
            st.session_state.rapport_source = None
            st.rerun()

    if lancer:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".xml", mode="wb"
        ) as tmp:
            tmp.write(uploaded_file.read())
            tmp_path = tmp.name
        output_dir = "reports/json/a10_tests"
        os.makedirs(output_dir, exist_ok=True)
        st.session_state.avoir = is_ubl_credit_note(tmp_path)
        # Un avoir reste présenté comme un avoir, que l'option soit cochée ou non.
        # Une facture d'un profil reconnu autre qu'AIFE (Peppol BIS) est confiée
        # d'office au moteur multiprofil, option cochée ou non.
        # Avenant A4 du 20/11/2026 : un fichier CII est lui aussi confié d'office
        # au moteur multiprofil, option cochée ou non ; c'est le moteur qui choisit
        # le profil de validation par compatibilité structurelle, ou n'en choisit
        # aucun.
        st.session_state.detection_auto = (
            bool(detection_auto) or is_invoice_of_another_recognised_profile(tmp_path)
            or is_cii_document(tmp_path)
        ) and not st.session_state.avoir
        # R17 : la confirmation ne vaut que pour le fichier CII réellement validé.
        st.session_state.cible_cii = bool(cii_confirme) and is_cii_document(tmp_path)
        runner = None
        if st.session_state.cible_cii:
            def runner(path, folder):
                return run_validation_with_progress(path, folder, cii_d16b=True)
        elif st.session_state.detection_auto:
            def runner(path, folder):
                return run_validation_with_progress(path, folder, auto_detection=True)
        rapport, st.session_state.incident = run_validation_contained(
            tmp_path, output_dir,
            st.session_state.avoir or st.session_state.detection_auto or st.session_state.cible_cii, runner)
        os.unlink(tmp_path)
        st.session_state.rapport = rapport
        # Le résultat affiché reste attaché au fichier réellement validé.
        st.session_state.rapport_source = uploaded_signature(uploaded_file)

# Un autre fichier choisi après une validation : l'ancien résultat n'est plus affiché
# (il concernait un autre document) tant que la nouvelle validation n'est pas lancée.
if (uploaded_file is not None and st.session_state.get("rapport_source") is not None
        and uploaded_signature(uploaded_file) != st.session_state.rapport_source):
    st.session_state.rapport = None
    st.session_state.incident = False
    st.session_state.rapport_source = None

# ------------------------------------------------------------------ #
#  Affichage rapport
# ------------------------------------------------------------------ #
if st.session_state.rapport is not None:
    rapport = st.session_state.rapport
    code    = rapport["code_statut"]
    statut  = rapport["statut"]
    nb_err  = rapport["nb_erreurs"]
    # R17 : une facture CII confirmée à l'écran est présentée comme une facture
    # confiée au moteur multiprofil, avec son profil « demandé ».
    cible_cii = bool(st.session_state.get("cible_cii", False))
    auto_invoice = st.session_state.get("detection_auto", False) or cible_cii
    labels  = result_labels(rapport, st.session_state.get("avoir", False), auto_invoice)
    avoir_view = credit_note_presentation(rapport, st.session_state.get("avoir", False), auto_invoice,
                                          requested_profile=cible_cii)
    errors_text = f"{nb_err} erreur(s) détectée(s)"
    if avoir_view is not None and avoir_view["count_text"]:
        errors_text = avoir_view["count_text"]
    if avoir_view is not None:
        header_slot.markdown(
            HEADER_HTML.replace(PIPELINE_RULES_STEP, display_text(avoir_view["rules_step"])),
            unsafe_allow_html=True)

    st.markdown("<div style='margin-top:14px;'></div>",
                unsafe_allow_html=True)

    # Status banner
    if code == 250:
        st.markdown(f"""
        <div class="status-banner ok">
          <div class="status-left">
            <span class="status-dot"></span>
            <div>
              <div class="status-label">Résultat</div>
              <div class="status-value">{display_text(labels["ok_value"])}</div>
            </div>
          </div>
          <div class="status-center">
            {display_text(labels["ok_center"])}
          </div>
          <div class="status-right">
            <div class="status-code">Code {display_text(code)}</div>
            <div class="status-errors">0 erreur détectée</div>
          </div>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div class="status-banner ko">
          <div class="status-left">
            <span class="status-dot"></span>
            <div>
              <div class="status-label">Résultat</div>
              <div class="status-value">{display_text(labels["ko_value"])}</div>
            </div>
          </div>
          <div class="status-center">
            {display_text(labels["ko_center"])}
          </div>
          <div class="status-right">
            <div class="status-code">Code {display_text(code)}</div>
            <div class="status-errors">{display_text(errors_text)}</div>
          </div>
        </div>
        """, unsafe_allow_html=True)

    # Portée partielle (profils dont le périmètre de règles est partiel) :
    # mention et décompte publiés par le rapport, affichés tels quels.
    if labels["scope"] is not None:
        scope = labels["scope"]
        non_evaluees = "".join(
            f"<li><b>{html.escape(d['regle'])}</b> : {html.escape(d['explication'] or d['motif'])}</li>"
            for d in scope.get("detail_non_evaluees", [])
        )
        st.markdown(
            '<div class="section-block" style="padding:16px 24px;">'
            '<div class="section-label">Portée du contrôle — couverture partielle</div>'
            f'<div style="font-size:14px;color:#334155;">{html.escape(scope["mention"])}</div>'
            '<div style="font-size:13px;color:#475569;margin-top:8px;">'
            f'Règles appelées : <b>{display_text(scope["regles_appelees"])}</b> &nbsp;|&nbsp; '
            f'applicables : <b>{display_text(scope["regles_applicables"])}</b> &nbsp;|&nbsp; '
            f'évaluées : <b>{display_text(scope["regles_evaluees"])}</b> &nbsp;|&nbsp; '
            f'non évaluées : <b>{display_text(scope["regles_non_evaluees"])}</b> &nbsp;|&nbsp; '
            f'en violation : <b>{display_text(scope["regles_en_violation"])}</b>'
            '</div>'
            + (f'<ul style="font-size:13px;color:#475569;margin:6px 0 0 18px;">{non_evaluees}</ul>'
               if non_evaluees else '')
            + '</div>',
            unsafe_allow_html=True
        )

    # KPI
    facture_id   = rapport.get("facture_id", "—")
    format_det   = rapport.get("format_detecte", "—")
    profil       = rapport.get("profil", "—")
    count_label  = "Nb erreurs"
    profil_attr  = ""
    if avoir_view is not None:
        # Avoir : libellés français ; l'identifiant complet du profil reste
        # consultable (infobulle de la vignette et ligne « Profil » ci-dessous).
        count_label = avoir_view["count_label"]
        profil_attr = f' title="{html.escape(avoir_view["profile_line"], quote=True)}"'
        profil = avoir_view["profile_label"]
        if facture_id == "INCONNU":
            facture_id = avoir_view["undetermined"]
        if format_det == "INCONNU":
            format_det = avoir_view["undetermined"]
    kpi_err_cls  = "red"   if nb_err > 0 else "green"
    kpi_code_cls = "red"   if code == 251 else "green"
    err_icon     = SVG["alert"] if nb_err > 0 else SVG["check"]
    code_icon    = SVG["alert"] if code == 251 else SVG["check"]

    st.markdown(f"""
    <div class="section-block" style="padding:20px 24px 18px 24px;">
      <div class="kpi-row" style="margin:0;">
        <div class="kpi">
          <span class="kpi-icon">{SVG["file"]}</span>
          <div class="kpi-label">{labels["document"]} ID</div>
          <div class="kpi-val">{display_text(facture_id)}</div>
        </div>
        <div class="kpi indigo">
          <span class="kpi-icon">{SVG["layers"]}</span>
          <div class="kpi-label">Format</div>
          <div class="kpi-val">{display_text(format_det)}</div>
        </div>
        <div class="kpi cyan">
          <span class="kpi-icon">{SVG["tag"]}</span>
          <div class="kpi-label">Profil</div>
          <div class="kpi-val"{profil_attr}>{display_text(profil)}</div>
        </div>
        <div class="kpi {kpi_err_cls}">
          <span class="kpi-icon">{err_icon}</span>
          <div class="kpi-label">{count_label}</div>
          <div class="kpi-val">{display_text(nb_err)}</div>
        </div>
        <div class="kpi {kpi_code_cls}">
          <span class="kpi-icon">{code_icon}</span>
          <div class="kpi-label">Code statut</div>
          <div class="kpi-val">{display_text(code)}</div>
        </div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    if avoir_view is not None:
        st.markdown(
            '<div style="font-size:13px;color:#475569;margin:-6px 0 4px 4px;">'
            f'{html.escape(avoir_view["profile_line"])}</div>',
            unsafe_allow_html=True
        )

    st.divider()

    col_left, col_right = st.columns([11, 10], gap="large")

    with col_left:
        st.markdown(
            '<div class="col-title">Erreurs et recommandations</div>',
            unsafe_allow_html=True
        )
        erreurs = rapport["erreurs"]
        if not erreurs:
            st.markdown(
                '<div class="no-error">'
                'Aucune erreur détectée.<br>'
                '<span style="font-size:13px;font-weight:400;opacity:.75;">'
                f'{html.escape(labels["no_error_caption"])}'
                '</span></div>',
                unsafe_allow_html=True
            )
        else:
            total = len(erreurs)
            for i, err in enumerate(erreurs, 1):
                render_error_card(err, i, total, credit_note=avoir_view is not None)

    with col_right:

        # Nettoyer pour l'affichage uniquement — rapport original intact
        rapport_display = clean_rapport_for_display(
            {k: v for k, v in rapport.items() if k != "_filepath"}
        )
        nb_champs       = len(rapport_display)
        nb_erreurs_json = len(rapport_display.get("erreurs", []))
        json_pretty     = _json.dumps(
            rapport_display, ensure_ascii=False, indent=2
        )

        # ── Titre + subtitle ───────────────────────────────────────────
        st.markdown(
            '<div class="col-title">Rapport JSON complet</div>'
            '<div style="font-size:12px;color:#94A3B8;font-weight:400;'
            'margin-top:-11px;margin-bottom:16px;letter-spacing:.15px;">'
            'Rapport structuré généré après validation</div>',
            unsafe_allow_html=True
        )

        # ── Données dynamiques ─────────────────────────────────────────
        statut_val   = rapport_display.get("statut", "")
        is_ok        = (statut_val == "ACCEPTEE")
        card_cls     = "status-ok" if is_ok else "status-ko"
        badge_statut = (
            '<span class="jbadge jbadge-ok">✓ Conforme</span>'
            if is_ok else
            '<span class="jbadge jbadge-ko">✕ Non conforme</span>'
        )
        if avoir_view is not None and avoir_view["json_badge"]:
            badge_statut = avoir_view["json_badge"]
        err_cls  = "jbadge-ok" if nb_erreurs_json == 0 else "jbadge-err"
        err_icon = "" if nb_erreurs_json == 0 else "⚠️ "
        err_lbl  = (f"{err_icon}{nb_erreurs_json} erreur(s)"
                    if nb_erreurs_json > 0 else "0 erreur")

        import base64 as _b64
        dl_href = (
            "data:application/json;base64,"
            + _b64.b64encode(json_pretty.encode("utf-8")).decode()
        )

        card_html = (
            f'<div class="json-card {card_cls}">'

            # Header : dots + filename + bouton pill gradient
            '  <div class="json-card-header">'
            '    <div class="json-header-left">'
            '      <div class="json-dots">'
            '        <span class="json-dot json-dot-r"></span>'
            '        <span class="json-dot json-dot-y"></span>'
            '        <span class="json-dot json-dot-g"></span>'
            '      </div>'
            '      <span class="json-fname">rapport_validation.json</span>'
            '    </div>'
            f'   <a class="json-dl-btn" href="{dl_href}"'
            '       download="rapport_validation.json">'
            '       ⬇ Télécharger JSON'
            '    </a>'
            '  </div>'

            # Toolbar : badges pills
            '  <div class="json-card-toolbar">'
            '    <span class="jbadge jbadge-json">JSON</span>'
            '    <span class="jbadge jbadge-utf">UTF-8</span>'
            f'   <span class="jbadge jbadge-fields">{nb_champs} champs</span>'
            f'   <span class="jbadge {err_cls}">{err_lbl}</span>'
            f'   {badge_statut}'
            '  </div>'

            '</div>'
        )
        st.markdown(card_html, unsafe_allow_html=True)

        # ── Viewer — st.code() natif Streamlit ────────────────────────
        st.code(json_pretty, language="json")
    st.divider()
    st.markdown('<div class="section-block">', unsafe_allow_html=True)
    st.markdown(
        '<div class="section-label">Rapport sauvegardé</div>',
        unsafe_allow_html=True
    )
    if "_filepath" in rapport:
        st.markdown(
            f'<div class="save-block">{display_text(rapport["_filepath"])}</div>'
            f'<div class="save-caption">'
            f'Le rapport JSON a été sauvegardé automatiquement.</div>',
            unsafe_allow_html=True
        )
    st.markdown('</div>', unsafe_allow_html=True)

elif st.session_state.get("incident"):
    # Avoir (ou facture en détection automatique) : incident technique du
    # moteur, aucun rapport produit. Aucune trace technique n'est affichée ; la
    # conformité n'est pas évaluée.
    header_slot.markdown(
        HEADER_HTML.replace(PIPELINE_RULES_STEP, CREDIT_NOTE_RULES_NOT_RUN),
        unsafe_allow_html=True)
    incident_document = (
        "de la facture"
        if st.session_state.get("detection_auto") or st.session_state.get("cible_cii")
        else "de l'avoir")
    st.markdown(f"""
    <div class="status-banner ko">
      <div class="status-left">
        <span class="status-dot"></span>
        <div>
          <div class="status-label">Résultat</div>
          <div class="status-value">NON ÉVALUÉ</div>
        </div>
      </div>
      <div class="status-center">
        Contrôle interrompu — la conformité {incident_document} n'a pas été évaluée
      </div>
      <div class="status-right">
        <div class="status-errors">Aucun rapport produit</div>
      </div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown(f"""
    <div class="section-desc input">
        <div class="desc-label">Description</div>
        <div class="desc-block">{CREDIT_NOTE_TECHNICAL_FAILURE_TEXT} Aucun rapport n'a été enregistré.</div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown("""
    <div class="section-action">
        <div class="action-label">Action corrective</div>
        <div class="action-block">Relancez la validation. Si l'incident se reproduit, signalez-le en joignant le fichier concerné : aucune correction du document n'est demandée à ce stade.</div>
    </div>
    """, unsafe_allow_html=True)

elif uploaded_file is None:
    st.markdown('<div style="margin-top:8px;"></div>',
                unsafe_allow_html=True)
    st.markdown("""
    <div class="empty-state">
        <strong>Sélectionnez un fichier XML UBL pour lancer la validation.</strong><br>
        Factures de test disponibles dans :<br>
        <code>data/a10_tests/valid/</code>
        &nbsp;&nbsp;|&nbsp;&nbsp;
        <code>data/a10_tests/invalid/</code>
        &nbsp;&nbsp;|&nbsp;&nbsp;
        <code>data/a10_tests/external/</code>
    </div>
    """, unsafe_allow_html=True)

# ------------------------------------------------------------------ #
#  Footer
# ------------------------------------------------------------------ #
st.markdown("""
<div class="app-footer">
  EDI Validator &nbsp;&bull;&nbsp;
  Validation UBL 2.1 &nbsp;&bull;&nbsp;
  Spécifications AIFE v3.1 &nbsp;&bull;&nbsp;
  EN16931 (CEN, 2017)
</div>
""", unsafe_allow_html=True)