import requests
import pandas as pd
import streamlit as st

# ============================================================
#  НАЛАШТУВАННЯ СТОРІНКИ
# ============================================================
st.set_page_config(page_title="NHL Shots Predictor", page_icon="🏒", layout="centered")

# Стилізація заголовка
st.title("🏒 NHL Shot Totals Predictor")
st.markdown("#### Формула: (Shots For + Shots Against) / 2")
st.divider()

# ============================================================
#  КОНСТАНТИ ТА ДАНІ
# ============================================================

TEAM_MAP = {
    "ANAHEIM DUCKS": "ANA", "ARIZONA COYOTES": "ARI", "BOSTON BRUINS": "BOS",
    "BUFFALO SABRES": "BUF", "CALGARY FLAMES": "CGY", "CAROLINA HURRICANES": "CAR",
    "CHICAGO BLACKHAWKS": "CHI", "COLORADO AVALANCHE": "COL", "COLUMBUS BLUE JACKETS": "CBJ",
    "DALLAS STARS": "DAL", "DETROIT RED WINGS": "DET", "EDMONTON OILERS": "EDM",
    "FLORIDA PANTHERS": "FLA", "LOS ANGELES KINGS": "LAK", "MINNESOTA WILD": "MIN",
    "MONTREAL CANADIENS": "MTL", "NASHVILLE PREDATORS": "NSH", "NEW JERSEY DEVILS": "NJD",
    "NEW YORK ISLANDERS": "NYI", "NEW YORK RANGERS": "NYR", "OTTAWA SENATORS": "OTT",
    "PHILADELPHIA FLYERS": "PHI", "PITTSBURGH PENGUINS": "PIT", "SAN JOSE SHARKS": "SJS",
    "SEATTLE KRAKEN": "SEA", "ST. LOUIS BLUES": "STL", "TAMPA BAY LIGHTNING": "TBL",
    "TORONTO MAPLE LEAFS": "TOR", "VANCOUVER CANUCKS": "VAN", "VEGAS GOLDEN KNIGHTS": "VGK",
    "WASHINGTON CAPITALS": "WSH", "WINNIPEG JETS": "WPG", "UTAH HOCKEY CLUB": "UTA" # Додав Юту, бо Арізона переїхала
}

# Інвертуємо словник для зручного пошуку в інтерфейсі (Назва -> Триграма)
NAME_TO_TRIGRAM = {k.title(): v for k, v in TEAM_MAP.items()}
SORTED_TEAMS = sorted(NAME_TO_TRIGRAM.keys())

STATS_URL = "https://api.nhle.com/stats/rest/en/team/summary"

# ============================================================
#  ФУНКЦІЇ (З КЕШУВАННЯМ)
# ============================================================

@st.cache_data(ttl=3600) # Кешуємо дані на 1 годину, щоб не спамити API
def get_nhl_shots_data(season="20242025"): # Змінив на актуальний сезон, якщо треба
    params = {
        "cayenneExp": f"seasonId={season} and gameTypeId=2"
    }
    try:
        r = requests.get(STATS_URL, params=params, timeout=10)
        r.raise_for_status()
        data = r.json().get("data", [])
    except Exception as e:
        st.error(f"Помилка API: {e}")
        return pd.DataFrame()

    rows = []
    for t in data:
        full_name = t.get("teamFullName", "").upper()
        # Спроба знайти триграму, або використовуємо перші 3 літери як фолбек
        trig = TEAM_MAP.get(full_name, full_name[:3].upper()) 
        
        rows.append({
            "team": trig,
            "teamFullName": full_name,
            "shotsFor": t.get("shotsForPerGame", 0),
            "shotsAgainst": t.get("shotsAgainstPerGame", 0),
        })
    
    return pd.DataFrame(rows)

# ============================================================
#  ІНТЕРФЕЙС
# ============================================================

# 1. Завантаження даних
with st.spinner('Завантаження статистики з NHL API...'):
    df = get_nhl_shots_data()

if df.empty:
    st.error("Не вдалося отримати дані. Спробуйте пізніше.")
    st.stop()

# 2. Блок вибору команд
col1, col2 = st.columns(2)

with col1:
    st.subheader("🏠 Вдома")
    home_name = st.selectbox("Оберіть домашню команду", SORTED_TEAMS, index=SORTED_TEAMS.index("New York Islanders") if "New York Islanders" in SORTED_TEAMS else 0)

with col2:
    st.subheader("✈️ На виїзді")
    # Автоматично обираємо іншу команду, щоб не співпадали
    default_away = "Seattle Kraken" if "Seattle Kraken" in SORTED_TEAMS else SORTED_TEAMS[1]
    away_name = st.selectbox("Оберіть виїзну команду", SORTED_TEAMS, index=SORTED_TEAMS.index(default_away))

# 3. Отримання статистики обраних команд
home_trigram = NAME_TO_TRIGRAM[home_name]
away_trigram = NAME_TO_TRIGRAM[away_name]

home_stats = df[df['team'] == home_trigram].iloc[0]
away_stats = df[df['team'] == away_trigram].iloc[0]

# 4. Розрахунок бази
exp_home = (home_stats['shotsFor'] + away_stats['shotsAgainst']) / 2
exp_away = (away_stats['shotsFor'] + home_stats['shotsAgainst']) / 2
base_total = exp_home + exp_away

# 5. Відображення детальної статистики
st.markdown("### 📊 Статистичний розбір")
stat_col1, stat_col2 = st.columns(2)

with stat_col1:
    st.info(f"**{home_name}**")
    st.write(f"Кидають самі: **{home_stats['shotsFor']:.2f}**")
    st.write(f"Дозволяють (vs): **{home_stats['shotsAgainst']:.2f}**")
    st.write(f"🆘 Очікувані кидки: **{exp_home:.2f}**")

with stat_col2:
    st.warning(f"**{away_name}**")
    st.write(f"Кидають самі: **{away_stats['shotsFor']:.2f}**")
    st.write(f"Дозволяють (vs): **{away_stats['shotsAgainst']:.2f}**")
    st.write(f"🆘 Очікувані кидки: **{exp_away:.2f}**")

st.divider()

# 6. Коригування (Фактори)
st.subheader("🔧 Коригування (Factors)")
c1, c2, c3 = st.columns(3)

with c1:
    is_b2b = st.toggle("Back-to-Back (Втомлені гості)", value=False)
with c2:
    bad_goalie = st.toggle("Слабкий воротар (Дірка)", value=False)
with c3:
    bookie_line = st.number_input("Лінія Букмекера", min_value=40.0, max_value=80.0, value=59.5, step=0.5)

correction = 0
if is_b2b:
    correction -= 1.8
if bad_goalie:
    correction += 1.5

final_pred = base_total + correction
diff = final_pred - bookie_line

# 7. ФІНАЛЬНИЙ РЕЗУЛЬТАТ
st.divider()
st.subheader("🎯 Прогноз")

# Великі метрики
m1, m2, m3 = st.columns(3)
m1.metric("Базовий тотал", f"{base_total:.2f}")
m2.metric("З урахуванням факторів", f"{final_pred:.2f}", delta=f"{correction:+.1f}")
m3.metric("Різниця з лінією", f"{diff:+.2f}", delta_color="off")

# Вердикт
if diff >= 2.5:
    st.success(f"🔥 **СИЛЬНИЙ OVER** (Більше). Запас: +{diff:.2f}")
elif diff > 1.0:
    st.success(f"👍 **Добрий OVER** (Більше). Запас: +{diff:.2f}")
elif diff <= -2.5:
    st.error(f"🔥 **СИЛЬНИЙ UNDER** (Менше). Запас: {diff:.2f}")
elif diff < -1.0:
    st.error(f"👍 **Добрий UNDER** (Менше). Запас: {diff:.2f}")
else:
    st.warning(f"⚖️ **NO BET / Без валью**. Різниця замала: {diff:.2f}")

# Візуалізація прогрес-баром
st.progress(min(max((final_pred - 40) / 40, 0.0), 1.0))