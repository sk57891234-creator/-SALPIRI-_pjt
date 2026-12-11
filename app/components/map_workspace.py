"""Single-screen map and species workspace inspired by the SALPIRI map design."""

from __future__ import annotations

import json
from html import escape
from functools import lru_cache
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.components.species_detail import render_species_detail
from app.components.species_directory import render_species_directory
from app.components.stats_dashboard import render_stats_dashboard
from app.data_loader import filter_species, join_subzone_species
from app.survey_data import summarize_survey_areas, summarize_vegetation_taxa

MACRO_LABELS = {
    "all": "전체 (16)",
    "gangwon": "강원 (3)",
    "central": "수도권·충청 (3)",
    "honam": "전라·제주 (5)",
    "yeongnam": "경상·울릉 (5)",
}
ADMIN_BOUNDARY_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "korea_municipalities_geo_simple.json"
)
PROVINCE_NAMES = {
    "11": "서울특별시",
    "21": "부산광역시",
    "22": "대구광역시",
    "23": "인천광역시",
    "24": "광주광역시",
    "25": "대전광역시",
    "26": "울산광역시",
    "29": "세종특별자치시",
    "31": "경기도",
    "32": "강원특별자치도",
    "33": "충청북도",
    "34": "충청남도",
    "35": "전북특별자치도",
    "36": "전라남도",
    "37": "경상북도",
    "38": "경상남도",
    "39": "제주특별자치도",
}
PROVINCE_COLORS = (
    "#DCEAE7",
    "#F8E3DE",
    "#E9E2EF",
    "#F8EAD4",
    "#DDE7F1",
    "#EDE2E9",
    "#E1EBDD",
    "#F3E4D6",
    "#E4E8F0",
    "#F7E5E1",
    "#E6E0ED",
    "#F8EBD8",
    "#DCE8F2",
    "#E9E5EF",
    "#DEEAE3",
    "#F4E3D8",
    "#E0EAF0",
)


@lru_cache(maxsize=1)
def _load_admin_geojson() -> dict:
    try:
        geojson = json.loads(ADMIN_BOUNDARY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            f"대한민국 시·군·구 경계 자료를 읽을 수 없습니다: {ADMIN_BOUNDARY_PATH}"
        ) from exc
    if geojson.get("type") != "FeatureCollection" or not geojson.get("features"):
        raise ValueError(f"행정경계 자료 형식이 올바르지 않습니다: {ADMIN_BOUNDARY_PATH}")
    return geojson


def _add_admin_boundaries(fig: go.Figure) -> None:
    geojson = _load_admin_geojson()
    features = geojson["features"]
    colorscale = []
    for index, color in enumerate(PROVINCE_COLORS):
        colorscale.extend(
            [
                [index / len(PROVINCE_COLORS), color],
                [(index + 1) / len(PROVINCE_COLORS), color],
            ]
        )
    location_codes = []
    province_indexes = []
    hover_labels = []
    for feature in features:
        properties = feature.get("properties", {})
        code = str(properties.get("code", ""))
        prefix = code[:2]
        if prefix not in PROVINCE_NAMES:
            raise ValueError(f"행정구역 코드의 시·도 접두부를 알 수 없습니다: {code}")
        location_codes.append(code)
        province_indexes.append(list(PROVINCE_NAMES).index(prefix))
        hover_labels.append(
            [str(properties.get("name", "")), PROVINCE_NAMES[prefix]]
        )
    fig.add_trace(
        go.Choropleth(
            geojson=geojson,
            featureidkey="properties.code",
            locations=location_codes,
            z=province_indexes,
            zmin=0,
            zmax=len(PROVINCE_COLORS),
            colorscale=colorscale,
            customdata=hover_labels,
            marker={"line": {"color": "#FFFFFF", "width": 1.15}},
            showscale=False,
            hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<extra></extra>",
            name="대한민국 시·군·구",
        )
    )
    fig.update_geos(
        fitbounds="locations",
        projection_type="mercator",
        showframe=False,
        showcoastlines=False,
        showland=False,
        bgcolor="#FFFFFF",
    )


def _set_region(code: str, regions: pd.DataFrame, species: pd.DataFrame) -> None:
    rows = regions.loc[regions["region_code"].astype(str).str.zfill(2).eq(code)]
    if rows.empty:
        raise ValueError(f"선택한 지역 정보를 찾을 수 없습니다: {code}")
    st.session_state["region"] = code
    st.session_state["macro"] = str(rows.iloc[0]["macro_region"])
    zone = rows.sort_values("subzone_code").iloc[0]
    _set_subzone(str(zone["subzone_code"]), regions, species)


def _set_subzone(code: str, regions: pd.DataFrame, species: pd.DataFrame) -> None:
    st.session_state["subzone"] = code
    if code == "all":
        rows = regions.loc[
            regions["region_code"].astype(str).str.zfill(2).eq(
                str(st.session_state.get("region", "01"))
            )
        ]
        joined = pd.concat(
            [
                join_subzone_species(regions, species, str(zone_code))
                for zone_code in rows["subzone_code"]
            ],
            ignore_index=True,
        ).drop_duplicates("species_id")
    else:
        joined = join_subzone_species(regions, species, code)
    if not joined.empty:
        st.session_state["species"] = str(joined.iloc[0]["species_id"])


def _set_search_result(
    species_id: str,
    region_code: str,
    subzone_code: str,
    macro: str,
) -> None:
    st.session_state["species"] = species_id
    st.session_state["region"] = region_code
    st.session_state["subzone"] = subzone_code
    st.session_state["macro"] = macro
    st.session_state["macro_filter"] = macro


def _map_figure(hubs: pd.DataFrame, selected: str, macro: str) -> go.Figure:
    visible_codes = set(hubs.loc[hubs["macro_region"].eq(macro), "region_code"])
    colors = [
        "#B8292F" if code == selected else "#1F4B3B" if code in visible_codes else "#756D5F"
        for code in hubs["region_code"]
    ]
    sizes = [24 if code == selected else 18 for code in hubs["region_code"]]
    fig = go.Figure()
    _add_admin_boundaries(fig)
    fig.add_trace(
        go.Scattergeo(
            lon=hubs["lon"],
            lat=hubs["lat"],
            mode="markers+text",
            text=hubs["region_code"],
            textposition="middle center",
            customdata=hubs["region_code"],
            hovertext=hubs["region_title"],
            hovertemplate="%{customdata} · %{hovertext}<extra></extra>",
            marker={
                "size": sizes,
                "color": colors,
                "line": {"color": "#FCF9F2", "width": 2},
                "opacity": [1 if code in visible_codes else 0.45 for code in hubs["region_code"]],
            },
            textfont={"family": "JetBrains Mono, monospace", "size": 9, "color": "#FFFFFF"},
            name="생태 지역",
        )
    )
    fig.update_layout(
        height=700,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        paper_bgcolor="#FFFFFF",
        showlegend=False,
        clickmode="event+select",
    )
    return fig


def _matches_for_zone(
    regions: pd.DataFrame,
    species: pd.DataFrame,
    zone_code: str,
) -> pd.DataFrame:
    if zone_code == "all":
        region_code = str(st.session_state.get("region", "01"))
        zones = regions.loc[
            regions["region_code"].astype(str).str.zfill(2).eq(region_code)
        ]
        joined = pd.concat(
            [
                join_subzone_species(regions, species, str(code))
                for code in zones["subzone_code"]
            ],
            ignore_index=True,
        ).drop_duplicates("species_id")
    else:
        joined = join_subzone_species(regions, species, zone_code)
    return joined


def _render_endangered_workspace(
    regions: pd.DataFrame,
    species: pd.DataFrame,
    province_occurrence: pd.DataFrame | None = None,
) -> None:
    hubs = (
        regions.sort_values(["region_code", "subzone_code"])
        .drop_duplicates("region_code")
        .copy()
    )
    hubs["region_code"] = hubs["region_code"].astype(str).str.zfill(2)
    current_macro = str(st.session_state.get("macro_filter", "all"))
    visible = hubs if current_macro == "all" else hubs.loc[hubs["macro_region"].eq(current_macro)]
    if st.session_state.get("region") not in set(visible["region_code"]) and not visible.empty:
        _set_region(str(visible.iloc[0]["region_code"]), regions, species)

    with st.container(border=True):
        macro_col, search_col = st.columns([1.65, 1.15], gap="small")
        with macro_col:
            macro = st.radio(
                "권역 필터",
                list(MACRO_LABELS),
                format_func=MACRO_LABELS.__getitem__,
                horizontal=True,
                key="macro_filter",
                label_visibility="collapsed",
            )
        with search_col:
            query = st.text_input(
                "종 검색",
                placeholder="종 이름 검색 (산양, 한란 등)",
                key="quick_species_search",
                label_visibility="collapsed",
            )
    st.session_state["macro"] = macro

    if macro != "all" and st.session_state.get("region") not in set(
        hubs.loc[hubs["macro_region"].eq(macro), "region_code"]
    ):
        _set_region(
            str(hubs.loc[hubs["macro_region"].eq(macro)].iloc[0]["region_code"]),
            regions,
            species,
        )

    if query.strip():
        results = filter_species(species, query)
        st.markdown("**검색 결과**")
        if results.empty:
            st.info("일치하는 생물종이 없습니다.")
        else:
            for start in range(0, len(results), 4):
                result_cols = st.columns(4)
                for col, (_, item) in zip(result_cols, results.iloc[start : start + 4].iterrows()):
                    region_codes = [
                        code.strip()
                        for code in str(item["regions"]).replace(",", ";").split(";")
                        if code.strip()
                    ]
                    code = region_codes[0] if region_codes else str(st.session_state["region"])
                    mapped = regions.loc[
                        regions["region_code"].astype(str).str.zfill(2).eq(code)
                        & regions["species_ids"].fillna("").astype(str).str.contains(
                            str(item["species_id"]), regex=False
                        )
                    ].sort_values("subzone_code")
                    zone_code = str(mapped.iloc[0]["subzone_code"]) if not mapped.empty else "all"
                    macro_code = str(hubs.loc[hubs["region_code"].eq(code), "macro_region"].iloc[0])
                    with col:
                        st.button(
                            f"{item['name_ko']} · 지역 {code}",
                            key=f"search_result_{item['species_id']}",
                            on_click=_set_search_result,
                            args=(str(item["species_id"]), code, zone_code, macro_code),
                            use_container_width=True,
                        )

    visible = hubs if macro == "all" else hubs.loc[hubs["macro_region"].eq(macro)]
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.markdown(
            '<div class="salpiri-map-heading"><span class="salpiri-kicker">대한민국 생태 지역 지도</span>'
            '<span class="salpiri-source">번호를 눌러 생태 지역을 선택</span></div>',
            unsafe_allow_html=True,
        )
        fig = _map_figure(hubs, str(st.session_state.get("region", "01")), macro)
        event = st.plotly_chart(
            fig,
            use_container_width=True,
            on_select="rerun",
            selection_mode="points",
            key="region_map",
            config={"displayModeBar": False},
        )
        st.caption(
            "행정구역 색상은 시·군·구 경계이며, 번호는 종별 관측 좌표가 아닌 생태 지역 안내입니다."
        )
        points = getattr(getattr(event, "selection", None), "points", [])
        if points:
            code = points[0].get("customdata")
            if code and str(code) in set(visible["region_code"]):
                if str(code) != str(st.session_state.get("region")):
                    _set_region(str(code), regions, species)
                    st.rerun()

        for start in range(0, len(visible), 4):
            cols = st.columns(4, gap="small")
            for col, (_, hub) in zip(cols, visible.iloc[start : start + 4].iterrows()):
                code = str(hub["region_code"])
                with col:
                    st.button(
                        f"{code} · {str(hub['region_title']).split('·')[0]}",
                        key=f"region_{code}",
                        type="primary" if code == st.session_state.get("region") else "secondary",
                        use_container_width=True,
                        on_click=_set_region,
                        args=(code, regions, species),
                    )

    with right:
        code = str(st.session_state.get("region", "01"))
        hub_rows = regions.loc[regions["region_code"].astype(str).str.zfill(2).eq(code)]
        if hub_rows.empty:
            st.warning("선택한 지역 정보를 찾을 수 없습니다.")
            return
        hub = hub_rows.iloc[0]
        with st.container(border=True):
            badge, province_col = st.columns([1, 3])
            with badge:
                st.markdown(
                    f'<span class="salpiri-seal">지역 {code}</span>',
                    unsafe_allow_html=True,
                )
            with province_col:
                st.caption(str(hub["province"]))
            st.subheader(str(hub["region_title"]))
            st.write(str(hub["region_summary"]))

            if province_occurrence is not None:
                province_name = str(hub["province"]).split(" · ")[0]
                matched_province = province_occurrence.loc[
                    province_occurrence["province"].eq(province_name)
                ]
                if not matched_province.empty:
                    row = matched_province.iloc[0]
                    st.markdown(
                        f'<div class="salpiri-stat-line">해당 시·도 출현 {int(row["total_count"])}종'
                        f' · 식물 {int(row["plants"])} · 어류 {int(row["fish"])}</div>',
                        unsafe_allow_html=True,
                    )

            st.markdown("**세부 탐사 구역**")
            selected_zone = str(st.session_state.get("subzone", "01-A"))
            zone_rows = hub_rows.sort_values("subzone_code")
            all_col, *zone_cols = st.columns(min(4, len(zone_rows) + 1), gap="small")
            with all_col:
                st.button(
                    "전체 구역",
                    key="zone_all",
                    type="primary" if selected_zone == "all" else "secondary",
                    use_container_width=True,
                    on_click=_set_subzone,
                    args=("all", regions, species),
                )
            for index, (_, zone) in enumerate(zone_rows.iterrows()):
                with zone_cols[index % len(zone_cols)]:
                    zone_code = str(zone["subzone_code"])
                    st.button(
                        f"{zone_code} {zone['subzone_name']}",
                        key=f"subzone_{zone_code}",
                        type="primary" if selected_zone == zone_code else "secondary",
                        use_container_width=True,
                        on_click=_set_subzone,
                        args=(zone_code, regions, species),
                    )

            if selected_zone == "all":
                st.info(f"{len(zone_rows)}개 세부 구역 통합 · 전체 서식 동·식물")
            else:
                selected_rows = hub_rows.loc[hub_rows["subzone_code"].eq(selected_zone)]
                if selected_rows.empty:
                    selected_rows = hub_rows.iloc[[0]]
                    selected_zone = str(selected_rows.iloc[0]["subzone_code"])
                    st.session_state["subzone"] = selected_zone
                zone = selected_rows.iloc[0]
                st.info(
                    f"{selected_zone} · {zone['subzone_name']} · {zone['subzone_meta']}"
                )

            st.markdown("**이 지역에 연결된 종 정보**")
            joined = _matches_for_zone(regions, species, selected_zone)
            if joined.empty:
                st.info("이 구역에 등록된 상세 종 정보가 아직 없습니다.")
            else:
                st.caption(
                    f"{len(joined)}종 상세 연결 · 선택하면 종 정보를 볼 수 있습니다"
                )
                for start in range(0, len(joined), 3):
                    species_cols = st.columns(3, gap="small")
                    for col, (_, item) in zip(species_cols, joined.iloc[start : start + 3].iterrows()):
                        with col:
                            st.button(
                                f"{item['name_ko']} · {str(item['grade']).replace('멸종위기 ', '')}",
                                key=f"mapped_species_{selected_zone}_{item['species_id']}",
                                type="primary"
                                if str(item["species_id"]) == str(st.session_state.get("species"))
                                else "secondary",
                                use_container_width=True,
                                on_click=lambda species_id=str(item["species_id"]): st.session_state.update(
                                    {"species": species_id}
                                ),
                            )

            st.divider()
            render_species_detail(
                species,
                str(st.session_state.get("species", "goral")),
                show_header=False,
            )
def _survey_map_figure(
    areas: pd.DataFrame,
    selected_area: str,
    area_numbers: dict[str, int],
) -> go.Figure:
    plotted = areas.dropna(subset=["latitude", "longitude"]).copy()
    colors = []
    sizes = []
    labels = []
    for _, area in plotted.iterrows():
        name = str(area["area_name"])
        number = area_numbers.get(name)
        if name == selected_area:
            colors.append("#D47C72")
            sizes.append(30)
        elif number is not None and number <= 16:
            colors.append(("#76A9C6", "#E6AD57", "#B39BB8", "#87B4A3")[(number - 1) % 4])
            sizes.append(18)
        else:
            colors.append("#91A3A8")
            sizes.append(3)
        labels.append(f"{number:02d}" if number is not None and number <= 16 else "")

    fig = go.Figure()
    _add_admin_boundaries(fig)
    fig.add_trace(
        go.Scattergeo(
            lon=plotted["longitude"],
            lat=plotted["latitude"],
            mode="markers+text",
            text=labels,
            textposition="middle center",
            customdata=plotted["area_name"],
            hovertext=[
                f"{row.area_name}<br>조사기록 {int(row.record_count):,}건 · 분류군 {int(row.taxon_count):,}종"
                for row in plotted.itertuples()
            ],
            hovertemplate="%{hovertext}<extra></extra>",
            marker={
                "size": sizes,
                "color": colors,
                "line": {"color": "#FFFFFF", "width": 1},
                "opacity": [0.96 if size > 3 else 0.28 for size in sizes],
            },
            textfont={"family": "JetBrains Mono, monospace", "size": 8, "color": "#FFFFFF"},
            name="전국 식생 조사구역",
        )
    )
    fig.update_layout(
        height=700,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        paper_bgcolor="#FFFFFF",
        showlegend=False,
        clickmode="event+select",
    )
    return fig


def _summarize_observation_sites(records: pd.DataFrame) -> pd.DataFrame:
    located_records = records.loc[
        records["site_id"].fillna("").astype(str).str.strip().ne("")
    ]
    if located_records.empty:
        return pd.DataFrame(
            columns=(
                "site_id",
                "record_count",
                "taxon_count",
                "latitude",
                "longitude",
                "area_name",
                "locality",
                "survey_years",
            )
        )

    summaries = (
        located_records.groupby("site_id", as_index=False, sort=False)
        .agg(
            record_count=("site_id", "size"),
            latitude=("latitude", "first"),
            longitude=("longitude", "first"),
            area_name=("area_name", "first"),
            locality=("locality", "first"),
            survey_years=(
                "survey_year",
                lambda values: " · ".join(
                    str(year) for year in sorted(values.unique())
                ),
            ),
        )
        .reset_index(drop=True)
    )
    identified_records = located_records.loc[
        located_records["name_ko"].fillna("").astype(str).str.strip().ne("")
        & located_records["scientific_name"].fillna("").astype(str).str.strip().ne("")
    ]
    identified_taxa = identified_records.groupby("site_id")["taxon_id"].nunique()
    summaries["taxon_count"] = (
        summaries["site_id"].map(identified_taxa).fillna(0).astype(int)
    )
    return summaries[
        [
            "site_id",
            "record_count",
            "taxon_count",
            "latitude",
            "longitude",
            "area_name",
            "locality",
            "survey_years",
        ]
    ]


def _observation_map_figure(
    sites: pd.DataFrame,
    selected_site: str,
) -> go.Figure:
    plotted = sites.dropna(subset=["latitude", "longitude"]).copy()
    colors = [
        "#B8292F" if str(site_id) == selected_site else "#1F6B56"
        for site_id in plotted["site_id"]
    ]
    sizes = [
        8 + min(8, int(record_count**0.5))
        for record_count in plotted["record_count"]
    ]
    hovertext = [
        f"<b>{escape(str(row.area_name))}</b><br>"
        f"{escape(str(row.locality))}<br>"
        f"{int(row.taxon_count)}종 · {int(row.record_count):,}건<br>"
        f"조사 연도 {escape(str(row.survey_years))}"
        for row in plotted.itertuples()
    ]

    fig = go.Figure()
    _add_admin_boundaries(fig)
    fig.add_trace(
        go.Scattergeo(
            lon=plotted["longitude"],
            lat=plotted["latitude"],
            mode="markers",
            customdata=plotted["site_id"].astype(str),
            hovertext=hovertext,
            hovertemplate="%{hovertext}<extra></extra>",
            marker={
                "size": sizes,
                "color": colors,
                "line": {"color": "#FFFFFF", "width": 1},
                "opacity": 0.88,
            },
            name="식생 조사 관찰 지점",
        )
    )
    fig.update_layout(
        height=700,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        paper_bgcolor="#FFFFFF",
        showlegend=False,
        clickmode="event+select",
    )
    return fig


def _filter_survey_records(
    observations: pd.DataFrame,
    year: str,
    query: str,
    taxon_id: str = "all",
) -> pd.DataFrame:
    records = observations
    if year != "전체":
        records = records.loc[records["survey_year"].eq(int(year))]
    normalized_query = query.strip().casefold()
    if normalized_query:
        searchable_columns = (
            "name_ko",
            "scientific_name",
            "locality",
            "survey_area",
            "community",
            "vegetation_type",
            "terrain",
            "canopy_dominant",
            "subcanopy_dominant",
            "shrub_dominant",
            "herb_dominant",
        )
        matched = pd.Series(False, index=records.index)
        for column in searchable_columns:
            matched |= (
                records[column]
                .fillna("")
                .astype(str)
                .str.casefold()
                .str.contains(normalized_query, regex=False)
            )
        records = records.loc[matched]
    if taxon_id != "all":
        records = records.loc[records["taxon_id"].eq(taxon_id)]
    return records


def _select_survey_area(area_name: str) -> None:
    st.session_state["survey_area_filter"] = area_name
    st.session_state["survey_records_page"] = 1


def _render_survey_taxon_detail(
    taxon: pd.Series,
    area_records: pd.DataFrame,
    species: pd.DataFrame,
) -> None:
    scientific_name = str(taxon["scientific_name"])
    matches = species.loc[
        species["scientific_name"]
        .fillna("")
        .astype(str)
        .str.casefold()
        .eq(scientific_name.casefold())
    ]
    if not matches.empty:
        render_species_detail(
            species,
            str(matches.iloc[0]["species_id"]),
            show_header=False,
        )
        return

    st.subheader(str(taxon["name_ko"]))
    st.markdown(f"*{scientific_name}*")
    st.caption(
        f"식생 조사 {int(taxon['observation_count']):,}건 · "
        f"{int(taxon['site_count']):,}개 지점 · 조사 연도 {taxon['survey_years']}"
    )
    st.markdown("**조사에서 확인한 생태 정보**")
    details = (
        ("조사 지역", "locality"),
        ("식생 군락", "community"),
        ("식생 유형", "vegetation_type"),
        ("지형", "terrain"),
        ("토양", "soil_type"),
    )
    for label, column in details:
        values = (
            area_records[column]
            .fillna("")
            .astype(str)
            .str.strip()
            .loc[lambda values: values.ne("")]
            .drop_duplicates()
            .head(3)
            .tolist()
        )
        if values:
            st.write(f"{label}: {', '.join(values)}")
    st.info(
        "제공된 조사 원자료에는 이 종의 사진이나 별도 생태 설명이 없어 "
        "실제 조사 기록에서 확인되는 정보만 표시합니다."
    )


def _render_plant_distribution_finder(
    observations: pd.DataFrame,
    taxa_catalog: pd.DataFrame,
    species: pd.DataFrame,
) -> None:
    st.subheader("전국 조사에서 발견된 식물 찾기")
    st.caption(
        "2019·2020년 전국자연환경조사 식생 기록에서 확인된 929개 분류군을 검색합니다. "
        "지도는 실제 조사 기록이 있는 평가단위만 표시하며, 미조사 지역의 부재를 뜻하지 않습니다."
    )
    query = st.text_input(
        "식물 국명 또는 학명",
        placeholder="예: 신갈나무, Quercus mongolica",
        key="public_plant_query",
    )
    available_taxa = taxa_catalog
    normalized_query = query.strip().casefold()
    if normalized_query:
        searchable = (
            available_taxa["name_ko"].fillna("").astype(str)
            + "\n"
            + available_taxa["scientific_name"].fillna("").astype(str)
        ).str.casefold()
        available_taxa = available_taxa.loc[
            searchable.str.contains(normalized_query, regex=False)
        ]
    if available_taxa.empty:
        st.info("일치하는 식물 기록이 없습니다. 국명이나 학명을 확인해 주세요.")
        return

    labels = {
        str(row.taxon_id): f"{row.name_ko} · {row.scientific_name}"
        for row in available_taxa.itertuples()
    }
    taxon_ids = available_taxa["taxon_id"].astype(str).tolist()
    if st.session_state.get("public_taxon_selection") not in taxon_ids:
        st.session_state["public_taxon_selection"] = taxon_ids[0]
    taxon_id = st.selectbox(
        "조사에서 확인된 식물",
        taxon_ids,
        format_func=labels.__getitem__,
        key="public_taxon_selection",
    )
    taxon = available_taxa.loc[
        available_taxa["taxon_id"].astype(str).eq(taxon_id)
    ].iloc[0]
    taxon_records = observations.loc[observations["taxon_id"].eq(taxon_id)]
    area_summary = summarize_survey_areas(taxon_records)
    if area_summary.empty:
        st.info("이 분류군에 연결된 위치 정보가 없습니다.")
        return

    area_names = area_summary["area_name"].astype(str).tolist()
    if st.session_state.get("public_plant_area") not in area_names:
        st.session_state["public_plant_area"] = area_names[0]
    selected_area = st.selectbox(
        "조사 기록이 있는 지역",
        area_names,
        key="public_plant_area",
    )
    selected_records = taxon_records.loc[
        taxon_records["area_name"].eq(selected_area)
    ]
    map_numbers = {
        str(row.area_name): int(row.area_number)
        for row in area_summary.itertuples()
    }
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        st.markdown("**조사 기록 분포**")
        st.plotly_chart(
            _survey_map_figure(area_summary, selected_area, map_numbers),
            width="stretch",
            config={"displayModeBar": False},
            key="public_plant_map",
        )
        st.caption(
            f"{len(area_summary):,}개 평가단위에서 확인 · "
            "마커는 평가단위별 대표 조사 좌표입니다."
        )
        st.dataframe(
            area_summary[
                [
                    "area_name",
                    "record_count",
                    "site_count",
                    "survey_years",
                    "locality",
                    "latitude",
                    "longitude",
                ]
            ],
            hide_index=True,
            width="stretch",
            height=240,
            column_config={
                "area_name": "조사 지역",
                "record_count": "기록 수",
                "site_count": "지점 수",
                "survey_years": "조사 연도",
                "locality": "조사지역",
                "latitude": "대표 위도",
                "longitude": "대표 경도",
            },
        )
    with right:
        st.markdown(f"**{taxon['name_ko']}**")
        st.markdown(f"*{taxon['scientific_name']}*")
        metrics = st.columns(2)
        metrics[0].metric("식생 조사기록", f"{int(taxon['observation_count']):,}건")
        metrics[1].metric("확인 지점", f"{int(taxon['site_count']):,}곳")
        _render_survey_taxon_detail(taxon, selected_records, species)


def _render_observation_explorer(
    observations: pd.DataFrame,
    species: pd.DataFrame,
) -> None:
    st.subheader("전국 식생 조사 관찰 지도")
    st.caption(
        "2019·2020년 전국자연환경조사 식생 기록의 실제 좌표를 지도에서 살펴봅니다. "
        "동물 관측 좌표는 제공 자료에 포함되지 않아 이 지도에는 표시하지 않습니다."
    )

    area_names = sorted(
        observations["area_name"].dropna().astype(str).unique().tolist()
    )
    with st.container(key="salpiri-observation-filters"):
        query_col, year_col, area_col = st.columns([1.5, 0.75, 1.25], gap="small")
        with query_col:
            query = st.text_input(
                "종 또는 장소 검색",
                placeholder="국명, 학명, 조사 지역",
                key="public_observation_query",
            )
        with year_col:
            year = st.selectbox(
                "조사 연도",
                ("전체", "2019", "2020"),
                key="public_observation_year",
            )
        with area_col:
            selected_area = st.selectbox(
                "조사 지역",
                ("전체 조사 구역", *area_names),
                key="public_observation_area",
            )

    filtered_records = _filter_survey_records(observations, year, query)
    if selected_area != "전체 조사 구역":
        filtered_records = filtered_records.loc[
            filtered_records["area_name"].eq(selected_area)
        ]
    sites = _summarize_observation_sites(filtered_records)
    if sites.empty:
        st.info("조건에 맞는 좌표가 있는 조사 기록이 없습니다.")
        return

    st.caption(
        f"{len(sites):,}개 조사 지점 · {len(filtered_records):,}건 · "
        f"{len(summarize_vegetation_taxa(filtered_records)):,}개 확인 분류군"
    )
    site_options = sites["site_id"].astype(str).tolist()
    site_ids = set(site_options)
    selected_site = str(st.session_state.get("public_observation_site", ""))
    if selected_site not in site_ids:
        selected_site = str(
            sites.sort_values(
                ["record_count", "area_name"],
                ascending=[False, True],
                kind="stable",
            ).iloc[0]["site_id"]
        )
        st.session_state["public_observation_site"] = selected_site
    site_labels = {
        str(row.site_id): (
            f"{row.area_name} · {row.locality} · "
            f"{float(row.latitude):.3f}, {float(row.longitude):.3f}"
        )
        for row in sites.itertuples()
    }

    with st.container(key="salpiri-observation-layout"):
        map_col, detail_col = st.columns([1.1, 1], gap="large")
        with map_col:
            st.markdown(
                '<div class="salpiri-map-heading"><span class="salpiri-kicker">'
                "OBSERVATIONS · KOREA</span>"
                '<span class="salpiri-source">전국 식생 조사 지점</span></div>',
                unsafe_allow_html=True,
            )
            event = st.plotly_chart(
                _observation_map_figure(sites, selected_site),
                width="stretch",
                on_select="rerun",
                selection_mode="points",
                key="public_observation_map",
                config={"displayModeBar": False},
            )
            points = getattr(getattr(event, "selection", None), "points", [])
            if points:
                clicked_site = str(points[0].get("customdata", ""))
                if clicked_site in site_ids:
                    selected_site = clicked_site
                    st.session_state["public_observation_site"] = selected_site
            st.caption(
                "점 하나는 같은 조사 좌표의 식생 기록을 묶은 것입니다. "
                "지점 목록에서 위치를 바꾸고, 조사 종과 원자료를 확인할 수 있습니다. "
                "기록이 없는 곳을 종의 부재로 뜻하지 않습니다."
            )

        with detail_col:
            selected_site = st.selectbox(
                "조사 지점 선택",
                site_options,
                format_func=site_labels.__getitem__,
                key="public_observation_site",
            )
            selected_records = filtered_records.loc[
                filtered_records["site_id"].astype(str).eq(selected_site)
            ]
            if selected_records.empty:
                st.info("지도에서 조사 지점을 선택해 주세요.")
                return

            location = sites.loc[sites["site_id"].astype(str).eq(selected_site)].iloc[0]
            st.markdown(
                f'<span class="salpiri-seal">{escape(str(location["area_name"]))}</span>',
                unsafe_allow_html=True,
            )
            st.subheader(str(location["locality"]) or str(location["area_name"]))
            st.caption(
                f'{float(location["latitude"]):.5f}°N, '
                f'{float(location["longitude"]):.5f}°E · '
                f'조사 연도 {location["survey_years"]}'
            )
            st.markdown(
                f"**{int(location['taxon_count']):,}종** · "
                f"{int(location['record_count']):,}건의 식생 기록"
            )

            site_taxa = summarize_vegetation_taxa(selected_records)
            if site_taxa.empty:
                st.info("이 지점에는 이름이 확인된 식물 분류군이 없습니다.")
                return
            taxon_ids = site_taxa["taxon_id"].astype(str).tolist()
            if st.session_state.get("public_observation_taxon") not in taxon_ids:
                st.session_state["public_observation_taxon"] = taxon_ids[0]
            taxon_labels = {
                str(row.taxon_id): f"{row.name_ko} · {row.scientific_name}"
                for row in site_taxa.itertuples()
            }
            taxon_id = st.selectbox(
                "이 지점에서 확인된 식물",
                taxon_ids,
                format_func=taxon_labels.__getitem__,
                key="public_observation_taxon",
            )
            selected_taxon = site_taxa.loc[
                site_taxa["taxon_id"].astype(str).eq(taxon_id)
            ].iloc[0]
            selected_taxon_records = selected_records.loc[
                selected_records["taxon_id"].eq(taxon_id)
            ]
            matching_profile = species["scientific_name"].fillna("").astype(str).str.casefold().eq(
                str(selected_taxon["scientific_name"]).casefold()
            )
            if matching_profile.any():
                st.caption(
                    "도감 프로필은 별도 종 자료입니다. 이 지점의 좌표는 위 조사기록에서 가져왔습니다."
                )
            _render_survey_taxon_detail(
                selected_taxon,
                selected_taxon_records,
                species,
            )
            with st.expander(
                f"이 종의 원 조사 기록 ({len(selected_taxon_records):,}건)"
            ):
                columns = [
                    "survey_year",
                    "survey_date",
                    "survey_area",
                    "community",
                    "vegetation_type",
                    "stratum",
                    "cover",
                    "elevation_m",
                ]
                st.dataframe(
                    selected_taxon_records[columns].head(50),
                    hide_index=True,
                    width="stretch",
                )


def _render_national_vegetation_workspace(
    observations: pd.DataFrame,
    taxa_catalog: pd.DataFrame,
    species: pd.DataFrame,
    survey_areas: pd.DataFrame | None,
    biodiversity_catalog: pd.DataFrame | None,
) -> None:
    st.title("전국 식생 정보")
    view = st.radio(
        "전국 식생 정보 보기",
        ("observations", "plants", "analysis"),
        format_func=lambda value: (
            "관찰 지도"
            if value == "observations"
            else "식물별 전국 분포"
            if value == "plants"
            else "전국 식생 조사 분석"
        ),
        horizontal=True,
        key="national_vegetation_view",
    )
    if view == "observations":
        _render_observation_explorer(observations, species)
    elif view == "plants":
        _render_plant_distribution_finder(observations, taxa_catalog, species)
    else:
        _render_survey_analysis(
            observations,
            taxa_catalog,
            survey_areas,
            species,
            biodiversity_catalog,
        )


def _render_vegetation_workspace(
    observations: pd.DataFrame,
    taxa_catalog: pd.DataFrame,
    all_areas: pd.DataFrame,
    species: pd.DataFrame,
) -> None:
    if "pending_survey_area" in st.session_state:
        pending_area = st.session_state.pop("pending_survey_area")
        known_areas = set(all_areas["area_name"])
        st.session_state["survey_area_filter"] = (
            pending_area if pending_area in known_areas else "전체 조사 구역"
        )

    area_options = ["전체 조사 구역", *all_areas["area_name"].astype(str).tolist()]
    if st.session_state.get("survey_area_filter") not in area_options:
        st.session_state["survey_area_filter"] = "전체 조사 구역"

    year_col, area_col, search_col = st.columns([0.75, 1.25, 1.4], gap="small")
    with year_col:
        year = st.selectbox("조사 연도", ["전체", "2019", "2020"], key="survey_year_filter")
    with area_col:
        selected_area = st.selectbox(
            "조사 구역",
            area_options,
            key="survey_area_filter",
        )
    with search_col:
        query = st.text_input(
            "종·지역·군락 검색",
            placeholder="국명, 학명, 조사 지역 또는 군락명",
            key="survey_search",
        )

    year_query_records = _filter_survey_records(observations, year, query)
    if selected_area != "전체 조사 구역":
        all_area_records = year_query_records.loc[
            year_query_records["area_name"].eq(selected_area)
        ]
    else:
        all_area_records = year_query_records
    if year == "전체" and not query.strip() and selected_area == "전체 조사 구역":
        available_taxa = taxa_catalog
    else:
        available_taxa = summarize_vegetation_taxa(all_area_records)
    taxon_options = ["all", *available_taxa["taxon_id"].astype(str).tolist()]
    taxon_labels = {
        str(row.taxon_id): f"{row.name_ko} · {row.scientific_name}"
        for row in available_taxa.itertuples()
    }
    if st.session_state.get("survey_taxon_filter", "all") not in taxon_options:
        st.session_state["survey_taxon_filter"] = "all"
    taxon_filter = st.selectbox(
        "확인할 식물 분류군",
        taxon_options,
        format_func=lambda value: (
            "전체 분류군" if value == "all" else taxon_labels.get(value, value)
        ),
        key="survey_taxon_filter",
    )
    if taxon_filter != "all":
        st.caption("종을 선택하면 상세 정보와 사진을 확인할 수 있습니다.")

    area_records = (
        all_area_records
        if taxon_filter == "all"
        else all_area_records.loc[all_area_records["taxon_id"].eq(taxon_filter)]
    )
    displayed_taxa = (
        available_taxa
        if taxon_filter == "all"
        else available_taxa.loc[available_taxa["taxon_id"].eq(taxon_filter)]
    )
    map_records = _filter_survey_records(observations, year, query, taxon_filter)
    map_areas = (
        all_areas
        if year == "전체" and not query.strip() and taxon_filter == "all"
        else summarize_survey_areas(map_records)
    )
    area_numbers = {
        str(row.area_name): int(row.area_number)
        for row in all_areas.itertuples()
    }

    left, right = st.columns([1.05, 1], gap="large")
    with left:
        st.markdown(
            '<div class="salpiri-map-heading"><span class="salpiri-kicker">KOREA · CITY / COUNTY</span>'
            '<span class="salpiri-source">번호를 눌러 조사구역별 종 기록 확인</span></div>',
            unsafe_allow_html=True,
        )
        fig = _survey_map_figure(map_areas, selected_area, area_numbers)
        event = st.plotly_chart(
            fig,
            width="stretch",
            on_select="rerun",
            selection_mode="points",
            key="survey_map",
            config={"displayModeBar": False},
        )
        points = getattr(getattr(event, "selection", None), "points", [])
        if points:
            area_name = points[0].get("customdata")
            if area_name and str(area_name) != selected_area:
                st.session_state["pending_survey_area"] = str(area_name)
                st.rerun()

        st.caption(
            f"{len(map_areas):,}개 조사구역 표시 · 번호는 조사자료의 평가단위 순위이며 행정구역 경계가 아닙니다"
        )
        st.caption(
            "행정경계: 통계청 시·군·구 2013 자료 · "
            "경계 원본은 [southkorea-maps](https://github.com/southkorea/southkorea-maps) "
            "저장소에서 제공"
        )
        popular_areas = map_areas.loc[
            map_areas["area_name"].isin(
                all_areas.head(16)["area_name"].astype(str)
            )
        ].sort_values("area_number")
        for start in range(0, len(popular_areas), 4):
            columns = st.columns(4, gap="small")
            for col, (_, area) in zip(
                columns, popular_areas.iloc[start : start + 4].iterrows()
            ):
                area_name = str(area["area_name"])
                number = area_numbers.get(area_name, 0)
                with col:
                    st.button(
                        f"{number:02d} · {area_name}",
                        key=f"survey_area_{number:02d}",
                        type="primary" if selected_area == area_name else "secondary",
                        help=f"조사기록 {int(area['record_count']):,}건 · 확인 분류군 {int(area['taxon_count']):,}종",
                        width="stretch",
                        on_click=_select_survey_area,
                        args=(area_name,),
                    )

    with right:
        with st.container(border=True):
            if selected_area == "전체 조사 구역":
                st.subheader("전국 식생 조사기록")
                st.caption("국립생태원 제5차 전국자연환경조사 · 식생자료")
            else:
                area_summary = all_areas.loc[
                    all_areas["area_name"].eq(selected_area)
                ]
                area_number = (
                    int(area_summary.iloc[0]["area_number"])
                    if not area_summary.empty
                    else 0
                )
                st.markdown(
                    f'<span class="salpiri-seal">조사 구역 {area_number:02d}</span>',
                    unsafe_allow_html=True,
                )
                st.subheader(selected_area)
                if not area_summary.empty and area_summary.iloc[0]["locality"]:
                    st.caption(str(area_summary.iloc[0]["locality"]))

            observation_count = len(area_records)
            taxon_count = len(displayed_taxa)
            metric_cols = st.columns(3)
            metric_cols[0].metric("조사기록", f"{observation_count:,}건")
            metric_cols[1].metric("확인 분류군", f"{taxon_count:,}종")
            metric_cols[2].metric(
                "조사 연도",
                " · ".join(
                    str(item) for item in sorted(area_records["survey_year"].unique())
                )
                or "자료 없음",
            )

            if area_records.empty:
                st.info("현재 필터에 해당하는 조사기록이 없습니다.")
            else:
                if 2020 in set(area_records["survey_year"]):
                    st.warning(
                        "2020년 원본의 ‘분류군’ 값은 모든 행에서 ‘담수어류’로 기록되어 있습니다. "
                        "이 값은 종 분류에 사용하지 않고, 식생 파일의 국명·학명 기준으로 표시합니다."
                    )
                if taxon_filter != "all":
                    selected_taxon = displayed_taxa.loc[
                        available_taxa["taxon_id"].eq(taxon_filter)
                    ]
                    if not selected_taxon.empty:
                        taxon = selected_taxon.iloc[0]
                        st.markdown("---")
                        _render_survey_taxon_detail(taxon, area_records, species)

                with st.expander(
                    f"조사 레코드 {len(area_records):,}건 자세히 보기 (페이지당 100건)",
                    expanded=False,
                ):
                    page_size = 100
                    page_count = max(1, (len(area_records) + page_size - 1) // page_size)
                    page_options = list(range(1, page_count + 1))
                    if st.session_state.get("survey_records_page", 1) not in page_options:
                        st.session_state["survey_records_page"] = 1
                    page = st.selectbox(
                        "레코드 페이지",
                        page_options,
                        format_func=lambda value: f"{value} / {page_count}",
                        key="survey_records_page",
                    )
                    start = (page - 1) * page_size
                    record_columns = [
                        "plot_id",
                        "survey_year",
                        "survey_date",
                        "name_ko",
                        "scientific_name",
                        "species_code",
                        "locality",
                        "survey_area",
                        "community",
                        "vegetation_type",
                        "latitude",
                        "longitude",
                        "elevation_m",
                        "terrain",
                        "microterrain",
                        "aspect",
                        "soil_type",
                        "slope",
                        "conservation_grade",
                        "canopy_dominant",
                        "subcanopy_dominant",
                        "shrub_dominant",
                        "herb_dominant",
                        "stratum",
                        "cover",
                        "source_taxon_group",
                    ]
                    page_records = area_records.iloc[start : start + page_size]
                    selection = st.dataframe(
                        page_records[record_columns],
                        hide_index=True,
                        width="stretch",
                        height=320,
                        on_select="rerun",
                        selection_mode="single-row",
                        key=(
                            f"survey_record_table_{page}_{year}_{selected_area}_"
                            f"{taxon_filter}_{query}"
                        ),
                    )
                    selected_rows = getattr(
                        getattr(selection, "selection", None), "rows", []
                    )
                    if selected_rows:
                        selected_record = page_records.iloc[int(selected_rows[0])]
                        st.markdown(
                            f"**원본 필드 전체 보기 · {selected_record['name_ko'] or '종명 미기록'}**"
                        )
                        st.json(json.loads(str(selected_record["source_attributes"])))

    if selected_area == "전체 조사 구역" and taxon_filter == "all":
        with st.expander(f"검색 결과 분류군 목록 ({len(available_taxa):,}종)"):
            st.dataframe(
                available_taxa[
                    [
                        "species_code",
                        "name_ko",
                        "scientific_name",
                        "observation_count",
                        "site_count",
                        "survey_years",
                    ]
                ],
                hide_index=True,
                width="stretch",
                height=360,
            )


def _render_biodiversity_catalog(biodiversity_catalog: pd.DataFrame) -> None:
    with st.expander(f"기관 대민서비스 자료 목록 ({len(biodiversity_catalog):,}건)"):
        st.caption(
            "국립생물자원관 대민서비스의 서식·자료 목록이며, 종별 출현 자료는 아닙니다."
        )
        catalog_query = st.text_input(
            "서비스 자료 검색",
            placeholder="자료명, 출처, 분류 또는 설명",
            key="biodiversity_catalog_search",
        )
        catalog = biodiversity_catalog
        if catalog_query.strip():
            catalog_text = catalog.fillna("").astype(str).agg(" ".join, axis=1)
            catalog = catalog.loc[
                catalog_text.str.casefold().str.contains(
                    catalog_query.strip().casefold(),
                    regex=False,
                )
            ]
        st.caption(f"검색 결과 {len(catalog):,}건")
        st.dataframe(
            catalog,
            hide_index=True,
            width="stretch",
            height=320,
        )


def _render_survey_analysis(
    vegetation_observations: pd.DataFrame,
    vegetation_taxa: pd.DataFrame | None,
    survey_areas: pd.DataFrame | None,
    species: pd.DataFrame,
    biodiversity_catalog: pd.DataFrame | None,
) -> None:
    st.subheader("전국 식생 조사 분석")
    st.caption(
        "국립생태원 제5차 전국자연환경조사 원자료를 분석하고, "
        "시·군·구 행정경계와 조사 지점·분류군 기록을 함께 확인합니다."
    )
    taxa_catalog = (
        summarize_vegetation_taxa(vegetation_observations)
        if vegetation_taxa is None
        else vegetation_taxa
    )
    all_areas = (
        summarize_survey_areas(vegetation_observations)
        if survey_areas is None
        else survey_areas
    )
    with st.container(key="salpiri-survey-metrics"):
        metrics = st.columns(4)
        metrics[0].metric("식생 조사기록", f"{len(vegetation_observations):,}건")
        metrics[1].metric("확인된 분류군", f"{len(taxa_catalog):,}종")
        metrics[2].metric("평가단위", f"{len(all_areas):,}곳")
        metrics[3].metric(
            "조사 연도",
            " · ".join(
                str(year)
                for year in sorted(vegetation_observations["survey_year"].unique())
            ),
        )
    st.info(
        "분포 표시는 2019·2020 식생 조사에서 기록된 지점에 한정됩니다. "
        "국가 생물종 통계는 총계 자료이며, 제공 파일에는 전국 동물 전체의 종별 출현 좌표가 없습니다."
    )
    _render_vegetation_workspace(
        vegetation_observations,
        taxa_catalog,
        all_areas,
        species,
    )
    if biodiversity_catalog is not None:
        _render_biodiversity_catalog(biodiversity_catalog)


def _render_main_workspace(
    regions: pd.DataFrame,
    species: pd.DataFrame,
    province_occurrence: pd.DataFrame | None,
    datasets: dict[str, pd.DataFrame] | None,
    vegetation_observations: pd.DataFrame,
    vegetation_taxa: pd.DataFrame | None,
    survey_areas: pd.DataFrame | None,
    biodiversity_catalog: pd.DataFrame | None,
) -> None:
    st.title("멸종위기종 생태지도")
    st.caption(
        "지역을 고르고 종을 살펴보세요. 어려운 용어는 줄이고, 지도·종 이름·전국 현황을 쉽게 찾아볼 수 있습니다."
    )
    if datasets is None:
        _render_endangered_workspace(regions, species, province_occurrence)
        return

    endangered_count = int(
        datasets["endangered_taxon_stats"]["designated_total"].sum()
    )
    province_count = len(datasets["province_occurrence"])
    with st.container(key="salpiri-main-metrics"):
        metrics = st.columns(3)
        metrics[0].metric("국내 자생생물 통계", f"{int(datasets['national_taxonomy_stats']['species_2024'].sum()):,}종")
        metrics[1].metric("멸종위기 야생생물", f"{endangered_count:,}종")
        metrics[2].metric("시·도별 출현 집계", f"{province_count}개 지역")
    st.info(
        "이 사이트에는 멸종위기종 282종의 고시 명단, 시·도별 집계, "
        "생태 상세가 있는 12종, 그리고 식생 조사에서 확인된 식물 기록이 있습니다. "
        "국가 종수는 집계값이므로 61,230종 모두의 상세 정보나 동물 전체의 출현 좌표를 뜻하지 않습니다. "
        "전국 식생 정보에서 관찰 지도, 식물별 전국 분포, 원자료 분석을 함께 살펴볼 수 있습니다."
    )
    view_options = ("map", "vegetation", "species", "statistics")
    if "main_view" not in st.session_state:
        if st.session_state.get("workspace_mode") == "survey":
            st.session_state["main_view"] = (
                "statistics"
                if st.session_state.get("expert_view") == "statistics"
                else "vegetation"
            )
        else:
            previous_view = st.session_state.get("public_view", "map")
            if previous_view in ("observations", "plants"):
                previous_view = "vegetation"
            st.session_state["main_view"] = (
                previous_view if previous_view in view_options else "map"
            )
    elif st.session_state["main_view"] in ("observations", "plants", "survey"):
        st.session_state["main_view"] = "vegetation"
    view = st.radio(
        "무엇을 찾으시나요?",
        view_options,
        format_func=lambda value: {
            "map": "지역 지도",
            "vegetation": "전국 식생 정보",
            "species": "멸종위기종 찾아보기",
            "statistics": "전국 생물 현황",
        }[value],
        help="지역 지도, 멸종위기종 도감, 전국 통계와 관찰·식물별 분포·조사 원자료를 한곳에서 살펴볼 수 있습니다.",
        horizontal=True,
        key="main_view",
    )
    if view == "map":
        _render_endangered_workspace(regions, species, province_occurrence)
    elif view == "species":
        render_species_directory(
            datasets["endangered_species_appendix"],
            species,
        )
    elif view == "vegetation":
        _render_national_vegetation_workspace(
            vegetation_observations,
            summarize_vegetation_taxa(vegetation_observations)
            if vegetation_taxa is None
            else vegetation_taxa,
            species,
            survey_areas,
            biodiversity_catalog,
        )
    else:
        render_stats_dashboard(datasets)


def render_map_workspace(
    regions: pd.DataFrame,
    species: pd.DataFrame,
    province_occurrence: pd.DataFrame | None = None,
    *,
    vegetation_observations: pd.DataFrame | None = None,
    vegetation_taxa: pd.DataFrame | None = None,
    survey_areas: pd.DataFrame | None = None,
    biodiversity_catalog: pd.DataFrame | None = None,
    datasets: dict[str, pd.DataFrame] | None = None,
) -> None:
    if vegetation_observations is None:
        _render_endangered_workspace(regions, species, province_occurrence)
        return

    st.markdown(
        '<span class="salpiri-kicker">SALPIRI</span>',
        unsafe_allow_html=True,
    )
    _render_main_workspace(
        regions,
        species,
        province_occurrence,
        datasets,
        vegetation_observations,
        vegetation_taxa,
        survey_areas,
        biodiversity_catalog,
    )
