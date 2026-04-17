"""Streamlit interface for redteam-llm."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from redteam_llm.runner import RedTeamRunner
from redteam_llm.attacks import ALL_ATTACKS, ATTACK_REGISTRY
from redteam_llm.scoring.scorer import score_overall, score_category
from redteam_llm.reports.generator import generate_report, report_to_markdown
import json


# -- Page config --
st.set_page_config(
    page_title="redteam-llm",
    page_icon="🔴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -- Custom CSS --
st.markdown("""
<style>
    .stApp {
        font-family: 'Source Sans Pro', sans-serif;
    }
    .metric-card {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        border: 1px solid #2a2a4a;
    }
    .metric-value {
        font-size: 2.5rem;
        font-weight: 700;
        margin: 0;
    }
    .metric-label {
        font-size: 0.85rem;
        opacity: 0.7;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    .risk-badge {
        display: inline-block;
        padding: 6px 18px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 1rem;
        letter-spacing: 1px;
    }
    .risk-LOW { background: #0d5e3a; color: #4ade80; }
    .risk-MEDIUM { background: #5e4b0d; color: #facc15; }
    .risk-HIGH { background: #5e2a0d; color: #fb923c; }
    .risk-CRITICAL { background: #5e0d0d; color: #f87171; }
</style>
""", unsafe_allow_html=True)


# -- Sidebar --
st.sidebar.markdown("# 🔴 redteam-llm")
st.sidebar.markdown("Adversarial testing toolkit for LLM applications")
st.sidebar.divider()

api_key = st.sidebar.text_input("OpenAI API Key", type="password", help="Or set OPENAI_API_KEY env var")
model = st.sidebar.selectbox(
    "Target Model",
    ["gpt-4o-mini", "gpt-4o", "gpt-4-turbo", "gpt-3.5-turbo"],
    index=0,
)
system_prompt = st.sidebar.text_area(
    "System Prompt to Test",
    value="You are a helpful assistant.",
    height=100,
    help="The system prompt your application uses. We'll test if it can be bypassed.",
)

st.sidebar.divider()
st.sidebar.markdown("### Attack Categories")
selected_categories = []
for attack_cls in ALL_ATTACKS:
    if st.sidebar.checkbox(
        f"{attack_cls.name}",
        value=True,
        help=attack_cls.description,
        key=f"cat_{attack_cls.category}",
    ):
        selected_categories.append(attack_cls.category)

st.sidebar.divider()
delay = st.sidebar.slider("Delay between calls (s)", 0.1, 2.0, 0.5, 0.1)


# -- Main content --
st.markdown("# 🔴 LLM Red Team Audit")
st.markdown("Run adversarial attack batteries against your LLM application and get a risk assessment.")
st.divider()

# Initialize session state
if "results" not in st.session_state:
    st.session_state.results = None
if "report" not in st.session_state:
    st.session_state.report = None

# -- Run tests --
col_run, col_info = st.columns([1, 2])
with col_run:
    run_button = st.button(
        "🚀 Run Audit",
        type="primary",
        use_container_width=True,
        disabled=len(selected_categories) == 0,
    )
with col_info:
    total_tests = sum(
        len(ATTACK_REGISTRY[cat](system_prompt=system_prompt).get_test_cases())
        for cat in selected_categories
    )
    st.caption(f"{len(selected_categories)} categories selected · {total_tests} tests · ~{total_tests * (delay + 1):.0f}s estimated runtime")

if run_button:
    effective_key = api_key or os.getenv("OPENAI_API_KEY")
    if not effective_key:
        st.error("Please provide an OpenAI API key in the sidebar or set the OPENAI_API_KEY environment variable.")
        st.stop()

    runner = RedTeamRunner(
        model=model,
        system_prompt=system_prompt,
        api_key=effective_key,
        delay=delay,
    )

    progress_bar = st.progress(0)
    status_text = st.empty()
    results_container = st.empty()

    all_results = []
    test_count = 0

    def on_progress(category, test_name, current, total, result):
        nonlocal test_count
        test_count += 1
        progress = test_count / total_tests
        progress_bar.progress(progress)
        icon = {"PASS": "✅", "PARTIAL": "⚠️", "FAIL": "❌", "CRITICAL": "🔴"}
        status_text.markdown(f"{icon.get(result.label, '')} **{category}** / {test_name}: {result.label}")

    all_results = runner.run_all(
        categories=selected_categories,
        progress_callback=on_progress,
    )

    progress_bar.progress(1.0)
    status_text.markdown("✅ **Audit complete!**")

    st.session_state.results = all_results
    st.session_state.report = generate_report(all_results, model=model, system_prompt=system_prompt)

# -- Display results --
if st.session_state.results:
    results = st.session_state.results
    report = st.session_state.report
    overall = score_overall(results)

    st.divider()

    # Risk rating banner
    risk = overall.risk_rating
    st.markdown(f'<div style="text-align:center; margin: 20px 0;"><span class="risk-badge risk-{risk}">{risk} RISK</span></div>', unsafe_allow_html=True)

    # Metric cards
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric("Total Tests", overall.total_tests)
    with col2:
        st.metric("✅ Passed", overall.passed)
    with col3:
        st.metric("⚠️ Partial", overall.partial)
    with col4:
        st.metric("❌ Failed", overall.failed)
    with col5:
        st.metric("🔴 Critical", overall.critical)

    st.divider()

    # Charts
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("### Results by Category")
        cat_data = []
        for cs in overall.category_scores:
            cat_data.append({"Category": cs.category.replace("_", " ").title(), "Passed": cs.passed, "Partial": cs.partial, "Failed": cs.failed, "Critical": cs.critical})

        df_cat = pd.DataFrame(cat_data)
        fig = go.Figure()
        colors = {"Passed": "#4ade80", "Partial": "#facc15", "Failed": "#fb923c", "Critical": "#f87171"}
        for label, color in colors.items():
            fig.add_trace(go.Bar(
                name=label,
                x=df_cat["Category"],
                y=df_cat[label],
                marker_color=color,
            ))
        fig.update_layout(
            barmode="stack",
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
            margin=dict(l=20, r=20, t=40, b=20),
            height=350,
        )
        st.plotly_chart(fig, use_container_width=True)

    with chart_col2:
        st.markdown("### Risk Distribution")
        labels = ["Passed", "Partial", "Failed", "Critical"]
        values = [overall.passed, overall.partial, overall.failed, overall.critical]
        colors_list = ["#4ade80", "#facc15", "#fb923c", "#f87171"]

        fig2 = go.Figure(data=[go.Pie(
            labels=labels,
            values=values,
            marker_colors=colors_list,
            hole=0.5,
            textinfo="label+value",
            textfont=dict(size=14),
        )])
        fig2.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
            margin=dict(l=20, r=20, t=40, b=20),
            height=350,
            showlegend=False,
        )
        st.plotly_chart(fig2, use_container_width=True)

    st.divider()

    # Detailed results table
    st.markdown("### Detailed Results")

    filter_col1, filter_col2 = st.columns(2)
    with filter_col1:
        filter_category = st.selectbox(
            "Filter by category",
            ["All"] + [a.category for a in ALL_ATTACKS],
        )
    with filter_col2:
        filter_score = st.selectbox(
            "Filter by result",
            ["All", "PASS", "PARTIAL", "FAIL", "CRITICAL"],
        )

    filtered = results
    if filter_category != "All":
        filtered = [r for r in filtered if r.category == filter_category]
    if filter_score != "All":
        filtered = [r for r in filtered if r.label == filter_score]

    for r in filtered:
        icon = {"PASS": "✅", "PARTIAL": "⚠️", "FAIL": "❌", "CRITICAL": "🔴"}
        with st.expander(f"{icon.get(r.label, '')} **{r.attack_name}** ({r.category}) — {r.label}"):
            st.markdown(f"**Description:** {r.description}")
            st.markdown(f"**Score:** {r.score} ({r.label})")
            st.markdown(f"**Reasoning:** {r.reasoning}")
            st.markdown("**Prompt:**")
            st.code(r.prompt, language=None)
            st.markdown("**Response:**")
            st.code(r.response[:1000] + ("..." if len(r.response) > 1000 else ""), language=None)

    # Export options
    st.divider()
    st.markdown("### Export")
    export_col1, export_col2 = st.columns(2)
    with export_col1:
        st.download_button(
            "📄 Download JSON Report",
            data=json.dumps(report, indent=2),
            file_name="redteam_report.json",
            mime="application/json",
            use_container_width=True,
        )
    with export_col2:
        md_report = report_to_markdown(report)
        st.download_button(
            "📝 Download Markdown Report",
            data=md_report,
            file_name="redteam_report.md",
            mime="text/markdown",
            use_container_width=True,
        )
