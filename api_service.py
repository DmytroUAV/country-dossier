import requests

API_URL = "https://api.worldbank.org/v2"
TIMEOUT = 10

# Показники Світового банку, які показуємо на сторінці країни
INDICATORS = {
    "population": ("SP.POP.TOTL", "Населення"),
    "gdp": ("NY.GDP.PCAP.CD", "ВВП на одну людину"),
    "inflation": ("FP.CPI.TOTL.ZG", "Інфляція"),
    "life": ("SP.DYN.LE00.IN", "Тривалість життя"),
}

# Назви регіонів українською
REGIONS = {
    "East Asia & Pacific": "Східна Азія та Тихий океан",
    "Europe & Central Asia": "Європа та Центральна Азія",
    "Latin America & Caribbean": "Латинська Америка та Карибський басейн",
    "Middle East & North Africa": "Близький Схід та Північна Африка",
    "Middle East, North Africa, Afghanistan & Pakistan": "Близький Схід та Північна Африка",
    "North America": "Північна Америка",
    "South Asia": "Південна Азія",
    "Sub-Saharan Africa": "Африка на південь від Сахари",
}

# Кеш списку країн, щоб не завантажувати його при кожному пошуку
countries_cache = []


# Крок 1. Один GET-запит до API з обробкою помилок
def get_json(path, params=None):
    if params is None:
        params = {}
    params["format"] = "json"
    try:
        response = requests.get(API_URL + path, params=params, timeout=TIMEOUT)
    except requests.exceptions.Timeout:
        return None, "Світовий банк не відповів за " + str(TIMEOUT) + " с. Спробуйте пізніше."
    except requests.exceptions.ConnectionError:
        return None, "Сервіс Світового банку недоступний. Перевірте підключення до Інтернету."
    except requests.exceptions.RequestException:
        return None, "Під час звернення до Світового банку сталася помилка."

    if response.status_code != 200:
        return None, "Світовий банк повернув помилку " + str(response.status_code) + "."
    try:
        data = response.json()
    except ValueError:
        return None, "Світовий банк повернув відповідь у неочікуваному форматі."

    # При неправильних параметрах API повертає [{"message": [...]}]
    if not isinstance(data, list) or len(data) == 0 or "message" in data[0]:
        return None, "Світовий банк не прийняв запит. Перевірте введені дані."
    return data, None


# Крок 2. Список усіх країн (без регіонів-агрегатів)
def get_countries():
    if countries_cache:
        return countries_cache, None
    data, error = get_json("/country", {"per_page": 400})
    if error:
        return None, error
    for c in data[1] or []:
        if c["region"]["value"].strip() == "Aggregates":
            continue
        countries_cache.append(prepare_country(c))
    return countries_cache, None


# Крок 3. Вибір потрібних полів країни
def prepare_country(c):
    region = c.get("region", {}).get("value", "").strip()
    return {
        "code": c.get("id", ""),
        "iso2": c.get("iso2Code", "").lower(),
        "name": c.get("name", "Без назви"),
        "region": REGIONS.get(region, region or "невідомо"),
        "income": c.get("incomeLevel", {}).get("value", "невідомо"),
        "capital": c.get("capitalCity") or "невідомо",
    }


# Крок 4. Пошук країни за назвою або кодом
def find_countries(query):
    countries, error = get_countries()
    if error:
        return None, error
    q = query.lower()
    found = []
    for c in countries:
        # Код країни шукаємо лише великими літерами (UKR, PL), щоб «ni» не відкривало одразу Нікарагуа
        if query.isupper() and (c["code"].lower() == q or c["iso2"] == q):
            return [c], None
        if c["name"].lower() == q:
            return [c], None
        if q in c["name"].lower():
            found.append(c)
    return found, None


def get_country(code):
    countries, error = get_countries()
    if error:
        return None, error
    for c in countries:
        if c["code"] == code.upper():
            return c, None
    return None, "Країну з кодом " + code + " не знайдено."


# Крок 5. Значення одного показника за роки (від старих до нових)
def get_series(code, indicator_id):
    data, error = get_json("/country/" + code + "/indicator/" + indicator_id,
                           {"date": "2004:2024", "per_page": 100})
    if error:
        return None, error
    series = []
    for item in reversed(data[1] or []):
        if item["value"] is not None:
            series.append({"year": int(item["date"]), "value": item["value"]})
    return series, None


# Крок 6. Усі показники країни: останнє значення та зміна
def get_indicators(code):
    result = {}
    for key, (indicator_id, label) in INDICATORS.items():
        series, error = get_series(code, indicator_id)
        if error:
            return None, error
        item = {"label": label, "series": series, "value": None, "year": None, "change": None}
        if series:
            item["value"] = series[-1]["value"]
            item["year"] = series[-1]["year"]
        if len(series) >= 2 and series[-2]["value"]:
            item["change"] = (series[-1]["value"] - series[-2]["value"]) / abs(series[-2]["value"]) * 100
        result[key] = item
    return result, None
