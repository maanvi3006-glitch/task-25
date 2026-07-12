"""
dashboard.py
============
PlaceMux — Go-Live Launch Monitoring Dashboard (Streamlit + Plotly).

Run:
    streamlit run dashboard.py

Sections:
    - Sidebar filters (date range, company, industry, college, branch,
      role, subscription plan) + auto-refresh control
    - Executive Summary KPI cards + Launch Health Score
    - Alert System (red warning boxes for breached thresholds)
    - Trend charts (users, revenue, jobs, applications, funnels, logins,
      growth, activity heatmap)
    - Analytics leaderboards (top companies, colleges, industries, etc.)
"""

from datetime import datetime, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import config as cfg
import metrics_engine as me
import alerts as alert_engine
from utils import run_query

# ---------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------
st.set_page_config(
    page_title=cfg.APP_TITLE,
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

HEALTH_COLORS = {
    "Excellent": "#16a34a",
    "Good": "#65a30d",
    "Average": "#d97706",
    "Critical": "#dc2626",
}


def inject_css():
    st.markdown("""
        <style>
        .kpi-card {
            background: #ffffff;
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            padding: 16px 18px;
            box-shadow: 0 1px 2px rgba(0,0,0,0.04);
        }
        .kpi-label { font-size: 0.80rem; color: #6b7280; font-weight: 600; text-transform: uppercase; letter-spacing: .03em;}
        .kpi-value { font-size: 1.6rem; color: #111827; font-weight: 700; margin-top: 2px;}
        .alert-box-critical {
            background: #fee2e2; border-left: 6px solid #dc2626;
            padding: 12px 16px; border-radius: 6px; margin-bottom: 10px;
        }
        .alert-box-warning {
            background: #fef3c7; border-left: 6px solid #d97706;
            padding: 12px 16px; border-radius: 6px; margin-bottom: 10px;
        }
        .alert-title { font-weight: 700; color: #111827; }
        .alert-message { color: #374151; font-size: 0.92rem; }
        .health-badge {
            display: inline-block; padding: 6px 16px; border-radius: 999px;
            color: white; font-weight: 700; font-size: 1rem;
        }
        </style>
    """, unsafe_allow_html=True)


# ---------------------------------------------------------------------
# Sidebar: filters + auto refresh
# ---------------------------------------------------------------------
def render_sidebar():
    st.sidebar.title("🚀 PlaceMux")
    st.sidebar.caption("Go-Live Launch Monitoring")
    st.sidebar.divider()

    st.sidebar.subheader("Filters")

    min_date = (datetime.now() - timedelta(days=cfg.LAUNCH_WINDOW_DAYS)).date()
    max_date = datetime.now().date()
    date_range = st.sidebar.date_input(
        "Date Range", value=(min_date, max_date), min_value=min_date, max_value=max_date
    )

    industries = ["All"] + sorted(run_query("SELECT DISTINCT industry FROM companies")["industry"].tolist())
    industry = st.sidebar.selectbox("Industry", industries)

    company_query = "SELECT DISTINCT company_name FROM companies"
    if industry != "All":
        company_query += f" WHERE industry = '{industry}'"
    companies = ["All"] + sorted(run_query(company_query)["company_name"].tolist())
    company = st.sidebar.selectbox("Company", companies)

    colleges = ["All"] + sorted(run_query("SELECT DISTINCT college FROM students")["college"].tolist())
    college = st.sidebar.selectbox("College", colleges)

    branches = ["All"] + sorted(run_query("SELECT DISTINCT branch FROM students")["branch"].tolist())
    branch = st.sidebar.selectbox("Branch", branches)

    roles = ["All"] + sorted(run_query("SELECT DISTINCT role FROM jobs")["role"].tolist())
    role = st.sidebar.selectbox("Job Role", roles)

    plans = ["All"] + sorted(run_query("SELECT DISTINCT subscription_plan FROM companies")["subscription_plan"].tolist())
    plan = st.sidebar.selectbox("Subscription Plan", plans)

    st.sidebar.divider()
    st.sidebar.subheader("Live Monitoring")
    auto_refresh = st.sidebar.checkbox("Auto-refresh", value=False)
    interval = st.sidebar.number_input(
        "Refresh interval (seconds)", min_value=10, max_value=300,
        value=cfg.AUTO_REFRESH_SECONDS, step=5
    )
    if st.sidebar.button("🔄 Refresh Now"):
        st.rerun()

    st.sidebar.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    return {
        "date_range": date_range,
        "industry": industry,
        "company": company,
        "college": college,
        "branch": branch,
        "role": role,
        "plan": plan,
        "auto_refresh": auto_refresh,
        "interval": interval,
    }


# ---------------------------------------------------------------------
# Executive Summary
# ---------------------------------------------------------------------
def kpi_card(col, label, value):
    with col:
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-label">{label}</div>'
            f'<div class="kpi-value">{value}</div></div>',
            unsafe_allow_html=True,
        )


def render_executive_summary():
    st.subheader("📊 Executive Summary")
    totals = me.executive_summary_totals()

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    kpi_card(c1, "Total Users", f"{totals['total_users']:,}")
    kpi_card(c2, "Total Companies", f"{totals['total_companies']:,}")
    kpi_card(c3, "Jobs Posted", f"{totals['jobs_posted']:,}")
    kpi_card(c4, "Applications", f"{totals['applications']:,}")
    kpi_card(c5, "Revenue", f"₹{totals['total_revenue']/1e7:,.2f} Cr")
    kpi_card(c6, "Active Users (7d)", f"{totals['active_users_7d']:,}")

    st.write("")
    render_health_score()


def render_health_score():
    health = me.launch_health_score()
    score, label, components = health["score"], health["label"], health["components"]
    color = HEALTH_COLORS.get(label, "#6b7280")

    col1, col2 = st.columns([1, 2])
    with col1:
        st.markdown("##### Launch Health Score")
        st.markdown(
            f'<div style="font-size:3rem;font-weight:800;color:{color};">{score:.1f}</div>'
            f'<span class="health-badge" style="background:{color};">{label}</span>',
            unsafe_allow_html=True,
        )
        st.caption("30% User Activity · 30% Revenue · 20% Job Activity · 20% Platform Stability")

    with col2:
        fig = go.Figure(go.Bar(
            x=list(components.values()),
            y=["User Activity", "Revenue", "Job Activity", "Platform Stability"],
            orientation="h",
            marker_color=[color] * 4,
            text=[f"{v:.1f}" for v in components.values()],
            textposition="outside",
        ))
        fig.update_layout(
            height=220, margin=dict(l=10, r=10, t=10, b=10),
            xaxis=dict(range=[0, 110], title="Score"),
            plot_bgcolor="white",
        )
        st.plotly_chart(fig, use_container_width=True)


# ---------------------------------------------------------------------
# Alert System
# ---------------------------------------------------------------------
def render_alerts():
    st.subheader("🚨 Alert System")
    active = alert_engine.get_active_alerts()
    if not active:
        st.success("✅ All monitored KPIs are within healthy thresholds. No active alerts.")
        return
    for a in active:
        css_class = "alert-box-critical" if a["severity"] == "critical" else "alert-box-warning"
        icon = "🔴" if a["severity"] == "critical" else "🟠"
        st.markdown(
            f'<div class="{css_class}">'
            f'<div class="alert-title">{icon} {a["title"]}</div>'
            f'<div class="alert-message">{a["message"]}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------
def render_charts():
    st.subheader("📈 Launch Trends")

    tab1, tab2, tab3, tab4 = st.tabs(
        ["User & Revenue", "Jobs & Applications", "Funnels", "Growth & Activity"]
    )

    with tab1:
        col1, col2 = st.columns(2)
        with col1:
            df = me.daily_active_users_trend(30)
            fig = px.line(df, x="date", y="active_users", markers=True,
                           title="Daily Active Users (Last 30 Days)")
            fig.update_traces(line_color="#2563eb")
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            df = me.revenue_trend(30)
            fig = px.area(df, x="date", y="revenue", title="Revenue Trend (Last 30 Days)")
            fig.update_traces(line_color="#16a34a")
            st.plotly_chart(fig, use_container_width=True)

        df = me.login_trend(30)
        fig = px.bar(df, x="date", y=["successful_logins", "failed_logins"],
                      title="Login Trend (Success vs Failed)", barmode="stack")
        st.plotly_chart(fig, use_container_width=True)

    with tab2:
        col1, col2 = st.columns(2)
        with col1:
            df = me.job_posting_trend(30)
            fig = px.bar(df, x="date", y="jobs_posted", title="Job Posting Trend")
            fig.update_traces(marker_color="#7c3aed")
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            df = me.applications_trend(30)
            fig = px.line(df, x="date", y="applications", markers=True,
                           title="Applications Trend")
            fig.update_traces(line_color="#ea580c")
            st.plotly_chart(fig, use_container_width=True)

    with tab3:
        col1, col2 = st.columns(2)
        with col1:
            df = me.interview_funnel()
            fig = go.Figure(go.Funnel(y=df["stage"], x=df["count"],
                                        marker={"color": "#0ea5e9"}))
            fig.update_layout(title="Interview / Hiring Funnel")
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            df = me.offer_funnel()
            fig = px.pie(df, names="stage", values="count", title="Offer Status Breakdown",
                          hole=0.45)
            st.plotly_chart(fig, use_container_width=True)

    with tab4:
        df = me.platform_growth_trend(30)
        fig = px.line(df, x="date", y=["new_students", "new_companies", "jobs_posted"],
                       title="Platform Growth Trend", markers=True)
        st.plotly_chart(fig, use_container_width=True)

        heat = me.activity_heatmap_data(30)
        if not heat.empty:
            order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
            pivot = heat.pivot(index="day_of_week", columns="hour", values="count").reindex(order)
            fig = px.imshow(pivot, aspect="auto", color_continuous_scale="Blues",
                              title="Activity Heatmap (Day of Week × Hour)")
            st.plotly_chart(fig, use_container_width=True)


# ---------------------------------------------------------------------
# Analytics leaderboards
# ---------------------------------------------------------------------
def render_analytics():
    st.subheader("🏆 Analytics & Leaderboards")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Top Growing Companies (14d)**")
        st.dataframe(me.top_growing_companies(10), use_container_width=True, hide_index=True)
    with col2:
        st.markdown("**Most Active Colleges**")
        st.dataframe(me.most_active_colleges(10), use_container_width=True, hide_index=True)

    col3, col4 = st.columns(2)
    with col3:
        st.markdown("**Highest Hiring Companies**")
        st.dataframe(me.highest_hiring_companies(10), use_container_width=True, hide_index=True)
    with col4:
        st.markdown("**Best Performing Industries**")
        st.dataframe(me.best_performing_industries(10), use_container_width=True, hide_index=True)

    col5, col6 = st.columns(2)
    with col5:
        st.markdown("**Revenue Leaderboard**")
        df = me.revenue_leaderboard(10)
        df["total_revenue"] = df["total_revenue"].map(lambda v: f"₹{v:,.0f}")
        st.dataframe(df, use_container_width=True, hide_index=True)
    with col6:
        st.markdown("**Recent Platform Events**")
        st.dataframe(me.recent_platform_events(10), use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------
def main():
    inject_css()
    filters = render_sidebar()

    st.title(cfg.APP_TITLE)
    st.caption(
        "Real-time simulated monitoring of marketplace launch health — "
        "user activity, revenue, marketplace throughput, and platform stability."
    )

    render_executive_summary()
    st.divider()
    render_alerts()
    st.divider()
    render_charts()
    st.divider()
    render_analytics()

    if filters["auto_refresh"]:
        st.caption(f"Auto-refresh is ON — refreshing every {filters['interval']}s.")
        import time
        time.sleep(filters["interval"])
        st.rerun()


if __name__ == "__main__":
    main()
