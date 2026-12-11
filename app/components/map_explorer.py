"""Region, ecological hub, and subzone exploration."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data_loader import join_subzone_species

MACRO_LABELS = {
    "all": "전체 권역 (16)",
    "gangwon": "강원특별자치도 (3)",
    "central": "수도권·충청 (3)",
    "honam": "전라·제주 (5)",
    "yeongnam": "경상·울릉 (5)",
}


def _reset_region() -> None:
    st.session_state["macro"] = "all"
    st.session_state["macro_filter"] = "all"
    st.session_state["region"] = "01"
    st.session_state["subzone"] = "01-A"
    st.session_state["species"] = "goral"


def _select_subzone(code: str, regions: pd.DataFrame, species: pd.DataFrame) -> None:
    st.session_state["subzone"] = code
    joined = join_subzone_species(regions, species, code)
    if not joined.empty:
        st.session_state["species"] = str(joined.iloc[0]["species_id"])


def _select_region(code: str, regions: pd.DataFrame, species: pd.DataFrame) -> None:
    hub_rows = regions.loc[regions["region_code"].astype(str).str.zfill(2).eq(code)]
    if hub_rows.empty:
        raise ValueError(f"선택한 지역 정보를 찾을 수 없습니다: {code}")
    st.session_state["region"] = code
    first_zone = hub_rows.sort_values("subzone_code").iloc[0]
    _select_subzone(str(first_zone["subzone_code"]), regions, species)


def render_map_explorer(regions: pd.DataFrame, species: pd.DataFrame) -> None:
    st.header("지역 번호 지도")
    st.caption("전국 생태 지역과 세부 시·군 탐사 구역을 선택해 서식종을 살펴봅니다.")
    if "macro_filter" not in st.session_state:
        st.session_state["macro_filter"] = st.session_state.get("macro", "all")

    controls = st.columns([4, 1])
    with controls[0]:
        macro = st.radio(
            "권역",
            list(MACRO_LABELS),
            format_func=MACRO_LABELS.__getitem__,
            horizontal=True,
            key="macro_filter",
            label_visibility="collapsed",
        )
    with controls[1]:
        st.button(
            "전체 지역 초기화",
            key="reset_regions",
            on_click=_reset_region,
            use_container_width=True,
        )
    st.session_state["macro"] = macro

    hubs = (
        regions.sort_values(["region_code", "subzone_code"])
        .drop_duplicates("region_code")
        .copy()
    )
    hubs["region_code"] = hubs["region_code"].astype(str).str.zfill(2)
    visible = hubs if macro == "all" else hubs.loc[hubs["macro_region"].eq(macro)]
    visible_codes = set(visible["region_code"])
    if st.session_state.get("region") not in visible_codes and not visible.empty:
        code = str(visible.iloc[0]["region_code"])
        _select_region(code, regions, species)

    left, right = st.columns([1.2, 1], gap="large")
    with left:
        selected = str(st.session_state.get("region", "01"))
        map_view = st.radio(
            "지도 보기",
            ["입체 지형도", "위경도 지도"],
            horizontal=True,
            key="map_view",
            label_visibility="collapsed",
            index=1,
        )
        if map_view == "입체 지형도":
            st.markdown(
                """
                <div style="border:2px solid #D4C9B4;border-radius:6px;overflow:hidden;background:#EFE8DA">
                  <img src="https://lh3.googleusercontent.com/aida/ALJJyrCAoEDoNZc-3mnurh7sxvaIajJET8dsI_lExaarPKCVbfpLxTR8sx7MnZ5cIzJcE-xvCVPPFcGCkr1BZbljW4tQFI8QQthZBeOrI0UxvWxid3c8NpyzcFp_NamUFIr9NJXNNTyK_cHG6bIO7-WqyrIXWS4Eh5D84OmCGPgMoNNpobJgLMvAMgkxLb7jOwmwI4MqJaILEUr4zl8gp2s3o0zjN_lW4qsEND-ElOun2qHkJNrBsTfn"
                       alt="대한민국 전국 생태 지역 입체 지형도"
                       style="display:block;width:100%;aspect-ratio:4/3;object-fit:cover">
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            fig = go.Figure(
                go.Scatter(
                    x=visible["lon"],
                    y=visible["lat"],
                    mode="markers+text",
                    text=visible["region_code"],
                    textposition="top center",
                    customdata=visible["region_code"],
                    marker={
                        "size": [22 if code == selected else 15 for code in visible["region_code"]],
                        "color": [
                            "#B8292F" if code == selected else "#1F4B3B"
                            for code in visible["region_code"]
                        ],
                        "line": {"color": "#FCF9F2", "width": 2},
                    },
                    hovertext=visible["region_title"],
                    hovertemplate="%{customdata} · %{hovertext}<extra></extra>",
                    name="생태 지역",
                )
            )
            fig.update_layout(
                height=390,
                margin={"l": 8, "r": 8, "t": 12, "b": 8},
                paper_bgcolor="#FCF9F2",
                plot_bgcolor="#EFE8DA",
                showlegend=False,
                xaxis={"title": "경도 (°E)", "range": [124, 132], "gridcolor": "#D4C9B4"},
                yaxis={"title": "위도 (°N)", "range": [32.5, 39], "gridcolor": "#D4C9B4"},
            )
            event = st.plotly_chart(
                fig,
                use_container_width=True,
                on_select="rerun",
                selection_mode="points",
                key="region_map",
            )
            points = getattr(getattr(event, "selection", None), "points", [])
            if points:
                code = points[0].get("customdata")
                if isinstance(code, (list, tuple)):
                    code = code[0] if code else None
                if code and str(code) in visible_codes and str(code) != selected:
                    _select_region(str(code), regions, species)
                    st.rerun()

        st.markdown("**지역 번호 선택**")
        for start in range(0, len(visible), 4):
            cols = st.columns(4)
            for col, (_, hub) in zip(cols, visible.iloc[start : start + 4].iterrows()):
                code = str(hub["region_code"])
                with col:
                    if st.button(
                        f"{code} · {hub['region_title'].split('·')[0]}",
                        key=f"region_{code}",
                        type="primary" if code == selected else "secondary",
                        use_container_width=True,
                    ):
                        _select_region(code, regions, species)
                        st.rerun()

    with right:
        code = str(st.session_state.get("region", "01"))
        hub_rows = regions.loc[regions["region_code"].astype(str).str.zfill(2).eq(code)]
        if hub_rows.empty:
            st.warning("선택한 지역 정보를 찾을 수 없습니다.")
            return
        hub = hub_rows.iloc[0]
        st.markdown(f'<span class="salpiri-kicker">REGION {code}</span>', unsafe_allow_html=True)
        st.subheader(str(hub["region_title"]))
        st.caption(str(hub["province"]))
        st.write(str(hub["region_summary"]))

        zone_cols = st.columns(min(3, max(1, len(hub_rows))))
        for index, (_, zone) in enumerate(hub_rows.iterrows()):
            zone_code = str(zone["subzone_code"])
            with zone_cols[index % len(zone_cols)]:
                if st.button(
                    f"{zone_code} {zone['subzone_name']}",
                    key=f"subzone_{zone_code}",
                    type="primary"
                    if zone_code == st.session_state.get("subzone")
                    else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["region"] = code
                    _select_subzone(zone_code, regions, species)
                    st.rerun()

        zone_code = str(st.session_state.get("subzone", "01-A"))
        zone_rows = hub_rows.loc[hub_rows["subzone_code"].eq(zone_code)]
        if zone_rows.empty:
            zone_rows = hub_rows.iloc[[0]]
            zone_code = str(zone_rows.iloc[0]["subzone_code"])
            st.session_state["subzone"] = zone_code
        zone = zone_rows.iloc[0]
        st.info(f"{zone_code} · {zone['subzone_name']} · {zone['subzone_meta']}")
        st.markdown("**이 구역의 종**")
        joined = join_subzone_species(regions, species, zone_code)
        if joined.empty:
            st.info("이 구역에 등록된 상세 종 정보가 아직 없습니다.")
        else:
            for _, item in joined.iterrows():
                if st.button(
                    f"{item['name_ko']} · {item['grade']}",
                    key=f"mapped_species_{zone_code}_{item['species_id']}",
                    use_container_width=True,
                ):
                    st.session_state["species"] = str(item["species_id"])
                    st.rerun()