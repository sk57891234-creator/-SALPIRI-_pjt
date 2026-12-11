"""SALPIRI hanji paper and seal palette."""

import streamlit as st


def apply_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Gowun+Batang:wght@400;700&family=IBM+Plex+Sans+KR:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
        :root {
          --paper: #F3F7F9; --paper-light: #FFFFFF; --green: #285D78;
          --terracotta: #D88172; --seal: #2879A4; --ink: #253541; --line: #D5E0E7;
        }
        html, body, [class*="css"] { font-family: "IBM Plex Sans KR", sans-serif; color: var(--ink); }
        h1, h2, h3 { font-family: "Gowun Batang", serif !important; color: var(--green); }
        [data-testid="stAppViewContainer"] { background: var(--paper); }
        [data-testid="stHeader"] { background: rgba(255,255,255,.96); border-bottom: 2px solid var(--line); }
        [data-testid="stToolbar"], #MainMenu, footer { visibility: hidden; }
        [data-testid="stAppViewContainer"] > .main .block-container {
          max-width: 1280px;
          padding: .8rem 32px 2rem;
        }
        [data-testid="stHorizontalBlock"] { gap: 1.25rem; }
        [data-testid="stRadio"] > label { color: #625D54; }
        [data-testid="stRadio"] [role="radiogroup"] {
          gap: .35rem;
          background: var(--paper-light);
          padding: .35rem;
          border: 1px solid var(--line);
          border-radius: 6px;
        }
        [data-testid="stRadio"] [role="radio"] {
          min-height: 34px;
          align-items: center;
          padding: .35rem .7rem;
          border-radius: 4px;
        }
        [data-testid="stRadio"] [role="radio"][aria-checked="true"] {
          background: #2879A4;
          color: #FFFFFF;
        }
        [data-testid="stTabs"] [role="tablist"] {
          background: var(--paper-light);
          border: 1px solid var(--line);
          border-radius: 6px;
          padding: .25rem;
        }
        [data-testid="stTabs"] [role="tab"][aria-selected="true"] {
          background: #E7F0F5;
          border-bottom: 2px solid var(--terracotta);
        }
        [data-testid="stButton"] button {
          min-height: 2.75rem;
          border-radius: 4px;
          border-color: var(--line);
          font-family: "IBM Plex Sans KR", sans-serif;
        }
        [data-testid="stButton"] button:focus-visible,
        [data-testid="stRadio"] [role="radio"]:focus-visible,
        [data-testid="stSelectbox"] input:focus-visible,
        [data-testid="stTextInput"] input:focus-visible {
          outline: 3px solid #D88172;
          outline-offset: 2px;
        }
        [data-testid="stButton"] button[kind="primary"] {
          background: #2879A4;
          border-color: #2879A4;
        }
        [data-testid="stColumn"] {
          min-width: 0;
        }
        [data-testid="stDataFrame"] {
          border: 1px solid var(--line);
          border-radius: 6px;
          overflow: hidden;
        }
        .salpiri-map-heading {
          display: flex;
          justify-content: space-between;
          align-items: baseline;
          gap: .75rem;
          margin: .25rem .25rem .5rem;
        }
        .salpiri-stat-line {
          border: 1px solid var(--line);
          border-radius: 4px;
          background: #E7F0F5;
          padding: .45rem .65rem;
          color: var(--green);
          font-family: "JetBrains Mono", monospace;
          font-size: .75rem;
        }
        [data-testid="stMetric"] {
          background: var(--paper-light); border: 1px solid var(--line);
          border-radius: 12px; padding: 1rem;
        }
        .salpiri-kicker { color: var(--terracotta); font-family: "JetBrains Mono", monospace; letter-spacing: .08em; }
        .salpiri-card {
          background: var(--paper-light); border: 1px solid var(--line);
          border-radius: 12px; padding: 1rem; height: 100%;
        }
        .salpiri-source { color: #625D54; font-size: .85rem; }
        .salpiri-seal {
          display: inline-block; padding: .18rem .55rem; margin: .1rem;
          border-radius: 999px; border: 1px solid var(--line); background: #E7F0F5;
          font-size: .82rem;
        }
        @media (max-width: 640px) {
          [data-testid="stAppViewContainer"] > .main .block-container {
            padding: .6rem 16px 1.5rem;
          }
          h1 { font-size: 1.85rem !important; line-height: 1.25 !important; }
          [data-testid="stMetric"] { padding: .5rem; }
          [data-testid="stMetricLabel"] p { font-size: .72rem; white-space: normal; }
          [data-testid="stMetricValue"] { font-size: 1.35rem; }
          [data-testid="stRadio"] [role="radio"] { padding: .25rem .4rem; }
          .st-key-salpiri-public-metrics [data-testid="stHorizontalBlock"],
          .st-key-salpiri-expert-metrics [data-testid="stHorizontalBlock"],
          .st-key-salpiri-observation-filters [data-testid="stHorizontalBlock"],
          .st-key-salpiri-observation-layout [data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
          }
          .st-key-salpiri-public-metrics [data-testid="stColumn"],
          .st-key-salpiri-expert-metrics [data-testid="stColumn"],
          .st-key-salpiri-observation-filters [data-testid="stColumn"],
          .st-key-salpiri-observation-layout [data-testid="stColumn"] {
            flex: 1 1 100% !important;
            min-width: 100% !important;
            width: 100% !important;
          }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )