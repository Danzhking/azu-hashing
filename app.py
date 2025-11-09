# -*- coding: utf-8 -*-
from flask import Flask, render_template, request, redirect, url_for
from dataclasses import dataclass, asdict
from typing import List, Tuple, Dict, Any
import math

app = Flask(__name__)


# -------------------------
# Модель записи в "памяти"
# -------------------------
@dataclass
class Record:
    key: str  # исходное ключевое слово (строка)
    value: Any  # произвольное значение (можно хранить число или текст)
    id: int  # уникальный id


# Простая "ассoциативная память" — список записей
memory: List[Record] = []
next_id = 1


# -------------------------
# 1) перевод строки -> числовое значение (v)
#    используем базовую функцию: суммируем символы в выбранной системе
# -------------------------
def string_to_number_ascii(s: str, base: int = 256) -> int:
    """Перевод строки в число: считаем по основанию base (по байтам ASCII/UTF-8)."""
    # для простоты используем ord(ch) for ch in s, и собираем в систему base
    v = 0
    for ch in s:
        v = v * base + (ord(ch) % base)
    return v


# -------------------------
# 2) Методы хеширования
# -------------------------
def hash_division(v: int, table_size: int) -> int:
    """Метод деления: h(v) = (v mod A) + B, здесь просто v mod table_size."""
    if table_size <= 0:
        raise ValueError("table_size must be > 0")
    return v % table_size


def hash_extract_bits(v: int, out_bits: int, positions: List[int] = None) -> int:
    """
    Метод извлечения битов: выбираем `out_bits` битов из числа v.
    positions: список индексов битов (0 = LSB). Если None — возьмем центральные/низшие.
    """
    if positions:
        out = 0
        for i, pos in enumerate(positions):
            bit = (v >> pos) & 1
            out |= bit << i
        return out
    else:
        # возьмём младшие out_bits битов
        mask = (1 << out_bits) - 1
        return v & mask


def hash_square(v: int, out_bits: int) -> int:
    """
    Метод квадрата: берем v^2 и извлекаем средние биты.
    Для простоты: считаем v2 = v*v, затем берем биты с позиции mid - out_bits//2
    """
    v2 = v * v
    total_bits = v2.bit_length() or 1
    # положение середины
    start = max(0, (total_bits - out_bits) // 2)
    return (v2 >> start) & ((1 << out_bits) - 1)


# -------------------------
# 3) Базовые операции
#   Для моделирования операций используем числовой образ ключа v (или хеш-адрес)
# -------------------------
def op_search_equal(records: List[Record], key_v: int, method_func) -> List[Record]:
    """Поиск по совпадению: сравниваем числовой образ (v) или хеш-адрес."""
    # В этой модели method_func возвращает хеш-адрес (можно выбрать метод)
    res = []
    for r in records:
        rv = string_to_number_ascii(r.key)
        if method_func(rv) == method_func(key_v):
            res.append(r)
    return res


def op_find_max(records: List[Record], v_getter) -> List[Record]:
    """Поиск максимума по числовому признаку v_getter(record)."""
    if not records:
        return []
    max_val = max(v_getter(r) for r in records)
    return [r for r in records if v_getter(r) == max_val]


def op_find_min(records: List[Record], v_getter) -> List[Record]:
    if not records:
        return []
    min_val = min(v_getter(r) for r in records)
    return [r for r in records if v_getter(r) == min_val]


def op_all_greater(records: List[Record], threshold_v: int, v_getter) -> List[Record]:
    return [r for r in records if v_getter(r) > threshold_v]


def op_all_less(records: List[Record], threshold_v: int, v_getter) -> List[Record]:
    return [r for r in records if v_getter(r) < threshold_v]


def op_interval(
    records: List[Record], low_v: int, high_v: int, v_getter
) -> List[Record]:
    return [r for r in records if low_v <= v_getter(r) <= high_v]


def op_nearest_greater(records: List[Record], target_v: int, v_getter) -> List[Record]:
    greater = [r for r in records if v_getter(r) > target_v]
    if not greater:
        return []
    min_diff = min(v_getter(r) - target_v for r in greater)
    return [r for r in greater if v_getter(r) - target_v == min_diff]


def op_nearest_less(records: List[Record], target_v: int, v_getter) -> List[Record]:
    less = [r for r in records if v_getter(r) < target_v]
    if not less:
        return []
    min_diff = min(target_v - v_getter(r) for r in less)
    return [r for r in less if target_v - v_getter(r) == min_diff]


def op_nearest_abs(records: List[Record], target_v: int, v_getter) -> List[Record]:
    if not records:
        return []
    mind = min(abs(v_getter(r) - target_v) for r in records)
    return [r for r in records if abs(v_getter(r) - target_v) == mind]


# -------------------------
# Вспомогательная оболочка: выбранный метод и параметры
# -------------------------
def get_method_function(form):
    """
    Возвращает функций и v_getter в зависимости от выбранного метода и параметров,
    чтобы использовать в операциях.
    """
    method = form.get("method", "division")
    table_size = int(form.get("table_size", 101))  # для метода деления
    out_bits = int(form.get("out_bits", 16))  # для извлечения/квадрата
    positions = None
    # positions можно прочитать как comma-separated
    pos_text = form.get("positions", "").strip()
    if pos_text:
        try:
            positions = [int(x.strip()) for x in pos_text.split(",") if x.strip() != ""]
        except:
            positions = None

    if method == "division":
        # method_func: принимает v (числовой образ ключа) и возвращает хеш-адрес
        method_func = lambda v: hash_division(v, table_size)
        v_getter = lambda r: method_func(string_to_number_ascii(r.key))
    elif method == "extract":
        method_func = lambda v: hash_extract_bits(v, out_bits, positions)
        v_getter = lambda r: method_func(string_to_number_ascii(r.key))
    elif method == "square":
        method_func = lambda v: hash_square(v, out_bits)
        v_getter = lambda r: method_func(string_to_number_ascii(r.key))
    else:
        # default
        method_func = lambda v: hash_division(v, table_size)
        v_getter = lambda r: method_func(string_to_number_ascii(r.key))

    return method, method_func, v_getter


# -------------------------
# Роуты Flask
# -------------------------
@app.route("/", methods=["GET", "POST"])
def index():
    global next_id
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            key = request.form.get("key", "").strip()
            value = request.form.get("value", "").strip()
            if key:
                memory.append(Record(key=key, value=value, id=next_id))
                next_id += 1
            return redirect(url_for("index"))
        elif action == "clear":
            memory.clear()
            return redirect(url_for("index"))

    # GET
    return render_template("index.html", memory=memory)


@app.route("/run", methods=["POST"])
def run():
    # собираем параметры
    method, method_func, v_getter = get_method_function(request.form)

    op = request.form.get("operation")
    key = request.form.get("query_key", "").strip()
    low = request.form.get("low", "").strip()
    high = request.form.get("high", "").strip()
    table_size = int(request.form.get("table_size", 101))
    out_bits = int(request.form.get("out_bits", 16))

    # для операций нужен числовой образ (v) либо хеш-адрес
    query_v = string_to_number_ascii(key) if key else None

    results: List[Record] = []
    op_desc = ""

    # соответствие операций -> реализация
    if op == "search_equal":
        op_desc = "Поиск по совпадению"
        # используем хеш-адрес функции method_func: сравнение по хешу
        if query_v is None:
            results = []
        else:
            results = [
                r
                for r in memory
                if method_func(string_to_number_ascii(r.key)) == method_func(query_v)
            ]
    elif op == "find_max":
        op_desc = "Поиск максимума"
        results = op_find_max(memory, v_getter)
    elif op == "find_min":
        op_desc = "Поиск минимума"
        results = op_find_min(memory, v_getter)
    elif op == "all_greater":
        op_desc = "Поиск всех больших"
        if query_v is None:
            results = []
        else:
            results = op_all_greater(memory, method_func(query_v), v_getter)
    elif op == "all_less":
        op_desc = "Поиск всех меньших"
        if query_v is None:
            results = []
        else:
            results = op_all_less(memory, method_func(query_v), v_getter)
    elif op == "interval":
        op_desc = "Поиск по интервалу"
        if low == "" or high == "":
            results = []
        else:
            low_v = int(low)
            high_v = int(high)
            results = op_interval(memory, low_v, high_v, v_getter)
    elif op == "nearest_greater":
        op_desc = "Поиск ближайшего большего"
        if query_v is None:
            results = []
        else:
            results = op_nearest_greater(memory, method_func(query_v), v_getter)
    elif op == "nearest_less":
        op_desc = "Поиск ближайшего меньшего"
        if query_v is None:
            results = []
        else:
            results = op_nearest_less(memory, method_func(query_v), v_getter)
    elif op == "nearest_abs":
        op_desc = "Поиск ближайшего по абсолютной величине"
        if query_v is None:
            results = []
        else:
            results = op_nearest_abs(memory, method_func(query_v), v_getter)
    else:
        op_desc = "Неизвестная операция"
        results = []

    # для удобства: покажем пару диагностических чисел (числовой образ и хеш)
    diag = []
    if key:
        v = string_to_number_ascii(key)
        diag = [("numeric_v", v), ("hash", method_func(v))]

    return render_template(
        "results.html",
        memory=memory,
        results=results,
        op_desc=op_desc,
        method=method,
        diag=diag,
        params={"table_size": table_size, "out_bits": out_bits},
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
