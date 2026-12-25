from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import token_urlsafe
from string import Template
from threading import Lock
from urllib.parse import parse_qs
import logging
import json
import re
import webbrowser

# Файлы телефонной версии
ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
PAGE = Template((ROOT / "index.html").read_text(encoding="utf-8"))
HISTORY = ROOT / "history.txt"
LOG = ROOT / "mobile.log"
RECEIVED = ROOT / "last-transfer.txt"
PERCENT = 10
TOKEN = token_urlsafe()
logging.basicConfig(filename=LOG, encoding="utf-8",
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
    names = ("employee", "machine", "price", "months")
    lock = Lock()
    last_result = None

    def do_GET(self):
        if self.path in ("/jsQR.js", "/scanner.js"):
            script = (ROOT / self.path[1:]).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(script)))
            self.end_headers()
            self.wfile.write(script)
            return
        if self.path not in ("/", "/result", "/journal"):
            self.send_error(404)
            return
        # После повторного открытия восстанавливаем только историю.
        with self.lock:
            journal = self.path == "/journal"
            lines = LOG.read_text(encoding="utf-8").splitlines() if journal else loadHistory()
            if self.path == "/result" and Form.last_result:
                fields, message = Form.last_result
                Form.last_result = None
            else:
                fields = dict.fromkeys(self.names, "")
                message = "История запросов загружена" if lines else "История пуста"
        page = PAGE.substitute(
            **{key: escape(value) for key, value in fields.items()},
            version=escape(VERSION), token=TOKEN, message=escape(message),
            status="error" if message == "Ввод не принят" else "result",
            screen="journal" if journal else "home",
            heading="Журнал" if journal else "История запросов",
            history="".join(f"<li>{escape(line)}</li>" for line in lines)
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)

    # Принимаем только целый набор с последовательной нумерацией.
    def receive(self, length):
        if self.headers.get("X-Token") != TOKEN:
            self.send_error(403)
            return
        try:
            batch = json.loads(self.rfile.read(length))
            batch_id = batch["id"]
            rows = batch["rows"]
            if not re.fullmatch("[0-9a-f]{32}", batch_id) or not isinstance(rows, list):
                raise ValueError
            if len(rows) != batch["total"] or len(rows) > 10000:
                raise ValueError
            files = {"history": [], "log": []}
            for number, row in enumerate(rows, 1):
                line = row["text"]
                if row["number"] != number or not isinstance(line, str) or line.splitlines() != [line]:
                    raise ValueError
                files[row["source"]].append(line + "\n")
        except (ValueError, KeyError, TypeError):
            self.send_error(400)
            return

        with self.lock:
            # При повторном чтении того же набора не дублируем строки.
            if not RECEIVED.exists() or RECEIVED.read_text(encoding="utf-8") != batch_id:
                with HISTORY.open("a", encoding="utf-8") as history:
                    history.writelines(files["history"])
                with LOG.open("a", encoding="utf-8") as log:
                    log.writelines(files["log"])
                RECEIVED.write_text(batch_id, encoding="utf-8")
        self.send_response(204)
        self.end_headers()

    def do_POST(self):
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or len(length) > 8:
            self.send_error(400)
            return
        if self.path == "/receive" and int(length) <= 32000000:
            return self.receive(int(length))
        if self.path != "/" or int(length) > 8192:
            self.send_error(400)
            return
        data = parse_qs(self.rfile.read(int(length)).decode("utf-8", "replace"))
        if data.get("token") != [TOKEN]:
            self.send_error(403)
            return
        fields = {}
        for key in self.names:
            fields[key] = " ".join(data.get(key, [""])[0].splitlines()).strip()
        with self.lock:
            if data.get("action") == ["clear"]:
                HISTORY.write_text("", encoding="utf-8")
                RECEIVED.unlink(missing_ok=True)
                message = "История пуста"
                logging.info(f"{datetime.now():%H:%M}, {fields['employee']} - История очищена")
            else:
                message = calculate(fields)
            Form.last_result = fields, message
        # Обновление страницы не повторяет расчет
        self.send_response(303)
        self.send_header("Location", "/result")
        self.end_headers()


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8026), Form) as server:
        print("http://127.0.0.1:8026/   Для остановки нажмите Ctrl+C.")
        webbrowser.open("http://127.0.0.1:8026/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
