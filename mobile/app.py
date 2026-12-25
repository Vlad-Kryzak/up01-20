from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from secrets import token_urlsafe
from string import Template
from urllib.parse import parse_qs
import logging
import webbrowser

# Файлы телефонной версии
ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
PAGE = Template((ROOT / "index.html").read_text(encoding="utf-8"))
HISTORY = ROOT / "history.txt"
PERCENT = 10
TOKEN = token_urlsafe()
logging.basicConfig(filename=ROOT / "mobile.log", encoding="utf-8",
                    format="[%(levelname)s] %(message)s", level=logging.INFO)


def loadHistory():
    if HISTORY.exists():
        return HISTORY.read_text(encoding="utf-8").splitlines()
    return []


# Проверка ввода и расчет по правилам компьютерной версии
def calculate(fields):
    name_machine = fields["machine"]
    employee = fields["employee"]
    time = datetime.now().strftime("%H:%M")
    try:
        price = int(fields["price"])
        times = int(fields["months"])
        if not name_machine or price <= 0 or times <= 0:
            raise ValueError
        paypal = price / times + price * PERCENT / 100
    except (ValueError, OverflowError):
        logging.error(f"{time}, {employee} - Ввод не принят")
        return "Ввод не принят"

    if paypal.is_integer():
        paypal = int(paypal)
    message = f"Платёж месяца: {paypal}"
    author = f"{employee}, " if employee else ""
    line = f"{time}, {author}{name_machine}, {price}, {times} — {message}"
    with HISTORY.open("a", encoding="utf-8") as file:
        file.write(line + "\n")
    logging.info(line)
    return message


# Форма одного оператора
class Form(BaseHTTPRequestHandler):
    fields = dict(employee="", machine="", price="", months="")
    message = ""

    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        lines = loadHistory()
        message = self.message or ("История запросов загружена" if lines else "История пуста")
        page = PAGE.substitute(
            **{key: escape(value) for key, value in self.fields.items()},
            version=escape(VERSION), token=TOKEN, message=escape(message),
            status="error" if message == "Ввод не принят" else "result",
            history="".join(f"<li>{escape(line)}</li>" for line in lines)
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)

    def do_POST(self):
        length = self.headers.get("Content-Length", "")
        if self.path != "/" or not length.isdecimal() or len(length) > 5 or int(length) > 8192:
            self.send_error(400)
            return
        data = parse_qs(self.rfile.read(int(length)).decode("utf-8", "replace"))
        if data.get("token") != [TOKEN]:
            self.send_error(403)
            return
        for key in self.fields:
            self.fields[key] = " ".join(data.get(key, [""])[0].splitlines()).strip()
        if data.get("action") == ["clear"]:
            HISTORY.write_text("", encoding="utf-8")
            Form.message = "История пуста"
            logging.info(f"{datetime.now():%H:%M}, {self.fields['employee']} - История очищена")
        else:
            Form.message = calculate(self.fields)
        # Обновление страницы не повторяет расчет
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 8026), Form) as server:
        print("http://127.0.0.1:8026/   Для остановки нажмите Ctrl+C.")
        webbrowser.open("http://127.0.0.1:8026/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
