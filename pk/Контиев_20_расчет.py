import logging
from datetime import datetime
from pathlib import Path

# Справочник ставок
PERCENT = 10
HISTORY_FILE = Path(__file__).with_name("Контиев_20_история.txt")
LOG_FILE = Path(__file__).with_name("Контиев_20_журнал.log")

# Настройка журнала
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="[%(levelname)s] %(message)s",
    encoding="utf-8"
)


# Расчет и запись результата
def calculate(fields, employee):
    if not inputAccepted(fields):
        return showReject(employee), None

    name_machine, price, times = fields
    part = monthPart(price, times)
    paypal = lineTotal(part, price)
    message = showResult(paypal)
    line = addHistory(name_machine, price, times, message, employee)
    return message, line


# Расчет стоимости за месяц
def monthPart(price, times):
    return price / times


# Прибавление процента от стоимости
def lineTotal(part, price):
    return part + price * PERCENT / 100


# Вывод результата
def showResult(paypal):
    if paypal.is_integer():
        paypal = int(paypal)

    message = f"Платёж месяца: {paypal}"
    return message


# Проверка входных данных
def inputAccepted(fields):
    if fields is None:
        return False

    name_machine, price, times = fields

    return bool(name_machine.strip()) and price > 0 and times > 0


# Вывод ошибки
def showReject(employee):
    message = "Ввод не принят"

    time = datetime.now().strftime("%H:%M")

    logging.error(f"{time}, {employee} - {message}")
    return message


# Добавление строки в историю
def addHistory(name_machine, price, times, message, employee):
    time = datetime.now().strftime("%H:%M")

    if not employee:
        line = f"{time}, {name_machine}, {price}, {times} — {message}"
    else:
        line = f"{time}, {employee}, {name_machine}, {price}, {times} — {message}"

    with HISTORY_FILE.open("a", encoding="utf-8") as file:
        file.write(line + "\n")

    logging.info(line)
    return line


# Чтение сохраненных расчетов
def loadHistory():
    if HISTORY_FILE.exists():
        return HISTORY_FILE.read_text(encoding="utf-8").splitlines()
    return []


# Очистка файла истории
def clearHistory(employee):
    HISTORY_FILE.write_text("", encoding="utf-8")
    time = datetime.now().strftime("%H:%M")
    logging.info(f"{time}, {employee} - История очищена")
