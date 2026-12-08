from flask import Flask, render_template, request, redirect, url_for, jsonify
import database
import api_service

app = Flask(__name__)
app.json.ensure_ascii = False
app.json.sort_keys = False
database.init_db()


# Гарний вигляд чисел у шаблонах: 37860221 -> 37 860 221
@app.template_filter("num")
def num(value, digits=0):
    if value is None:
        return "немає даних"
    text = "{:,.{}f}".format(value, digits)
    return text.replace(",", " ").replace(".", ",")


# Крок 1. Перевірка введеної назви країни
def check_query(query):
    if not query:
        return "Введіть назву країни."
    if len(query) < 2:
        return "Назва повинна містити щонайменше 2 символи."
    if len(query) > 60:
        return "Назва занадто довга (максимум 60 символів)."
    for ch in query:
        if not (ch.isascii() and (ch.isalpha() or ch in " -'.,()")):
            return "Вводьте назву англійською, наприклад: Ukraine, Poland, Japan."
    return None


# Крок 2. Точки для SVG-графіка (x – роки, y – значення)
def chart_points(series, max_value, width=640, height=220):
    if not series or not max_value:
        return ""
    points = []
    for item in series:
        x = (item["year"] - 2004) / 20 * width
        y = height - item["value"] / max_value * height
        points.append(str(round(x, 1)) + "," + str(round(y, 1)))
    return " ".join(points)


def max_of(*series_list):
    values = [item["value"] for s in series_list for item in s]
    return max(values) * 1.1 if values else 0


# Крок 3. Головна сторінка та пошук
@app.route("/")
def index():
    return render_template("index.html", history=database.get_history())


@app.route("/search")
def search():
    query = request.args.get("country", "").strip()
    message = check_query(query)
    if message:
        return render_template("index.html", query=query, error=message, history=database.get_history())
    found, error = api_service.find_countries(query)
    if error:
        return render_template("index.html", query=query, error=error, history=database.get_history())
    database.add_history(query, len(found))
    if len(found) == 1:
        return redirect(url_for("country", code=found[0]["code"]))
    return render_template("index.html", query=query, found=found, history=database.get_history())


# Крок 4. Досьє країни з API
@app.route("/country/<code>")
def country(code):
    info, error = api_service.get_country(code)
    if error:
        return render_template("country.html", error=error), 404
    data, error = api_service.get_indicators(info["code"])
    if error:
        return render_template("country.html", info=info, error=error)
    gdp = data["gdp"]["series"]
    points = chart_points(gdp, max_of(gdp))
    saved = database.get_country_by_code(info["code"])
    return render_template("country.html", info=info, data=data, gdp=gdp, points=points, saved=saved)


# Крок 5. Збереження країни (POST)
@app.route("/save/<code>", methods=["POST"])
def save(code):
    info, error = api_service.get_country(code)
    if error:
        return redirect(url_for("saved", msg=error))
    data, error = api_service.get_indicators(info["code"])
    if error:
        return redirect(url_for("country", code=code))
    record = {
        "code": info["code"],
        "name": info["name"],
        "region": info["region"],
        "capital": info["capital"],
        "population": data["population"]["value"],
        "gdp": data["gdp"]["value"],
        "inflation": data["inflation"]["value"],
        "life": data["life"]["value"],
        "data_year": data["gdp"]["year"],
    }
    if database.add_country(record) is None:
        return redirect(url_for("saved", msg=info["name"] + " вже є у збережених"))
    return redirect(url_for("saved", msg=info["name"] + " збережено"))


# Крок 6. Збережені країни: пошук, фільтр, сортування
@app.route("/saved")
def saved():
    q = request.args.get("q", "").strip()
    region = request.args.get("region", "")
    sort = request.args.get("sort", "name")
    countries = database.get_countries(q, region, sort)
    return render_template("saved.html", countries=countries, q=q, region=region, sort=sort,
                           regions=database.get_regions(), stats=database.get_stats(),
                           msg=request.args.get("msg"))


@app.route("/saved/<int:country_id>/edit", methods=["GET", "POST"])
def edit(country_id):
    item = database.get_country(country_id)
    if item is None:
        return render_template("country.html", error="Запис не знайдено."), 404
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        note = request.form.get("note", "").strip()
        if not name:
            return render_template("edit.html", item=item, error="Назва не може бути порожньою.")
        if len(note) > 300:
            return render_template("edit.html", item=item, error="Нотатка занадто довга (максимум 300 символів).")
        database.update_country(country_id, {"name": name, "note": note})
        return redirect(url_for("saved", msg="Зміни збережено"))
    return render_template("edit.html", item=item)


@app.route("/saved/<int:country_id>/delete", methods=["POST"])
def delete(country_id):
    item = database.get_country(country_id)
    if item and database.delete_country(country_id):
        return redirect(url_for("saved", msg=item["name"] + " видалено"))
    return redirect(url_for("saved", msg="Запис не знайдено"))


# Крок 7. Порівняння двох країн
@app.route("/compare")
def compare():
    a = request.args.get("a", "").strip().upper()
    b = request.args.get("b", "").strip().upper()
    countries, error = api_service.get_countries()
    if error:
        return render_template("compare.html", error=error)
    if not a or not b:
        return render_template("compare.html", countries=countries, a=a, b=b)
    if a == b:
        return render_template("compare.html", countries=countries, a=a, b=b, error="Оберіть дві різні країни.")
    first, error1 = api_service.get_country(a)
    second, error2 = api_service.get_country(b)
    data_a, error3 = api_service.get_indicators(a) if first else (None, None)
    data_b, error4 = api_service.get_indicators(b) if second else (None, None)
    error = error1 or error2 or error3 or error4
    if error:
        return render_template("compare.html", countries=countries, a=a, b=b, error=error)
    top = max_of(data_a["gdp"]["series"], data_b["gdp"]["series"])
    return render_template("compare.html", countries=countries, a=a, b=b, first=first, second=second,
                           data_a=data_a, data_b=data_b,
                           points_a=chart_points(data_a["gdp"]["series"], top),
                           points_b=chart_points(data_b["gdp"]["series"], top))


# REST API
NUMBER_FIELDS = ["population", "gdp", "inflation", "life", "data_year"]
TEXT_FIELDS = ["code", "name", "region", "capital", "note"]


# Крок 8. Перевірка JSON для POST і PATCH
def validate(data, partial=False):
    errors = {}
    if not isinstance(data, dict) or not data:
        return {"body": "Очікується непорожній JSON-об'єкт"}
    unknown = [key for key in data if key not in NUMBER_FIELDS + TEXT_FIELDS]
    if unknown:
        errors["fields"] = "Невідомі поля: " + ", ".join(unknown)
    if partial and "code" in data:
        errors["code"] = "Код країни змінювати не можна"
    for key in ["code", "name"]:
        if not partial or key in data:
            value = data.get(key)
            if not isinstance(value, str) or not value.strip():
                errors[key] = "Поле " + key + " обов'язкове і не може бути порожнім"
    for key in TEXT_FIELDS:
        if key in data and key not in errors and not isinstance(data[key], str):
            errors[key] = "Поле " + key + " повинно бути рядком"
    for key in NUMBER_FIELDS:
        value = data.get(key)
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0):
            errors[key] = "Поле " + key + " повинно бути невід'ємним числом або null"
    return errors


def error(message, code, details=None):
    body = {"error": message}
    if details:
        body["details"] = details
    return jsonify(body), code


@app.route("/api/countries", methods=["GET"])
def api_get_countries():
    countries = database.get_countries(request.args.get("q", "").strip(),
                                       request.args.get("region", ""),
                                       request.args.get("sort", "name"))
    return jsonify(countries), 200


@app.route("/api/countries/<int:country_id>", methods=["GET"])
def api_get_country(country_id):
    item = database.get_country(country_id)
    if item is None:
        return error("Країну з id " + str(country_id) + " не знайдено", 404)
    return jsonify(item), 200


@app.route("/api/countries", methods=["POST"])
def api_create_country():
    data = request.get_json(silent=True)
    errors = validate(data)
    if errors:
        return error("Некоректні дані", 400, errors)
    data["code"] = data["code"].strip().upper()
    data["name"] = data["name"].strip()
    new_id = database.add_country(data)
    if new_id is None:
        return error("Країна з кодом " + data["code"] + " вже збережена", 400)
    return jsonify(database.get_country(new_id)), 201, {"Location": url_for("api_get_country", country_id=new_id)}


@app.route("/api/countries/<int:country_id>", methods=["PATCH"])
def api_patch_country(country_id):
    if database.get_country(country_id) is None:
        return error("Країну з id " + str(country_id) + " не знайдено", 404)
    data = request.get_json(silent=True)
    errors = validate(data, partial=True)
    if errors:
        return error("Некоректні дані", 400, errors)
    database.update_country(country_id, data)
    return jsonify(database.get_country(country_id)), 200


@app.route("/api/countries/<int:country_id>", methods=["DELETE"])
def api_delete_country(country_id):
    item = database.get_country(country_id)
    if item is None:
        return error("Країну з id " + str(country_id) + " не знайдено", 404)
    database.delete_country(country_id)
    return jsonify({"message": item["name"] + " видалено", "id": country_id}), 200


@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return error("Ресурс не знайдено", 404)
    return render_template("country.html", error="Сторінку не знайдено."), 404


@app.errorhandler(405)
def not_allowed(e):
    if request.path.startswith("/api/"):
        return error("Метод " + request.method + " не підтримується", 405)
    return e


if __name__ == "__main__":
    app.run(debug=True)
