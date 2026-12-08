# Досьє країни

Flask-застосунок для перегляду показників країн за даними Світового банку.
Можна знайти країну, подивитися населення, ВВП, інфляцію і тривалість життя,
зберегти країну у свій список і порівняти дві країни на графіку.

API: World Bank Indicators API – https://datahelpdesk.worldbank.org/knowledgebase/articles/889392
Ключ не потрібен.

## Запуск

```
pip install -r requirements.txt
python app.py
```

Адреса: http://127.0.0.1:5000

## База даних (database.db)

- countries – id, code, name, region, capital, population, gdp, inflation, life, data_year, note, saved_at
- search_history – id, query, found, searched_at

## REST API

- GET /api/countries – усі збережені країни (параметри q, region, sort)
- GET /api/countries/<id> – одна країна
- POST /api/countries – додати країну
- PATCH /api/countries/<id> – змінити країну
- DELETE /api/countries/<id> – видалити країну
