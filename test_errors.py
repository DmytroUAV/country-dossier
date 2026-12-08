# Перевірка помилкових сценаріїв без вимкнення Інтернету.
# requests.get підміняється через unittest.mock, сторінки відкриваються тестовим клієнтом Flask.
import re
from unittest import mock
import requests
import app
import api_service

client = app.app.test_client()


def message(url):
    response = client.get(url)
    html = response.get_data(as_text=True)
    found = re.findall(r'class="msg (?:error|warn)"[^>]*>([^<]*)', html)
    text = found[0].strip() if found else "OK"
    return str(response.status_code) + " " + text


print("Перевірка введення:")
for value in ["", "a", "Україна", "x" * 61]:
    print("  " + repr(value)[:14].rjust(14) + " -> " + message("/search?country=" + value))

print("\nПомилки зовнішнього API:")
cases = {
    "Timeout": requests.exceptions.Timeout(),
    "ConnectionError": requests.exceptions.ConnectionError(),
}
for name, exc in cases.items():
    api_service.countries_cache.clear()
    with mock.patch("api_service.requests.get", side_effect=exc):
        print("  " + name.rjust(15) + " -> " + message("/search?country=Ukraine"))

api_service.countries_cache.clear()
with mock.patch("api_service.requests.get", return_value=mock.Mock(status_code=503)):
    print("  " + "HTTP 503".rjust(15) + " -> " + message("/search?country=Ukraine"))

print("\nНемає результатів і неіснуючі записи:")
print("  " + "qwzxjk".rjust(15) + " -> " + message("/search?country=qwzxjk"))
print("  " + "/country/XYZ".rjust(15) + " -> " + message("/country/XYZ"))
print("  " + "/api/countries/999".rjust(15) + " -> " + str(client.get("/api/countries/999").get_json()))
