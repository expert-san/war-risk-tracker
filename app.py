import os
import sqlite3
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# 페이지 기본 설정
st.set_page_config(
    page_title="WWRI - 세계 전쟁 위험 모니터",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# DB 경로 설정
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(CURRENT_DIR, "data", "wwri.db")


def safe_read_sql(conn: sqlite3.Connection, query: str) -> pd.DataFrame:
    try:
        return pd.read_sql_query(query, conn)
    except Exception:
        return pd.DataFrame()


def load_data():
    if not os.path.exists(DB_PATH):
        return tuple(pd.DataFrame() for _ in range(8))

    conn = sqlite3.connect(DB_PATH)
    try:
        df_scores = safe_read_sql(conn, "SELECT * FROM risk_scores ORDER BY date ASC")
        df_alerts = safe_read_sql(conn, "SELECT * FROM alerts ORDER BY id DESC LIMIT 15")
        df_market = safe_read_sql(
            conn,
            "SELECT * FROM market_data WHERE date = (SELECT MAX(date) FROM market_data)"
        )
        df_conflict = safe_read_sql(
            conn,
            "SELECT * FROM conflict_data WHERE date = (SELECT MAX(date) FROM conflict_data)"
        )
        df_news = safe_read_sql(conn, "SELECT * FROM news_events ORDER BY id DESC LIMIT 25")
        df_military = safe_read_sql(conn, "SELECT * FROM military_events ORDER BY id DESC LIMIT 20")
        df_geo = safe_read_sql(conn, "SELECT * FROM geopolitical_data ORDER BY date DESC LIMIT 10")
        df_signals = safe_read_sql(conn, "SELECT * FROM threat_signals ORDER BY id DESC LIMIT 30")
    finally:
        conn.close()

    return df_scores, df_alerts, df_market, df_conflict, df_news, df_military, df_geo, df_signals


def add_risk_bands(fig: go.Figure, y_max: float = 100) -> None:
    """차트 배경에 위험 단계 구간 색상 밴드 추가"""
    bands = [
        (0, 20, "rgba(40, 167, 69, 0.06)", "안정"),
        (20, 40, "rgba(255, 193, 7, 0.08)", "관심"),
        (40, 60, "rgba(253, 126, 20, 0.09)", "주의"),
        (60, 80, "rgba(220, 53, 69, 0.09)", "경계"),
        (80, 100, "rgba(111, 66, 193, 0.09)", "심각"),
    ]
    for y0, y1, color, label in bands:
        fig.add_hrect(
            y0=y0, y1=min(y1, y_max),
            fillcolor=color, line_width=0, layer="below",
            annotation_text=label, annotation_position="top left",
            annotation_font_size=10, annotation_font_color="#666"
        )


def build_period_summary(df: pd.DataFrame, label: str) -> dict:
    if df.empty:
        return {"기간": label, "일수": 0, "평균": None, "최고": None, "최저": None, "변화": None}
    return {
        "기간": label,
        "일수": len(df),
        "평균": round(float(df["wwri_score"].mean()), 1),
        "최고": round(float(df["wwri_score"].max()), 1),
        "최저": round(float(df["wwri_score"].min()), 1),
        "변화": round(float(df["wwri_score"].iloc[-1] - df["wwri_score"].iloc[0]), 1)
    }


def make_trend_chart(df: pd.DataFrame, title: str, show_ma7: bool = False, show_ma30: bool = False) -> go.Figure:
    fig = go.Figure()
    if df.empty:
        fig.update_layout(title=f"{title} (데이터 없음)", height=360)
        return fig

    fig.add_trace(go.Scatter(
        x=df["date_dt"],
        y=df["wwri_score"],
        mode="lines+markers",
        name="일별 WWRI",
        line=dict(color="#1f77b4", width=2.5),
        marker=dict(size=6),
        hovertemplate="%{x|%Y-%m-%d}<br>WWRI: <b>%{y:.1f}점</b><extra></extra>"
    ))

    if show_ma7 and len(df) >= 3:
        ma7 = df["wwri_score"].rolling(window=7, min_periods=1).mean()
        fig.add_trace(go.Scatter(
            x=df["date_dt"],
            y=ma7,
            mode="lines",
            name="7일 이동평균",
            line=dict(color="#ff7f0e", width=2, dash="dash"),
            hovertemplate="%{x|%Y-%m-%d}<br>7일 평균: %{y:.1f}점<extra></extra>"
        ))

    if show_ma30 and len(df) >= 7:
        ma30 = df["wwri_score"].rolling(window=30, min_periods=1).mean()
        fig.add_trace(go.Scatter(
            x=df["date_dt"],
            y=ma30,
            mode="lines",
            name="30일 이동평균",
            line=dict(color="#d62728", width=2, dash="dot"),
            hovertemplate="%{x|%Y-%m-%d}<br>30일 평균: %{y:.1f}점<extra></extra>"
        ))

    add_risk_bands(fig)
    fig.update_layout(
        title=title,
        xaxis_title="날짜",
        yaxis_title="위험 점수 (0~100)",
        yaxis=dict(range=[0, 100]),
        height=380,
        margin=dict(l=20, r=20, t=45, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hovermode="x unified"
    )
    return fig


def make_quarterly_chart(df: pd.DataFrame) -> go.Figure:
    """분기별 평균·최고·최저 위험점수 비교 그래프"""
    if df.empty:
        return go.Figure()

    q_df = df.copy()
    q_df["quarter"] = q_df["date_dt"].dt.year.astype(str) + " Q" + q_df["date_dt"].dt.quarter.astype(str)
    agg = q_df.groupby("quarter", as_index=False).agg(
        avg_score=("wwri_score", "mean"),
        max_score=("wwri_score", "max"),
        min_score=("wwri_score", "min"),
        days=("wwri_score", "count")
    )

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=agg["quarter"],
        y=agg["avg_score"].round(1),
        name="분기 평균",
        marker_color="#2a9d8f",
        text=agg["avg_score"].round(1),
        textposition="outside",
        hovertemplate="%{x}<br>평균: <b>%{y:.1f}점</b><extra></extra>"
    ))
    fig.add_trace(go.Scatter(
        x=agg["quarter"],
        y=agg["max_score"].round(1),
        mode="markers+lines",
        name="분기 최고",
        line=dict(color="#dc3545", width=2, dash="dot"),
        marker=dict(size=10, symbol="triangle-up"),
        hovertemplate="%{x}<br>최고: <b>%{y:.1f}점</b><extra></extra>"
    ))
    fig.add_trace(go.Scatter(
        x=agg["quarter"],
        y=agg["min_score"].round(1),
        mode="markers+lines",
        name="분기 최저",
        line=dict(color="#28a745", width=2, dash="dot"),
        marker=dict(size=10, symbol="triangle-down"),
        hovertemplate="%{x}<br>최저: <b>%{y:.1f}점</b><extra></extra>"
    ))

    add_risk_bands(fig)
    fig.update_layout(
        title="분기별 WWRI 위험점수 비교 (평균 · 최고 · 최저)",
        xaxis_title="분기",
        yaxis_title="위험 점수 (0~100)",
        yaxis=dict(range=[0, 100]),
        height=380,
        margin=dict(l=20, r=20, t=45, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    return fig


def make_component_trend_chart(df: pd.DataFrame, title: str) -> go.Figure:
    """5대 세부 영역별 기간 추세 다중 선 그래프"""
    fig = go.Figure()
    if df.empty:
        return fig

    series_map = [
        ("conflict_score", "무력충돌 (30%)", "#e63946"),
        ("military_score", "군사동원 (25%)", "#f4a261"),
        ("geopolitical_score", "지정학 (20%)", "#8e44ad"),
        ("market_score", "금융·에너지 (15%)", "#2a9d8f"),
        ("defense_score", "방위산업 (10%)", "#264653"),
    ]
    for col, label, color in series_map:
        if col in df.columns:
            fig.add_trace(go.Scatter(
                x=df["date_dt"],
                y=df[col],
                mode="lines",
                name=label,
                line=dict(color=color, width=2)
            ))

    fig.update_layout(
        title=title,
        xaxis_title="날짜",
        yaxis_title="세부 점수 (0~100)",
        yaxis=dict(range=[0, 100]),
        height=320,
        margin=dict(l=20, r=20, t=40, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hovermode="x unified"
    )
    return fig


# --- UI 시작 ---
st.title("🌐 WORLD WAR RISK MONITOR")
st.caption("글로벌·국내 금융, 군사 행동, 6대 분쟁 지역, 사이버·핵·해상·외교 특수 신호를 누적·추적하는 시스템")

df_scores, df_alerts, df_market, df_conflict, df_news, df_military, df_geo, df_signals = load_data()

if df_scores.empty:
    st.warning("⚠️ 아직 축적된 데이터가 없습니다. 사이드바에서 수집 파이프라인을 실행해 주세요.")
    if st.sidebar.button("🚀 지금 데이터 수집 파이프라인 실행"):
        from src.main import run_pipeline
        with st.spinner("데이터를 수집하고 WWRI 위험도를 계산 중입니다..."):
            run_pipeline()
        st.success("데이터 수집 완료! 페이지를 새로고침합니다.")
        st.rerun()
    st.stop()

# 날짜 컬럼 변환 및 기간별 데이터 슬라이스
df_scores["date_dt"] = pd.to_datetime(df_scores["date"])
df_scores = df_scores.sort_values("date_dt").reset_index(drop=True)

latest = df_scores.iloc[-1]
latest_dt = latest["date_dt"]
score = float(latest["wwri_score"])
level = latest["risk_level"]

# 실제 누적 일수 기준으로 정확한 7일/30일 변화량 계산
df_7d = df_scores[df_scores["date_dt"] >= latest_dt - pd.Timedelta(days=6)]
df_30d = df_scores[df_scores["date_dt"] >= latest_dt - pd.Timedelta(days=29)]
df_365d = df_scores[df_scores["date_dt"] >= latest_dt - pd.Timedelta(days=364)]
current_quarter_mask = (
    (df_scores["date_dt"].dt.year == latest_dt.year)
    & (df_scores["date_dt"].dt.quarter == latest_dt.quarter)
)
df_cur_q = df_scores[current_quarter_mask]

calc_change_7d = round(score - float(df_7d["wwri_score"].iloc[0]), 1) if len(df_7d) >= 2 else 0.0
calc_change_30d = round(score - float(df_30d["wwri_score"].iloc[0]), 1) if len(df_30d) >= 2 else 0.0

# 최신 GPR 지수 추출
latest_gpr = None
if not df_geo.empty:
    gpr_rows = df_geo[df_geo["indicator_name"] == "GPR_Daily"]
    if not gpr_rows.empty:
        latest_gpr = float(gpr_rows.iloc[0]["value"])

# 1. 상단 핵심 요약 메트릭
col1, col2, col3, col4 = st.columns(4)

level_colors = {
    "안정": "#28a745",
    "관심": "#ffc107",
    "주의": "#fd7e14",
    "경계": "#dc3545",
    "심각": "#6f42c1"
}
badge_color = level_colors.get(level, "#6c757d")

with col1:
    st.metric(
        label="🛡️ 종합 전쟁 위험지수 (WWRI)",
        value=f"{score:.1f} 점",
        delta=f"{calc_change_7d:+.1f} 점 (최근 7일 변화)"
    )

with col2:
    st.markdown(f"""
    <div style="background-color: {badge_color}22; border-left: 5px solid {badge_color}; padding: 12px; border-radius: 5px;">
        <span style="font-size: 14px; color: #888;">현재 위험 판정</span><br>
        <b style="font-size: 24px; color: {badge_color};">{level} 단계</b>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.metric(
        label="📅 최근 갱신 일자",
        value=latest["date"],
        delta=f"{calc_change_30d:+.1f} 점 (최근 30일 변화)"
    )

with col4:
    if latest_gpr is not None:
        st.metric(
            label="🌍 합성 지정학 지수 (GPR 추정)",
            value=f"{latest_gpr:.1f}",
            delta=f"{latest_gpr - 100.0:+.1f} (평시 100 기준)",
            help="외부 공식 GPR 원천값이 아닌, 수집 뉴스 밀도와 VIX·유가 변동을 결합한 자체 합성 추정치입니다."
        )
    else:
        st.metric(label="⚠️ 최근 감지된 경고", value=f"{len(df_alerts)} 건")

st.divider()

# 2. 기간별 위험점수 추세 분석 (1주일 / 1개월 / 분기별 / 1년 / 한눈에 비교)
st.subheader("📈 기간별 전쟁 위험지수(WWRI) 한눈에 보기")

# 기간별 요약 표 먼저 표시
summary_rows = [
    build_period_summary(df_7d, "최근 1주일 (7일)"),
    build_period_summary(df_30d, "최근 1개월 (30일)"),
    build_period_summary(df_cur_q, f"현재 분기 ({latest_dt.year} Q{latest_dt.quarter})"),
    build_period_summary(df_365d, "최근 1년 (365일)"),
]
st.dataframe(
    pd.DataFrame(summary_rows),
    use_container_width=True,
    hide_index=True,
    column_config={
        "기간": st.column_config.TextColumn("기간"),
        "일수": st.column_config.NumberColumn("누적 일수", format="%d일"),
        "평균": st.column_config.NumberColumn("평균 점수", format="%.1f점"),
        "최고": st.column_config.NumberColumn("최고 점수", format="%.1f점"),
        "최저": st.column_config.NumberColumn("최저 점수", format="%.1f점"),
        "변화": st.column_config.NumberColumn("기간 내 변화", format="%+.1f점"),
    }
)

tab_1w, tab_1m, tab_q, tab_1y, tab_overview = st.tabs([
    "1주일 (7일)", "1개월 (30일)", "분기별 (Quarterly)", "1년 (365일)", "한눈에 비교"
])

with tab_1w:
    st.plotly_chart(make_trend_chart(df_7d, "최근 1주일 WWRI 추세"), use_container_width=True)
    st.plotly_chart(make_component_trend_chart(df_7d, "최근 1주일 5대 세부 영역 추세"), use_container_width=True)

with tab_1m:
    st.plotly_chart(make_trend_chart(df_30d, "최근 1개월 WWRI 추세 (7일 이동평균 포함)", show_ma7=True), use_container_width=True)
    st.plotly_chart(make_component_trend_chart(df_30d, "최근 1개월 5대 세부 영역 추세"), use_container_width=True)

with tab_q:
    st.plotly_chart(make_quarterly_chart(df_scores), use_container_width=True)
    q_comp = df_scores.copy()
    q_comp["quarter"] = q_comp["date_dt"].dt.year.astype(str) + " Q" + q_comp["date_dt"].dt.quarter.astype(str)
    q_agg = q_comp.groupby("quarter", as_index=False)[[
        "conflict_score", "military_score", "geopolitical_score", "market_score", "defense_score"
    ]].mean().round(1)
    q_melt = q_agg.melt(id_vars="quarter", var_name="영역", value_name="평균 점수")
    q_labels = {
        "conflict_score": "무력충돌(30%)",
        "military_score": "군사동원(25%)",
        "geopolitical_score": "지정학(20%)",
        "market_score": "금융·에너지(15%)",
        "defense_score": "방위산업(10%)",
    }
    q_melt["영역"] = q_melt["영역"].map(q_labels)
    fig_q_comp = px.bar(
        q_melt, x="quarter", y="평균 점수", color="영역", barmode="group",
        title="분기별 5대 세부 영역 평균 점수"
    )
    fig_q_comp.update_layout(height=320, yaxis=dict(range=[0, 100]), margin=dict(l=20, r=20, t=40, b=20))
    st.plotly_chart(fig_q_comp, use_container_width=True)

with tab_1y:
    total_days = len(df_365d)
    if total_days < 365:
        st.caption(f"ℹ️ 현재 누적 데이터가 **{total_days}일**입니다. 매일 데이터가 쌓이면서 365일 연간 추세가 자동으로 확장됩니다.")
    st.plotly_chart(
        make_trend_chart(df_365d, "최근 1년 WWRI 추세 (7일 · 30일 이동평균)", show_ma7=True, show_ma30=True),
        use_container_width=True
    )
    m_df = df_365d.copy()
    m_df["month"] = m_df["date_dt"].dt.strftime("%Y-%m")
    m_agg = m_df.groupby("month", as_index=False)["wwri_score"].mean().round(1)
    fig_m = px.bar(m_agg, x="month", y="wwri_score", text="wwri_score", title="월별 평균 WWRI 점수")
    fig_m.update_traces(textposition="outside", marker_color="#457b9d")
    fig_m.update_layout(height=300, yaxis=dict(range=[0, 100]), margin=dict(l=20, r=20, t=40, b=20))
    st.plotly_chart(fig_m, use_container_width=True)

with tab_overview:
    ov_l, ov_r = st.columns(2)
    with ov_l:
        st.plotly_chart(make_trend_chart(df_7d, "1주일 (7일)"), use_container_width=True)
        st.plotly_chart(make_quarterly_chart(df_scores), use_container_width=True)
    with ov_r:
        st.plotly_chart(make_trend_chart(df_30d, "1개월 (30일)", show_ma7=True), use_container_width=True)
        st.plotly_chart(make_trend_chart(df_365d, "1년 (누적 전체)", show_ma7=True, show_ma30=True), use_container_width=True)

st.divider()

# 3. 6대 글로벌 핫스팟 & 오늘의 5대 영역 점수
c_left, c_right = st.columns([3, 2])

with c_left:
    st.subheader("📍 6대 글로벌 핫스팟 상태")
    if not df_conflict.empty:
        st.dataframe(
            df_conflict[["region", "conflict_level", "incident_count", "notes"]].rename(
                columns={"region": "지역", "conflict_level": "위험 상태", "incident_count": "감지건수", "notes": "세부"}
            ),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("지역별 데이터 준비 중")

with c_right:
    st.subheader("⚖️ 현재 5대 세부 영역별 점수")
    categories = ["무력충돌(30%)", "군사동원(25%)", "지정학(20%)", "금융시장(15%)", "방위산업(10%)"]
    scores = [
        latest.get("conflict_score", 0),
        latest.get("military_score", 0),
        latest.get("geopolitical_score", 0),
        latest.get("market_score", 0),
        latest.get("defense_score", 0)
    ]
    fig_bar = go.Figure(go.Bar(
        x=scores,
        y=categories,
        orientation='h',
        marker=dict(color=['#e63946', '#f4a261', '#8e44ad', '#2a9d8f', '#264653'])
    ))
    fig_bar.update_layout(height=250, margin=dict(l=10, r=10, t=10, b=10), xaxis=dict(range=[0, 100]))
    st.plotly_chart(fig_bar, use_container_width=True)

st.divider()

# 4. 신규: 특수 전쟁 전조 신호 모니터 (6대 비대칭·인프라·핵·해상·외교·영공·여행경보)
st.subheader("🔎 특수 전쟁 전조 신호 모니터 (6대 조기 경보)")
signal_labels = {
    "cyber_warfare": "사이버전·인프라",
    "nuclear_cbrn": "핵·화생방",
    "maritime_chokepoint": "해상요충지 봉쇄",
    "diplomatic_sanctions": "외교단절·제재",
    "airspace_closure": "영공 폐쇄·NOTAM",
    "travel_advisory": "공식 여행경보"
}
if not df_signals.empty:
    s_cols = st.columns(3)
    for idx, (stype, slabel) in enumerate(signal_labels.items()):
        sub_s = df_signals[df_signals["signal_type"] == stype]
        severe_n = int((sub_s["severity"] == "심각").sum()) if not sub_s.empty else 0
        with s_cols[idx % 3]:
            st.metric(label=slabel, value=f"{len(sub_s)}건", delta=f"심각 {severe_n}건" if severe_n else "심각 0건")

    df_sig_disp = df_signals.copy()
    df_sig_disp["signal_type"] = df_sig_disp["signal_type"].map(lambda x: signal_labels.get(x, x))
    st.dataframe(
        df_sig_disp[["date", "signal_type", "region", "severity", "description", "source"]].rename(
            columns={"date": "일자", "signal_type": "신호 유형", "region": "지역", "severity": "심각도", "description": "내용", "source": "출처"}
        ),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("아직 수집된 특수 전쟁 전조 신호가 없습니다. 다음 수집 실행부터 자동으로 기록됩니다.")

st.divider()

# 5. 확장된 시장 지표(5개 탭 분리) & 최근 경고
c_market, c_alert = st.columns([3, 2])

with c_market:
    st.subheader("📊 글로벌·국내 방산, 원자재, 식량·해운·반도체 및 거시 지표")
    if not df_market.empty:
        rename_cols = {
            "name": "항목", "price": "현재가",
            "change_1d": "1일(%)", "change_7d": "7일(%)", "change_30d": "30일(%)"
        }
        tab_all, tab_def, tab_cmd, tab_supply, tab_macro = st.tabs([
            "전체", "방산주 (미·한·유럽·일)", "에너지·원자재", "식량·해운·반도체", "환율·금리·VIX"
        ])

        with tab_all:
            st.dataframe(df_market[["name", "price", "change_1d", "change_7d", "change_30d"]].rename(columns=rename_cols), use_container_width=True, hide_index=True)
        with tab_def:
            sub = df_market[df_market["category"].isin(["defense", "defense_us", "defense_kr", "defense_eu", "defense_jp"])]
            st.dataframe(sub[["name", "price", "change_1d", "change_7d", "change_30d"]].rename(columns=rename_cols), use_container_width=True, hide_index=True)
        with tab_cmd:
            sub = df_market[df_market["category"].isin(["oil", "energy", "gold", "commodities"])]
            st.dataframe(sub[["name", "price", "change_1d", "change_7d", "change_30d"]].rename(columns=rename_cols), use_container_width=True, hide_index=True)
        with tab_supply:
            sub = df_market[df_market["category"].isin(["agriculture", "shipping", "semiconductor"])]
            if not sub.empty:
                st.dataframe(sub[["name", "price", "change_1d", "change_7d", "change_30d"]].rename(columns=rename_cols), use_container_width=True, hide_index=True)
            else:
                st.info("식량·해운·반도체 지표는 다음 수집 실행부터 표시됩니다.")
        with tab_macro:
            sub = df_market[df_market["category"].isin(["fx", "fx_kr", "fx_tw", "fx_safe", "credit", "volatility", "bonds", "benchmark", "benchmark_kr", "benchmark_jp"])]
            st.dataframe(sub[["name", "price", "change_1d", "change_7d", "change_30d"]].rename(columns=rename_cols), use_container_width=True, hide_index=True)
    else:
        st.info("시장 데이터 준비 중")

with c_alert:
    st.subheader("🔔 감지된 경고 및 이상 신호")
    if not df_alerts.empty:
        for _, alert in df_alerts.iterrows():
            with st.expander(f"[{alert['alert_level']}] {alert['title']} ({alert['date']})", expanded=True):
                st.write(alert.get("description", ""))
                st.markdown(f"```\n{alert.get('triggers', '')}\n```")
    else:
        st.success("최근 발생한 이상 신호가 없습니다. 평온한 상태입니다.")

# 6. 감지된 군사적 움직임 (military_events)
st.divider()
st.subheader("🎖️ 최근 감지된 군사적 움직임 (병력 이동·훈련·배치·교전)")
if not df_military.empty:
    event_labels = {
        "evacuation": "🚨 미군가족/비전투원 철수(NEO)",
        "troop_movement": "병력 이동",
        "exercise": "군사 훈련",
        "mobilization": "동원령",
        "deployment": "무기/전력 배치",
        "combat_action": "교전/공습"
    }
    df_mil_disp = df_military.copy()
    df_mil_disp["event_type"] = df_mil_disp["event_type"].map(lambda x: event_labels.get(x, x))
    st.dataframe(
        df_mil_disp[["date", "region", "event_type", "severity", "description", "source"]].rename(
            columns={"date": "일자", "region": "지역", "event_type": "유형", "severity": "심각도", "description": "내용", "source": "출처"}
        ),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("아직 기록된 군사적 움직임 이벤트가 없습니다.")

# 7. 수집된 주요 뉴스
st.divider()
st.subheader("📰 최근 감지된 군사·분쟁 주요 뉴스 (영문/한국어)")
if not df_news.empty:
    for _, item in df_news.iterrows():
        st.markdown(f"- **[{item['source']}]** [{item['title']}]({item['link']}) ({item['date']}) — *태그: {item.get('keywords', '')}*")
