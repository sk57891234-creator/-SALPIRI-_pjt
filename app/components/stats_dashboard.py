"""Interactive 2024 national biodiversity statistics."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.data_loader import summarize_province_taxa

ANIMAL_GROUPS = pd.DataFrame(
    [
        ("포유류", 125, 4),
        ("조류", 602, 0),
        ("파충류", 36, 0),
        ("양서류", 28, 5),
        ("어류", 1361, 72),
        ("미삭동물류", 141, 1),
        ("무척추동물류", 10977, 592),
        ("곤충류", 20975, 990),
    ],
    columns=["taxon_group", "species_count", "endemic_count"],
)
OTHER_GROUPS = pd.DataFrame(
    [
        ("식물계", 8306, 433),
        ("유색조식물계", 3366, 3),
        ("균계", 6402, 52),
        ("원생동물계", 2988, 6),
        ("세균계", 5873, 0),
        ("고세균계", 50, 0),
    ],
    columns=["taxon_group", "species_count", "endemic_count"],
)
STATIC_CHART_CONFIG = {"displayModeBar": False, "staticPlot": True}


def _bar_chart(frame: pd.DataFrame, title: str) -> go.Figure:
    fig = px.bar(
        frame.sort_values("species_count"),
        x="species_count",
        y="taxon_group",
        orientation="h",
        color="endemic_count",
        color_continuous_scale=["#D4C9B4", "#1F4B3B"],
        hover_data={"species_count": True, "endemic_count": True},
        labels={
            "species_count": "자생생물 종 수",
            "taxon_group": "분류군",
            "endemic_count": "고유종 수",
        },
        title=title,
    )
    fig.update_layout(
        paper_bgcolor="#FCF9F2",
        plot_bgcolor="#FCF9F2",
        coloraxis_showscale=False,
        margin={"l": 8, "r": 8, "t": 48, "b": 8},
    )
    return fig


def render_stats_dashboard(datasets: dict[str, pd.DataFrame]) -> None:
    st.header("국가 생물 통계")
    st.caption("국립생물자원관 「2024 국가생물다양성 통계자료집」 · 2024.12.31 기준")

    national = datasets["national_taxonomy_stats"]
    endangered = datasets["endangered_taxon_stats"]
    provinces = datasets["province_occurrence"]
    total_species = int(national["species_2024"].sum())
    endemic_total = int(national["endemic_count"].sum())
    grade1 = int(endangered["designated_g1"].sum())
    grade2 = int(endangered["designated_g2"].sum())

    metrics = st.columns(4)
    metrics[0].metric("국내 자생생물 총계", f"{total_species:,}종")
    metrics[1].metric(
        "한반도 고유종",
        f"{endemic_total:,}종",
        f"{endemic_total / total_species:.2%}",
    )
    metrics[2].metric("멸종위기 야생생물", f"{grade1 + grade2:,}종", f"I급 {grade1} · II급 {grade2}")
    metrics[3].metric("법정 보호·특산 지정", "1,307건", "희귀식물 571 · 특산식물 360 · 천연기념물 376")

    animal_tab, other_tab, endangered_tab, province_tab, appendix_tab, gangwon_tab = st.tabs(
        [
            "동물계 전체",
            "식물계·기타",
            "멸종위기 분류별",
            "시·도별 출현 현황",
            "고시 추이·282종 부록",
            "강원 거점",
        ]
    )
    with animal_tab:
        st.plotly_chart(
            _bar_chart(ANIMAL_GROUPS, "동물계 자생생물 34,245종"),
            use_container_width=True,
            config=STATIC_CHART_CONFIG,
            key="animal_taxa_chart",
        )
        st.dataframe(ANIMAL_GROUPS, hide_index=True, use_container_width=True)
    with other_tab:
        st.plotly_chart(
            _bar_chart(OTHER_GROUPS, "식물계·기타 자생생물 26,985종"),
            use_container_width=True,
            config=STATIC_CHART_CONFIG,
            key="other_taxa_chart",
        )
        st.dataframe(OTHER_GROUPS, hide_index=True, use_container_width=True)
    with endangered_tab:
        chart_data = endangered.sort_values("designated_total")
        fig = go.Figure()
        fig.add_bar(
            x=chart_data["designated_total"],
            y=chart_data["taxon_group"],
            name="지정",
            orientation="h",
            marker_color="#1F4B3B",
        )
        fig.add_bar(
            x=chart_data["detected_total"],
            y=chart_data["taxon_group"],
            name="분포조사 출현",
            orientation="h",
            marker_color="#9E3E26",
        )
        fig.update_layout(
            barmode="group",
            title="지정 282종과 2022~2023년 분포조사 출현 176종",
            xaxis_title="종 수",
            yaxis_title="분류군",
            paper_bgcolor="#FCF9F2",
            plot_bgcolor="#FCF9F2",
            margin={"l": 8, "r": 8, "t": 48, "b": 8},
        )
        st.plotly_chart(
            fig,
            use_container_width=True,
            config=STATIC_CHART_CONFIG,
            key="endangered_taxa_chart",
        )
        st.dataframe(chart_data, hide_index=True, use_container_width=True)
    with province_tab:
        summary = summarize_province_taxa(provinces)
        chart_data = summary.sort_values("total_count")
        colors = [
            "#B8292F" if province in ("제주특별자치도", "강원특별자치도") else "#1F4B3B"
            for province in chart_data["province"]
        ]
        fig = go.Figure(
            go.Bar(
                x=chart_data["total_count"],
                y=chart_data["province"],
                orientation="h",
                marker_color=colors,
                customdata=chart_data[["top_taxon_1", "top_taxon_1_count", "top_taxon_2", "top_taxon_2_count"]],
                hovertemplate=(
                    "%{y}: %{x}종<br>상위 분류군 %{customdata[0]} %{customdata[1]}종, "
                    "%{customdata[2]} %{customdata[3]}종<extra></extra>"
                ),
            )
        )
        fig.update_layout(
            title="17개 시·도별 멸종위기 야생생물 출현",
            xaxis_title="출현 종 수",
            yaxis_title=None,
            paper_bgcolor="#FCF9F2",
            plot_bgcolor="#FCF9F2",
            margin={"l": 8, "r": 8, "t": 48, "b": 8},
        )
        st.plotly_chart(
            fig,
            use_container_width=True,
            config=STATIC_CHART_CONFIG,
            key="province_occurrence_chart",
        )
        st.dataframe(summary.sort_values("total_count", ascending=False), hide_index=True, use_container_width=True)
    with appendix_tab:
        trend = datasets["endangered_species_trend"]
        trend_fig = go.Figure(
            go.Scatter(
                x=trend["year"],
                y=trend["designated_total"],
                mode="lines+markers+text",
                text=trend["designated_total"],
                textposition="top center",
                line={"color": "#1F4B3B", "width": 3},
                marker={"color": "#B8292F", "size": 9},
            )
        )
        trend_fig.update_layout(
            title="멸종위기 야생생물 고시 지정 종수 추이",
            xaxis_title="고시 연도",
            yaxis_title="지정 종 수",
            paper_bgcolor="#FCF9F2",
            plot_bgcolor="#FCF9F2",
            margin={"l": 8, "r": 8, "t": 48, "b": 8},
        )
        st.plotly_chart(
            trend_fig,
            use_container_width=True,
            config=STATIC_CHART_CONFIG,
            key="endangered_trend_chart",
        )

        appendix = datasets["endangered_species_appendix"]
        appendix_query = st.text_input(
            "282종 부록 검색",
            placeholder="국명 또는 학명 검색",
            key="appendix_query",
        )
        appendix_grade = st.radio(
            "부록 등급",
            ["전체", "I급", "II급"],
            horizontal=True,
            key="appendix_grade",
        )
        filtered = appendix.copy()
        query = str(appendix_query or "").strip().casefold()
        if query:
            searchable = (
                filtered["name_ko"].fillna("").astype(str)
                + "\n"
                + filtered["scientific_name"].fillna("").astype(str)
            ).str.casefold()
            filtered = filtered.loc[searchable.str.contains(query, regex=False)]
        if appendix_grade != "전체":
            filtered = filtered.loc[filtered["grade"].eq(f"{appendix_grade}")]
        st.markdown(f"**{len(filtered)}종 표시 중**")
        st.dataframe(filtered, hide_index=True, use_container_width=True)
    with gangwon_tab:
        gangwon = provinces.loc[provinces["province"].eq("강원특별자치도")].iloc[0]
        gangwon_metrics = st.columns(3)
        gangwon_metrics[0].metric("강원 출현 종", f"{int(gangwon['total_count'])}종")
        gangwon_metrics[1].metric("육상식물", f"{int(gangwon['plants'])}종")
        gangwon_metrics[2].metric("어류", f"{int(gangwon['fish'])}종")

        protected = datasets["gangwon_protected_areas"]
        protected_fig = px.bar(
            protected.sort_values("total_area_km2"),
            x="total_area_km2",
            y="municipality",
            orientation="h",
            color="core_area_km2",
            color_continuous_scale=["#D4C9B4", "#1F4B3B"],
            labels={
                "total_area_km2": "보호지역 면적 (㎢)",
                "municipality": "시·군",
                "core_area_km2": "핵심구역 (㎢)",
            },
            title="백두대간 강원 보호구역 · 12개 시·군",
        )
        protected_fig.update_layout(
            paper_bgcolor="#FCF9F2",
            plot_bgcolor="#FCF9F2",
            coloraxis_showscale=False,
            margin={"l": 8, "r": 8, "t": 48, "b": 8},
        )
        st.plotly_chart(
            protected_fig,
            use_container_width=True,
            config=STATIC_CHART_CONFIG,
            key="gangwon_protected_areas_chart",
        )
        total_area = float(protected["total_area_km2"].sum())
        st.metric("백두대간 보호구역 면적 합계", f"{total_area:,.2f}㎢")
        st.dataframe(protected, hide_index=True, use_container_width=True)

        institutions = datasets["gangwon_conservation_institutions"]
        st.subheader("강원 서식지외보전기관")
        st.dataframe(institutions, hide_index=True, use_container_width=True)