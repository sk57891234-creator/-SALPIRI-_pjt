"""Inline species encyclopedia panel."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from app.data_loader import resolve_image_path

IMAGE_CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "species_images.csv"


@st.cache_data(show_spinner=False)
def _load_species_image_catalog() -> pd.DataFrame:
    return pd.read_csv(IMAGE_CATALOG_PATH, encoding="utf-8", keep_default_na=False)


def render_species_detail(
    species: pd.DataFrame,
    species_id: str,
    *,
    show_header: bool = True,
) -> None:
    if show_header:
        st.header("선택 종 상세")
    matches = species.loc[species["species_id"].eq(species_id)]
    if matches.empty:
        st.info("상세 정보를 선택해 주세요.")
        return
    item = matches.iloc[0]
    st.subheader(str(item["name_ko"]))
    st.markdown(
        f'<span class="salpiri-seal">{item["kind_label"]}</span>'
        f'<span class="salpiri-seal">{item["grade"]}</span>'
        f'<span class="salpiri-seal">{item["iucn"]}</span>'
        f'<span class="salpiri-seal">{item["monument"]}</span>',
        unsafe_allow_html=True,
    )

    left, right = st.columns([1, 2], gap="large")
    with left:
        image_catalog = _load_species_image_catalog()
        image_matches = image_catalog.loc[
            image_catalog["species_id"].eq(str(item["species_id"]))
        ]
        image_info = image_matches.iloc[0] if not image_matches.empty else None
        image_path = (
            image_info["image_path"]
            if image_info is not None
            else item["image_path"]
        )
        image = resolve_image_path(image_path)
        if image_info is not None and image is None:
            st.error(f"등록된 종 사진 파일을 찾을 수 없습니다: {image_path}")
        elif image is None:
            st.markdown(
                f"""
                <div class="salpiri-card" style="min-height:210px;display:grid;place-items:center;text-align:center">
                  <div><div style="font-size:2rem;color:#1F4B3B">SALPIRI</div>
                  <strong>{item['name_ko']}</strong><br>
                  <span class="salpiri-source">이미지 자료 없음 · 정보 카드로 표시</span></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.image(str(image), use_container_width=True, caption=str(item["name_ko"]))
            if image_info is not None:
                st.caption(
                    f"사진: {image_info['artist']} · {image_info['license']}"
                )
                st.markdown(
                    f"[이용 허가]({image_info['license_url']})"
                )
                st.caption(str(image_info["image_note"]))
        st.markdown(
            f"**연결된 생태지역:** {', '.join(str(item['regions']).split(';'))}"
        )
    with right:
        st.markdown(f"**분류체계**  \n{item['taxonomy']}")
        st.markdown(f"**학명 · 영명**  \n*{item['scientific_name']}* · {item['name_en']}")
        metrics = st.columns(2)
        metrics[0].markdown(f"**크기·형태**  \n{item['size_weight']}")
        metrics[1].markdown(f"**국내 현황**  \n{item['population']}")
        metrics[0].markdown(f"**먹이·생육 환경**  \n{item['diet']}")
        metrics[1].markdown(f"**번식·개화기**  \n{item['breeding']}")
        st.markdown(f"**생태와 서식 환경**  \n{item['ecology']}")
        st.markdown(f"**위협 요인**  \n{item['threat']}")
        st.markdown("**복원·보전 이력**")
        timeline = [step.strip() for step in str(item["timeline"]).split("|") if step.strip()]
        if timeline:
            cols = st.columns(len(timeline))
            for col, step in zip(cols, timeline):
                col.markdown(f'<div class="salpiri-card">{step}</div>', unsafe_allow_html=True)