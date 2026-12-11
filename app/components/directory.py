"""Searchable species directory with inline detail selection."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.data_loader import filter_species

FILTERS = {
    "전체 동·식물": {},
    "동물": {"kind": "animal"},
    "식물": {"kind": "plant"},
    "멸종위기 I급": {"grade": "grade1"},
    "멸종위기 II급": {"grade": "grade2"},
    "강원특별자치도": {"gangwon_only": True},
}


def _reset_directory() -> None:
    st.session_state["directory_query"] = ""
    st.session_state["directory_filter"] = "전체 동·식물"


def render_directory(species: pd.DataFrame) -> None:
    st.header("동·식물 도감")
    st.caption("국문명·학명 또는 지역 번호로 검색하고 상세 정보를 선택하세요.")
    query = st.text_input(
        "종 검색",
        placeholder="예: 산양, Cypripedium, 01",
        key="directory_query",
    )
    selected_filter = st.radio(
        "필터",
        list(FILTERS),
        horizontal=True,
        key="directory_filter",
    )
    filtered = filter_species(species, query, **FILTERS[selected_filter])
    st.markdown(f"**{len(filtered)}종 표시 중**")

    if filtered.empty:
        st.info(
            "검색 조건에 맞는 멸종위기 동·식물이 없습니다. "
            "검색어를 지우거나 전체 필터로 돌아가 보세요."
        )
        st.button(
            "검색·필터 초기화",
            key="clear_directory",
            on_click=_reset_directory,
        )
        return

    for start in range(0, len(filtered), 4):
        cols = st.columns(4)
        for col, (_, item) in zip(cols, filtered.iloc[start : start + 4].iterrows()):
            with col:
                with st.container(border=True):
                    st.markdown(f"### {item['name_ko']}")
                    st.caption(f"*{item['scientific_name']}*")
                    st.markdown(f"{item['kind_label']} · {item['grade']}")
                    st.caption(f"지역 {', '.join(str(item['regions']).split(';'))}")
                    st.write(str(item["short_desc"]))
                    if st.button(
                        "상세 보기",
                        key=f"directory_{item['species_id']}",
                        use_container_width=True,
                    ):
                        st.session_state["species"] = str(item["species_id"])
                        st.rerun()