#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ROSE v2 — школьный помощник для командной строки.
Тёмно-красный градиент, меню со стрелками, 17 инструментов.
Запуск:  python rose.py      (лучше в Windows Terminal / современном cmd)
"""

import atexit
import difflib
import json
import math
import os
import random
import re
import secrets
import shutil
import statistics
import string
import subprocess
import sys
import threading
import time
import traceback
from collections import Counter
from datetime import date, datetime, timedelta
from fractions import Fraction

# ───────────────────────── окружение ─────────────────────────
if os.name == "nt":
    os.system("")                      # включает ANSI в cmd
    os.system("chcp 65001 >nul")
    os.system("title ROSE School Tool")
    for _s in (sys.stdout, sys.stdin):
        try:
            _s.reconfigure(encoding="utf-8")
        except Exception:
            pass
else:
    _print_title = "\033]0;ROSE School Tool\007"
    sys.stdout.write(_print_title)

INTERACTIVE = sys.stdin.isatty() and sys.stdout.isatty()
DATA_FILE = os.path.join(os.path.expanduser("~"), ".rose_school.json")

# ───────────────────────── цвета и градиент ─────────────────────────
RESET, BOLD = "\033[0m", "\033[1m"


def rgb(r, g, b):
    return f"\033[38;2;{r};{g};{b}m"


def bgc(r, g, b):
    return f"\033[48;2;{r};{g};{b}m"


ERR = rgb(255, 95, 95)
OK = rgb(130, 220, 150)
WARN = rgb(255, 185, 90)
ACC = rgb(225, 35, 50)       # акцент — красный
TXT = rgb(236, 218, 218)     # основной текст
DIM = rgb(140, 108, 108)     # приглушённый

# Тёмно-красный градиент (циклический: тёмный → яркий → тёмный)
GRAD = [(95, 0, 12), (150, 0, 20), (215, 22, 38), (250, 50, 58),
        (215, 22, 38), (150, 0, 20), (95, 0, 12)]


def grad_color(t):
    t = t % 1.0 if t > 1 or t < 0 else t
    seg = t * (len(GRAD) - 1)
    i = min(int(seg), len(GRAD) - 2)
    f = seg - i
    return tuple(int(a + (b - a) * f) for a, b in zip(GRAD[i], GRAD[i + 1]))


def gradient(text, y=0, h=1, phase=0.0):
    """Градиент по символам: слева направо + лёгкий наклон по вертикали."""
    n = max(len(text) - 1, 1)
    out = []
    for x, ch in enumerate(text):
        if ch == " ":
            out.append(ch)
            continue
        t = ((x / n) * 0.8 + (y / max(h - 1, 1)) * 0.2 + phase) % 1.0
        out.append(rgb(*grad_color(t)) + ch)
    return "".join(out) + RESET


def vcol(y, n):
    """Цвет для рамки: тёмный по краям, яркий в центре."""
    return rgb(*grad_color(0.5 * (1 - abs(2 * y / max(n, 1) - 1))))


def bar(frac, width=30):
    filled = int(max(0.0, min(1.0, frac)) * width)
    s = ""
    for i in range(width):
        if i < filled:
            s += rgb(*grad_color(0.5 * i / width)) + "█"
        else:
            s += DIM + "░"
    return s + RESET


# ───────────────────────── логотип ─────────────────────────
LOGO = r"""
 ██▀███   ▒█████    ██████ ▓█████ 
▓██ ▒ ██▒▒██▒  ██▒▒██    ▒ ▓█   ▀ 
▓██ ░▄█ ▒▒██░  ██▒░ ▓██▄   ▒███   
▒██▀▀█▄  ▒██   ██░  ▒   ██▒▒▓█  ▄ 
░██▓ ▒██▒░ ████▓▒░▒██████▒▒░▒████▒
░ ▒▓ ░▒▓░░ ▒░▒░▒░ ▒ ▒▓▒ ▒ ░░░ ▒░ ░
  ░▒ ░ ▒░  ░ ▒ ▒░ ░ ░▒  ░ ░ ░ ░  ░
  ░░   ░ ░ ░ ░ ▒  ░  ░  ░     ░   
   ░         ░ ░        ░     ░  ░
"""
LOGO_LINES = LOGO.strip("\n").split("\n")
LOGO_W = max(len(l) for l in LOGO_LINES)
DAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота"]
DAYS_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

# ───────────────────────── терминал ─────────────────────────
BLOCK_W = 64
MARGIN = 0
CURRENT = ("", "")     # (раздел, инструмент)
_print, _input = print, input


def term_size():
    s = shutil.get_terminal_size((100, 30))
    return s.columns, s.lines


def print(*args, sep=" ", end="\n", **kw):          # noqa: A001
    """print с автоматическим отступом — вывод инструментов остаётся по центру."""
    text = sep.join(str(a) for a in args)
    m = " " * MARGIN
    parts = [("\r" + m + l[1:]) if l.startswith("\r") else m + l
             for l in text.split("\n")]
    _print("\n".join(parts), end=end, **kw)
    sys.stdout.flush()


def input(prompt=""):                                # noqa: A001
    return _input(" " * MARGIN + prompt)


def cursor(show):
    if INTERACTIVE:
        _print("\033[?25h" if show else "\033[?25l", end="", flush=True)


atexit.register(lambda: cursor(True))


def clear():
    if INTERACTIVE:
        _print("\033[H\033[2J\033[3J", end="", flush=True)
    else:
        _print("-" * 40)


def write_frame(lines):
    """Рисует кадр целиком без мерцания."""
    _print("\033[H" + "\n".join(l + "\033[K" for l in lines) + "\033[J",
           end="", flush=True)


def flush_input():
    """Выбрасывает «залётные» нажатия (например, Enter от Alt+Enter), чтобы меню не открывало пункт само."""
    try:
        if os.name == "nt":
            import msvcrt
            while msvcrt.kbhit():
                msvcrt.getwch()
        else:
            import termios
            termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)
    except Exception:
        pass


_TTY_OLD = None


def raw_mode(on):
    """Держит терминал в cbreak-режиме, пока открыто меню (нужно для плавной анимации)."""
    global _TTY_OLD
    if os.name == "nt" or not INTERACTIVE:
        return
    import termios
    import tty
    fd = sys.stdin.fileno()
    if on and _TTY_OLD is None:
        _TTY_OLD = termios.tcgetattr(fd)
        tty.setcbreak(fd)
    elif not on and _TTY_OLD is not None:
        termios.tcsetattr(fd, termios.TCSADRAIN, _TTY_OLD)
        _TTY_OLD = None


atexit.register(lambda: raw_mode(False))


def get_key(timeout=None):
    """Возвращает нажатую клавишу; если задан timeout и клавиши нет — None."""
    if os.name == "nt":
        import msvcrt
        if timeout is not None:
            end = time.time() + timeout
            while not msvcrt.kbhit():
                if time.time() >= end:
                    return None
                time.sleep(0.01)
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            return {"H": "up", "P": "down", "G": "home", "O": "end",
                    "I": "pgup", "Q": "pgdn", "K": "left", "M": "right", "\x85": "f11",
                    "\x3b": "f1"}.get(msvcrt.getwch(), "")
        if ch == "\r":
            return "enter"
        if ch == "\x1b":
            return "esc"
        if ch == "\x03":
            raise KeyboardInterrupt
        return ch
    import select
    import termios
    import tty
    fd = sys.stdin.fileno()
    owned = _TTY_OLD is None
    old = termios.tcgetattr(fd) if owned else None
    try:
        if owned:
            tty.setraw(fd)
        if timeout is not None and not select.select([fd], [], [], timeout)[0]:
            return None
        b = os.read(fd, 1)                       # читаем напрямую, без буфера Python
        if b == b"\x1b":
            if select.select([fd], [], [], 0.05)[0]:
                seq = os.read(fd, 8).decode("ascii", "ignore")
                return {"[A": "up", "[B": "down", "[C": "right", "[D": "left", "OP": "f1", "[H": "home", "[F": "end",
                        "OH": "home", "OF": "end", "[5": "pgup", "[6": "pgdn",
                        "[1": "home", "[4": "end"}.get(seq[:2], "")
            return "esc"
        if b in (b"\r", b"\n"):
            return "enter"
        if b == b"\x03":
            raise KeyboardInterrupt
        if b and b[0] >= 0xC0:                   # многобайтный UTF-8 (кириллица)
            extra = 1 if b[0] < 0xE0 else 2 if b[0] < 0xF0 else 3
            b += os.read(fd, extra)
        return b.decode("utf-8", "ignore")
    finally:
        if owned:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)


# ───────────────────────── оформление инструментов ─────────────────────────
def header(sub=""):
    """Компактная шапка внутри инструмента: ROSE › Раздел › Инструмент."""
    global MARGIN
    w, _ = term_size()
    MARGIN = max(0, (w - BLOCK_W) // 2)
    clear()
    sec, name = CURRENT
    plain = f"ROSE  ›  {sec}  ›  {name}"
    pad = " " * max(0, (w - len(plain)) // 2)
    _print("\n" + pad + gradient("ROSE") + DIM + "  ›  " + TXT + sec
           + DIM + "  ›  " + RESET + BOLD + ACC + name + RESET)
    rule = "━" * BLOCK_W
    _print(" " * MARGIN + gradient(rule))
    if sub:
        print(DIM + sub + RESET)
    print()


_PAUSE = {"again": False, "answer": None}


def pause():
    """Ждёт Enter. В играх спрашивает «Ещё раз?» (ответ N — вернуться в меню)."""
    label = "Ещё раз? Enter — да, N — в меню" if _PAUSE["again"] else "Enter — назад в меню"
    try:
        print()
        _PAUSE["answer"] = input(DIM + f"  {label} ❯ " + RESET).strip().lower()
    except EOFError:
        _PAUSE["answer"] = "n"


def replay(fn):
    """Оборачивает игру/тренажёр: после окончания предлагает сыграть ещё раз."""
    def run():
        _PAUSE["again"] = True
        try:
            while True:
                _PAUSE["answer"] = None
                fn()
                ans = _PAUSE["answer"]
                if ans is None:                       # игра сама не делала паузу (например, змейка)
                    clear()
                    try:
                        ans = _input(" " * MARGIN + DIM + "  Ещё раз? Enter — да, N — в меню ❯ " + RESET).strip().lower()
                    except EOFError:
                        ans = "n"
                if ans in ("n", "н", "q", "й", "нет", "no"):
                    return
        finally:
            _PAUSE["again"] = False
    run.__name__ = fn.__name__
    return run


def ask_float(prompt):
    while True:
        try:
            return float(input(prompt).replace(",", "."))
        except ValueError:
            print(ERR + "  Нужно число!" + RESET)


def ask_int(prompt, lo=None, hi=None):
    while True:
        try:
            v = int(float(input(prompt).replace(",", ".")))
            if (lo is not None and v < lo) or (hi is not None and v > hi):
                raise ValueError
            return v
        except ValueError:
            print(ERR + "  Нужно целое число" +
                  (f" от {lo} до {hi}" if lo is not None and hi is not None else "")
                  + "!" + RESET)


def load():
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("notes", [])
    d.setdefault("homework", [])
    d.setdefault("grades", {})
    d.setdefault("schedule", {})
    d.setdefault("best", {})
    d.setdefault("exams", [])
    d.setdefault("settings", {})
    d.setdefault("cards", [])
    d.setdefault("habits", {})
    d.setdefault("focus", [])
    return d


def save(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def fmt(x):
    return f"{x:.6g}"


# ───────────────────────── МАТЕМАТИКА ─────────────────────────
def calculator():
    header("Выражения: 2+2*3, sqrt(16), sin(pi/2), 2^10, ans*2.   copy — скопировать ответ,  q — выход")
    env = {k: getattr(math, k) for k in dir(math) if not k.startswith("_")}
    env["__builtins__"] = {"abs": abs, "round": round, "min": min, "max": max,
                           "sum": sum, "pow": pow}
    env["ans"] = 0
    while True:
        try:
            expr = input(ACC + "  ❯ " + RESET).strip()
        except EOFError:
            return
        if expr.lower() in ("copy", "коп"):
            print((OK + "    Скопировано ✔" if copy_text(str(env["ans"])) else WARN + "    Не получилось скопировать") + RESET)
            continue
        if expr.lower() in ("q", "exit", "выход", ""):
            return
        try:
            res = eval(expr.replace("^", "**").replace(",", "."), env)
            env["ans"] = res
            print(OK + f"    = {res}" + RESET)
        except Exception as e:
            print(ERR + f"    Ошибка: {e}" + RESET)


def quadratic():
    header("Решаем уравнение  ax² + bx + c = 0")
    a, b, c = ask_float("  a = "), ask_float("  b = "), ask_float("  c = ")
    print()
    if a == 0:
        print(WARN + "  Это не квадратное уравнение (a = 0)." + RESET)
        if b != 0:
            print(OK + f"  x = {fmt(-c / b)}" + RESET)
        return pause()
    d = b * b - 4 * a * c
    print(TXT + f"  D = b² − 4ac = {fmt(d)}" + RESET)
    if d > 0:
        print(OK + f"  x₁ = {fmt((-b + math.sqrt(d)) / (2 * a))}")
        print(f"  x₂ = {fmt((-b - math.sqrt(d)) / (2 * a))}" + RESET)
        print(DIM + f"\n  Проверка по Виету: x₁+x₂ = {fmt(-b / a)},  x₁·x₂ = {fmt(c / a)}" + RESET)
    elif d == 0:
        print(OK + f"  x = {fmt(-b / (2 * a))}  (один корень)" + RESET)
    else:
        re, im = -b / (2 * a), math.sqrt(-d) / (2 * abs(a))
        print(WARN + "  Действительных корней нет." + RESET)
        print(DIM + f"  Комплексные (для старших классов): {fmt(re)} ± {fmt(im)}i" + RESET)
    pause()


def stats():
    header("Статистика: введи числа через пробел или запятую")
    raw = input("  Числа: ").replace(",", " ").replace(";", " ").split()
    try:
        nums = [float(x) for x in raw]
    except ValueError:
        print(ERR + "  Там есть не только числа." + RESET)
        return pause()
    if not nums:
        return
    modes = statistics.multimode(nums) if hasattr(statistics, "multimode") else [statistics.mode(nums)]
    print()
    rows = [("Количество", len(nums)), ("Сумма", fmt(sum(nums))),
            ("Среднее", fmt(statistics.mean(nums))),
            ("Медиана", fmt(statistics.median(nums))),
            ("Мода", ", ".join(fmt(m) for m in modes) if len(modes) < len(nums) else "нет"),
            ("Минимум", fmt(min(nums))), ("Максимум", fmt(max(nums))),
            ("Размах", fmt(max(nums) - min(nums))),
            ("Станд. отклонение", fmt(statistics.pstdev(nums)))]
    for k, v in rows:
        print(f"  {DIM}{k:<20}{RESET}{OK}{v}{RESET}")
    pause()


def percent():
    header("Проценты")
    print(f"  {ACC}[1]{RESET} Найти p% от числа")
    print(f"  {ACC}[2]{RESET} Сколько процентов составляет A от B")
    print(f"  {ACC}[3]{RESET} Увеличить / уменьшить число на p%")
    print(f"  {ACC}[4]{RESET} Найти число по его части (A — это p%)\n")
    ch = input("  Выбор: ").strip()
    print()
    if ch == "1":
        p, n = ask_float("  p = "), ask_float("  число = ")
        print(OK + f"\n  {fmt(p)}% от {fmt(n)} = {fmt(n * p / 100)}" + RESET)
    elif ch == "2":
        a, b = ask_float("  A = "), ask_float("  B = ")
        print(OK + f"\n  {fmt(a)} от {fmt(b)} = {fmt(a / b * 100)}%" + RESET if b else ERR + "  B ≠ 0" + RESET)
    elif ch == "3":
        n, p = ask_float("  число = "), ask_float("  p (с минусом — уменьшить) = ")
        print(OK + f"\n  Результат: {fmt(n * (1 + p / 100))}" + RESET)
    elif ch == "4":
        a, p = ask_float("  A = "), ask_float("  p = ")
        print(OK + f"\n  Число = {fmt(a * 100 / p)}" + RESET if p else ERR + "  p ≠ 0" + RESET)
    pause()


def geometry():
    header("Площади, периметры и объёмы")
    for i, n in enumerate(["Круг", "Треугольник (3 стороны)", "Прямоугольник",
                           "Трапеция", "Шар", "Цилиндр", "Теорема Пифагора"], 1):
        print(f"  {ACC}[{i}]{RESET} {n}")
    ch = input("\n  Выбор: ").strip()
    print()
    if ch == "1":
        r = ask_float("  Радиус: ")
        print(OK + f"\n  S = {math.pi * r * r:.3f}    L = {2 * math.pi * r:.3f}" + RESET)
    elif ch == "2":
        a, b, c = ask_float("  a: "), ask_float("  b: "), ask_float("  c: ")
        p = (a + b + c) / 2
        s = p * (p - a) * (p - b) * (p - c)
        print((OK + f"\n  S = {math.sqrt(s):.3f}    P = {fmt(a + b + c)}" if s > 0
               else ERR + "\n  Такого треугольника не существует.") + RESET)
    elif ch == "3":
        a, b = ask_float("  a: "), ask_float("  b: ")
        print(OK + f"\n  S = {fmt(a * b)}    P = {fmt(2 * (a + b))}    d = {math.hypot(a, b):.3f}" + RESET)
    elif ch == "4":
        a, b, h = ask_float("  Основание a: "), ask_float("  Основание b: "), ask_float("  Высота h: ")
        print(OK + f"\n  S = {fmt((a + b) / 2 * h)}" + RESET)
    elif ch == "5":
        r = ask_float("  Радиус: ")
        print(OK + f"\n  V = {4 / 3 * math.pi * r ** 3:.3f}    S = {4 * math.pi * r * r:.3f}" + RESET)
    elif ch == "6":
        r, h = ask_float("  Радиус: "), ask_float("  Высота: ")
        print(OK + f"\n  V = {math.pi * r * r * h:.3f}    S = {2 * math.pi * r * (r + h):.3f}" + RESET)
    elif ch == "7":
        print(DIM + "  Неизвестную сторону оставь пустой." + RESET)
        a, b, c = (input(f"  {n}: ").replace(",", ".").strip() for n in ("катет a", "катет b", "гипотенуза c"))
        try:
            if not c:
                print(OK + f"\n  c = {math.hypot(float(a), float(b)):.4f}" + RESET)
            elif not a:
                print(OK + f"\n  a = {math.sqrt(float(c) ** 2 - float(b) ** 2):.4f}" + RESET)
            else:
                print(OK + f"\n  b = {math.sqrt(float(c) ** 2 - float(a) ** 2):.4f}" + RESET)
        except (ValueError, TypeError):
            print(ERR + "  Проверь данные (гипотенуза больше катета)." + RESET)
    pause()


def numbers():
    header("Простые числа, НОД и НОК")
    print(f"  {ACC}[1]{RESET} Разложение на простые множители / проверка")
    print(f"  {ACC}[2]{RESET} НОД и НОК двух чисел\n")
    ch = input("  Выбор: ").strip()
    print()
    if ch == "1":
        n = ask_int("  Число (≥ 2): ", 2)
        x, f, d = n, [], 2
        while d * d <= x:
            while x % d == 0:
                f.append(d)
                x //= d
            d += 1
        if x > 1:
            f.append(x)
        print(OK + ("\n  Простое число ✔" if f == [n]
                    else f"\n  {n} = " + " × ".join(map(str, f))) + RESET)
    elif ch == "2":
        a, b = ask_int("  a = ", 1), ask_int("  b = ", 1)
        g = math.gcd(a, b)
        print(OK + f"\n  НОД = {g}\n  НОК = {a * b // g}" + RESET)
    pause()


# ───────────────────────── ШКОЛА ─────────────────────────
def trainer():
    header("Тренажёр устного счёта")
    ops = {"1": "+", "2": "−", "3": "×", "4": "÷", "5": "смесь"}
    for k, v in ops.items():
        print(f"  {ACC}[{k}]{RESET} {v}")
    op = ops.get(input("\n  Действие: ").strip(), "смесь")
    lvl = ask_int("  Уровень (1–3): ", 1, 3)
    n = ask_int("  Сколько примеров (1–50): ", 1, 50)
    mul, add = {1: (9, 20), 2: (12, 60), 3: (25, 99)}[lvl]

    def make(o):
        if o == "+":
            a, b = random.randint(1, add), random.randint(1, add)
            return f"{a} + {b}", a + b
        if o == "−":
            a, b = sorted((random.randint(1, add), random.randint(1, add)), reverse=True)
            return f"{a} − {b}", a - b
        if o == "×":
            a, b = random.randint(2, mul), random.randint(2, mul)
            return f"{a} × {b}", a * b
        b, q = random.randint(2, mul), random.randint(2, mul)
        return f"{b * q} ÷ {b}", q

    ok, t0, streak, best_streak = 0, time.time(), 0, 0
    print()
    for i in range(1, n + 1):
        q, ans = make(random.choice("+−×÷") if op == "смесь" else op)
        try:
            got = int(float(input(f"  {DIM}{i:>2}/{n}{RESET}  {TXT}{q} = {RESET}")))
        except (ValueError, EOFError):
            got = None
        if got == ans:
            ok, streak = ok + 1, streak + 1
            best_streak = max(best_streak, streak)
            print(OK + "       ✔ верно" + RESET)
            beep("ok")
        else:
            streak = 0
            print(ERR + f"       ✘ правильно: {ans}" + RESET)
            beep("bad")
    secs = time.time() - t0
    mark = 5 if ok == n else 4 if ok >= n * 0.75 else 3 if ok >= n * 0.5 else 2
    print(f"\n  {bar(ok / n, 30)}  {ok}/{n}")
    print(f"  {DIM}Время:{RESET} {secs:.0f} с   {DIM}Серия:{RESET} {best_streak}   "
          f"{DIM}Оценка:{RESET} {BOLD}{ACC}{mark}{RESET}")
    data = load()
    key = f"{op}-L{lvl}"
    if ok == n and (key not in data["best"] or secs < data["best"][key]):
        data["best"][key] = round(secs, 1)
        save(data)
        print(WARN + f"  ★ Новый рекорд для режима «{key}»: {secs:.1f} с!" + RESET)
    pause()


def grades():
    header("Оценки и средний балл")
    data = load()
    g = data["grades"]
    print(f"  {ACC}[1]{RESET} Добавить оценки   {ACC}[2]{RESET} Показать   {ACC}[3]{RESET} Сбросить\n")
    ch = input("  Выбор: ").strip()
    print()
    if ch == "1":
        subj = input("  Предмет: ").strip()
        marks = input("  Оценки через пробел: ").split()
        g.setdefault(subj, []).extend(int(m) for m in marks if m.isdigit() and 1 <= int(m) <= 5)
        save(data)
        print(OK + "\n  Сохранено ✔" + RESET)
    elif ch == "2":
        allm = []
        for s, m in sorted(g.items()):
            if m:
                avg = sum(m) / len(m)
                print(f"  {TXT}{s:<16}{RESET}{bar(avg / 5, 20)} {OK}{avg:.2f}{RESET}  {DIM}{m}{RESET}")
                allm += m
        if allm:
            print(f"\n  {BOLD}{ACC}Общий средний балл: {sum(allm) / len(allm):.2f}{RESET}")
        else:
            print(DIM + "  Пока пусто." + RESET)
    elif ch == "3":
        data["grades"] = {}
        save(data)
        print(WARN + "  Очищено." + RESET)
    pause()


def homework():
    header("Домашние задания")
    data = load()
    hw = data["homework"]
    if not hw:
        print(DIM + "  Заданий нет — отдыхаем 🙂" + RESET)
    for i, h in enumerate(hw, 1):
        mark = OK + "✔" if h["done"] else ERR + "○"
        style = DIM if h["done"] else TXT
        print(f"  {i:>2}. {mark}{RESET} {ACC}[{h['subject']}]{RESET} {style}{h['task']}{RESET}  {DIM}до {h['due']}{RESET}")
    left = sum(1 for h in hw if not h["done"])
    if hw:
        print(f"\n  {bar((len(hw) - left) / len(hw), 24)}  {DIM}осталось: {left}{RESET}")
    print(f"\n  {ACC}[a]{RESET} добавить  {ACC}[d]{RESET} выполнено  {ACC}[r]{RESET} удалить  {DIM}Enter — назад{RESET}")
    ch = input("  ❯ ").strip().lower()
    if ch == "a":
        hw.append({"subject": input("  Предмет: "), "task": input("  Задание: "),
                   "due": input("  Срок: "), "done": False})
    elif ch in ("d", "r") and hw:
        idx = ask_int("  Номер: ", 1, len(hw)) - 1
        if ch == "d":
            hw[idx]["done"] = True
        else:
            hw.pop(idx)
    save(data)
    if ch:
        homework()


def schedule():
    header("Расписание уроков")
    data = load()
    sch = data["schedule"]
    today = datetime.now().weekday()
    for i, d in enumerate(DAYS):
        lessons = sch.get(d, [])
        mark = ACC + "▶ " if i == today else "  "
        print(f"{mark}{BOLD if i == today else ''}{TXT}{d}{RESET}")
        if lessons:
            for j, l in enumerate(lessons, 1):
                print(f"      {DIM}{j}.{RESET} {l}")
        else:
            print(DIM + "      —" + RESET)
    print(f"\n  {ACC}[a]{RESET} добавить урок  {ACC}[c]{RESET} очистить день  {DIM}Enter — назад{RESET}")
    ch = input("  ❯ ").strip().lower()
    if ch in ("a", "c"):
        for i, d in enumerate(DAYS, 1):
            print(f"  {ACC}{i}{RESET} {d}")
        day = DAYS[ask_int("  День: ", 1, 6) - 1]
        if ch == "a":
            sch.setdefault(day, []).append(input("  Урок (например: 08:30 Алгебра, каб. 12): "))
        else:
            sch[day] = []
        save(data)
        schedule()


def notes():
    header("Заметки")
    data = load()
    if not data["notes"]:
        print(DIM + "  Пока нет заметок." + RESET)
    for i, n in enumerate(data["notes"], 1):
        print(f"  {i:>2}. {DIM}{n['date']}{RESET}  {TXT}{n['text']}{RESET}")
    print(f"\n  {ACC}[a]{RESET} добавить  {ACC}[r]{RESET} удалить  {DIM}Enter — назад{RESET}")
    ch = input("  ❯ ").strip().lower()
    if ch == "a":
        data["notes"].append({"date": datetime.now().strftime("%d.%m %H:%M"),
                              "text": input("  Текст: ")})
    elif ch == "r" and data["notes"]:
        data["notes"].pop(ask_int("  Номер: ", 1, len(data["notes"])) - 1)
    save(data)
    if ch:
        notes()


def pomodoro():
    """Pomodoro на весь экран: пока работаешь — роза раскрывается, на отдыхе — осыпаются лепестки."""
    w, h = term_size()
    if not INTERACTIVE or w < 44 or h < 20:
        return pomodoro_text()
    header("Роза раскрывается, пока ты работаешь.   Пробел — пауза,  Q — стоп")
    work = ask_int("  Минут работы (25): ", 1, 180)
    rest = ask_int("  Минут отдыха (5): ", 1, 60)
    st, stopped, finished = None, False, False
    t_wall = time.time()
    raw_mode(True)
    cursor(False)
    try:
        for label, mins in (("РАБОТА", work), ("ОТДЫХ", rest)):
            total, elapsed, paused, last = mins * 60.0, 0.0, False, time.time()
            while elapsed < total and not stopped:
                now = time.time()
                if not paused:
                    elapsed += now - last
                last = now
                w, h = term_size()
                H = h - 1
                if st is None or st[0] != (w, H):
                    st = ((w, H), scene_state(w, H))
                prog = min(1.0, elapsed / total)
                if label == "РАБОТА":
                    ts, et = 1.5 + 2.1 * prog, now - t_wall
                else:
                    ts, et = 4.0 + min(elapsed, 1.3), 3.3 + elapsed
                pix, _, _ = rose_scene(ts, w, H, st[1], et, False)
                rows = emit_rows(pix, w, H)
                left = max(0, int(total - elapsed + 0.999))
                col = ACC if label == "РАБОТА" else OK
                line = f"{label}   {left // 60:02d}:{left % 60:02d}" + ("   ⏸ пауза" if paused else "")
                rows[H - 3] = " " * ((w - len(line)) // 2) + BOLD + col + line + RESET
                rows[H - 2] = " " * ((w - 40) // 2) + bar(prog, 40)
                hint = "Пробел — пауза     Q — стоп"
                rows[H - 1] = " " * ((w - len(hint)) // 2) + DIM + hint + RESET
                write_frame(rows)
                k = get_key(0.03)
                if k == " ":
                    paused = not paused
                elif k in ("q", "Q", "esc", "й", "Й"):
                    stopped = True
            if label == "РАБОТА":
                log_focus(elapsed / 60)
            if stopped:
                break
            _print("\a", end="", flush=True)
            beep("win")
        finished = not stopped
    finally:
        raw_mode(False)
        cursor(True)
        flush_input()
    header()
    print((OK + "  Цикл завершён — молодец! ★" if finished else WARN + "  Таймер остановлен.") + RESET)
    pause()


def pomodoro_text():
    header("Таймер Pomodoro — работай и отдыхай по расписанию.  Ctrl+C — прервать")
    work = ask_int("  Минут работы (25): ", 1, 180)
    rest = ask_int("  Минут отдыха (5): ", 1, 60)
    try:
        for label, mins, col in (("РАБОТА", work, ACC), ("ОТДЫХ", rest, OK)):
            total = mins * 60
            for s in range(total, -1, -1):
                print(f"\r  {col}{label}{RESET} {bar(1 - s / total, 30)} "
                      f"{BOLD}{s // 60:02d}:{s % 60:02d}{RESET}  ", end="")
                time.sleep(1)
            _print("\a")
            if label == "РАБОТА":
                log_focus(mins)
        print(WARN + "\n  Цикл завершён — молодец! ★" + RESET)
    except KeyboardInterrupt:
        print(WARN + "\n\n  Таймер остановлен." + RESET)
    pause()


def picker():
    header("Случайный ученик / жребий")
    names = [n.strip() for n in input("  Имена через запятую: ").split(",") if n.strip()]
    if not names:
        return
    for i in range(24):
        print(f"\r  {rgb(*grad_color(0.5 * (i % 12) / 12))}▸ {random.choice(names):<28}{RESET}", end="")
        time.sleep(0.04 + i * 0.006)
    print(f"\r  {BOLD}{ACC}★ {random.choice(names)} ★{RESET}" + " " * 20)
    pause()


# ───────────────────────── ЗНАНИЯ ─────────────────────────
ELEMENTS = [
    (1, "H", "Водород", 1.008), (2, "He", "Гелий", 4.003), (3, "Li", "Литий", 6.94),
    (4, "Be", "Бериллий", 9.012), (5, "B", "Бор", 10.81), (6, "C", "Углерод", 12.011),
    (7, "N", "Азот", 14.007), (8, "O", "Кислород", 15.999), (9, "F", "Фтор", 18.998),
    (10, "Ne", "Неон", 20.18), (11, "Na", "Натрий", 22.99), (12, "Mg", "Магний", 24.305),
    (13, "Al", "Алюминий", 26.982), (14, "Si", "Кремний", 28.085), (15, "P", "Фосфор", 30.974),
    (16, "S", "Сера", 32.06), (17, "Cl", "Хлор", 35.45), (18, "Ar", "Аргон", 39.948),
    (19, "K", "Калий", 39.098), (20, "Ca", "Кальций", 40.078), (21, "Sc", "Скандий", 44.956),
    (22, "Ti", "Титан", 47.867), (23, "V", "Ванадий", 50.942), (24, "Cr", "Хром", 51.996),
    (25, "Mn", "Марганец", 54.938), (26, "Fe", "Железо", 55.845), (27, "Co", "Кобальт", 58.933),
    (28, "Ni", "Никель", 58.693), (29, "Cu", "Медь", 63.546), (30, "Zn", "Цинк", 65.38),
    (31, "Ga", "Галлий", 69.723), (32, "Ge", "Германий", 72.63), (33, "As", "Мышьяк", 74.922),
    (34, "Se", "Селен", 78.971), (35, "Br", "Бром", 79.904), (36, "Kr", "Криптон", 83.798),
    (47, "Ag", "Серебро", 107.87), (50, "Sn", "Олово", 118.71), (53, "I", "Йод", 126.904),
    (56, "Ba", "Барий", 137.327), (78, "Pt", "Платина", 195.084), (79, "Au", "Золото", 196.967),
    (80, "Hg", "Ртуть", 200.59), (82, "Pb", "Свинец", 207.2), (92, "U", "Уран", 238.029),
]


def periodic():
    header("Таблица Менделеева (основные элементы)")
    cols = 4
    cells = [f"{ACC}{z:>2}{RESET} {BOLD}{s:<2}{RESET} {DIM}{n[:9]:<9}{RESET}" for z, s, n, _ in ELEMENTS]
    for i in range(0, len(cells), cols):
        print("   ".join(cells[i:i + cols]))
    print(f"\n  {DIM}Введи символ, название или номер (Enter — назад){RESET}")
    while True:
        q = input("  ❯ ").strip().lower()
        if not q:
            return
        hit = [e for e in ELEMENTS if q in (str(e[0]), e[1].lower(), e[2].lower())
               or (len(q) > 2 and e[2].lower().startswith(q))]
        if hit:
            z, s, n, m = hit[0]
            print(f"    {BOLD}{ACC}{s}{RESET}  {TXT}{n}{RESET}  {DIM}№{RESET}{z}  "
                  f"{DIM}масса{RESET} {m}  {DIM}период{RESET} {_period(z)}")
        else:
            print(ERR + "    Не найдено." + RESET)


def _period(z):
    for i, lim in enumerate((2, 10, 18, 36, 54, 86, 118), 1):
        if z <= lim:
            return i


FORMULAS = {
    "Алгебра": [
        "(a ± b)² = a² ± 2ab + b²", "a² − b² = (a − b)(a + b)",
        "a³ ± b³ = (a ± b)(a² ∓ ab + b²)",
        "ax² + bx + c = 0:  D = b² − 4ac,  x = (−b ± √D) / 2a",
        "Виет:  x₁ + x₂ = −b/a,   x₁·x₂ = c/a",
        "Арифм. прогрессия:  aₙ = a₁ + (n−1)d,   Sₙ = (a₁ + aₙ)·n / 2",
        "Геом. прогрессия:  bₙ = b₁·qⁿ⁻¹,   Sₙ = b₁(qⁿ − 1)/(q − 1)",
        "Логарифм:  log(ab) = log a + log b,   log aᵇ = b·log a"],
    "Геометрия": [
        "Пифагор:  a² + b² = c²", "Треугольник:  S = ½·a·h,   S = ½·ab·sin C",
        "Герон:  S = √(p(p−a)(p−b)(p−c)),  p = P/2",
        "Круг:  S = πr²,   L = 2πr", "Параллелограмм:  S = a·h",
        "Трапеция:  S = (a + b)/2 · h", "Шар:  V = 4/3 πr³,  S = 4πr²",
        "Цилиндр:  V = πr²h", "Конус:  V = ⅓ πr²h",
        "Теорема косинусов:  c² = a² + b² − 2ab·cos C"],
    "Физика": [
        "Скорость:  v = s / t", "Ускорение:  a = (v − v₀) / t",
        "2-й закон Ньютона:  F = m·a", "Импульс:  p = m·v",
        "Плотность:  ρ = m / V", "Давление:  p = F / S",
        "Работа:  A = F·s,   Мощность:  N = A / t",
        "Кин. энергия:  Eₖ = mv²/2,   Пот. энергия:  Eₚ = mgh",
        "Закон Ома:  I = U / R,   Мощность тока:  P = U·I",
        "Количество теплоты:  Q = c·m·Δt", "Тяготение:  F = G·m₁m₂ / r²"],
    "Химия": [
        "Количество вещества:  n = m / M", "Молярный объём газа:  Vₘ = 22,4 л/моль",
        "Массовая доля:  ω = m(в-ва) / m(р-ра) · 100%",
        "Концентрация:  C = n / V", "Плотность газа:  ρ = M / Vₘ"],
}


def formulas():
    header("Шпаргалка формул")
    topics = list(FORMULAS)
    for i, t in enumerate(topics, 1):
        print(f"  {ACC}[{i}]{RESET} {t}")
    ch = input("\n  Раздел (Enter — все): ").strip()
    sel = [topics[int(ch) - 1]] if ch.isdigit() and 1 <= int(ch) <= len(topics) else topics
    for t in sel:
        print(f"\n  {BOLD}{ACC}◆ {t.upper()}{RESET}")
        for f in FORMULAS[t]:
            print(f"    {DIM}•{RESET} {TXT}{f}{RESET}")
    pause()


CONV = {
    "Длина": {"км": 1000, "м": 1, "дм": 0.1, "см": 0.01, "мм": 0.001},
    "Масса": {"т": 1000, "ц": 100, "кг": 1, "г": 0.001, "мг": 1e-6},
    "Время": {"сут": 86400, "ч": 3600, "мин": 60, "с": 1},
    "Площадь": {"км²": 1e6, "га": 1e4, "м²": 1, "см²": 1e-4},
    "Объём": {"м³": 1000, "л": 1, "мл": 0.001},
    "Скорость": {"км/ч": 1 / 3.6, "м/с": 1},
}


def converter():
    header("Конвертер величин")
    cats = list(CONV) + ["Температура"]
    for i, c in enumerate(cats, 1):
        print(f"  {ACC}[{i}]{RESET} {c}")
    ci = ask_int("\n  Категория: ", 1, len(cats)) - 1
    if cats[ci] == "Температура":
        print(f"\n  {ACC}[1]{RESET} °C → °F   {ACC}[2]{RESET} °F → °C   {ACC}[3]{RESET} °C → K")
        t = input("  Выбор: ").strip()
        v = ask_float("  Значение: ")
        res = {"1": f"{fmt(v * 9 / 5 + 32)} °F", "2": f"{fmt((v - 32) * 5 / 9)} °C",
               "3": f"{fmt(v + 273.15)} K"}.get(t)
        if res:
            print(OK + f"\n  = {res}" + RESET)
        return pause()
    units = list(CONV[cats[ci]])
    print("\n  " + "   ".join(f"{ACC}{i}{RESET} {u}" for i, u in enumerate(units, 1)))
    a = units[ask_int("  Из: ", 1, len(units)) - 1]
    b = units[ask_int("  В:  ", 1, len(units)) - 1]
    v = ask_float("  Значение: ")
    print(OK + f"\n  {fmt(v)} {a} = {fmt(v * CONV[cats[ci]][a] / CONV[cats[ci]][b])} {b}" + RESET)
    pause()


# ───────────────────────── ГРАФИКИ ─────────────────────────
GRAPH_COLORS = [(255, 90, 95), (95, 170, 255), (120, 230, 150), (255, 205, 90)]


def _nice_step(target):
    mag = 10 ** math.floor(math.log10(max(target, 1e-12)))
    for m in (1, 2, 5, 10):
        if m * mag >= target:
            return m * mag
    return 10 * mag


def _num(v):
    s = f"{v:.6g}"
    return "0" if s in ("-0", "0") else s


def _compile_funcs(text):
    env = {k: getattr(math, k) for k in dir(math) if not k.startswith("_")}
    env.update({"abs": abs, "min": min, "max": max, "ln": math.log, "tg": math.tan,
                "ctg": lambda v: 1 / math.tan(v), "sign": lambda v: (v > 0) - (v < 0)})
    env["__builtins__"] = {}
    funcs = []
    for part in text.split(";"):
        part = part.strip()
        for pre in ("y=", "y =", "f(x)=", "f(x) ="):
            if part.lower().startswith(pre):
                part = part[len(pre):].strip()
        if not part:
            continue
        expr = part.replace("^", "**").replace(",", ".")
        code = compile(expr, "<f>", "eval")
        eval(code, {**env, "x": 1.0})            # проверка: ловим синтаксис и неизвестные имена
        funcs.append((part, lambda x, c=code: eval(c, {**env, "x": x})))
    return funcs[:4]


def _graph_frame(funcs, cx, cy, sc, w, h):
    H = h - 4
    PW, PH = w, 2 * H
    pix = {}
    dim = THEMES[THEME["name"]]["dim"]
    xmin, xmax = cx - PW / 2 / sc, cx + PW / 2 / sc
    ymin, ymax = cy - PH / 2 / sc, cy + PH / 2 / sc
    px = lambda x: PW / 2 + (x - cx) * sc
    py = lambda y: PH / 2 - (y - cy) * sc
    step = _nice_step(16 / sc)
    grid = tuple(int(c * 0.30) for c in dim)
    axis = tuple(int(c * 0.85) for c in dim)
    for k in range(math.ceil(xmin / step), math.floor(xmax / step) + 1):
        X = int(round(px(k * step)))
        for Y in range(0, PH, 2):
            pix[(X, Y)] = grid
    for k in range(math.ceil(ymin / step), math.floor(ymax / step) + 1):
        Y = int(round(py(k * step)))
        for X in range(0, PW, 2):
            pix[(X, Y)] = grid
    if xmin <= 0 <= xmax:
        X = int(round(px(0)))
        for Y in range(PH):
            pix[(X, Y)] = axis
    if ymin <= 0 <= ymax:
        Y = int(round(py(0)))
        for X in range(PW):
            pix[(X, Y)] = axis
    for idx, (_, f) in enumerate(funcs):
        col, prev = GRAPH_COLORS[idx % len(GRAPH_COLORS)], None
        for X in range(PW):
            try:
                y = f(xmin + (X + 0.5) / sc)
                Yf = py(float(y))
                if not math.isfinite(Yf) or abs(Yf) > 1e7:
                    raise ValueError
            except Exception:
                prev = None
                continue
            Yi = int(round(Yf))
            lo, hi = (Yi, Yi) if prev is None or abs(Yi - prev) >= PH else (min(prev, Yi), max(prev, Yi))
            for Yy in range(lo, hi + 1):
                if 0 <= Yy < PH:
                    pix[(X, Yy)] = col
            prev = Yi
    rows = emit_rows(pix, PW, H)
    # подписи делений — поверх кадра
    labels = []
    ax_row = min(max(int(py(0)) // 2, 0), H - 1)
    lab_row = ax_row + 1 if ax_row + 1 < H else ax_row - 1
    ax_col = min(max(int(px(0)), 0), w - 8)
    for k in range(math.ceil(xmin / step), math.floor(xmax / step) + 1):
        if k == 0:
            continue
        txt, col_ = _num(k * step), int(px(k * step)) + 1
        if 0 <= col_ and col_ + len(txt) < w:
            labels.append((lab_row + 2, col_ + 1, txt))
    for k in range(math.ceil(ymin / step), math.floor(ymax / step) + 1):
        r_ = int(py(k * step)) // 2
        if k != 0 and 0 <= r_ < H:
            labels.append((r_ + 2, ax_col + 2, _num(k * step)))
    labels.append((ax_row + 2, ax_col + 2, "0"))
    legend = "".join(f"{rgb(*GRAPH_COLORS[i % 4])}■{RESET} {TXT}y = {t}{RESET}    " for i, (t, _) in enumerate(funcs))
    info = f"x ∈ [{xmin:.3g}; {xmax:.3g}]   y ∈ [{ymin:.3g}; {ymax:.3g}]   сетка {_num(step)}"
    hint = "← ↑ ↓ → двигать    + / − масштаб    R сброс    C другая функция    Q выход"
    lines = [" " + legend] + rows + [DIM + " " + info + RESET, DIM + " " + hint + RESET]
    return lines, labels


def grapher():
    header("Рисует y = f(x).  Можно несколько через «;»,  например:  sin(x); x^2/5; sqrt(x)")
    print(DIM + "  Доступно: sin cos tg sqrt abs ln log exp pi e ^ (степень)" + RESET + "\n")

    def ask():
        while True:
            try:
                txt = input(ACC + "  y = " + RESET).strip()
            except EOFError:
                return None
            if not txt:
                return None
            try:
                return _compile_funcs(txt)
            except Exception as e:
                print(ERR + f"    Не получилось разобрать: {e}" + RESET)

    funcs = ask()
    if not funcs:
        return
    if not INTERACTIVE:
        print(WARN + "  Для графика нужен интерактивный терминал." + RESET)
        return pause()
    w, h = term_size()
    cx, cy, sc = 0.0, 0.0, max(2.0, w / 24)
    base_sc = sc
    raw_mode(True)
    cursor(False)
    try:
        size = None
        while True:
            w, h = term_size()
            if h < 12 or w < 40:
                lines, labels = ["Окно слишком маленькое"], []
            else:
                lines, labels = _graph_frame(funcs, cx, cy, sc, w, h)
            write_frame(lines)
            for (r_, c_, txt) in labels:
                _print(f"\033[{r_};{c_}H{DIM}{txt}{RESET}", end="")
            _print("", end="", flush=True)
            k = get_key(0.4)
            if k is None:
                continue
            dx, dy = 0.12 * w / sc, 0.12 * (h * 2) / sc
            if k == "up":
                cy += dy
            elif k == "down":
                cy -= dy
            elif k == "right":
                cx += dx
            elif k == "left":
                cx -= dx
            elif k in ("+", "="):
                sc *= 1.25
            elif k in ("-", "_"):
                sc /= 1.25
            elif k in ("r", "R", "к", "К"):
                cx, cy, sc = 0.0, 0.0, base_sc
            elif k in ("c", "C", "с", "С"):
                raw_mode(False)
                cursor(True)
                header("Новая функция")
                new = ask()
                raw_mode(True)
                cursor(False)
                if new:
                    funcs = new
            elif k in ("q", "Q", "esc", "й", "Й"):
                break
    finally:
        raw_mode(False)
        cursor(True)
        flush_input()


# ───────────────────────── КОНТРОЛЬНЫЕ ─────────────────────────
def _parse_date(txt):
    txt = txt.strip().replace("/", ".").replace("-", ".")
    parts = txt.split(".")
    today = date.today()
    try:
        d, m = int(parts[0]), int(parts[1])
        if len(parts) >= 3 and parts[2]:
            y = int(parts[2])
            y = y + 2000 if y < 100 else y
            return date(y, m, d)
        res = date(today.year, m, d)
        return res if res >= today else date(today.year + 1, m, d)
    except (ValueError, IndexError):
        return None


def _days_word(n):
    n = abs(n)
    if 11 <= n % 100 <= 14:
        return "дней"
    return {1: "день", 2: "дня", 3: "дня", 4: "дня"}.get(n % 10, "дней")


def exams():
    header("Контрольные, экзамены, дедлайны")
    data = load()
    ex = sorted(data["exams"], key=lambda e: e["date"])
    data["exams"] = ex
    today = date.today()
    if not ex:
        print(DIM + "  Ничего не запланировано." + RESET)
    for i, e in enumerate(ex, 1):
        d = date.fromisoformat(e["date"])
        left = (d - today).days
        if left < 0:
            tag, col = f"прошло {-left} {_days_word(left)} назад", DIM
        elif left == 0:
            tag, col = "СЕГОДНЯ!", ERR + BOLD
        elif left <= 3:
            tag, col = f"через {left} {_days_word(left)}", ERR
        elif left <= 7:
            tag, col = f"через {left} {_days_word(left)}", WARN
        else:
            tag, col = f"через {left} {_days_word(left)}", OK
        print(f"  {i:>2}. {TXT}{e['subject']:<16}{RESET}{DIM}{e['kind']:<12}{RESET}"
              f"{d:%d.%m.%Y}  {col}{tag}{RESET}")
    print(f"\n  {ACC}[a]{RESET} добавить  {ACC}[r]{RESET} удалить  {DIM}Enter — назад{RESET}")
    ch = input("  ❯ ").strip().lower()
    if ch == "a":
        subj = input("  Предмет: ").strip()
        kind = input("  Что (контрольная/экзамен/проект): ").strip() or "контрольная"
        while True:
            d = _parse_date(input("  Дата (дд.мм или дд.мм.гггг): "))
            if d:
                break
            print(ERR + "  Не понял дату." + RESET)
        ex.append({"subject": subj, "kind": kind, "date": d.isoformat()})
    elif ch == "r" and ex:
        ex.pop(ask_int("  Номер: ", 1, len(ex)) - 1)
    save(data)
    if ch:
        exams()


# ───────────────────────── ВИКТОРИНА ─────────────────────────
QUIZ = {
    "Математика": [
        ("Чему равно число π с точностью до сотых?", ["3,14", "3,41", "2,71", "3,24"], 0),
        ("Чему равна сумма углов треугольника?", ["180°", "90°", "360°", "270°"], 0),
        ("Чему равен корень из 144?", ["11", "12", "14", "13"], 1),
        ("Какое из чисел простое?", ["21", "27", "29", "33"], 2),
        ("Сколько будет 15% от 200?", ["20", "30", "25", "35"], 1),
        ("Сколько сторон у шестиугольника?", ["5", "6", "7", "8"], 1),
        ("Чему равно 2 в степени 10?", ["512", "1000", "1024", "2048"], 2),
        ("Как называется треугольник с двумя равными сторонами?",
         ["Равнобедренный", "Равносторонний", "Прямоугольный", "Тупоугольный"], 0),
    ],
    "География": [
        ("Какая страна самая большая по площади?", ["Канада", "Россия", "Китай", "США"], 1),
        ("Столица Австралии?", ["Сидней", "Мельбурн", "Канберра", "Перт"], 2),
        ("Самый большой океан Земли?", ["Атлантический", "Индийский", "Тихий", "Северный Ледовитый"], 2),
        ("Самая высокая гора мира?", ["Эльбрус", "Эверест", "Монблан", "К2"], 1),
        ("Самое глубокое озеро мира?", ["Ладожское", "Байкал", "Виктория", "Каспийское"], 1),
        ("Столица Японии?", ["Киото", "Осака", "Токио", "Нагоя"], 2),
        ("На каком материке находится большая часть Египта?", ["Азия", "Европа", "Африка", "Австралия"], 2),
        ("Самая маленькая по площади страна мира?", ["Монако", "Ватикан", "Мальта", "Лихтенштейн"], 1),
    ],
    "История": [
        ("В каком году началась Великая Отечественная война?", ["1939", "1941", "1914", "1945"], 1),
        ("Кто стал первым человеком в космосе?", ["Герман Титов", "Алексей Леонов", "Юрий Гагарин", "Нил Армстронг"], 2),
        ("В каком году Гагарин полетел в космос?", ["1957", "1961", "1965", "1969"], 1),
        ("Кто основал Санкт-Петербург?", ["Иван Грозный", "Пётр I", "Екатерина II", "Александр I"], 1),
        ("В каком году произошло Крещение Руси (по традиции)?", ["862", "1147", "988", "1240"], 2),
        ("В каком году произошла Куликовская битва?", ["1242", "1380", "1480", "1612"], 1),
        ("Кто был первым президентом США?", ["Линкольн", "Джефферсон", "Вашингтон", "Адамс"], 2),
        ("В каком году началась Великая французская революция?", ["1689", "1789", "1815", "1848"], 1),
    ],
    "Биология": [
        ("Какой газ растения поглощают при фотосинтезе?", ["Кислород", "Углекислый газ", "Азот", "Водород"], 1),
        ("Сколько камер в сердце человека?", ["2", "3", "4", "5"], 2),
        ("В каком органоиде клетки идёт фотосинтез?", ["Митохондрия", "Хлоропласт", "Рибосома", "Ядро"], 1),
        ("Самое большое млекопитающее на Земле?", ["Слон", "Синий кит", "Жираф", "Кашалот"], 1),
        ("Сколько ног у насекомого?", ["4", "6", "8", "10"], 1),
        ("Какие клетки крови переносят кислород?", ["Лейкоциты", "Тромбоциты", "Эритроциты", "Лимфоциты"], 2),
        ("Как называется наука о растениях?", ["Зоология", "Ботаника", "Экология", "Микология"], 1),
        ("Сколько хромосом в клетках человека?", ["23", "44", "46", "48"], 2),
    ],
    "Физика и химия": [
        ("Скорость света в вакууме примерно равна…", ["300 000 км/с", "150 000 км/с", "1 000 000 км/с", "30 000 км/с"], 0),
        ("Химический символ золота?", ["Ag", "Au", "Fe", "Go"], 1),
        ("Химическая формула воды?", ["CO₂", "H₂O", "O₂", "NaCl"], 1),
        ("Единица силы в СИ?", ["Джоуль", "Ватт", "Ньютон", "Паскаль"], 2),
        ("При какой температуре кипит вода при нормальном давлении?", ["90 °C", "100 °C", "110 °C", "120 °C"], 1),
        ("Самый лёгкий химический элемент?", ["Гелий", "Водород", "Литий", "Кислород"], 1),
        ("Какую величину измеряют в амперах?", ["Напряжение", "Сопротивление", "Силу тока", "Мощность"], 2),
        ("Ускорение свободного падения у поверхности Земли ≈", ["1,6 м/с²", "3,7 м/с²", "9,8 м/с²", "24,8 м/с²"], 2),
    ],
}


def quiz():
    header("Викторина по школьным предметам")
    subjects = list(QUIZ)
    for i, sname in enumerate(subjects, 1):
        print(f"  {ACC}[{i}]{RESET} {sname}")
    print(f"  {ACC}[0]{RESET} Всё вперемешку")
    ci = ask_int("\n  Тема: ", 0, len(subjects))
    pool = [(sub, q) for sub in subjects for q in QUIZ[sub]] if ci == 0 else [(subjects[ci - 1], q) for q in QUIZ[subjects[ci - 1]]]
    random.shuffle(pool)
    pool = pool[:10]
    ok, wrong = 0, []
    print()
    for n, (sub, (q, opts, right)) in enumerate(pool, 1):
        order = list(range(4))
        random.shuffle(order)
        print(f"  {DIM}{n}/{len(pool)}{RESET}  {BOLD}{TXT}{q}{RESET}")
        for k, idx in enumerate(order):
            print(f"      {ACC}{'ABCD'[k]}{RESET}  {opts[idx]}")
        while True:
            try:
                ans = input("  ❯ ").strip().lower()
            except EOFError:
                ans = "a"
            ans = {"1": "a", "2": "b", "3": "c", "4": "d", "а": "a", "в": "b", "с": "c"}.get(ans, ans)
            if ans in ("a", "b", "c", "d"):
                break
            print(ERR + "  Ответь буквой A–D" + RESET)
        got = order["abcd".index(ans)]
        if got == right:
            ok += 1
            print(OK + "     ✔ верно" + RESET + "\n")
            beep("ok")
        else:
            wrong.append((q, opts[right]))
            print(ERR + f"     ✘ правильный ответ: {opts[right]}" + RESET + "\n")
            beep("bad")
    pct = ok * 100 // len(pool)
    mark = 5 if pct >= 90 else 4 if pct >= 70 else 3 if pct >= 50 else 2
    print(f"  {bar(ok / len(pool), 30)}  {ok}/{len(pool)}   {DIM}Оценка:{RESET} {BOLD}{ACC}{mark}{RESET}")
    data = load()
    key = "quiz-" + ("все" if ci == 0 else subjects[ci - 1])
    if pct > data["best"].get(key, -1):
        data["best"][key] = pct
        save(data)
        print(WARN + f"  ★ Лучший результат в «{key[5:]}»: {pct}%" + RESET)
    if wrong:
        print(f"\n  {DIM}Над чем поработать:{RESET}")
        for q, r in wrong:
            print(f"   {DIM}•{RESET} {q}  {OK}→ {r}{RESET}")
    pause()


# ═════════════════════════ ПАКЕТ ФИШЕК: МАТЕМАТИКА ═════════════════════════
def pick(options, prompt="  Выбор: "):
    """Нумерованный выбор. Возвращает индекс с 0 или None."""
    for i, o in enumerate(options, 1):
        print(f"  {ACC}[{i}]{RESET} {o}")
    print()
    ch = input(prompt).strip()
    return int(ch) - 1 if ch.isdigit() and 1 <= int(ch) <= len(options) else None


def copy_text(text):
    """Копирует текст в буфер обмена (Windows/macOS/Linux). Возвращает True при успехе."""
    try:
        if os.name == "nt":
            subprocess.run(["clip"], input=text.encode("utf-16"), check=True)
        elif sys.platform == "darwin":
            subprocess.run(["pbcopy"], input=text.encode(), check=True)
        else:
            for cmd in (["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "-b", "-i"]):
                if shutil.which(cmd[0]):
                    subprocess.run(cmd, input=text.encode(), check=True)
                    return True
            return False
        return True
    except Exception:
        return False


def cramer():
    header("Система 2×2:   a₁x + b₁y = c₁   и   a₂x + b₂y = c₂")
    a1, b1, c1 = ask_float("  a₁ = "), ask_float("  b₁ = "), ask_float("  c₁ = ")
    a2, b2, c2 = ask_float("  a₂ = "), ask_float("  b₂ = "), ask_float("  c₂ = ")
    d, dx, dy = a1 * b2 - a2 * b1, c1 * b2 - c2 * b1, a1 * c2 - a2 * c1
    print(f"\n  {DIM}D = {fmt(d)},  Dx = {fmt(dx)},  Dy = {fmt(dy)}{RESET}")
    if d != 0:
        x, y = dx / d, dy / d
        print(OK + f"\n  x = {fmt(x)}\n  y = {fmt(y)}" + RESET)
        print(DIM + f"\n  Проверка: {fmt(a1 * x + b1 * y)} = {fmt(c1)},  {fmt(a2 * x + b2 * y)} = {fmt(c2)}" + RESET)
    elif dx == 0 and dy == 0:
        print(WARN + "\n  Бесконечно много решений (прямые совпадают)." + RESET)
    else:
        print(ERR + "\n  Решений нет (прямые параллельны)." + RESET)
    pause()


def fractions_calc():
    header("Дроби:  1/2 + 3/4,   (2/3)*(9/10),   0.25 + 1/3.   Пусто — выход")
    env = {"F": Fraction, "__builtins__": {}}
    while True:
        try:
            e = input(ACC + "  ❯ " + RESET).strip()
        except EOFError:
            return
        if not e or e.lower() == "q":
            return
        try:
            expr = re.sub(r"\d+(?:[.,]\d+)?", lambda m: f'F("{m.group(0).replace(",", ".")}")', e.replace("^", "**"))
            r = Fraction(eval(expr, env))
            whole, rem = divmod(abs(r.numerator), r.denominator)
            sign = "−" if r < 0 else ""
            line = f"{r.numerator}/{r.denominator}" if r.denominator != 1 else f"{r.numerator}"
            print(OK + f"    = {line}" + RESET)
            if r.denominator != 1 and abs(r) > 1:
                print(DIM + f"      смешанное число: {sign}{whole} {rem}/{r.denominator}" + RESET)
            print(DIM + f"      десятичная: {float(r):.8g}" + RESET)
        except Exception as ex:
            print(ERR + f"    Ошибка: {ex}" + RESET)


_DIG = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def to_base(n, b):
    if n == 0:
        return "0"
    s, neg = "", n < 0
    n = abs(n)
    while n:
        s = _DIG[n % b] + s
        n //= b
    return ("-" if neg else "") + s


def bases():
    header("Системы счисления")
    s = input("  Число: ").strip().upper()
    base = ask_int("  Основание исходной системы (2–36): ", 2, 36)
    try:
        n = int(s, base)
    except ValueError:
        print(ERR + "\n  В числе есть цифры, которых нет в этой системе." + RESET)
        return pause()
    print()
    for name, b in (("двоичная (2)", 2), ("восьмеричная (8)", 8), ("десятичная (10)", 10), ("шестнадцатеричная (16)", 16)):
        print(f"  {DIM}{name:<26}{RESET}{OK}{to_base(n, b)}{RESET}")
    if 0 < n < 65536:
        print(f"\n  {DIM}Перевод в двоичную — деление на 2:{RESET}")
        x, steps = n, []
        while x and len(steps) < 18:
            steps.append(f"{x} ÷ 2 = {x // 2}, остаток {x % 2}")
            x //= 2
        for st_ in steps:
            print("    " + st_)
    pause()


ROMAN = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"),
         (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def to_roman(n):
    out = ""
    for v, r in ROMAN:
        while n >= v:
            out += r
            n -= v
    return out


def from_roman(s):
    vals = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total = 0
    for i, ch in enumerate(s):
        v = vals[ch]
        total += -v if i + 1 < len(s) and vals[s[i + 1]] > v else v
    if to_roman(total) != s:
        raise ValueError("неправильная запись")
    return total


def roman():
    header("Римские цифры ↔ арабские.   Пусто — выход")
    while True:
        try:
            s = input(ACC + "  ❯ " + RESET).strip().upper()
        except EOFError:
            return
        if not s:
            return
        try:
            if s.isdigit():
                n = int(s)
                if not 1 <= n <= 3999:
                    raise ValueError("число от 1 до 3999")
                print(OK + f"    {n} = {to_roman(n)}" + RESET)
            else:
                print(OK + f"    {s} = {from_roman(s)}" + RESET)
        except (ValueError, KeyError) as ex:
            print(ERR + f"    Не получилось: {ex}" + RESET)


def combinatorics():
    header("Комбинаторика: n объектов, выбираем k")
    n, k = ask_int("  n = ", 0, 170), ask_int("  k = ", 0, 170)
    print()
    rows = [("Перестановки  Pₙ = n!", math.factorial(n))]
    if k <= n:
        rows += [("Размещения  Aₙᵏ = n!/(n−k)!", math.perm(n, k)),
                 ("Сочетания  Cₙᵏ = n!/(k!(n−k)!)", math.comb(n, k))]
    else:
        print(WARN + "  k > n: размещения и сочетания без повторений невозможны." + RESET)
    rows += [("Размещения с повторениями  nᵏ", n ** k)]
    if n + k - 1 >= 0 and n > 0:
        rows += [("Сочетания с повторениями", math.comb(n + k - 1, k))]
    for name, v in rows:
        s = str(v)
        print(f"  {DIM}{name:<40}{RESET}{OK}{s if len(s) < 30 else s[:12] + '…(' + str(len(s)) + ' цифр)'}{RESET}")
    pause()


def progressions():
    header("Прогрессии")
    ch = pick(["Арифметическая  aₙ = a₁ + (n−1)d", "Геометрическая  bₙ = b₁·qⁿ⁻¹"])
    if ch is None:
        return
    a, d = ask_float("  Первый член = "), ask_float("  Разность d = " if ch == 0 else "  Знаменатель q = ")
    n = ask_int("  n = ", 1, 1000)
    if ch == 0:
        an = a + (n - 1) * d
        sn = (a + an) * n / 2
        terms = [a + i * d for i in range(min(n, 10))]
    else:
        an = a * d ** (n - 1)
        sn = a * n if d == 1 else a * (d ** n - 1) / (d - 1)
        terms = [a * d ** i for i in range(min(n, 10))]
    print(OK + f"\n  n-й член = {fmt(an)}\n  Сумма первых n = {fmt(sn)}" + RESET)
    print(DIM + "  Первые члены: " + ", ".join(fmt(t) for t in terms) + (" …" if n > 10 else "") + RESET)
    if ch == 1 and abs(d) < 1:
        print(DIM + f"  Бесконечная убывающая: S∞ = {fmt(a / (1 - d))}" + RESET)
    pause()


def trig():
    header("Тригонометрия")
    ch = pick(["Таблица для 0°, 30°, 45°, 60°, 90°", "sin, cos, tg, ctg любого угла", "Градусы ↔ радианы"])
    print()
    if ch == 0:
        print(f"  {BOLD}{ACC}{'угол':<8}{'sin':<10}{'cos':<10}{'tg':<10}{'ctg':<10}{RESET}")
        for row in (("0°", "0", "1", "0", "—"), ("30°", "1/2", "√3/2", "√3/3", "√3"),
                    ("45°", "√2/2", "√2/2", "1", "1"), ("60°", "√3/2", "1/2", "√3", "√3/3"),
                    ("90°", "1", "0", "—", "0")):
            print("  " + f"{TXT}{row[0]:<8}{RESET}" + "".join(f"{v:<10}" for v in row[1:]))
    elif ch == 1:
        a = ask_float("  Угол в градусах: ")
        r = math.radians(a)
        s_, c_ = math.sin(r), math.cos(r)
        f = lambda v: "не существует" if abs(v) > 1e12 else f"{v:.6f}".rstrip("0").rstrip(".")
        print(OK + f"\n  sin = {f(s_)}\n  cos = {f(c_)}\n  tg  = {f(s_ / c_) if abs(c_) > 1e-12 else 'не существует'}"
              f"\n  ctg = {f(c_ / s_) if abs(s_) > 1e-12 else 'не существует'}" + RESET)
    elif ch == 2:
        k = pick(["Градусы → радианы", "Радианы → градусы"])
        if k == 0:
            g = ask_float("  Градусы: ")
            fr = Fraction(g).limit_denominator(360)
            print(OK + f"\n  {fmt(g)}° = {fr.numerator}π/{fr.denominator} ≈ {math.radians(g):.5f} рад" + RESET)
        elif k == 1:
            r = ask_float("  Радианы: ")
            print(OK + f"\n  {fmt(r)} рад = {math.degrees(r):.4f}°" + RESET)
    pause()


def multtable():
    header("Таблица умножения")
    raw = input("  До какого числа (2–20, Enter = 10): ").strip()
    n = int(raw) if raw.isdigit() and 2 <= int(raw) <= 20 else 10
    hl = input("  Подсветить число (Enter — нет): ").strip()
    hl = int(hl) if hl.isdigit() else None
    print()
    print("     " + "".join(f"{ACC}{j:>4}{RESET}" for j in range(1, n + 1)))
    for i in range(1, n + 1):
        line = f"  {ACC}{i:>3}{RESET}"
        for j in range(1, n + 1):
            col = rgb(*grad_color(0.12 + 0.4 * (i * j) / (n * n)))
            if hl in (i, j):
                line += f"{BOLD}{rgb(255, 230, 230)}{i * j:>4}{RESET}"
            else:
                line += f"{col}{i * j:>4}{RESET}"
        print(line)
    pause()


def numtables():
    header("Таблицы чисел")
    ch = pick(["Квадраты и кубы", "Простые числа до N", "Числа Фибоначчи", "Факториалы"])
    print()
    if ch == 0:
        n = ask_int("  До какого числа (1–30): ", 1, 30)
        print(f"\n  {ACC}{'n':>4}{'n²':>8}{'n³':>9}{RESET}")
        for i in range(1, n + 1):
            print(f"  {i:>4}{i * i:>8}{i ** 3:>9}")
    elif ch == 1:
        n = ask_int("  N (2–1000): ", 2, 1000)
        sieve = [True] * (n + 1)
        sieve[0:2] = [False, False]
        for i in range(2, int(n ** 0.5) + 1):
            if sieve[i]:
                for j in range(i * i, n + 1, i):
                    sieve[j] = False
        ps = [i for i, f in enumerate(sieve) if f]
        print(f"\n  {DIM}Найдено: {len(ps)}{RESET}\n")
        for i in range(0, len(ps), 12):
            print("  " + "".join(f"{p:>5}" for p in ps[i:i + 12]))
    elif ch == 2:
        n = ask_int("  Сколько чисел (1–50): ", 1, 50)
        a, b, out = 0, 1, []
        for _ in range(n):
            out.append(a)
            a, b = b, a + b
        for i in range(0, n, 6):
            print("  " + "".join(f"{v:>12}" for v in out[i:i + 6]))
    elif ch == 3:
        for i in range(0, 16):
            print(f"  {i:>3}! = {math.factorial(i)}")
    pause()


# ═════════════════════════ ЯЗЫКИ И ШИФРЫ ═════════════════════════
def wordcount():
    header("Счётчик слов и символов — вставь текст, закончи пустой строкой")
    lines = []
    while True:
        try:
            l = input(DIM + "  │ " + RESET)
        except EOFError:
            break
        if not l.strip():
            break
        lines.append(l)
    text = "\n".join(lines)
    if not text.strip():
        return
    words = re.findall(r"[\w-]+", text.lower())
    sents = len(re.findall(r"[.!?…]+", text)) or 1
    rows = [("Символов", len(text.replace("\n", ""))), ("Без пробелов", len(re.sub(r"\s", "", text))),
            ("Слов", len(words)), ("Предложений", sents), ("Строк", len(lines)),
            ("Средняя длина слова", f"{sum(map(len, words)) / max(len(words), 1):.1f}"),
            ("Время чтения", f"≈ {max(1, round(len(words) / 180 * 60))} сек")]
    print()
    for k, v in rows:
        print(f"  {DIM}{k:<22}{RESET}{OK}{v}{RESET}")
    top = Counter(w for w in words if len(w) > 3).most_common(5)
    if top:
        print(f"\n  {DIM}Частые слова:{RESET} " + ", ".join(f"{w} ×{c}" for w, c in top))
    pause()


MORSE_EN = dict(zip("abcdefghijklmnopqrstuvwxyz", ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --..".split()))
MORSE_RU = dict(zip("абвгдежзийклмнопрстуфхцчшщъыьэюя", ".- -... .-- --. -.. . ...- --.. .. .--- -.- .-.. -- -. --- .--. .-. ... - ..- ..-. .... -.-. ---. ---- --.- -..- -.-- -..- ..-.. ..-- .-.-".split()))
MORSE_DIG = dict(zip("0123456789", "----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----.".split()))


def morse():
    header("Азбука Морзе")
    mode = pick(["Текст → Морзе (русский)", "Текст → Морзе (английский)",
                 "Морзе → текст (русский)", "Морзе → текст (английский)"])
    if mode is None:
        return
    table = dict(MORSE_RU if mode in (0, 2) else MORSE_EN)
    table.update(MORSE_DIG)
    txt = input("\n  Текст: ").strip()
    if mode < 2:
        words = [" ".join(table[c] for c in w.lower() if c in table) for w in txt.split()]
        res = "  /  ".join(words)
    else:
        rev = {v: k for k, v in table.items()}
        txt = txt.replace("—", "-").replace("−", "-").replace("·", ".").replace("•", ".")
        res = "".join(" " if t in ("/", "|") else rev.get(t, "?") for t in txt.split())
    print(OK + f"\n  {res}" + RESET)
    pause()


RU_AB = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
EN_AB = "abcdefghijklmnopqrstuvwxyz"


def caesar_shift(text, k):
    out = []
    for ch in text:
        lo = ch.lower()
        for ab in (RU_AB, EN_AB):
            if lo in ab:
                r = ab[(ab.index(lo) + k) % len(ab)]
                out.append(r.upper() if ch.isupper() else r)
                break
        else:
            out.append(ch)
    return "".join(out)


def caesar():
    header("Шифр Цезаря (русский и английский алфавит)")
    ch = pick(["Зашифровать", "Расшифровать (знаю ключ)", "Подобрать ключ — показать все сдвиги"])
    if ch is None:
        return
    txt = input("\n  Текст: ")
    if ch == 2:
        print()
        for k in range(1, 33):
            print(f"  {ACC}{k:>2}{RESET}  {caesar_shift(txt, -k)}")
    else:
        k = ask_int("  Ключ (сдвиг): ")
        print(OK + "\n  " + caesar_shift(txt, k if ch == 0 else -k) + RESET)
    pause()


TRANSLIT = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
                    ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s",
                     "t", "u", "f", "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya"]))


def translit():
    header("Транслитерация кириллицы в латиницу (как в загранпаспорте). Пусто — выход")
    while True:
        try:
            s = input(ACC + "  ❯ " + RESET)
        except EOFError:
            return
        if not s.strip():
            return
        out = "".join((TRANSLIT[c.lower()].capitalize() if c.isupper() else TRANSLIT[c]) if c.lower() in TRANSLIT else c
                      for c in s)
        print(OK + f"    {out}" + RESET)


def palindromes():
    header("Палиндромы и анаграммы")
    ch = pick(["Проверить палиндром (шалаш, А роза упала на лапу Азора)", "Проверить анаграммы (два слова)",
               "Посчитать гласные и согласные"])
    print()
    if ch == 0:
        s = input("  Фраза: ")
        t = re.sub(r"[\W_]", "", s.lower())
        print((OK + "\n  ✔ Это палиндром!" if t and t == t[::-1] else ERR + "\n  ✘ Не палиндром.") + RESET)
    elif ch == 1:
        a, b = input("  Слово 1: "), input("  Слово 2: ")
        n = lambda x: sorted(re.sub(r"[\W_]", "", x.lower()))
        print((OK + "\n  ✔ Это анаграммы!" if n(a) == n(b) and n(a) else ERR + "\n  ✘ Не анаграммы.") + RESET)
    elif ch == 2:
        s = input("  Текст: ").lower()
        v = sum(c in "аеёиоуыэюяaeiou" for c in s)
        c_ = sum(c.isalpha() for c in s) - v
        print(OK + f"\n  Гласных: {v}\n  Согласных: {c_}" + RESET)
    pause()


WORDLIST = ["лиса", "мост", "кедр", "звезда", "река", "ветер", "орёл", "тигр", "марс", "облако", "роза", "ключ",
            "море", "гроза", "лес", "снег", "волна", "огонь", "камень", "лампа", "книга", "ракета", "планета",
            "мельница", "радуга", "якорь", "маяк", "гитара", "шахматы", "компас", "бамбук", "пингвин"]


def passwords():
    header("Генератор надёжных паролей")
    n = ask_int("  Длина (8–40): ", 8, 40)
    sym = input("  Добавить символы !@#$%? (д/н): ").strip().lower() in ("д", "y", "да", "yes")
    pool = string.ascii_letters + string.digits + ("!@#$%&*?" if sym else "")
    print()
    first = ""
    for i in range(5):
        while True:
            pw = "".join(secrets.choice(pool) for _ in range(n))
            if any(c.islower() for c in pw) and any(c.isupper() for c in pw) and any(c.isdigit() for c in pw):
                break
        first = first or pw
        print(f"  {ACC}{i + 1}{RESET}  {TXT}{pw}{RESET}")
    bits = n * math.log2(len(pool))
    label, col = (("слабый", ERR) if bits < 50 else ("средний", WARN) if bits < 70 else ("хороший", OK) if bits < 90 else ("отличный", OK))
    print(f"\n  {bar(min(1, bits / 110), 24)}  {col}{label}{RESET} {DIM}≈ {bits:.0f} бит{RESET}")
    phrase = "-".join(secrets.choice(WORDLIST).capitalize() for _ in range(3)) + f"-{secrets.randbelow(90) + 10}"
    print(f"\n  {DIM}Запоминающийся вариант:{RESET} {BOLD}{phrase}{RESET}")
    if input("\n  Скопировать первый пароль в буфер? (д/н): ").strip().lower() in ("д", "y", "да"):
        print((OK + "  Скопировано ✔" if copy_text(first) else WARN + "  Не получилось скопировать.") + RESET)
    pause()


# ═════════════════════════ ЗНАНИЯ И УЧЁБА (расширение) ═════════════════════════
def beep(kind):
    """Короткие звуки (Windows). Выключаются в настройках."""
    if os.name != "nt" or not SETTINGS.get("sound", True):
        return
    notes = {"ok": [(988, 60)], "bad": [(196, 140)], "win": [(659, 80), (784, 80), (1047, 160)]}.get(kind, [])

    def play():
        try:
            import winsound
            for f, d in notes:
                winsound.Beep(f, d)
        except Exception:
            pass
    threading.Thread(target=play, daemon=True).start()


def log_focus(minutes):
    if minutes < 1:
        return
    d = load()
    d["focus"].append({"date": date.today().isoformat(), "min": int(minutes)})
    save(d)


def flashcards():
    header("Карточки с повторением (система Лейтнера)")
    data = load()
    cards = data["cards"]
    today = date.today()
    due = [c for c in cards if date.fromisoformat(c["due"]) <= today]
    print(f"  {DIM}Всего карточек: {len(cards)},  на сегодня: {len(due)}{RESET}\n")
    ch = pick(["Учить сегодняшние", "Добавить карточку", "Список", "Удалить"])
    print()
    if ch == 0:
        if not due:
            print(OK + "  На сегодня всё повторено ✔" + RESET)
            return pause()
        random.shuffle(due)
        good = 0
        for c in due:
            print(f"  {BOLD}{TXT}{c['q']}{RESET}")
            input(DIM + "     Enter — показать ответ " + RESET)
            print(f"  {OK}→ {c['a']}{RESET}")
            knew = input("     Знал? (д/н): ").strip().lower() in ("д", "y", "да", "yes")
            c["box"] = min(5, c["box"] + 1) if knew else 1
            c["due"] = (today + timedelta(days=[0, 1, 3, 7, 14, 30][c["box"]])).isoformat()
            good += knew
            beep("ok" if knew else "bad")
            print()
        save(data)
        print(WARN + f"  Готово! Знал {good} из {len(due)}." + RESET)
    elif ch == 1:
        q, a = input("  Вопрос / слово: ").strip(), input("  Ответ / перевод: ").strip()
        if q and a:
            cards.append({"q": q, "a": a, "box": 1, "due": today.isoformat()})
            save(data)
            print(OK + "  Добавлено ✔" + RESET)
    elif ch == 2:
        for i, c in enumerate(cards, 1):
            print(f"  {i:>2}. {TXT}{c['q']}{RESET} {DIM}→ {c['a']}   [ящик {c['box']}]{RESET}")
    elif ch == 3 and cards:
        cards.pop(ask_int("  Номер: ", 1, len(cards)) - 1)
        save(data)
        print(WARN + "  Удалено." + RESET)
    pause()


MASS = {s: m for _, s, _, m in ELEMENTS}


def parse_formula(f):
    stack, i = [{}], 0
    while i < len(f):
        c = f[i]
        if c in "([":
            stack.append({})
            i += 1
        elif c in ")]":
            i += 1
            j = i
            while j < len(f) and f[j].isdigit():
                j += 1
            mult = int(f[i:j] or 1)
            i = j
            top = stack.pop()
            for k, v in top.items():
                stack[-1][k] = stack[-1].get(k, 0) + v * mult
        elif c.isupper():
            j = i + 1
            while j < len(f) and f[j].islower():
                j += 1
            sym = f[i:j]
            i = j
            while j < len(f) and f[j].isdigit():
                j += 1
            cnt = int(f[i:j] or 1)
            i = j
            if sym not in MASS:
                raise KeyError(sym)
            stack[-1][sym] = stack[-1].get(sym, 0) + cnt
        else:
            raise ValueError(f"лишний символ «{c}»")
    if len(stack) != 1:
        raise ValueError("не закрыта скобка")
    return stack[0]


def molar():
    header("Молярная масса вещества:  H2O,  H2SO4,  Ca(OH)2,  Al2(SO4)3.   Пусто — выход")
    while True:
        try:
            f = input(ACC + "  ❯ " + RESET).strip()
        except EOFError:
            return
        if not f:
            return
        try:
            comp = parse_formula(f)
            total = sum(MASS[s] * n for s, n in comp.items())
            print(OK + f"    M({f}) = {total:.3f} г/моль" + RESET)
            for s, n in comp.items():
                part = MASS[s] * n / total
                print(f"      {TXT}{s:<3}{RESET}×{n:<3}{bar(part, 20)} {DIM}{part * 100:5.1f}%{RESET}")
        except KeyError as ex:
            print(ERR + f"    Элемента {ex.args[0]} нет в моей таблице." + RESET)
        except (ValueError, IndexError) as ex:
            print(ERR + f"    Ошибка в формуле: {ex}" + RESET)


PHYS = [
    ("Скорость  v = s / t", {"v": ("скорость, м/с", lambda d: d["s"] / d["t"]), "s": ("путь, м", lambda d: d["v"] * d["t"]), "t": ("время, с", lambda d: d["s"] / d["v"])}),
    ("Плотность  ρ = m / V", {"ρ": ("плотность, кг/м³", lambda d: d["m"] / d["V"]), "m": ("масса, кг", lambda d: d["ρ"] * d["V"]), "V": ("объём, м³", lambda d: d["m"] / d["ρ"])}),
    ("2-й закон Ньютона  F = m·a", {"F": ("сила, Н", lambda d: d["m"] * d["a"]), "m": ("масса, кг", lambda d: d["F"] / d["a"]), "a": ("ускорение, м/с²", lambda d: d["F"] / d["m"])}),
    ("Давление  p = F / S", {"p": ("давление, Па", lambda d: d["F"] / d["S"]), "F": ("сила, Н", lambda d: d["p"] * d["S"]), "S": ("площадь, м²", lambda d: d["F"] / d["p"])}),
    ("Работа  A = F·s", {"A": ("работа, Дж", lambda d: d["F"] * d["s"]), "F": ("сила, Н", lambda d: d["A"] / d["s"]), "s": ("путь, м", lambda d: d["A"] / d["F"])}),
    ("Мощность  N = A / t", {"N": ("мощность, Вт", lambda d: d["A"] / d["t"]), "A": ("работа, Дж", lambda d: d["N"] * d["t"]), "t": ("время, с", lambda d: d["A"] / d["N"])}),
    ("Кинетическая энергия  E = m·v²/2", {"E": ("энергия, Дж", lambda d: d["m"] * d["v"] ** 2 / 2), "m": ("масса, кг", lambda d: 2 * d["E"] / d["v"] ** 2), "v": ("скорость, м/с", lambda d: math.sqrt(2 * d["E"] / d["m"]))}),
    ("Закон Ома  I = U / R", {"I": ("сила тока, А", lambda d: d["U"] / d["R"]), "U": ("напряжение, В", lambda d: d["I"] * d["R"]), "R": ("сопротивление, Ом", lambda d: d["U"] / d["I"])}),
    ("Мощность тока  P = U·I", {"P": ("мощность, Вт", lambda d: d["U"] * d["I"]), "U": ("напряжение, В", lambda d: d["P"] / d["I"]), "I": ("сила тока, А", lambda d: d["P"] / d["U"])}),
    ("Теплота  Q = c·m·Δt", {"Q": ("теплота, Дж", lambda d: d["c"] * d["m"] * d["t"]), "c": ("удельная теплоёмкость, Дж/(кг·°C)", lambda d: d["Q"] / (d["m"] * d["t"])), "m": ("масса, кг", lambda d: d["Q"] / (d["c"] * d["t"])), "t": ("Δt, °C", lambda d: d["Q"] / (d["c"] * d["m"]))}),
    ("Вес  P = m·g  (g = 9,8 м/с²)", {"P": ("вес, Н", lambda d: d["m"] * 9.8), "m": ("масса, кг", lambda d: d["P"] / 9.8)}),
]


def physics():
    header("Решатель физических формул: оставь пустым то, что нужно найти")
    ch = pick([t for t, _ in PHYS], "  Формула: ")
    if ch is None:
        return
    title, vs = PHYS[ch]
    print(f"\n  {BOLD}{ACC}{title}{RESET}\n")
    vals, unknown = {}, []
    for v, (desc, _) in vs.items():
        raw = input(f"  {v} — {desc}: ").strip().replace(",", ".")
        if raw:
            try:
                vals[v] = float(raw)
            except ValueError:
                print(ERR + "  Нужно число." + RESET)
                return pause()
        else:
            unknown.append(v)
    if len(unknown) != 1:
        print(ERR + "\n  Оставь пустой ровно одну величину." + RESET)
        return pause()
    u = unknown[0]
    try:
        res = vs[u][1](vals)
        print(OK + f"\n  {u} = {fmt(res)}   ({vs[u][0]})" + RESET)
    except (ZeroDivisionError, ValueError):
        print(ERR + "\n  С такими числами посчитать нельзя (деление на ноль или корень из отрицательного)." + RESET)
    pause()


def elements_trainer():
    header("Тренажёр таблицы Менделеева")
    pool = [e for e in ELEMENTS if e[0] <= 36]
    ok = 0
    for i in range(1, 11):
        z, sym, name, _ = random.choice(pool)
        if random.random() < 0.5:
            ans, right = input(f"  {DIM}{i:>2}/10{RESET}  Символ элемента «{name}»: ").strip(), sym
            good = ans == sym
        else:
            ans, right = input(f"  {DIM}{i:>2}/10{RESET}  Как называется элемент {sym}: ").strip(), name
            good = ans.lower().replace("ё", "е") == name.lower().replace("ё", "е")
        if good:
            ok += 1
            print(OK + "       ✔" + RESET)
            beep("ok")
        else:
            print(ERR + f"       ✘ правильно: {right}" + RESET)
            beep("bad")
    print(f"\n  {bar(ok / 10, 30)}  {ok}/10")
    pause()


CAPITALS = [("Россия", "Москва"), ("Казахстан", "Астана"), ("Франция", "Париж"), ("Германия", "Берлин"), ("Италия", "Рим"),
            ("Испания", "Мадрид"), ("Великобритания", "Лондон"), ("Португалия", "Лиссабон"), ("Греция", "Афины"),
            ("Польша", "Варшава"), ("Украина", "Киев"), ("Беларусь", "Минск"), ("Китай", "Пекин"), ("Япония", "Токио"),
            ("Индия", "Нью-Дели"), ("Турция", "Анкара"), ("Египет", "Каир"), ("Канада", "Оттава"), ("США", "Вашингтон"),
            ("Бразилия", "Бразилиа"), ("Аргентина", "Буэнос-Айрес"), ("Австралия", "Канберра"), ("Швеция", "Стокгольм"),
            ("Норвегия", "Осло"), ("Финляндия", "Хельсинки"), ("Австрия", "Вена"), ("Швейцария", "Берн"),
            ("Нидерланды", "Амстердам"), ("Бельгия", "Брюссель"), ("Чехия", "Прага"), ("Венгрия", "Будапешт"),
            ("Румыния", "Бухарест"), ("Болгария", "София"), ("Иран", "Тегеран"), ("Южная Корея", "Сеул"),
            ("Таиланд", "Бангкок"), ("Вьетнам", "Ханой"), ("Мексика", "Мехико"), ("Куба", "Гавана"), ("Узбекистан", "Ташкент"),
            ("Кыргызстан", "Бишкек"), ("Монголия", "Улан-Батор")]


def capitals():
    header("Столицы мира")
    ok = 0
    qs = random.sample(CAPITALS, 10)
    for n, (country, cap) in enumerate(qs, 1):
        wrong = random.sample([c for _, c in CAPITALS if c != cap], 3)
        opts = wrong + [cap]
        random.shuffle(opts)
        print(f"  {DIM}{n}/10{RESET}  {BOLD}{TXT}Столица страны «{country}»?{RESET}")
        for k, o in enumerate(opts):
            print(f"      {ACC}{'ABCD'[k]}{RESET}  {o}")
        while True:
            try:
                a = input("  ❯ ").strip().lower()
            except EOFError:
                a = "a"
            a = {"1": "a", "2": "b", "3": "c", "4": "d"}.get(a, a)
            if a in ("a", "b", "c", "d"):
                break
        if opts["abcd".index(a)] == cap:
            ok += 1
            print(OK + "     ✔\n" + RESET)
            beep("ok")
        else:
            print(ERR + f"     ✘ правильно: {cap}\n" + RESET)
            beep("bad")
    print(f"  {bar(ok / 10, 30)}  {ok}/10")
    d = load()
    if ok * 10 > d["best"].get("capitals", -1):
        d["best"]["capitals"] = ok * 10
        save(d)
    pause()


def grade_needed():
    header("Какую оценку нужно получить, чтобы вытянуть средний балл?")
    data = load()
    raw = input("  Текущие оценки через пробел (Enter — выбрать предмет из «Оценок»): ").split()
    if raw:
        marks = [int(x) for x in raw if x.isdigit() and 1 <= int(x) <= 5]
    else:
        subs = [s for s, m in data["grades"].items() if m]
        if not subs:
            print(WARN + "  В разделе «Оценки» пока пусто." + RESET)
            return pause()
        i = pick(subs, "  Предмет: ")
        if i is None:
            return
        marks = data["grades"][subs[i]]
    if not marks:
        return
    target = ask_float("  Какой средний балл хочешь (например 4.5): ")
    k = ask_int("  Сколько ещё оценок получишь (1–10): ", 1, 10)
    n, s = len(marks), sum(marks)
    print(f"\n  {DIM}Сейчас: {s / n:.2f}  ({n} оценок){RESET}")
    need = target * (n + k) - s
    if need > 5 * k + 1e-9:
        print(ERR + f"  Не получится: даже с одними пятёрками выйдет {(s + 5 * k) / (n + k):.2f}." + RESET)
    elif need <= 3 * k:
        print(OK + "  Уже достаточно — хватит и троек 🙂" + RESET)
    else:
        for fives in range(k + 1):
            if 4 * (k - fives) + 5 * fives >= need - 1e-9:
                print(OK + f"  Нужно: {fives}×«5» и {k - fives}×«4»  →  {(s + 5 * fives + 4 * (k - fives)) / (n + k):.2f}" + RESET)
                break
        print(DIM + f"  В среднем нужно получать ≈ {need / k:.2f}" + RESET)
    pause()


def habits():
    header("Привычки: отмечай каждый день и держи серию")
    data = load()
    hb = data["habits"]
    today = date.today()
    for i, (name, days) in enumerate(hb.items(), 1):
        ds = set(days)
        d, streak = (today if today.isoformat() in ds else today - timedelta(days=1)), 0
        while d.isoformat() in ds:
            streak += 1
            d -= timedelta(days=1)
        grid = "".join((ACC + "■" if (today - timedelta(days=13 - k)).isoformat() in ds else DIM + "□") + RESET + " " for k in range(14))
        mark = OK + "✔" if today.isoformat() in ds else DIM + "·"
        print(f"  {i:>2}. {mark}{RESET} {TXT}{name:<18}{RESET}{grid} {WARN}серия {streak}{RESET}")
    if not hb:
        print(DIM + "  Привычек пока нет." + RESET)
    print(f"\n  {ACC}[a]{RESET} новая  {ACC}[m]{RESET} отметить сегодня  {ACC}[r]{RESET} удалить  {DIM}Enter — назад{RESET}")
    ch = input("  ❯ ").strip().lower()
    if ch == "a":
        name = input("  Название (например: читать 20 минут): ").strip()
        if name:
            hb.setdefault(name, [])
    elif ch in ("m", "r") and hb:
        name = list(hb)[ask_int("  Номер: ", 1, len(hb)) - 1]
        if ch == "m":
            if today.isoformat() not in hb[name]:
                hb[name].append(today.isoformat())
            beep("win")
        else:
            del hb[name]
    save(data)
    if ch:
        habits()


def study_stats():
    header("Статистика учёбы (по таймеру Pomodoro)")
    data = load()
    by_day = Counter()
    for e in data["focus"]:
        by_day[e["date"]] += e["min"]
    today = date.today()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    mx = max([by_day[d.isoformat()] for d in days] + [30])
    for d in days:
        m = by_day[d.isoformat()]
        print(f"  {DIM}{DAYS_SHORT[d.weekday()]} {d:%d.%m}{RESET}  {bar(m / mx, 30)}  {TXT}{m // 60} ч {m % 60:02d} мин{RESET}")
    week = sum(by_day[d.isoformat()] for d in days)
    total = sum(by_day.values())
    streak, d = 0, today
    while by_day[d.isoformat()] > 0 or (d == today and streak == 0 and by_day[(today - timedelta(days=1)).isoformat()] > 0):
        if by_day[d.isoformat()] > 0:
            streak += 1
        d -= timedelta(days=1)
    print(f"\n  {DIM}За неделю:{RESET} {OK}{week // 60} ч {week % 60} мин{RESET}   {DIM}Всего:{RESET} {OK}{total // 60} ч{RESET}   {DIM}Серия дней:{RESET} {WARN}{streak}{RESET}")
    if not data["focus"]:
        print(DIM + "\n  Данных пока нет — запусти таймер Pomodoro." + RESET)
    pause()


def export_data():
    header("Экспорт всех данных в текстовый файл")
    data = load()
    out = [f"ROSE — экспорт {datetime.now():%d.%m.%Y %H:%M}", ""]
    out.append("== Оценки ==")
    out += [f"{s}: {m}" for s, m in data["grades"].items()] or ["—"]
    out += ["", "== Домашние задания =="]
    out += [f"[{'x' if h['done'] else ' '}] {h['subject']}: {h['task']} (до {h['due']})" for h in data["homework"]] or ["—"]
    out += ["", "== Контрольные =="]
    out += [f"{e['date']}  {e['subject']} — {e['kind']}" for e in data["exams"]] or ["—"]
    out += ["", "== Расписание =="]
    for dname, ls in data["schedule"].items():
        out += [f"{dname}:"] + [f"   {l}" for l in ls]
    out += ["", "== Заметки =="]
    out += [f"{n['date']}  {n['text']}" for n in data["notes"]] or ["—"]
    out += ["", "== Карточки =="]
    out += [f"{c['q']} — {c['a']}" for c in data["cards"]] or ["—"]
    path = os.path.join(os.path.expanduser("~"), f"rose_export_{date.today().isoformat()}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(OK + f"  Готово ✔  {path}" + RESET)
    pause()


def backup():
    header("Резервная копия и восстановление")
    ch = pick(["Создать резервную копию", "Восстановить из копии"])
    print()
    home = os.path.expanduser("~")
    if ch == 0:
        path = os.path.join(home, f"rose_backup_{date.today().isoformat()}.json")
        if not os.path.exists(DATA_FILE):
            save(load())
        shutil.copyfile(DATA_FILE, path)
        print(OK + f"  Копия сохранена: {path}" + RESET)
    elif ch == 1:
        path = input("  Путь к файлу копии: ").strip().strip('"')
        try:
            with open(path, encoding="utf-8") as f:
                json.load(f)
            if input(WARN + "  Текущие данные будут заменены. Продолжить? (д/н): " + RESET).strip().lower() in ("д", "y", "да"):
                shutil.copyfile(path, DATA_FILE)
                print(OK + "  Восстановлено ✔" + RESET)
        except Exception as ex:
            print(ERR + f"  Не получилось: {ex}" + RESET)
    pause()


def search_all():
    header("Поиск по всем данным")
    q = input("  Что ищем: ").strip().lower()
    if not q:
        return
    data = load()
    hits = []
    hits += [("Заметка", n["text"]) for n in data["notes"] if q in n["text"].lower()]
    hits += [("ДЗ", f"{h['subject']}: {h['task']}") for h in data["homework"] if q in (h["subject"] + h["task"]).lower()]
    hits += [("Контрольная", f"{e['subject']} {e['date']}") for e in data["exams"] if q in (e["subject"] + e["kind"]).lower()]
    hits += [("Карточка", f"{c['q']} → {c['a']}") for c in data["cards"] if q in (c["q"] + c["a"]).lower()]
    hits += [("Урок", f"{d}: {l}") for d, ls in data["schedule"].items() for l in ls if q in l.lower()]
    hits += [("Предмет", f"{s}: {m}") for s, m in data["grades"].items() if q in s.lower()]
    print()
    if not hits:
        print(DIM + "  Ничего не найдено." + RESET)
    for kind, txt in hits[:40]:
        print(f"  {ACC}{kind:<12}{RESET}{TXT}{txt}{RESET}")
    pause()


# ═════════════════════════ ПЕРЕРЫВ: ИГРЫ И ЭКРАНЫ ═════════════════════════
def _need_tty():
    if INTERACTIVE:
        return False
    print(WARN + "  Это работает только в интерактивном терминале." + RESET)
    pause()
    return True


_GAME_T0 = [0.0]


def game_enter():
    raw_mode(True)
    cursor(False)
    clear()
    flush_input()                    # убираем залётные нажатия (например, повтор Enter)
    _GAME_T0[0] = time.time()


def any_key(timeout):
    """True, если пользователь нажал клавишу (первые 0.6 с и неизвестные коды игнорируются)."""
    k = get_key(timeout)
    if k is None or k == "":
        return False
    return time.time() - _GAME_T0[0] > 0.6


def game_exit():
    raw_mode(False)
    cursor(True)
    flush_input()


def _centered(w, text, plain_len=None):
    return " " * max(0, (w - (plain_len if plain_len is not None else len(text))) // 2) + text


DIRS = {"up": (0, -1), "w": (0, -1), "ц": (0, -1), "down": (0, 1), "s": (0, 1), "ы": (0, 1),
        "left": (-1, 0), "a": (-1, 0), "ф": (-1, 0), "right": (1, 0), "d": (1, 0), "в": (1, 0)}


def snake():
    header()
    if _need_tty():
        return
    w, h = term_size()
    cols, rows = max(10, min(34, (w - 6) // 2)), max(8, min(20, h - 8))
    body = [(cols // 2 - i, rows // 2) for i in range(3)]
    d, score, speed = (1, 0), 0, 0.16
    data = load()
    best = data["best"].get("snake", 0)

    def place():
        free = [(x, y) for x in range(cols) for y in range(rows) if (x, y) not in body]
        return random.choice(free) if free else None

    food = place()

    def frame(msg=""):
        w, _ = term_size()
        left = " " * max(0, (w - (cols * 2 + 2)) // 2)
        title = f"ЗМЕЙКА    счёт {score}    рекорд {max(best, score)}"
        lines = ["", _centered(w, gradient(title), len(title)), left + gradient("╭" + "─" * (cols * 2) + "╮")]
        idx = {p: i for i, p in enumerate(body)}
        for y in range(rows):
            cells = []
            for x in range(cols):
                if (x, y) in idx:
                    cells.append(rgb(*rpal(0.95 - 0.6 * idx[(x, y)] / max(len(body), 1))) + "██")
                elif (x, y) == food:
                    cells.append(rgb(255, 215, 110) + "██")
                else:
                    cells.append(DIM + " ·" if (x + y) % 3 == 0 else "  ")
            lines.append(left + gradient("│") + "".join(cells) + RESET + gradient("│"))
        lines.append(left + gradient("╰" + "─" * (cols * 2) + "╯"))
        lines.append(_centered(w, DIM + (msg or "стрелки / WASD — поворот    Q — выход") + RESET, len(msg or "стрелки / WASD — поворот    Q — выход")))
        return lines

    game_enter()
    try:
        while True:
            write_frame(frame())
            deadline, nd = time.time() + speed, d
            while True:
                rem = deadline - time.time()
                if rem <= 0:
                    break
                k = get_key(rem)
                if k is None:
                    break
                if k in ("q", "Q", "esc", "й", "Й"):
                    return
                m = DIRS.get(k)
                if m and (m[0] != -d[0] or m[1] != -d[1]):
                    nd = m
            d = nd
            head = (body[0][0] + d[0], body[0][1] + d[1])
            if not (0 <= head[0] < cols and 0 <= head[1] < rows) or head in body[:-1]:
                beep("bad")
                if score > best:
                    data["best"]["snake"] = score
                    save(data)
                write_frame(frame(f"Игра окончена!  Счёт: {score}" + ("   ★ НОВЫЙ РЕКОРД" if score > best else "") + "    любая клавиша — выход"))
                time.sleep(0.4)
                flush_input()
                get_key()
                return
            body.insert(0, head)
            if head == food:
                score += 1
                beep("ok")
                speed = max(0.055, speed * 0.97)
                food = place()
                if food is None:
                    break
            else:
                body.pop()
    finally:
        game_exit()


def reaction():
    header("Тест реакции: как только появится зелёное «ЖМИ!» — нажми любую клавишу")
    if _need_tty():
        return
    times = []
    raw_mode(True)
    cursor(False)
    try:
        while len(times) < 5:
            print(ERR + f"  ■ Раунд {len(times) + 1}/5 — жди…" + RESET)
            end, early = time.time() + random.uniform(1.5, 4.0), False
            flush_input()
            while time.time() < end:
                if get_key(0.01) is not None:
                    early = True
                    break
            if early:
                print(WARN + "    Слишком рано! Раунд заново." + RESET)
                time.sleep(0.8)
                continue
            print(OK + BOLD + "  ■■■  ЖМИ!  ■■■" + RESET)
            t0 = time.perf_counter()
            get_key()
            ms = (time.perf_counter() - t0) * 1000
            times.append(ms)
            print(f"    {TXT}{ms:.0f} мс{RESET}\n")
            time.sleep(0.5)
    finally:
        game_exit()
    avg = sum(times) / len(times)
    verdict = "молния ⚡" if avg < 220 else "отлично" if avg < 300 else "нормально" if avg < 400 else "потренируйся ещё"
    print(f"  {BOLD}{ACC}Среднее: {avg:.0f} мс{RESET}  {DIM}— {verdict}{RESET}")
    d = load()
    if "reaction" not in d["best"] or avg < d["best"]["reaction"]:
        d["best"]["reaction"] = round(avg)
        save(d)
        print(WARN + "  ★ Личный рекорд!" + RESET)
    pause()


def guess_number():
    header("Угадай число от 1 до 100")
    secret, tries, lo, hi = random.randint(1, 100), 0, 1, 100
    while True:
        g = ask_int(f"  {DIM}[{lo}…{hi}]{RESET} Твоя догадка: ", 1, 100)
        tries += 1
        if g < secret:
            lo = max(lo, g + 1)
            print(WARN + "     больше ▲" + RESET)
        elif g > secret:
            hi = min(hi, g - 1)
            print(WARN + "     меньше ▼" + RESET)
        else:
            beep("win")
            print(OK + f"\n  ★ Угадал за {tries} {'попытку' if tries == 1 else 'попытки' if tries < 5 else 'попыток'}!" + RESET)
            break
    d = load()
    if "guess" not in d["best"] or tries < d["best"]["guess"]:
        d["best"]["guess"] = tries
        save(d)
        print(DIM + "  Новый личный рекорд." + RESET)
    pause()


HANG_WORDS = ["школа", "учитель", "тетрадь", "портфель", "математика", "география", "биология", "физика", "химия",
              "история", "литература", "алгебра", "геометрия", "перемена", "звонок", "дневник", "каникулы",
              "компьютер", "программа", "планета", "космос", "динозавр", "кенгуру", "альпинист", "олимпиада",
              "клавиатура", "библиотека", "лаборатория", "микроскоп", "экзамен"]


def _gallows(n):
    p = ["O" if n >= 1 else " ", "|" if n >= 2 else " ", "/" if n >= 3 else " ", "\\" if n >= 4 else " ",
         "/" if n >= 5 else " ", "\\" if n >= 6 else " "]
    return ["  ┌───┐", f"  │   {p[0]}", f"  │  {p[2]}{p[1]}{p[3]}", f"  │  {p[4]} {p[5]}", "──┴──"]


def hangman():
    word = random.choice(HANG_WORDS)
    used, wrong = set(), 0
    while True:
        header("Виселица: угадай слово по буквам (можно сразу слово целиком)")
        for l in _gallows(wrong):
            print("    " + ERR + l + RESET)
        shown = " ".join(c.upper() if c in used else "_" for c in word)
        print(f"\n    {BOLD}{TXT}{shown}{RESET}")
        print(f"\n  {DIM}Использованные:{RESET} {' '.join(sorted(used)) or '—'}    {DIM}Ошибок:{RESET} {wrong}/6")
        if all(c in used for c in word):
            beep("win")
            print(OK + "\n  ★ Победа!" + RESET)
            break
        if wrong >= 6:
            beep("bad")
            print(ERR + f"\n  Проигрыш. Слово было: {word.upper()}" + RESET)
            break
        g = input("\n  Буква или слово: ").strip().lower()
        if len(g) == 1 and g.isalpha() and g not in used:
            used.add(g)
            if g not in word:
                wrong += 1
                beep("bad")
        elif len(g) > 1:
            if g == word:
                used |= set(word)
            else:
                wrong += 1
                beep("bad")
    pause()


TTT_LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


def ttt_winner(b):
    for a, c, d in TTT_LINES:
        if b[a] != " " and b[a] == b[c] == b[d]:
            return b[a]
    return "draw" if " " not in b else None


def ttt_best(b):
    def mm(bd, turn):
        w = ttt_winner(bd)
        if w == "O":
            return 1
        if w == "X":
            return -1
        if w == "draw":
            return 0
        sc = []
        for i in range(9):
            if bd[i] == " ":
                bd[i] = turn
                sc.append(mm(bd, "X" if turn == "O" else "O"))
                bd[i] = " "
        return max(sc) if turn == "O" else min(sc)

    best = None
    for i in range(9):
        if b[i] == " ":
            b[i] = "O"
            s = mm(b, "X")
            b[i] = " "
            if best is None or s > best[0]:
                best = (s, i)
    return best[1]


def tictactoe():
    header("Крестики-нолики: ты — X, бот — O")
    lvl = pick(["Лёгкий бот (случайные ходы)", "Сложный бот (непобедимый)"])
    if lvl is None:
        return
    b = [" "] * 9
    while True:
        header("Крестики-нолики — клетки 1–9")
        for r in range(3):
            row = []
            for c in range(3):
                v = b[r * 3 + c]
                row.append((ACC + BOLD + "X" if v == "X" else rgb(95, 170, 255) + BOLD + "O" if v == "O" else DIM + str(r * 3 + c + 1)) + RESET)
            print("        " + f" {DIM}│{RESET} ".join(row))
            if r < 2:
                print("        " + DIM + "──┼───┼──" + RESET)
        w = ttt_winner(b)
        if w:
            print()
            if w == "X":
                beep("win")
                print(OK + "  ★ Ты победил!" + RESET)
            elif w == "O":
                beep("bad")
                print(ERR + "  Бот победил." + RESET)
            else:
                print(WARN + "  Ничья." + RESET)
            break
        m = ask_int("\n  Твой ход (1–9): ", 1, 9) - 1
        if b[m] != " ":
            continue
        b[m] = "X"
        if not ttt_winner(b):
            free = [i for i in range(9) if b[i] == " "]
            b[ttt_best(b) if lvl == 1 else random.choice(free)] = "O"
    pause()


SENTENCES = ["Быстрая бурая лиса перепрыгивает через ленивую собаку.",
             "Тот, кто хочет, ищет способ, а кто не хочет — ищет причину.",
             "Знание — сила, но только тогда, когда ты умеешь им пользоваться.",
             "Учиться, учиться и ещё раз учиться, говорил Ленин.",
             "Каждый день — это новая возможность стать лучше, чем вчера.",
             "Ошибки — это доказательство того, что ты пытаешься."]


def typing_test():
    header("Скорость печати: перепечатай предложение как можно точнее и быстрее")
    results = []
    for n in range(3):
        s = random.choice(SENTENCES)
        input(DIM + f"  Раунд {n + 1}/3 — Enter, чтобы начать " + RESET)
        print(f"\n  {BOLD}{TXT}{s}{RESET}\n")
        t0 = time.time()
        typed = input(ACC + "  ❯ " + RESET)
        dt = max(time.time() - t0, 0.1)
        acc = difflib.SequenceMatcher(None, s, typed).ratio()
        cpm = len(typed) / dt * 60 * acc
        results.append((cpm, acc))
        print(f"  {OK}{cpm:.0f} знаков/мин{RESET}   {DIM}точность {acc * 100:.0f}%   (≈ {cpm / 5:.0f} слов/мин){RESET}\n")
    avg = sum(r[0] for r in results) / 3
    print(f"  {BOLD}{ACC}Средняя скорость: {avg:.0f} знаков/мин{RESET}")
    d = load()
    if avg > d["best"].get("typing", 0):
        d["best"]["typing"] = round(avg)
        save(d)
        print(WARN + "  ★ Личный рекорд!" + RESET)
    pause()


DICE = {1: ["       ", "   ●   ", "       "], 2: [" ●     ", "       ", "     ● "], 3: [" ●     ", "   ●   ", "     ● "],
        4: [" ●   ● ", "       ", " ●   ● "], 5: [" ●   ● ", "   ●   ", " ●   ● "], 6: [" ●   ● ", " ●   ● ", " ●   ● "]}


def dice_coin():
    header("Монета и кубики.   Введи:  монета   |   кубик   |   3d6   |   d20   |   пусто — выход")
    while True:
        try:
            s = input(ACC + "  ❯ " + RESET).strip().lower()
        except EOFError:
            return
        if not s:
            return
        if s.startswith("мон"):
            n = ask_int("    Сколько раз бросить (1–1000): ", 1, 1000)
            res = [random.choice("ОР") for _ in range(n)]
            print(OK + f"    Орёл: {res.count('О')}   Решка: {res.count('Р')}" + RESET + (DIM + "   " + " ".join(res) if n <= 30 else "") + RESET)
            continue
        m = re.fullmatch(r"(\d*)\s*(?:d|к|кубик)\s*(\d*)", s)
        if not m:
            print(ERR + "    Не понял. Например: 2d6" + RESET)
            continue
        cnt, sides = int(m.group(1) or 1), int(m.group(2) or 6)
        if not (1 <= cnt <= 20 and 2 <= sides <= 1000):
            print(ERR + "    До 20 кубиков, граней от 2 до 1000." + RESET)
            continue
        rolls = [random.randint(1, sides) for _ in range(cnt)]
        if sides == 6:
            for r in range(3):
                print("    " + "  ".join(ACC + "│" + RESET + TXT + DICE[v][r] + RESET + ACC + "│" + RESET for v in rolls))
        print(OK + f"    {rolls}   сумма = {sum(rolls)}" + RESET)


def matrix_rain():
    header()
    if _need_tty():
        return
    w, h = term_size()
    H = h - 1
    chars = "0123456789АБВГДЕЖЗИКЛМНОПРСТУФХЦЧШЩЭЮЯ"
    cols = [{"y": random.uniform(-H, 0), "sp": random.uniform(0.35, 1.0), "len": random.randint(5, max(6, H // 2))} for _ in range(w)]
    levels = [rgb(*rpal(0.15 + 0.8 * i / 7)) for i in range(8)]
    head = rgb(240, 230, 230)
    game_enter()
    try:
        while True:
            lines = []
            for y in range(H):
                parts, last = [], None
                for x in range(w - 1):
                    c = cols[x]
                    d = c["y"] - y
                    if 0 <= d < 1:
                        code = head
                    elif 1 <= d < c["len"]:
                        code = levels[7 - int(7 * d / c["len"])]
                    else:
                        parts.append(" ")
                        continue
                    if code is not last:
                        parts.append(code)
                        last = code
                    parts.append(random.choice(chars))
                lines.append("".join(parts) + RESET)
            lines.append(DIM + _centered(w, "любая клавиша — выход", 21) + RESET)
            write_frame(lines)
            for c in cols:
                c["y"] += c["sp"]
                if c["y"] - c["len"] > H:
                    c["y"], c["sp"], c["len"] = random.uniform(-10, 0), random.uniform(0.35, 1.0), random.randint(5, max(6, H // 2))
            if any_key(0.045):
                break
    finally:
        game_exit()


def fire():
    header()
    if _need_tty():
        return
    w, h = term_size()
    PW, PH = min(w, 110), min(2 * (h - 1), 64)
    padl, padt = " " * ((w - PW) // 2), max(0, (h - 1) - PH // 2)
    shades = [rpal(i / 15) for i in range(16)]
    heat = [[0.0] * PW for _ in range(PH)]
    game_enter()
    try:
        while True:
            heat[-1] = [random.uniform(0.6, 1.0) if random.random() < 0.92 else 0.0 for _ in range(PW)]
            for y in range(PH - 2, -1, -1):
                b1, b2 = heat[y + 1], heat[min(y + 2, PH - 1)]
                row = [0.0] * PW
                for x in range(PW):
                    xl, xr = (x - 1 if x else 0), (x + 1 if x < PW - 1 else x)
                    v = (b1[xl] + b1[x] + b1[xr] + b2[x]) / 4.0 - random.uniform(0.005, 0.03)
                    row[x] = v if v > 0 else 0.0
                heat[y] = row
            pix = {}
            for y in range(PH):
                row = heat[y]
                for x in range(PW):
                    v = row[x]
                    if v > 0.05:
                        pix[(x, y)] = shades[min(15, int(v * 17))]
            rows = [""] * padt + [padl + r for r in emit_rows(pix, PW, PH // 2)]
            rows.append(DIM + _centered(w, "любая клавиша — выход", 21) + RESET)
            write_frame(rows)
            if any_key(0.01):
                break
    finally:
        game_exit()


FONT = {"0": ["###", "#.#", "#.#", "#.#", "###"], "1": [".#.", "##.", ".#.", ".#.", "###"],
        "2": ["###", "..#", "###", "#..", "###"], "3": ["###", "..#", "###", "..#", "###"],
        "4": ["#.#", "#.#", "###", "..#", "..#"], "5": ["###", "#..", "###", "..#", "###"],
        "6": ["###", "#..", "###", "#.#", "###"], "7": ["###", "..#", "..#", "..#", "..#"],
        "8": ["###", "#.#", "###", "#.#", "###"], "9": ["###", "#.#", "###", "..#", "###"],
        ":": [".", "#", ".", "#", "."]}
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]


def big_clock():
    header()
    if _need_tty():
        return
    game_enter()
    try:
        while True:
            w, h = term_size()
            now = datetime.now()
            text = now.strftime("%H:%M:%S")
            unit = lambda sx: sx * sum(1 if ch == ":" else 3 for ch in text) + sx * (len(text) - 1)
            sx = next((s for s in (4, 3, 2, 1) if unit(s) <= w - 2), 1)
            sy = 2 if sx >= 3 else 1
            total_w = unit(sx)
            phase = (time.time() * 0.05) % 1.0
            rows = [""] * 5 * sy
            xpos = 0
            for ch in text:
                glyph = FONT[ch]
                for r in range(5):
                    seg = ""
                    for px in glyph[r]:
                        col = rgb(*grad_color((xpos / total_w) * 0.8 + phase))
                        seg += (col + "█" * sx) if px == "#" else " " * sx
                        xpos += sx
                    xpos -= sx * len(glyph[r])
                    for k in range(sy):
                        rows[r * sy + k] += seg + " " * sx
                xpos += sx * len(glyph[0]) + sx
            date_line = f"{DAYS[now.weekday()] if now.weekday() < 6 else 'Воскресенье'}, {now.day} {MONTHS[now.month - 1]} {now.year}"
            pad = max(0, (h - len(rows) - 4) // 2)
            lines = [""] * pad + [_centered(w, r.rstrip() + RESET, total_w) for r in rows]
            lines += ["", _centered(w, gradient(date_line), len(date_line)), "", _centered(w, DIM + "любая клавиша — выход" + RESET, 21)]
            write_frame(lines)
            if any_key(0.25):
                break
    finally:
        game_exit()


# ═════════════════════════ СИСТЕМА: НАСТРОЙКИ, ПОИСК, СПРАВКА ═════════════════════════
SETTINGS = {}


def set_setting(key, val):
    SETTINGS[key] = val
    d = load()
    d["settings"][key] = val
    save(d)


TIPS = [
    "Метод Pomodoro: 25 минут работы и 5 минут отдыха — мозг устаёт меньше.",
    "Повторяй новое в тот же день, через 3 дня и через неделю — запомнится надолго.",
    "Объясни тему вслух, как будто учишь друга: пробелы в знаниях сразу видны.",
    "Самое трудное домашнее задание делай первым, пока голова свежая.",
    "Спи 8–9 часов: во сне мозг закрепляет выученное.",
    "Пей воду во время учёбы: обезвоживание снижает концентрацию.",
    "Клавиша T меняет тему оформления, S ставит ★ на любимые инструменты.",
    "Нажми «/» — поиск по всем инструментам программы.",
    "Можно запускать сразу: python rose.py график   или   python rose.py змейка",
    "Клавиша L открывает последний использованный инструмент.",
    "В карточках Лейтнера чем лучше ты знаешь ответ, тем реже он появляется.",
    "Пиши план на завтра вечером — утром не придётся тратить силы на выбор.",
    "Решай задачи письменно: так легче найти ошибку.",
    "Каждый час делай перерыв: встань, пройдись, посмотри вдаль.",
    "Учись в одном и том же месте — мозг быстрее включается в работу.",
    "Убери телефон из поля зрения на время учёбы.",
    "Ошибки в контрольной — самый ценный материал для повторения.",
    "Трудные тексты читай вслух: так запоминается лучше.",
    "Рисуй схемы и графики — визуальная память сильнее текстовой.",
    "Награждай себя за выполненную цель: приятное закрепляет привычку.",
    "Не получается задача — отложи на 15 минут, решение часто приходит само.",
    "Маленькие ежедневные шаги побеждают редкие марафоны.",
    "В «Настройках» можно задать своё имя и дату каникул.",
    "Клавиша F включает и выключает полный экран, ? — справка.",
    "В «Привычках» серия дней мотивирует не пропускать занятия.",
]


def tip_of_day():
    return TIPS[date.today().toordinal() % len(TIPS)]


def greeting():
    hr = datetime.now().hour
    g = "Доброй ночи" if hr < 5 else "Доброе утро" if hr < 12 else "Добрый день" if hr < 18 else "Добрый вечер"
    name = SETTINGS.get("name")
    return f"{g}, {name}!" if name else f"{g}!"


def settings_tool():
    while True:
        header("Настройки")
        on = lambda k, dflt=True: "вкл" if SETTINGS.get(k, dflt) else "выкл"
        hol = SETTINGS.get("holiday")
        items = [f"Тема оформления: {THEME['name']}",
                 f"Моё имя: {SETTINGS.get('name') or '— не задано'}",
                 f"Заставка с розой при запуске: {on('intro')}",
                 f"Звуки (Windows): {on('sound')}",
                 f"Полный экран при запуске: {on('fullscreen')}",
                 f"Отсчёт до каникул: {hol['label'] + ' — ' + hol['date'] if hol else '— не задан'}",
                 f"Размер окон меню: {'компактные' if SETTINGS.get('windows', 'compact') == 'compact' else 'обычные'}",
                 "Сбросить избранное ★"]
        ch = pick(items + ["Назад"])
        if ch is None or ch == len(items):
            return
        if ch == 0:
            t = pick(THEME_NAMES, "  Тема: ")
            if t is not None:
                apply_theme(THEME_NAMES[t])
                set_setting("theme", THEME_NAMES[t])
        elif ch == 1:
            set_setting("name", input("  Как тебя зовут: ").strip())
        elif ch in (2, 3, 4):
            key = ("intro", "sound", "fullscreen")[ch - 2]
            set_setting(key, not SETTINGS.get(key, True))
        elif ch == 5:
            label = input("  Название (например: Зимние каникулы, Enter — убрать): ").strip()
            if not label:
                set_setting("holiday", None)
            else:
                dt = _parse_date(input("  Дата начала (дд.мм): "))
                if dt:
                    set_setting("holiday", {"label": label, "date": dt.isoformat()})
                else:
                    print(ERR + "  Не понял дату." + RESET)
                    time.sleep(1)
        elif ch == 6:
            set_setting("windows", "normal" if SETTINGS.get("windows", "compact") == "compact" else "compact")
        elif ch == 7:
            set_setting("fav", [])


HELP_KEYS = [("↑ ↓  Home / End", "выбор в окне"), ("← →  Tab", "переключить окно (всего три)"), ("Enter", "открыть"), ("1–99", "быстрый переход по номеру"),
             ("/", "поиск по инструментам"), ("S", "поставить / снять ★ (избранное)"), ("B", "перейти к следующему ★"),
             ("L", "открыть последний использованный инструмент"), ("T", "сменить тему оформления"),
             ("F / F11", "полный экран"), ("? / F1", "эта справка"), ("Esc / Q", "выход")]


def help_screen():
    header("Горячие клавиши и советы")
    for k, v in HELP_KEYS:
        print(f"  {ACC}{k:<18}{RESET}{TXT}{v}{RESET}")
    print(f"\n  {BOLD}{ACC}Быстрый запуск из командной строки{RESET}")
    print(f"  {TXT}python rose.py график{RESET}      {DIM}— открыть инструмент сразу{RESET}")
    print(f"  {TXT}python rose.py --list{RESET}      {DIM}— список инструментов{RESET}")
    print(f"  {TXT}python rose.py 17{RESET}          {DIM}— по номеру из меню{RESET}")
    print(f"\n  {BOLD}{ACC}Данные{RESET}  {DIM}{DATA_FILE}{RESET}")
    print(f"  {DIM}Сегодняшний совет: {tip_of_day()}{RESET}")
    pause()


ALIASES = {"calc": "Калькулятор", "graph": "График функции", "snake": "Змейка", "quiz": "Викторина",
           "pomodoro": "Таймер Pomodoro", "fire": "Огонь", "matrix": "Матрица", "clock": "Часы", "hw": "Домашние задания",
           "notes": "Заметки", "grades": "Оценки и средний балл", "morse": "Азбука Морзе", "cards": "Карточки",
           "settings": "Настройки", "help": "Справка", "pass": "Генератор паролей", "game": "Змейка", "timer": "Таймер Pomodoro"}


def find_tool(query):
    q = query.strip().lower()
    if q.isdigit() and 1 <= int(q) <= len(TOOLS):
        return int(q) - 1
    q = ALIASES.get(q, q).lower()
    for i, t in enumerate(TOOLS):
        if t[1].lower() == q:
            return i
    for i, t in enumerate(TOOLS):
        if q in t[1].lower():
            return i
    for i, t in enumerate(TOOLS):
        if q in t[3].lower():
            return i
    return None


def menu_search():
    """Поиск инструмента по слову. Возвращает индекс или None."""
    global CURRENT
    CURRENT = ("ROSE", "Поиск")
    header()
    q = input("  Что ищешь (название или слово): ").strip().lower()
    if not q:
        return None
    hits = [i for i, (sec, name, _, desc) in enumerate(TOOLS) if q in name.lower() or q in desc.lower() or q in sec.lower()][:15]
    if not hits:
        print(ERR + "\n  Ничего не нашлось." + RESET)
        pause()
        return None
    print()
    for n, i in enumerate(hits, 1):
        print(f"  {ACC}[{n:>2}]{RESET} {TXT}{TOOLS[i][1]:<28}{RESET}{DIM}{TOOLS[i][3]}{RESET}")
    ch = input("\n  Номер (Enter — первый): ").strip()
    return hits[int(ch) - 1] if ch.isdigit() and 1 <= int(ch) <= len(hits) else hits[0]


def cli_list():
    _print(gradient("ROSE — школьный помощник"))
    _print("Запуск: python rose.py <название или номер>\n")
    i = 0
    for sec, items in MENU:
        _print(f" {sec}")
        for name, _, _ in items:
            i += 1
            _print(f"   {i:>2}. {name}")


def run_cli(query):
    idx = find_tool(query)
    if idx is None:
        _print(f"Не нашёл «{query}». Список: python rose.py --list")
        return
    run_tool(idx)


# ───────────────────────── полный экран ─────────────────────────
FS = {"on": False, "wt": False, "alt": False}


def _vk(code, up=False):
    import ctypes
    ctypes.windll.user32.keybd_event(code, 0, 2 if up else 0, 0)


def _tap(*codes):
    for c in codes:
        _vk(c)
    for c in reversed(codes):
        _vk(c, True)


def go_fullscreen():
    """Автоматически разворачивает окно на весь экран."""
    if not INTERACTIVE or "--no-fullscreen" in sys.argv or FS["on"]:
        return
    try:
        if os.name == "nt":
            import ctypes
            k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
            if os.environ.get("WT_SESSION"):          # Windows Terminal → F11
                _tap(0x7A)
                FS["wt"] = True
            else:                                      # классический cmd
                hwnd = k32.GetConsoleWindow()
                if hwnd:
                    u32.ShowWindow(hwnd, 3)            # развернуть
                mode = ctypes.c_ulong(0)
                if k32.GetConsoleDisplayMode(ctypes.byref(mode)) and mode.value == 0:
                    _tap(0x12, 0x0D)                   # Alt+Enter → полный экран
            FS["on"] = True
            time.sleep(0.6)
        else:
            _print("\033[9;1t", end="", flush=True)     # xterm: развернуть
            FS["on"] = True
            time.sleep(0.2)
    except Exception:
        pass


def leave_fullscreen():
    if not FS["on"]:
        return
    try:
        if os.name == "nt":
            if FS["wt"]:
                _tap(0x7A)
            else:
                import ctypes
                mode = ctypes.c_ulong(0)
                if ctypes.windll.kernel32.GetConsoleDisplayMode(ctypes.byref(mode)) and mode.value:
                    _tap(0x12, 0x0D)
            time.sleep(0.3)
        else:
            _print("\033[9;0t", end="", flush=True)
    except Exception:
        pass
    FS["on"] = False


def toggle_fullscreen():
    if FS["on"]:
        leave_fullscreen()
    else:
        go_fullscreen()


def alt_screen(on):
    """Отдельный экранный буфер: без прокрутки и мусора, как в настоящих TUI-программах."""
    if INTERACTIVE and FS["alt"] != on:
        _print("\033[?1049h" if on else "\033[?1049l", end="", flush=True)
        FS["alt"] = on


# ───────────────────────── МЕНЮ ─────────────────────────
def replay_intro():
    """Заставка с розой — можно посмотреть в любой момент."""
    if not INTERACTIVE:
        print(WARN + "  Нужен интерактивный терминал." + RESET)
        return pause()
    raw_mode(True)
    try:
        flush_input()
        intro()
    finally:
        raw_mode(False)
        cursor(True)
        flush_input()


MENU = [
    ("МАТЕМАТИКА", [
        ("Калькулятор", calculator, "Выражения, функции math, ans, копирование ответа"),
        ("График функции", grapher, "Рисует y=f(x): двигай и масштабируй стрелками"),
        ("Квадратное уравнение", quadratic, "Дискриминант, корни, проверка по Виету"),
        ("Система уравнений 2×2", cramer, "Решение методом Крамера с проверкой"),
        ("Дроби", fractions_calc, "Калькулятор обыкновенных дробей и смешанных чисел"),
        ("Проценты", percent, "4 типа задач на проценты"),
        ("Статистика", stats, "Среднее, медиана, мода, размах, отклонение"),
        ("Числа: ПМ, НОД, НОК", numbers, "Разложение на простые множители, НОД и НОК"),
        ("Системы счисления", bases, "Двоичная, восьмеричная, десятичная, шестнадцатеричная"),
        ("Римские цифры", roman, "Перевод римских и арабских чисел"),
        ("Комбинаторика", combinatorics, "Перестановки, размещения, сочетания"),
        ("Прогрессии", progressions, "Арифметическая и геометрическая: член и сумма"),
        ("Тригонометрия", trig, "Таблица углов, sin/cos/tg/ctg, градусы и радианы"),
        ("Геометрия", geometry, "Площади, объёмы, теорема Пифагора"),
        ("Таблицы чисел", numtables, "Квадраты, кубы, простые, Фибоначчи, факториалы"),
        ("Таблица умножения", multtable, "Цветная таблица с подсветкой числа"),
    ]),
    ("ЯЗЫКИ И ШИФРЫ", [
        ("Счётчик слов", wordcount, "Символы, слова, предложения, частые слова"),
        ("Азбука Морзе", morse, "Русский и английский, в обе стороны"),
        ("Шифр Цезаря", caesar, "Шифрование, расшифровка, подбор ключа"),
        ("Транслитерация", translit, "Кириллица → латиница, как в паспорте"),
        ("Палиндромы и анаграммы", palindromes, "Проверка фраз и слов, гласные и согласные"),
        ("Генератор паролей", passwords, "Надёжные пароли, оценка стойкости, копирование"),
    ]),
    ("УЧЁБА", [
        ("Тренажёр устного счёта", replay(trainer), "Режимы, уровни, серии и рекорды"),
        ("Оценки и средний балл", grades, "Средний балл по предметам с графиками"),
        ("Какая оценка нужна", grade_needed, "Сколько пятёрок нужно, чтобы вытянуть балл"),
        ("Домашние задания", homework, "Список дел с прогрессом"),
        ("Расписание уроков", schedule, "Неделя по дням, сегодня подсвечивается"),
        ("Заметки", notes, "Быстрые записи с датой"),
        ("Контрольные и экзамены", exams, "Обратный отсчёт до контрольных и дедлайнов"),
        ("Привычки", habits, "Отмечай каждый день и держи серию"),
        ("Статистика учёбы", study_stats, "Сколько времени ты занимался (из Pomodoro)"),
        ("Карточки", flashcards, "Повторение по системе Лейтнера: слова, даты, формулы"),
    ]),
    ("ЗНАНИЯ", [
        ("Таблица Менделеева", periodic, "Поиск элемента по символу, имени, номеру"),
        ("Молярная масса", molar, "Считает M(H2SO4), Ca(OH)2 и процентный состав"),
        ("Тренажёр элементов", replay(elements_trainer), "Символы и названия элементов"),
        ("Шпаргалка формул", formulas, "Алгебра, геометрия, физика, химия"),
        ("Решатель формул физики", physics, "Найди любую величину из 11 формул"),
        ("Конвертер величин", converter, "Длина, масса, время, площадь, температура…"),
        ("Викторина", replay(quiz), "40 вопросов по 5 предметам, оценка и рекорды"),
        ("Столицы мира", replay(capitals), "42 страны, 10 вопросов за раунд"),
    ]),
    ("ПЕРЕРЫВ", [
        ("Таймер Pomodoro", pomodoro, "Роза раскрывается, пока ты работаешь"),
        ("Случайный ученик", replay(picker), "Жребий с анимацией"),
        ("Змейка", replay(snake), "Классика: стрелки или WASD, рекорды"),
        ("Виселица", replay(hangman), "Угадай школьное слово"),
        ("Крестики-нолики", replay(tictactoe), "С ботом: лёгким или непобедимым"),
        ("Угадай число", replay(guess_number), "От 1 до 100 с подсказками"),
        ("Тест реакции", replay(reaction), "5 попыток, среднее в миллисекундах"),
        ("Скорость печати", replay(typing_test), "Знаки в минуту и точность"),
        ("Монета и кубики", dice_coin, "Монета, d6 с рисунком, 3d20 и т.д."),
        ("Часы", big_clock, "Большие часы с переливающимся градиентом"),
        ("Матрица", matrix_rain, "Падающие символы в цвете темы"),
        ("Огонь", fire, "Живое пламя из пикселей"),
        ("Заставка с розой", replay_intro, "Посмотреть анимацию раскрытия розы ещё раз"),
    ]),
    ("ДАННЫЕ И НАСТРОЙКИ", [
        ("Поиск по данным", search_all, "Заметки, ДЗ, карточки, контрольные, уроки"),
        ("Экспорт в файл", export_data, "Все данные одним текстовым файлом"),
        ("Резервная копия", backup, "Сохранить и восстановить все данные"),
        ("Настройки", settings_tool, "Тема, имя, каникулы, заставка, звуки"),
        ("Справка", help_screen, "Горячие клавиши и быстрый запуск"),
    ]),
]
TOOLS = [(sec, name, fn, desc) for sec, items in MENU for name, fn, desc in items]
BOX_W = 50

# три окна меню: (заголовок окна, [разделы])
PANELS = [("ЦИФРЫ И СЛОВА", ["МАТЕМАТИКА", "ЯЗЫКИ И ШИФРЫ"]),
          ("УЧЁБА И ЗНАНИЯ", ["УЧЁБА", "ЗНАНИЯ"]),
          ("ОТДЫХ И НАСТРОЙКИ", ["ПЕРЕРЫВ", "ДАННЫЕ И НАСТРОЙКИ"])]


def _panel_tools():
    start, idx = {}, 0
    for sec, items in MENU:
        start[sec] = list(range(idx, idx + len(items)))
        idx += len(items)
    return [[i for sec in secs for i in start[sec]] for _, secs in PANELS]


PT = _panel_tools()


def panel_of(sel):
    return next(p for p, lst in enumerate(PT) if sel in lst)


def move_in_panel(sel, step):
    lst = PT[panel_of(sel)]
    return lst[(lst.index(sel) + step) % len(lst)]


def switch_panel(sel, step):
    p = panel_of(sel)
    q = (p + step) % len(PT)
    pos = PT[p].index(sel) / max(len(PT[p]) - 1, 1)
    return PT[q][round(pos * (len(PT[q]) - 1))]


def run_tool(idx):
    global CURRENT
    sec, name, fn, _ = TOOLS[idx]
    CURRENT = (sec.capitalize(), name)
    set_setting("recent", ([name] + [n for n in SETTINGS.get("recent", []) if n != name])[:5])
    cursor(True)
    try:
        fn()
    except (KeyboardInterrupt, EOFError):
        pass
    except Exception:
        raw_mode(False)
        cursor(True)
        _print("\n" + ERR + "  Ошибка в инструменте — покажи это разработчику:" + RESET)
        _print(traceback.format_exc())
        try:
            _input("  Enter — назад ")
        except EOFError:
            pass
    cursor(False)


def dashboard(w=100):
    """Строка-сводка: приветствие, ДЗ, средний балл, ближайшая контрольная, каникулы."""
    try:
        data = load()
        left = sum(1 for h in data["homework"] if not h["done"])
        marks = [m for v in data["grades"].values() for m in v]
        parts = [("", greeting()), ("ДЗ", f"{left} осталось" if left else "всё сделано ✔"),
                 ("Ср. балл", f"{sum(marks) / len(marks):.2f}" if marks else "—")]
        today = date.today()
        up = sorted((date.fromisoformat(e["date"]), e) for e in data["exams"] if date.fromisoformat(e["date"]) >= today)
        if up:
            d, e = up[0]
            n = (d - today).days
            parts.append((e["subject"], "сегодня!" if n == 0 else f"через {n} {_days_word(n)}"))
        hol = SETTINGS.get("holiday")
        if hol:
            n = (date.fromisoformat(hol["date"]) - today).days
            if n >= 0:
                parts.append((hol["label"], "уже сегодня!" if n == 0 else f"через {n} {_days_word(n)}"))
        fmt_p = lambda k, v: f"{k}: {v}" if k else v
        while True:
            plain = "   •   ".join(fmt_p(k, v) for k, v in parts)
            if len(plain) <= w - 4 or len(parts) <= 2:
                break
            parts.pop()
        colored = f"{DIM}   •   {RESET}".join((f"{DIM}{k}:{RESET} " if k else "") + f"{TXT}{v}{RESET}" for k, v in parts)
        return plain, colored
    except Exception:
        return "", ""


# размеры окон меню: (ширина крайних, ширина среднего, макс. число строк)
WINDOW_SIZES = {"compact": (30, 38, 18), "normal": (34, 48, 99)}


def _render_panels(sel, state, w, h, head, center):
    """Три окна рядом: у каждого своя рамка, прокрутка и заголовок."""
    gap = 2
    total = w - 2 - 2 * gap
    side_c, center_c, rows_cap = WINDOW_SIZES.get(SETTINGS.get("windows", "compact"), WINDOW_SIZES["compact"])
    center_w = max(30, min(center_c, int(total * 0.38)))   # среднее окно — самое большое
    side_w = max(26, min(side_c, (total - center_w) // 2))  # крайние окна — компактнее
    widths = [side_w, center_w, side_w]
    avail = max(4, min(rows_cap, h - len(head) - 2 - 3 - 1))
    active = panel_of(sel)
    tops = state.setdefault("tops", [0, 0, 0])
    sec_items, base, idx = dict(MENU), {}, 0
    for sec, items in MENU:
        base[sec] = idx
        idx += len(items)
    fav = SETTINGS.get("fav", [])
    panels = []
    for p, (title, secs) in enumerate(PANELS):
        ow = widths[p]
        iw = ow - 2
        rows = []
        for sec in secs:
            rows.append(("h", sec, None))
            for j, (name, _, _) in enumerate(sec_items[sec]):
                rows.append(("i", base[sec] + j, name))
        top = tops[p]
        if p == active:
            sel_row = next(i for i, r in enumerate(rows) if r[0] == "i" and r[1] == sel)
            if sel_row < top:
                top = sel_row
            if sel_row >= top + avail:
                top = sel_row - avail + 1
            if top == sel_row and sel_row > 0 and rows[sel_row - 1][0] == "h":
                top -= 1
        top = max(0, min(top, max(0, len(rows) - avail)))
        tops[p] = top
        view = rows[top:top + avail]
        n = avail + 2
        act = p == active
        edge_c = lambda y: (vcol(y, n) if act else DIM)
        label = f" {title} "
        fill = "─" * max(0, ow - 4 - len(label))
        if top > 0:
            fill = fill[:-3] + " ▲ " if len(fill) >= 3 else fill
        lines = [edge_c(0) + "╭─" + (ACC + BOLD if act else DIM) + label + RESET + edge_c(0) + fill + "╮" + RESET]
        for y in range(avail):
            edge = edge_c(y + 1) + "│" + RESET
            if y >= len(view):
                lines.append(edge + " " * iw + edge)
                continue
            kind, a, b = view[y]
            if kind == "h":
                txt = f" ◆ {a} "
                content = ACC + BOLD + txt + RESET + DIM + "─" * max(0, iw - len(txt)) + RESET
            else:
                lab = ("★ " if TOOLS[a][1] in fav else "") + b
                if len(lab) > iw - 7:
                    lab = lab[:iw - 8] + "…"
                if a == sel:
                    plain = f" ❯ {a + 1:>2}  {lab}"
                    content = (bgc(*SEL) + ACC + BOLD + " ❯ " + TXT + f"{a + 1:>2}  {lab}"
                               + " " * (iw - len(plain)) + RESET)
                else:
                    plain = f"   {a + 1:>2}  {lab}"
                    content = DIM + f"   {a + 1:>2}  " + RESET + TXT + lab + " " * (iw - len(plain)) + RESET
            lines.append(edge + content + edge)
        more = top + avail < len(rows)
        bot = "─" * (ow - 2)
        if more:
            bot = bot[:-3] + " ▼ "
        lines.append(edge_c(n - 1) + "╰" + bot + "╯" + RESET)
        panels.append(lines)
    left = " " * max(0, (w - (sum(widths) + 2 * gap)) // 2)
    box = [left + (" " * gap).join(panels[p][r] for p in range(3)) for r in range(avail + 2)]
    desc = TOOLS[sel][3]
    keys = "↑↓ выбор   ←→ окно   Enter открыть   / поиск   S ★   L последний   T тема   ? справка"
    foot = [center(len(desc), DIM + desc + RESET), "", center(len(keys), DIM + keys + RESET)]
    lines = head + box + [""] + foot
    pad = max(0, (h - len(lines) - 1) // 2)
    write_frame([""] * pad + lines)


def render_menu(sel, state):
    w, h = term_size()
    center = lambda n, s: " " * max(0, (w - n) // 2) + s

    # шапка
    head = []
    if h >= 40:
        for y, l in enumerate(LOGO_LINES):
            head.append(center(LOGO_W, gradient(l.ljust(LOGO_W), y, len(LOGO_LINES))))
    else:
        t = "R   O   S   E"
        head.append(center(len(t), BOLD + gradient(t)))
    now = datetime.now()
    sub = f"S C H O O L   T O O L   v2    {DAYS_SHORT[now.weekday()]} {now:%d.%m  %H:%M}"
    head.append(center(len(sub), gradient(sub)))
    if state.get("dash") is None or time.time() - state.get("dash_t", 0) > 20:
        state["dash"], state["dash_t"] = dashboard(w), time.time()
    plain, colored = state["dash"]
    head.append(center(len(plain), colored))
    if h >= 34:
        tip = ("✦ " + tip_of_day())[: max(10, w - 6)]
        head.append(center(len(tip), DIM + tip + RESET))
    head.append("")

    if w >= 90:
        return _render_panels(sel, state, w, h, head, center)

    # строки меню
    rows, ti = [], 0
    for sec, items in MENU:
        rows.append(("h", sec, None))
        for name, _, _ in items:
            rows.append(("i", ti, name))
            ti += 1

    foot_n = 3
    avail = max(4, h - len(head) - 2 - foot_n - 1)
    sel_row = next(i for i, r in enumerate(rows) if r[0] == "i" and r[1] == sel)
    top = state["top"]
    if sel_row < top:
        top = sel_row
    if sel_row >= top + avail:
        top = sel_row - avail + 1
    if top == sel_row and sel_row > 0 and rows[sel_row - 1][0] == "h":
        top -= 1
    top = max(0, min(top, max(0, len(rows) - avail)))
    state["top"] = top
    view = rows[top:top + avail]
    n = len(view) + 2

    def border(kind, y):
        l, r = ("╭", "╮") if kind == "top" else ("╰", "╯")
        more = (top > 0) if kind == "top" else (top + avail < len(rows))
        mid = ("▲" if kind == "top" else "▼") if more else "─"
        mark = f" {mid} " if more else "───"
        body = ("─" * ((BOX_W - 3) // 2)) + mark + ("─" * (BOX_W - 3 - (BOX_W - 3) // 2))
        return center(BOX_W + 2, vcol(y, n) + l + body + r + RESET)

    box = [border("top", 0)]
    for y, (kind, a, b) in enumerate(view, 1):
        if kind == "i" and TOOLS[a][1] in SETTINGS.get("fav", []):
            b = "★ " + b
        edge = vcol(y, n) + "│" + RESET
        if kind == "h":
            txt = f" ◆ {a} "
            content = ACC + BOLD + txt + RESET + DIM + "─" * (BOX_W - len(txt)) + RESET
        elif a == sel:
            plain = f" ❯ {a + 1:>2}  {b}"
            content = (bgc(*SEL) + ACC + BOLD + " ❯ " + TXT + f"{a + 1:>2}  {b}"
                       + " " * (BOX_W - len(plain)) + RESET)
        else:
            plain = f"   {a + 1:>2}  {b}"
            content = DIM + f"   {a + 1:>2}  " + RESET + TXT + b + " " * (BOX_W - len(plain)) + RESET
        box.append(center(BOX_W + 2, edge + content + edge))
    box.append(border("bot", n - 1))

    desc = TOOLS[sel][3]
    foot = [center(len(desc), DIM + desc + RESET), "",
            center(70, DIM + "↑↓ выбор  Enter открыть  / поиск  S ★  L последний  T тема  ? справка" + RESET)]

    lines = head + box + [""] + foot
    pad = max(0, (h - len(lines) - 1) // 2)
    write_frame([""] * pad + lines)


def key_pressed():
    try:
        if os.name == "nt":
            import msvcrt
            return msvcrt.kbhit()
        import select
        return bool(select.select([sys.stdin], [], [], 0)[0])
    except Exception:
        return False


def sm(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


ROSE_PAL = [(38, 0, 8), (92, 0, 14), (160, 8, 26), (222, 28, 42), (255, 92, 98)]


def rpal(v):
    v = max(0.0, min(1.0, v)) * (len(ROSE_PAL) - 1)
    i = min(int(v), len(ROSE_PAL) - 2)
    f = v - i
    a, b = ROSE_PAL[i], ROSE_PAL[i + 1]
    return (int(a[0] + (b[0] - a[0]) * f), int(a[1] + (b[1] - a[1]) * f),
            int(a[2] + (b[2] - a[2]) * f))


SEL = (78, 0, 12)        # фон выбранного пункта меню
GLOW = (170, 6, 22)      # свечение розы
EMBER = (190, 30, 22)    # угольки


def _cyc(a, b, c, d):
    return [a, b, c, d, c, b, a]


THEMES = {
    "Роза": dict(grad=_cyc((95, 0, 12), (150, 0, 20), (215, 22, 38), (250, 50, 58)),
                 pal=[(38, 0, 8), (92, 0, 14), (160, 8, 26), (222, 28, 42), (255, 92, 98)],
                 acc=(225, 35, 50), dim=(140, 108, 108), sel=(78, 0, 12), glow=(170, 6, 22), ember=(190, 30, 22)),
    "Сапфир": dict(grad=_cyc((10, 25, 95), (20, 60, 160), (40, 110, 230), (90, 170, 255)),
                   pal=[(5, 10, 40), (10, 30, 95), (25, 70, 170), (60, 130, 235), (150, 200, 255)],
                   acc=(70, 140, 245), dim=(105, 115, 140), sel=(8, 22, 78), glow=(20, 60, 170), ember=(40, 90, 200)),
    "Изумруд": dict(grad=_cyc((0, 70, 30), (0, 120, 50), (20, 175, 80), (70, 225, 125)),
                    pal=[(2, 30, 12), (5, 75, 32), (15, 130, 60), (45, 190, 100), (150, 240, 175)],
                    acc=(60, 200, 110), dim=(110, 140, 120), sel=(0, 60, 25), glow=(10, 120, 50), ember=(30, 160, 70)),
    "Золото": dict(grad=_cyc((110, 60, 0), (170, 100, 0), (230, 160, 20), (255, 210, 80)),
                   pal=[(45, 25, 0), (105, 60, 0), (170, 110, 8), (235, 175, 35), (255, 230, 140)],
                   acc=(240, 180, 40), dim=(150, 130, 100), sel=(80, 45, 0), glow=(170, 110, 10), ember=(210, 150, 30)),
    "Фиалка": dict(grad=_cyc((60, 0, 95), (105, 20, 160), (155, 50, 215), (205, 100, 250)),
                   pal=[(25, 0, 40), (65, 0, 100), (110, 25, 165), (160, 60, 220), (220, 150, 255)],
                   acc=(180, 90, 240), dim=(130, 110, 145), sel=(50, 0, 80), glow=(110, 25, 170), ember=(140, 50, 200)),
    "Закат": dict(grad=_cyc((120, 20, 60), (200, 50, 50), (250, 110, 40), (255, 190, 80)),
                  pal=[(45, 5, 30), (110, 15, 55), (190, 45, 50), (245, 115, 45), (255, 215, 120)],
                  acc=(250, 110, 60), dim=(150, 115, 110), sel=(90, 20, 40), glow=(200, 70, 40), ember=(230, 110, 40)),
    "Лёд": dict(grad=_cyc((10, 70, 110), (20, 120, 170), (60, 190, 225), (170, 235, 255)),
                pal=[(5, 25, 45), (10, 65, 105), (25, 125, 175), (80, 200, 230), (200, 245, 255)],
                acc=(90, 200, 235), dim=(115, 135, 150), sel=(6, 45, 75), glow=(30, 130, 180), ember=(70, 170, 210)),
    "Мята": dict(grad=_cyc((0, 90, 80), (10, 150, 125), (60, 205, 170), (160, 245, 220)),
                 pal=[(2, 35, 30), (5, 85, 72), (20, 150, 120), (75, 210, 175), (190, 250, 230)],
                 acc=(80, 215, 180), dim=(115, 145, 138), sel=(0, 65, 55), glow=(15, 150, 120), ember=(50, 190, 150)),
}
THEME_NAMES = list(THEMES)
THEME = {"name": "Роза"}


def apply_theme(name):
    global GRAD, ROSE_PAL, ACC, DIM, SEL, GLOW, EMBER
    if name not in THEMES:
        name = "Роза"
    t = THEMES[name]
    GRAD, ROSE_PAL = t["grad"], t["pal"]
    ACC, DIM = rgb(*t["acc"]), rgb(*t["dim"])
    SEL, GLOW, EMBER = t["sel"], t["glow"], t["ember"]
    THEME["name"] = name


def cycle_theme():
    nxt = THEME_NAMES[(THEME_NAMES.index(THEME["name"]) + 1) % len(THEME_NAMES)]
    try:
        apply_theme(nxt)
    except Exception:
        apply_theme("Роза")
        nxt = "Роза"
    SETTINGS["theme"] = nxt
    try:
        d = load()
        d["settings"]["theme"] = nxt
        save(d)
    except Exception:
        pass                       # не удалось записать файл — тема всё равно применена


ERROR_LOG = os.path.join(os.path.expanduser("~"), ".rose_error.log")


def report_error():
    """Пишет ошибку в файл и показывает на экране, вместо тихого вылета."""
    text = traceback.format_exc()
    try:
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now():%d.%m.%Y %H:%M:%S}]\n{text}")
    except Exception:
        pass
    return text


def scene_state(W, H):
    rnd = random.Random(7)
    PW, PH = W, H * 2
    return {
        "embers": [(rnd.random() * PW, rnd.random() * PH, 2 + rnd.random() * 6, rnd.random() * 6.28)
                   for _ in range(max(24, PW // 3))],
        "petals": [(3.3 + i * 0.2 + rnd.random() * 0.2, rnd.random() * 6.28, 9 + rnd.random() * 9,
                    (rnd.random() - 0.5) * 8, rnd.random() * 6.28) for i in range(16)],
        "sparks": [(3.5 + rnd.random() * 1.9, rnd.random() * 6.28, 1.05 + rnd.random() * 0.6)
                   for _ in range(12)],
        "dew": [(rnd.random() * 6.28, 0.25 + rnd.random() * 0.6) for _ in range(6)],
    }


def rose_scene(t, W, H, st, et=None, fade_on=True):
    """Полноэкранная сцена: пиксели 1×1 через полублоки (▀), вдвое выше разрешение.
    Возвращает (словарь пикселей, fade, сколько букв ROSE показать)."""
    PW, PH = W, H * 2
    pix = {}

    def put(x, y, c):
        if 0 <= x < PW and 0 <= y < PH:
            pix[(x, y)] = c

    cx, cy = PW // 2, int(PH * 0.36)
    Rmax = min(PW * 0.30, PH * 0.30, 40.0)
    yb = int(PH * 0.86)
    g = sm(0.0, 1.0, t)               # рост стебля
    bud = sm(0.9, 1.4, t)             # появление бутона
    b = sm(1.5, 3.6, t)               # раскрытие
    et = t if et is None else et
    fade = (1 - sm(5.0, 5.6, t)) if fade_on else 1.0
    glow_i = 0.12 * bud + 0.6 * b

    # — искры-угольки на всём экране —
    for (x0, y0, sp, ph) in st["embers"]:
        y = (y0 - sp * et) % PH
        x = x0 + 3 * math.sin(et * 0.9 + ph)
        tw = 0.45 + 0.55 * math.sin(et * 3 + ph * 3) ** 2
        put(int(x), int(y), (int(EMBER[0] * tw), int(EMBER[1] * tw), int(EMBER[2] * tw)))

    # — стебель —
    top_y = yb - g * (yb - cy)
    amp = Rmax * 0.10

    def stem_x(y):
        return cx + amp * math.sin((y - cy) / max(yb - cy, 1) * math.pi * 1.3)

    for y in range(int(top_y), yb + 1):
        u = (y - cy) / max(yb - cy, 1)
        xo = int(round(stem_x(y)))
        w = 1 + int(u * 1.6)
        for dx in range(-w, w + 1):
            sh = 0.5 + 0.5 * (1 - abs(dx) / (w + 0.6)) + (0.18 if dx == -1 else 0)
            put(xo + dx, y, (int(26 * sh + 8), int(118 * sh + 10), int(52 * sh + 8)))

    # — листья —
    def leaf(base_u, side):
        y_b = cy + base_u * (yb - cy)
        if top_y > y_b:
            return
        ls = sm(0, 1, (y_b - top_y) / (0.2 * (yb - cy)))
        x_b = stem_x(y_b)
        L, Wd = Rmax * 1.0 * ls, Rmax * 0.26 * ls
        if L < 2:
            return
        ang = math.radians(34)
        dx_, dy_ = side * math.cos(ang), -math.sin(ang)
        for y in range(int(y_b - L), int(y_b + 3)):
            for x in range(int(x_b - L - 2), int(x_b + L + 3)):
                qx, qy = x - x_b, y - y_b
                u = (qx * dx_ + qy * dy_) / L
                v = (-qx * dy_ + qy * dx_) / Wd
                if 0 <= u <= 1 and abs(v) <= math.sin(math.pi * u) ** 0.75:
                    sh = 0.55 + 0.25 * (1 - abs(v)) + 0.30 * math.exp(-(v * 7) ** 2)
                    sh += 0.05 * math.sin(u * 26 + abs(v) * 5) - 0.10 * u * 0 + 0.08 * (-(qx * 0.5 + qy * 0.5) / (L + 1))
                    sh = max(0.2, min(1.1, sh))
                    put(x, y, (int(24 * sh + 6), int(120 * sh + 8), int(50 * sh + 6)))

    leaf(0.55, -1)
    leaf(0.74, 1)

    # — голова розы —
    if bud > 0.01 and g >= 1:
        N = 10
        KS = [5, 5, 5, 4, 4, 4, 3, 3, 3, 3]
        shimmer = max(0.0, t - 3.6) * 0.5
        layers = []
        for i in range(N):
            o = sm(0.0, 1.0, b * 1.25 - 0.045 * i)
            Ri = Rmax * (1 - 0.088 * i) * (0.16 + 0.84 * o) * bud
            layers.append((Ri, (0.085 + 0.012 * i) * o, i * 2.399 + (1 - o) * 1.1 + shimmer + 0.6 * b))
        R0 = layers[0][0] * 1.15
        glowR = max(R0 * 1.7, 4)
        x0, x1 = int(cx - glowR), int(cx + glowR) + 1
        y0, y1 = int(cy - glowR), int(cy + glowR) + 1
        sweep = None
        if 4.0 < t < 5.3:
            sweep = -Rmax * 1.3 + (t - 4.0) / 1.3 * Rmax * 2.8
        for y in range(max(0, y0), min(PH, y1)):
            dy = y - cy
            for x in range(max(0, x0), min(PW, x1)):
                dx = x - cx
                r = math.hypot(dx, dy)
                if r > glowR:
                    continue
                kgl = (1 - r / glowR) ** 2 * glow_i
                gcol = (int(GLOW[0] * kgl), int(GLOW[1] * kgl), int(GLOW[2] * kgl)) if kgl > 0.025 else None
                if r > R0:
                    if gcol and (x, y) not in pix:
                        put(x, y, gcol)
                    continue
                th = math.atan2(dy, dx)
                hit = -1
                for i in range(N - 1, -1, -1):
                    Ri, amp_, phi = layers[i]
                    if r > Ri * (1 + amp_):
                        continue
                    e = Ri * (1 - amp_ * math.cos(KS[i] * (th - phi)))
                    if r <= e:
                        hit, ee = i, e
                        break
                if hit < 0:
                    if gcol and (x, y) not in pix:
                        put(x, y, gcol)
                    continue
                Ri, amp_, phi = layers[hit]
                sdist = r / max(ee, 1e-6)
                K = KS[hit]
                q = ((th - phi) * K / (2 * math.pi)) % 1.0
                seam = abs(q - 0.5) * 2
                if hit == N - 1:                                   # сердцевина
                    v = 0.2 + 0.3 * ((sdist * 2.5 + th / (2 * math.pi)) % 1.0)
                else:
                    v = 0.10 + 0.30 * sm(0.30, 1.0, sdist) - 0.20 * seam ** 3 + 0.08 * (1 - hit / (N - 1))
                    if sdist > 0.90:
                        v += 0.32 * (1 - seam) * sm(0.90, 1.0, sdist)
                    v += 0.02 * math.sin(q * 25 + sdist * 6)
                v += 0.14 * ((-dx - dy) / (r + 1e-6)) * sm(0, 1, sdist)
                if sweep is not None:
                    v += 0.4 * math.exp(-((dx + dy * 0.6 - sweep) / (0.18 * Rmax)) ** 2)
                col = rpal(v)
                if hit == 0 and gcol is not None and ee - r < 1.0:   # сглаживание силуэта
                    a_ = max(0.0, ee - r)
                    col = tuple(int(col[k] * a_ + gcol[k] * (1 - a_)) for k in range(3))
                put(x, y, col)

        # капли росы
        if b > 0.85:
            da = sm(0.85, 1.0, b)
            for (ang, fr) in st["dew"]:
                px_, py_ = int(cx + math.cos(ang) * fr * Rmax * 0.9), int(cy + math.sin(ang) * fr * Rmax * 0.9)
                tw = 0.6 + 0.4 * math.sin(et * 4 + ang * 5)
                put(px_, py_, (int(255 * da * tw), int(225 * da * tw), int(232 * da * tw)))
                put(px_ + 1, py_ + 1, (int(150 * da), int(30 * da), int(45 * da)))

        # падающие лепестки
        for (t_sp, ang, vy, vx, ph) in st["petals"]:
            tau = et - t_sp
            if tau < 0 or b < 0.98:
                continue
            x = cx + math.cos(ang) * Rmax * 0.9 + vx * tau + 4 * math.sin(tau * 3 + ph)
            y = cy + math.sin(ang) * Rmax * 0.7 + vy * tau + 3 * tau * tau
            c = rpal(0.55 + 0.3 * math.sin(tau * 5 + ph))
            xi, yi = int(x), int(y)
            put(xi, yi, c)
            put(xi + 1, yi, c)
            put(xi + (1 if int(tau * 6) % 2 else 0), yi + 1, rpal(0.4))

        # искры-звёздочки
        for (t_sp, ang, rk) in st["sparks"]:
            tau = et - t_sp
            if 0 <= tau < 0.4 and b > 0.9:
                lv = math.sin(math.pi * tau / 0.4)
                px_, py_ = int(cx + math.cos(ang) * rk * Rmax), int(cy + math.sin(ang) * rk * Rmax)
                put(px_, py_, (255, int(235 * lv), int(235 * lv)))
                for d in (1, 2):
                    c = (int(255 * lv / d), int(140 * lv / d), int(150 * lv / d))
                    for ox, oy in ((d, 0), (-d, 0), (0, d), (0, -d)):
                        put(px_ + ox, py_ + oy, c)

    letters = int(sm(0.55, 1.0, b) * 4 + 0.001) if b > 0 else 0
    return pix, fade, letters


def emit_rows(pix, W, H, fade=1.0):
    """Превращает пиксели в строки терминала: ▀ (верхний пиксель = цвет текста, нижний = фон)."""
    def sc(c):
        return c if fade >= 0.999 else (int(c[0] * fade), int(c[1] * fade), int(c[2] * fade))

    rows = []
    get = pix.get
    for r in range(H):
        parts = []
        cfg = cbg = None            # текущие цвета (шлём коды только при изменении)
        dirty = False
        ya, yb_ = 2 * r, 2 * r + 1
        for x in range(W):
            a, b = get((x, ya)), get((x, yb_))
            if a is None and b is None:
                if cbg is not None:
                    parts.append("\033[49m")
                    cbg = None
                parts.append(" ")
                continue
            if a is not None and b is not None:
                fg, bgx, ch = sc(a), sc(b), "▀"
            elif a is not None:
                fg, bgx, ch = sc(a), None, "▀"
            else:
                fg, bgx, ch = sc(b), None, "▄"
            if fg != cfg:
                parts.append(f"\033[38;2;{fg[0]};{fg[1]};{fg[2]}m")
                cfg = fg
            if bgx != cbg:
                parts.append(f"\033[48;2;{bgx[0]};{bgx[1]};{bgx[2]}m" if bgx else "\033[49m")
                cbg = bgx
            parts.append(ch)
            dirty = True
        if dirty:
            parts.append(RESET)
        rows.append("".join(parts))
    return rows


def intro():
    """Заставка: рост стебля → бутон → роза раскрывается (лепестки, роса, искры) → логотип."""
    if not INTERACTIVE:
        return
    cursor(False)
    flush_input()
    w, h = term_size()
    if w >= 44 and h >= 20:
        H = h - 1
        st = scene_state(w, H)
        T = 5.7
        t0 = time.time()
        while True:
            t = time.time() - t0
            if t > T:
                break
            fr0 = time.time()
            pix, fade, n = rose_scene(t, w, H, st)
            rows = emit_rows(pix, w, H, fade)
            if n:
                title = "   ".join("ROSE"[i] if i < n else " " for i in range(4))
                pad = " " * ((w - len(title)) // 2)
                rows[H - 3] = pad + BOLD + gradient(title, 0, 1, t * 0.15)
            hint = "нажми любую клавишу, чтобы пропустить"
            rows[H - 1] = " " * ((w - len(hint)) // 2) + DIM + hint + RESET
            write_frame(rows)
            if t > 0.8 and key_pressed():
                flush_input()
                return
            time.sleep(max(0.0, 0.033 - (time.time() - fr0)))
    logo_intro()


def logo_intro():
    """Логотип «проявляется» волной с раскалённым передним краем, затем полоса загрузки."""
    if not INTERACTIVE:
        return
    cursor(False)
    w, h = term_size()
    center = lambda n, s: " " * max(0, (w - n) // 2) + s
    total = len(LOGO_LINES) + 4
    pad = max(0, (h - total) // 2)
    steps = 28
    msgs = ["Инициализация…", "Загрузка модулей…", "Всё готово"]
    hot = rgb(255, 205, 205)
    for f in range(steps + 1):
        frac = f / steps
        k = int(sm(0.0, 0.7, frac) * (LOGO_W + 6))
        lines = [""] * pad
        for y, l in enumerate(LOGO_LINES):
            l = l.ljust(LOGO_W)
            a = max(0, k - 5)
            lines.append(center(LOGO_W, gradient(l[:a], y, len(LOGO_LINES), frac * 0.5)
                                + hot + l[a:k] + RESET))
        m = msgs[min(2, int(frac * 3))]
        lines += ["", center(40, bar(frac, 40)), center(len(m), DIM + m + RESET)]
        write_frame(lines)
        if f > 6 and key_pressed():
            break
        time.sleep(0.03)
    time.sleep(0.15)


def goodbye():
    w, h = term_size()
    clear()
    msg = "До встречи!  ROSE ждёт тебя снова."
    _print("\n" * max(0, h // 2 - 1) + " " * max(0, (w - len(msg)) // 2) + gradient(msg) + "\n" * 2)


def main_menu_text():
    """Запасной вариант без стрелок (если вывод не интерактивный)."""
    while True:
        _print(gradient("ROSE · SCHOOL TOOL"))
        i = 0
        for sec, items in MENU:
            _print(f"\n {sec}")
            for name, _, _ in items:
                i += 1
                _print(f"  {i:>2}. {name}")
        _print("   0. Выход")
        try:
            ch = _input("ROSE> ").strip()
        except EOFError:
            return
        if ch == "0":
            return
        if ch.isdigit() and 1 <= int(ch) <= len(TOOLS):
            run_tool(int(ch) - 1)


def main_menu():
    started = time.time()
    sel, buf = 0, ""
    state = {"top": 0, "dash": None, "dash_t": 0, "prev": [], "minute": None, "size": None}
    n = len(TOOLS)
    raw_mode(True)
    dirty = True

    def open_tool(i):
        raw_mode(False)
        run_tool(i)
        raw_mode(True)
        flush_input()
        state["dash"] = None
        clear()

    try:
        while True:
            w, h = term_size()
            if dirty:
                try:
                    render_menu(sel, state)
                except Exception:
                    raw_mode(False)
                    cursor(True)
                    clear()
                    _print(ERR + "  Ошибка при отрисовке меню:" + RESET)
                    _print(report_error())
                    _print(f"  Ошибка записана в {ERROR_LOG}")
                    _print(DIM + "  Нажми Enter — вернуться к стандартной теме Роза." + RESET)
                    try:
                        _input()
                    except EOFError:
                        pass
                    apply_theme("Роза")
                    raw_mode(True)
                    cursor(False)
                    clear()
                    state["dash"] = None
                    continue
                state["prev"], state["size"], state["minute"] = [], (w, h), datetime.now().minute
                dirty = False
            k = get_key(0.5)
            if k is None:                                   # раз в полсекунды проверяем часы и размер окна
                if (w, h) != state["size"] or datetime.now().minute != state["minute"]:
                    state["dash"] = None
                    dirty = True
                continue
            dirty = True
            multi = w >= 90
            if k == "up":
                sel, buf = (move_in_panel(sel, -1) if multi else (sel - 1) % n), ""
            elif k == "down":
                sel, buf = (move_in_panel(sel, 1) if multi else (sel + 1) % n), ""
            elif k in ("left", "right", "\t") and multi:
                sel, buf = switch_panel(sel, -1 if k == "left" else 1), ""
            elif k in ("home", "pgup"):
                sel, buf = (PT[panel_of(sel)][0] if multi else 0), ""
            elif k in ("end", "pgdn"):
                sel, buf = (PT[panel_of(sel)][-1] if multi else n - 1), ""
            elif k == "enter":
                if time.time() - started < 0.7:         # защита от случайного Enter при запуске
                    continue
                open_tool(sel)
            elif k in ("f11", "f", "F", "а", "А"):
                toggle_fullscreen()
                time.sleep(0.3)
                flush_input()
                clear()
            elif k in ("t", "T", "е", "Е"):
                cycle_theme()
                state["dash"] = None
                clear()
            elif k == "/":
                raw_mode(False)
                cursor(True)
                found = menu_search()
                raw_mode(True)
                cursor(False)
                clear()
                if found is not None:
                    sel = found
                    open_tool(found)
            elif k in ("s", "S", "ы", "Ы"):
                fav = list(SETTINGS.get("fav", []))
                name = TOOLS[sel][1]
                fav.remove(name) if name in fav else fav.append(name)
                set_setting("fav", fav)
            elif k in ("b", "B", "и", "И"):
                fav = SETTINGS.get("fav", [])
                idxs = [i for i, t in enumerate(TOOLS) if t[1] in fav]
                if idxs:
                    sel = next((i for i in idxs if i > sel), idxs[0])
            elif k in ("l", "L", "д", "Д"):
                rec = SETTINGS.get("recent", [])
                i = find_tool(rec[0]) if rec else None
                if i is not None:
                    sel = i
                    open_tool(i)
            elif k in ("?", "f1", "h", "H", "р", "Р"):
                raw_mode(False)
                cursor(True)
                global CURRENT
                CURRENT = ("ROSE", "Справка")
                help_screen()
                raw_mode(True)
                cursor(False)
                clear()
            elif k in ("esc", "q", "Q", "й", "Й"):
                return
            elif k.isdigit():
                buf = (buf + k)[-2:]
                if buf.isdigit() and 1 <= int(buf) <= n:
                    sel = int(buf) - 1
                elif 1 <= int(k) <= n:
                    sel, buf = int(k) - 1, k
    finally:
        raw_mode(False)


def main():
    SETTINGS.update(load()["settings"])
    apply_theme(SETTINGS.get("theme", "Роза"))
    if any(a in sys.argv for a in ("--list", "--help", "-h")):
        return cli_list()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args:
        return run_cli(" ".join(args))
    if not INTERACTIVE:
        return main_menu_text()
    try:
        if SETTINGS.get("fullscreen", True):
            go_fullscreen()
            time.sleep(0.3)
        flush_input()
        alt_screen(True)
        if SETTINGS.get("intro", True):
            intro()
        time.sleep(0.2)
        flush_input()
        clear()
        cursor(False)
        main_menu()
    except KeyboardInterrupt:
        pass
    finally:
        cursor(True)
        alt_screen(False)
        leave_fullscreen()
    goodbye()


if __name__ == "__main__":
    main()