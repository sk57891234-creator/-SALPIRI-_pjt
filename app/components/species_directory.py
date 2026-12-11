"""Accessible search and detail view for the official endangered-species list."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.species_detail import render_species_detail


def _find_species_detail(
    appendix_row: pd.Series,
    species: pd.DataFrame,
    appendix: pd.DataFrame,
) -> pd.Series | None:
    scientific_name = str(appendix_row["scientific_name"]).strip().casefold()
    exact = species.loc[
        species["scientific_name"].fillna("").astype(str).str.strip().str.casefold()
        .eq(scientific_name)
    ]
    if len(exact) == 1:
        return exact.iloc[0]

    binomial = " ".join(scientific_name.split()[:2])
    appendix_names = appendix["scientific_name"].fillna("").astype(str).str.casefold()
    if appendix_names.map(lambda name: " ".join(name.split()[:2])).eq(binomial).sum() != 1:
        return None
    details = species.loc[
        species["scientific_name"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.casefold()
        .map(lambda name: " ".join(name.split()[:2]))
        .eq(binomial)
    ]
    return details.iloc[0] if len(details) == 1 else None


def render_species_directory(
    appendix: pd.DataFrame,
    species: pd.DataFrame,
) -> None:
    st.subheader("멸종위기 야생생물 282종")
    st.caption(
        "국립생물자원관 「2024 국가생물다양성 통계자료집」 부록의 고시 명단입니다. "
        "이름·학명·등급으로 찾고, 자료에 상세 정보가 있는 종은 사진과 생태 정보를 함께 확인할 수 있습니다."
    )
    query_col, grade_col = st.columns([2, 1], gap="small")
    with query_col:
        query = st.text_input(
            "종 이름 또는 학명",
            placeholder="예: 산양, 늑대, Canis lupus",
            key="public_species_query",
        )
    with grade_col:
        grade = st.selectbox(
            "멸종위기 등급",
            ("전체", "I급", "II급"),
            key="public_species_grade",
        )

    filtered = appendix.copy()
    if grade != "전체":
        filtered = filtered.loc[filtered["grade"].eq(grade)]
    normalized_query = query.strip().casefold()
    if normalized_query:
        searchable = (
            filtered["name_ko"].fillna("").astype(str)
            + "\n"
            + filtered["scientific_name"].fillna("").astype(str)
        ).str.casefold()
        filtered = filtered.loc[searchable.str.contains(normalized_query, regex=False)]
    filtered = filtered.reset_index(drop=True)
    st.caption(f"검색 결과 {len(filtered):,}종")
    if filtered.empty:
        st.info("일치하는 종이 없습니다. 국명이나 학명을 확인해 주세요.")
        return

    st.dataframe(
        filtered[["grade", "name_ko", "scientific_name"]],
        hide_index=True,
        width="stretch",
        height=300,
        column_config={
            "grade": "등급",
            "name_ko": "국명",
            "scientific_name": "학명",
        },
    )
    if st.session_state.get("public_species_selection", 0) >= len(filtered):
        st.session_state["public_species_selection"] = 0
    selected_index = st.selectbox(
        "상세 확인할 종",
        range(len(filtered)),
        format_func=lambda index: (
            f"{filtered.iloc[index]['name_ko']} · "
            f"{filtered.iloc[index]['grade']} · "
            f"{filtered.iloc[index]['scientific_name']}"
        ),
        key="public_species_selection",
    )
    selected = filtered.iloc[selected_index]
    detail = _find_species_detail(selected, species, appendix)
    st.divider()
    if detail is not None:
        render_species_detail(
            species,
            str(detail["species_id"]),
            show_header=False,
        )
        return

    st.subheader(str(selected["name_ko"]))
    st.markdown(f"*{selected['scientific_name']}* · 멸종위기 {selected['grade']}")
    st.info(
        "현재 제공된 자료에서 확인되는 것은 고시 명단 정보입니다. "
        "이 종의 전국 출현 좌표·사진·상세 생태정보는 자료에 없어 임의로 표시하지 않습니다."
    )
