from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Талдау орталығы", page_icon="📊", layout="wide")
COLORS = ["#00786C", "#4658BA", "#D87A23", "#A44272", "#3286AC"]
# Файл атауы, мәтіндік бағандар, сандық бағандар
PROJECTS = {
    "Дүкен сатылымы": ("sales", ["city", "category", "product"], ["quantity", "price"]),
    "Студент үлгерімі": ("students", ["subject", "student"], ["score"]),
    "Жеке қаржы": ("finance", ["category"], ["income", "expense"]),
    "Аурухана": ("hospital", ["department"], ["patients", "discharged"]),
    "Әлеуметтік желі": ("social", ["platform"], ["views", "followers", "reactions"]),
}
LABEL = dict(date="Күн", city="Қала", category="Санат", product="Тауар",
             student="Студент", subject="Пән", department="Бөлім", platform="Платформа",
             revenue="Түсім (₸)", score="Балл", expense="Шығын (₸)", income="Кіріс (₸)",
             patients="Қабылданғандар", views="Қаралым", reactions="Реакция",
             discharged="Шыққандар", followers="Жаңа жазылушылар", count="Бағалар саны")


def number(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".").replace(",", " ")


def money(value):
    return number(value) + " ₸"


def metrics(items):
    for column, (label, value) in zip(st.columns(len(items)), items):
        column.metric(label, value, border=True)


def chart(fig, title):
    fig.update_layout(height=330, margin=dict(t=15, l=10, r=10, b=10),
                      legend=dict(orientation="h", y=-0.25), separators=", ")
    with st.container(border=True):
        st.markdown(f"**{title}**")
        st.plotly_chart(fig, theme=None, width="stretch", config={"displaylogo": False})


def leaders(series):
    return ", ".join(map(str, series[series == series.max()].index))


st.sidebar.header("Талдау орталығы")
title = st.sidebar.selectbox("Жоба", list(PROJECTS))
key, groups, numbers = PROJECTS[title]
sample = Path(__file__).with_name(key + ".csv")
upload = st.sidebar.file_uploader("Өз CSV файлыңызды жүктеңіз", type="csv", key=key)
st.sidebar.download_button("Үлгі CSV алу", sample.read_bytes(), sample.name, "text/csv")
st.title(title)
st.caption("3-практикалық жұмыс  /  " + (upload.name if upload else "Үлгі деректер · " + sample.name))

# 1–4. Бастапқы файлды өзгеріссіз көрсету
try:
    raw = pd.read_csv(upload if upload else sample, encoding="utf-8-sig", dtype=str)
except (ValueError, UnicodeError, OSError):
    st.error("CSV оқылмады. UTF-8 кодтауын және үтірмен бөлінген бағандарды тексеріңіз.")
    st.stop()

with st.expander(f"Бастапқы CSV  ·  {len(raw)} жол  ·  {len(raw.columns)} баған"):
    st.text(", ".join(raw.columns))
    full, first = st.tabs(["Барлық дерек", "Алғашқы 10 жол"])
    full.dataframe(raw, hide_index=True)
    first.dataframe(raw.head(10), hide_index=True)

df = raw.copy()
df.columns = df.columns.str.strip().str.lower()
required = ["date"] + groups + numbers
missing = [c for c in required if c not in df]
if missing or df.columns.has_duplicates:
    st.error("Жетіспейтін бағандар — " + ", ".join(missing) if missing else "Баған атаулары қайталанады.")
    st.stop()

# Тазалау және есептеу
df["date"] = pd.to_datetime(df.date, format="%Y-%m-%d", errors="coerce")
for field in groups:
    df[field] = df[field].str.strip().replace("", pd.NA)
for field in numbers:
    df[field] = pd.to_numeric(df[field], errors="coerce").astype(float)
    df = df[df[field].between(0, 100 if field == "score" else float("inf"), inclusive="both")
            & (df[field] < float("inf"))].copy()
df = df.dropna(subset=required).copy()
if key == "sales":
    df = df[df.quantity % 1 == 0].copy()
    df["revenue"] = df.quantity * df.price
elif key == "finance":
    df["balance"] = df.income - df.expense
if len(df) != len(raw):
    st.warning(f"Қате немесе бос мәндерге байланысты {len(raw) - len(df)} жол алынып тасталды.")
if df.empty:
    st.error("Жарамды жол жоқ. Күн форматы YYYY-MM-DD болуы керек.")
    st.stop()

# 11–12. Барлық көрсеткіштер бірдей сүзгілерге тәуелді
st.sidebar.subheader("Сүзгілер")
filtered = df
for field in groups[:2]:
    choices = sorted(df[field].unique())
    selected = st.sidebar.multiselect(LABEL[field], choices, default=choices)
    filtered = filtered[filtered[field].isin(selected)]
if filtered.empty:
    st.info("Сәйкес деректер жоқ. Сүзгіден басқа мән таңдаңыз.")
    st.stop()
data = filtered.sort_values("date")
st.caption(f"{data.date.min():%d.%m.%Y} — {data.date.max():%d.%m.%Y}  ·  {len(data)} жол таңдалды")

# 5–8, 13, 17–18. Негізгі көрсеткіштер
if key == "sales":
    metrics([("Жалпы түсім", money(data.revenue.sum())), ("Сатылған дана", number(data.quantity.sum())),
             ("Тапсырыс саны", len(data)), ("Орташа чек", money(data.revenue.mean()))])
    sold = data.groupby("product").quantity.sum()
    earned = data.groupby("product").revenue.sum()
    st.success(f"Ең көп сатылған тауар — {leaders(sold)} ({number(sold.max())} дана)  •  "
               f"Ең көп түсім әкелген тауар — {leaders(earned)} ({money(earned.max())})")
    bar, pie, value, trend = "city", "category", "revenue", ["revenue"]
elif key == "students":
    scores = data.groupby("student").score.mean()
    metrics([("Студент саны", len(scores)), ("Орташа балл", number(data.score.mean())),
             ("Ең жоғары балл", number(data.score.max())), ("Бағалар саны", len(data))])
    st.success(f"Үздік студент — {leaders(scores)} · {number(scores.max())} балл")
    bar, pie, value, trend = "subject", "subject", "score", ["score"]
elif key == "finance":
    income = data.income.sum()
    metrics([("Кіріс", money(income)), ("Шығын", money(data.expense.sum())),
             ("Үнем", money(data.balance.sum())),
             ("Үнем үлесі", number(data.balance.sum() / income * 100) + "%" if income else "—")])
    bar, pie, value, trend = "category", "category", "expense", ["income", "expense"]
elif key == "hospital":
    metrics([("Қабылданғандар", number(data.patients.sum())), ("Шыққандар", number(data.discharged.sum())),
             ("Бөлім саны", data.department.nunique()),
             ("Күніне орташа қабылдау", number(data.patients.sum() / data.date.nunique()))])
    bar, pie, value, trend = "department", "department", "patients", ["patients", "discharged"]
else:
    views = data.views.sum()
    metrics([("Қаралым", number(views)), ("Жаңа жазылушылар", number(data.followers.sum())),
             ("Реакция", number(data.reactions.sum())),
             ("Белсенділік", number(data.reactions.sum() / views * 100) + "%" if views else "—")])
    bar, pie, value, trend = "platform", "platform", "views", ["views", "reactions"]

# 14–16, 19. Бағандық, дөңгелек және сызықтық диаграммалар
agg = "mean" if key == "students" else "sum"
by_group = data.groupby(bar, as_index=False)[value].agg(agg).sort_values(value, ascending=False)
part = {"hospital": "discharged", "social": "followers"}.get(key, value)
if key == "students":
    part = "count"
    shares = data.groupby(pie).size().reset_index(name=part)
else:
    shares = data.groupby(pie, as_index=False)[part].sum()
left, right = st.columns(2)
with left:
    bars = px.bar(by_group, x=bar, y=value, color=bar, labels=LABEL, color_discrete_sequence=COLORS)
    bars.update_layout(showlegend=False)
    chart(bars, LABEL[bar] + " бойынша " + ("орташа балл" if agg == "mean" else LABEL[value].lower()))
with right:
    if shares[part].sum():
        chart(px.pie(shares, names=pie, values=part, hole=.55, labels=LABEL, color_discrete_sequence=COLORS),
              LABEL[pie] + " бойынша үлес · " + LABEL[part])
    else:
        st.info("Жалпы мән нөлге тең. Үлесті есептеу мүмкін емес.")
daily = data.groupby("date", as_index=False)[trend].agg(agg).rename(columns=LABEL)
chart(px.line(daily, x="Күн", y=[LABEL[c] for c in trend], markers=True,
              labels={"value": LABEL[value] if len(trend) == 1 else "Мән", "variable": "Көрсеткіш"},
              color_discrete_sequence=COLORS), "Күндік динамика")

# 6–10. Баға талдауы
if key == "sales":
    st.subheader("Бірлік бағасы")
    low, high = data.price.min(), data.price.max()
    metrics([("Ең арзан", money(low)), ("Ең қымбат", money(high)), ("Орташа баға", money(data.price.mean()))])
    for label, price in [("Ең арзан", low), ("Ең қымбат", high)]:
        st.text(label + " — " + ", ".join(data.loc[data.price == price, "product"].unique()))
    basic, expensive, ordered = st.tabs(["Сүзілген кесте", "50 000 ₸-ден жоғары", "Баға бойынша ↓"])
    basic.dataframe(data, hide_index=True)
    expensive.dataframe(data[data.price > 50000], hide_index=True)
    ordered.dataframe(data.sort_values("price", ascending=False), hide_index=True)
else:
    st.subheader("Сүзілген кесте")
    st.dataframe(data, hide_index=True)

# 20. Excel үшін UTF-8 BOM
st.download_button("Сүзілген нәтижені жүктеу", data.to_csv(index=False).encode("utf-8-sig"),
                   key + "_analysis.csv", "text/csv", type="primary")
