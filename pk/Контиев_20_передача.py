import io
import json
import tkinter as tk
from tkinter import messagebox
from uuid import uuid4

import segno
import Контиев_20_расчет as calculation


# Фиксируем состав передачи до начала показа
def makeFrames():
    records = [("history", line) for line in calculation.loadHistory()]
    if calculation.LOG_FILE.exists():
        lines = calculation.LOG_FILE.read_text(encoding="utf-8").splitlines()
        records.extend(("log", line) for line in lines)

    total = len(records)
    batch = {"id": uuid4().hex, "total": total}
    frames = [("Начало", dict(batch, type="start"))]
    for number, (source, text) in enumerate(records, 1):
        packet = dict(batch, type="chunk", number=number, source=source, text=text)
        frames.append((f"Кусок {number} из {total}", packet))
    frames.append(("Конец", dict(batch, type="end")))
    return frames


# Кодируем текст в UTF-8, включая русские буквы
def makeImage(packet):
    data = json.dumps(packet, ensure_ascii=False, separators=(",", ":"))
    code = segno.make_qr(data, encoding="utf-8", eci=True, error="m")
    stream = io.BytesIO()
    size = code.symbol_size()[0]
    code.save(stream, kind="png", scale=max(1, 420 // size))
    return tk.PhotoImage(data=stream.getvalue(), format="png")


def showTransfer(window):
    frames = makeFrames()
    dialog = tk.Toplevel(window)
    dialog.title("График — Передача на телефон")
    dialog.configure(bg="white")
    dialog.resizable(False, False)
    dialog.transient(window)
    dialog.grab_set()

    area = tk.Frame(dialog, width=440, height=440, bg="white")
    area.pack()
    picture = tk.Label(area, bg="white", bd=0)
    picture.place(relx=0.5, rely=0.5, anchor="center")
    label = tk.Label(dialog, font=("Arial", 16, "bold"), bg="white")
    label.pack()
    tk.Label(dialog, text="Смена кода каждые 2 секунды", bg="white").pack(pady=6)
    timer = None

    def stop():
        if timer is not None:
            dialog.after_cancel(timer)
        dialog.destroy()

    # После конца возвращаемся к началу того же набора
    def show(index):
        nonlocal timer
        caption, packet = frames[index]
        try:
            picture.image = makeImage(packet)
        except segno.DataOverflowError:
            stop()
            messagebox.showerror("Передача", f"{caption}: запись слишком длинная для QR-кода.")
            return
        picture.config(image=picture.image)
        label.config(text=caption)
        timer = dialog.after(2000, show, (index + 1) % len(frames))

    tk.Button(dialog, text="Остановить передачу", command=stop).pack(pady=(4, 16))
    dialog.protocol("WM_DELETE_WINDOW", stop)
    dialog.bind("<Escape>", lambda event: stop())
    show(0)
