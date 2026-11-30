
import os
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from scipy.stats import linregress

# =================================
# 1. 기본 설정
# =================================

st.set_page_config(
    page_title="지역별 의료 인프라와 건강검진",
    page_icon="🏥",
    layout="wide"
)

st.title("🏥 지역별 의료 인프라와 건강검진 수검률")

st.write(
    "우리나라 지역별 의료기관 수와 건강검진 수검률의 관계를 알아봅니다."
)

# =================================
# 2. CSV 파일 불러오기
# =================================

def read_csv_file(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {path}")

    for encoding in ["utf-8-sig", "cp949", "euc-kr", "utf-8"]:
        try:
            return pd.read_csv(path, encoding=encoding)
        except UnicodeDecodeError:
            continue

    raise ValueError(f"{path} 파일의 인코딩을 확인해 주세요.")


try:
    population = read_csv_file("data/population.csv")
    health = read_csv_file("data/health.csv")
    hospital = read_csv_file("data/hospital.csv")

except Exception as e:
    st.error(f"데이터를 불러올 수 없습니다: {e}")
    st.stop()

# =================================
# 3. 데이터 개요
# =================================

st.subheader("📋 데이터 개요")

for name, data in [
    ("인구 데이터", population),
    ("건강검진 데이터", health),
    ("의료기관 데이터", hospital)
]:
    st.markdown(f"### {name}")

    overview = pd.DataFrame({
        "열 이름": data.columns,
        "자료형": data.dtypes.astype(str).values,
        "빈 값 개수": data.isnull().sum().values
    })

    st.write(f"행 개수: {data.shape[0]}개")
    st.write(f"열 개수: {data.shape[1]}개")

    st.dataframe(
        overview,
        use_container_width=True,
        hide_index=True
    )

# =================================
# 4. 지역명 통일
# =================================

REGION_MAP = {
    "서울": "서울특별시",
    "부산": "부산광역시",
    "대구": "대구광역시",
    "인천": "인천광역시",
    "광주": "광주광역시",
    "대전": "대전광역시",
    "울산": "울산광역시",
    "세종": "세종특별자치시",
    "경기": "경기도",
    "강원": "강원특별자치도",
    "충북": "충청북도",
    "충남": "충청남도",
    "전북": "전북특별자치도",
    "전남": "전라남도",
    "경북": "경상북도",
    "경남": "경상남도",
    "제주": "제주특별자치도"
}


def normalize_region(value):
    value = str(value).strip()
    value = value.split()[0]
    value = value.split("(")[0].strip()

    return REGION_MAP.get(value, value)


# =================================
# 5. 인구 데이터 처리
# =================================

required_population = [
    "행정구역(시군구)별",
    "연령별"
]

if not all(col in population.columns for col in required_population):
    st.error("인구 자료의 열 이름을 확인해 주세요.")
    st.stop()

population_columns = [
    col for col in population.columns
    if str(col).startswith("20")
]

if not population_columns:
    st.error("인구 자료의 연도별 열을 찾을 수 없습니다.")
    st.stop()

population_year = population_columns[-1]

population = population[
    population["연령별"].astype(str).str.strip() == "계"
].copy()

population = population[
    ["행정구역(시군구)별", population_year]
].copy()

population.columns = ["지역", "인구수"]

population["지역"] = population["지역"].apply(normalize_region)

population["인구수"] = pd.to_numeric(
    population["인구수"],
    errors="coerce"
)

population = population[
    population["지역"] != "전국"
]

# =================================
# 6. 건강검진 데이터 처리
# =================================

required_health = [
    "시도",
    "대상인원",
    "수검인원"
]

if not all(col in health.columns for col in required_health):
    st.error("건강검진 파일의 열 이름을 확인해 주세요.")
    st.stop()

health = health[
    ["시도", "대상인원", "수검인원"]
].copy()

health.columns = [
    "지역",
    "대상인원",
    "수검인원"
]

health["지역"] = health["지역"].apply(normalize_region)

health["대상인원"] = pd.to_numeric(
    health["대상인원"],
    errors="coerce"
)

health["수검인원"] = pd.to_numeric(
    health["수검인원"],
    errors="coerce"
)

health["수검률(%)"] = (
    health["수검인원"] / health["대상인원"] * 100
)

# =================================
# 7. 의료기관 데이터 처리
# =================================

required_hospital = [
    "연도",
    "시도",
    "병의원_종합병원",
    "병의원_요양병원",
    "병의원_일반병원",
    "병의원_의원"
]

if not all(col in hospital.columns for col in required_hospital):
    st.error("의료기관 파일의 열 이름을 확인해 주세요.")
    st.stop()

# 2024년으로 고정

selected_year = 2024

st.sidebar.markdown("### 의료기관 자료 연도")
st.sidebar.markdown("**2024년**")

hospital["연도"] = pd.to_numeric(
    hospital["연도"],
    errors="coerce"
)

if selected_year not in hospital["연도"].values:
    st.error("의료기관 자료에 2024년 데이터가 없습니다.")
    st.stop()

hospital = hospital[
    hospital["연도"] == selected_year
].copy()

hospital["지역"] = hospital["시도"].apply(normalize_region)

facility_columns = [
    "병의원_종합병원",
    "병의원_요양병원",
    "병의원_일반병원",
    "병의원_의원"
]

for col in facility_columns:
    hospital[col] = pd.to_numeric(
        hospital[col],
        errors="coerce"
    )

hospital["의료기관 수"] = hospital[
    facility_columns
].sum(axis=1)

hospital = hospital[
    ["지역", "의료기관 수"]
]

# =================================
# 8. 데이터 결합
# =================================

df = pd.merge(
    health,
    hospital,
    on="지역",
    how="inner"
)

df = pd.merge(
    df,
    population,
    on="지역",
    how="inner"
)

df = df.dropna(
    subset=[
        "대상인원",
        "수검인원",
        "의료기관 수",
        "인구수"
    ]
)

df = df[
    (df["인구수"] > 0) &
    (df["대상인원"] > 0)
].copy()

df["인구 1만 명당 의료기관 수"] = (
    df["의료기관 수"] / df["인구수"] * 10000
)

if len(df) < 3:
    st.error("분석할 수 있는 지역이 3곳 미만입니다.")
    st.stop()

# =================================
# 9. 지역별 분석 데이터 표
# =================================

st.subheader("📊 1. 지역별 분석 데이터")

st.caption(
    f"의료기관 기준 연도: {selected_year}년 | "
    f"인구 기준: {population_year}"
)

display_df = df[
    [
        "지역",
        "인구수",
        "의료기관 수",
        "인구 1만 명당 의료기관 수",
        "대상인원",
        "수검인원",
        "수검률(%)"
    ]
].copy()

display_df = display_df.sort_values("지역")

st.dataframe(
    display_df.style.format({
        "인구수": "{:,.0f}",
        "의료기관 수": "{:,.0f}",
        "인구 1만 명당 의료기관 수": "{:.2f}",
        "대상인원": "{:,.0f}",
        "수검인원": "{:,.0f}",
        "수검률(%)": "{:.2f}%"
    }),
    use_container_width=True,
    hide_index=True
)

# =================================
# 10. 의료 인프라와 수검률 관계
# =================================

st.subheader("📈 2. 의료 인프라와 건강검진 수검률의 관계")

x_choice = st.radio(
    "가로축 기준 선택",
    [
        "의료기관 수",
        "인구 1만 명당 의료기관 수"
    ],
    horizontal=True
)

x = df[x_choice]
y = df["수검률(%)"]

if x.nunique() < 2:
    st.error("의료 인프라 지표의 값이 모두 같아 회귀선을 계산할 수 없습니다.")
    st.stop()

result = linregress(x, y)

slope = result.slope
intercept = result.intercept
r_value = result.rvalue

# =================================
# 11. 버블 크기 계산
# =================================

# 인구 규모 차이를 강조
# 가장 인구가 적은 지역을 기준으로 계산

min_population = df["인구수"].min()

df["버블크기"] = (
    df["인구수"] / min_population
) ** 1.5

# =================================
# 12. 버블차트 생성
# =================================

st.markdown("### 🔵 주민등록 인구를 나타내는 버블차트")

st.write(
    "원의 크기가 클수록 주민등록 인구가 많은 지역입니다. "
    "인구 규모 차이를 쉽게 비교하도록 원의 크기 차이를 강조했습니다."
)

fig = px.scatter(
    df,
    x=x_choice,
    y="수검률(%)",
    size="버블크기",
    size_max=85,
    hover_data={
        "지역": True,
        "인구수": ":,.0f",
        "의료기관 수": ":,.0f",
        "인구 1만 명당 의료기관 수": ":.2f",
        "수검률(%)": ":.2f",
        "버블크기": False
    },
    labels={
        x_choice: x_choice,
        "수검률(%)": "건강검진 수검률(%)",
        "인구수": "주민등록 인구 수"
    },
    title="지역별 의료 인프라와 건강검진 수검률"
)

fig.update_traces(
    marker=dict(
        opacity=0.7,
        line=dict(
            width=1.5,
            color="white"
        )
    )
)

# =================================
# 13. 지역명 자동 배치
# =================================

# 그래프의 좌표 범위

x_min = x.min()
x_max = x.max()
y_min = y.min()
y_max = y.max()

x_range = max(x_max - x_min, 1)
y_range = max(y_max - y_min, 1)

plot_width = 1100
plot_height = 650

label_data = []

for _, row in df.iterrows():

    px_x = (
        (row[x_choice] - x_min)
        / x_range * plot_width
    )

    px_y = (
        (y_max - row["수검률(%)"])
        / y_range * plot_height
    )

    label_data.append({
        "지역": row["지역"],
        "x": row[x_choice],
        "y": row["수검률(%)"],
        "px": px_x,
        "py": px_y,
        "width": max(90, len(row["지역"]) * 13 + 20),
        "height": 34
    })

# 서로 가까운 지역부터 처리

label_data.sort(
    key=lambda item: (item["px"], item["py"])
)

placed_labels = []

# 이름표 후보 위치

candidates = [
    (0, -75),
    (0, 75),
    (100, -50),
    (-100, -50),
    (100, 50),
    (-100, 50),
    (160, 0),
    (-160, 0),
    (0, -125),
    (0, 125),
    (160, -85),
    (-160, -85),
    (160, 85),
    (-160, 85),
    (220, 0),
    (-220, 0),
    (70, -140),
    (-70, -140),
    (70, 140),
    (-70, 140),
    (230, -120),
    (-230, -120),
    (230, 120),
    (-230, 120)
]

for item in label_data:

    best_position = None
    best_score = float("inf")

    width = item["width"]
    height = item["height"]

    for dx, dy in candidates:

        center_x = item["px"] + dx
        center_y = item["py"] + dy

        left = center_x - width / 2
        right = center_x + width / 2
        top = center_y - height / 2
        bottom = center_y + height / 2

        score = 0

        # 그래프 밖으로 나가는 위치에 불이익

        if left < 0:
            score += abs(left) * 100

        if right > plot_width:
            score += (right - plot_width) * 100

        if top < 0:
            score += abs(top) * 100

        if bottom > plot_height:
            score += (bottom - plot_height) * 100

        # 기존 이름표와 겹치는 정도 계산

        for old in placed_labels:

            overlap_x = max(
                0,
                min(right, old["right"])
                - max(left, old["left"])
            )

            overlap_y = max(
                0,
                min(bottom, old["bottom"])
                - max(top, old["top"])
            )

            overlap_area = overlap_x * overlap_y

            score += overlap_area * 100

        # 원래 데이터 점에서 너무 멀어지지 않게 함

        score += (dx ** 2 + dy ** 2) * 0.01

        if score < best_score:

            best_score = score

            best_position = {
                "dx": dx,
                "dy": dy,
                "left": left,
                "right": right,
                "top": top,
                "bottom": bottom
            }

    placed_labels.append(best_position)

    # 지역명 표시

    fig.add_annotation(
        x=item["x"],
        y=item["y"],
        xref="x",
        yref="y",
        text=f"<b>{item['지역']}</b>",
        showarrow=True,
        arrowhead=0,
        arrowsize=1,
        arrowwidth=1,
        arrowcolor="#64748b",
        ax=best_position["dx"],
        ay=best_position["dy"],
        bgcolor="rgba(255,255,255,0.98)",
        bordercolor="#64748b",
        borderwidth=1,
        borderpad=5,
        font=dict(
            size=12,
            color="#172554"
        )
    )

# =================================
# 14. 회귀선 추가
# =================================

line_x = [x.min(), x.max()]

line_y = [
    slope * value + intercept
    for value in line_x
]

fig.add_trace(
    go.Scatter(
        x=line_x,
        y=line_y,
        mode="lines",
        name="회귀선",
        line=dict(
            color="#FF8C42",
            width=2.5
        )
    )
)

# =================================
# 15. 그래프 디자인
# =================================

fig.update_layout(
    height=900,
    margin=dict(
        l=100,
        r=100,
        t=100,
        b=100
    ),
    xaxis_title=x_choice,
    yaxis_title="건강검진 수검률(%)",
    legend_title="그래프 설명",
    hoverlabel=dict(
        font_size=14
    ),
    font=dict(
        size=13
    ),
    plot_bgcolor="white"
)

fig.update_xaxes(
    showgrid=True,
    gridcolor="#E5E7EB"
)

fig.update_yaxes(
    showgrid=True,
    gridcolor="#E5E7EB",
    automargin=True
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# =================================
# 16. 그래프 해석 안내
# =================================

st.markdown("### 💡 버블차트 읽는 방법")

st.markdown("""
- **원의 크기:** 주민등록 인구 수를 바탕으로 강조한 크기
- **가로축:** 의료기관 수 또는 인구 1만 명당 의료기관 수
- **세로축:** 건강검진 수검률
- **회귀선:** 의료 인프라와 수검률 사이의 전체적인 경향
- **큰 원:** 주민등록 인구가 많은 지역
- **작은 원:** 주민등록 인구가 적은 지역

원의 크기와 위치를 함께 살펴보면
지역별 인구 규모와 의료 인프라, 건강검진 수검률의 관계를
한눈에 비교할 수 있습니다.
""")

# =================================
# 17. 자료 이용 시 유의사항
# =================================

st.divider()

st.subheader("⚠️ 자료 이용 시 유의사항")

st.markdown("""
- 건강검진 수검률은 수검인원을 대상인원으로 나누어 계산했습니다.
- 의료기관 수는 종합병원, 요양병원, 일반병원, 의원의 합계입니다.
- 의료기관 자료는 2024년을 기준으로 분석합니다.
- 버블 크기는 주민등록 인구 수를 바탕으로 시각적 차이를 강조했습니다.
- 건강검진 자료에는 연도가 표시되어 있지 않아 다른 자료와 기준 시점이 다를 수 있습니다.
- 건강검진 자료에 서울과 경기도가 없어 해당 지역은 분석에서 제외될 수 있습니다.
- 상관관계가 나타나더라도 의료기관 수가 건강검진 수검률의 원인이라고 단정할 수는 없습니다.
""")

st.divider()

st.caption(
    "지역별 의료 인프라와 건강검진 수검률 분석 프로젝트"
)
