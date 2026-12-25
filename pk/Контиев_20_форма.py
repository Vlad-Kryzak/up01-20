import tkinter as tk
import getpass
from Контиев_20_передача import showTransfer
import Контиев_20_расчет as calculation


# Передача данных в файл расчета
def start():
    message, line = calculation.calculate(readFields(), employee_entry.get())
    result.config(text=message)
    if line is None:
        return stopReject()

    history.insert(tk.END, line)
    return stop()


# Получение данных из полей
def readFields():
    try:
        name_machine = name_machine_entry.get()
        price = int(price_entry.get())
        times = int(times_entry.get())

        return name_machine, price, times

    except ValueError:
        return None


# Завершение при ошибке
def stopReject():
    return


# Завершение расчета
def stop():
    return


# Получение имени пользователя
def getEmployee():
    try:
        return getpass.getuser()
    except (OSError, KeyError):
        return ""


# Загрузка истории при запуске
def loadHistory():
    for line in calculation.loadHistory():
        history.insert(tk.END, line)

    if history.size() > 0:
        result.config(text="История запросов загружена")
    else:
        result.config(text="История пуста")


# Очистка истории
def clearHistory():
    calculation.clearHistory(employee_entry.get())
    history.delete(0, tk.END)
    result.config(text="История пуста")


# Создание окна
window = tk.Tk()
window.title('Лизинг станков "График"')
window.geometry("850x470")

tk.Label(window, text="Платеж месяца", font=("Arial", 16)).pack(pady=10)

# Поля ввода
tk.Label(window, text="Сотрудник").pack()
employee_entry = tk.Entry(window)
employee_entry.pack()
employee_entry.insert(0, getEmployee())

tk.Label(window, text="Станок").pack()
name_machine_entry = tk.Entry(window)
name_machine_entry.pack()

tk.Label(window, text="Стоимость").pack()
price_entry = tk.Entry(window)
price_entry.pack()

tk.Label(window, text="Месяцы").pack()
times_entry = tk.Entry(window)
times_entry.pack()

# Кнопки
buttons = tk.Frame(window)
buttons.pack(pady=10)

tk.Button(buttons, text="Рассчитать", command=start).pack(side=tk.LEFT, padx=5)
tk.Button(buttons, text="Очистить", command=clearHistory).pack(side=tk.LEFT, padx=5)

tk.Button(buttons, text="Передать на телефон", command=lambda: showTransfer(window)).pack(side=tk.LEFT, padx=5)

# Поле результата
result = tk.Label(window, text="История пуста")
result.pack()

# История запросов
tk.Label(window, text="История запросов").pack(pady=5)
history = tk.Listbox(window, width=100, height=8)
history.pack(padx=10, pady=5)

# Загрузка истории и запуск окна
loadHistory()
window.mainloop()