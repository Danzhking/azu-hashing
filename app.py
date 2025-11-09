from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from dataclasses import dataclass

# === Инициализация Flask и базы ===
app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)


# === Модель данных ===
class Record(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), nullable=False)
    value = db.Column(db.String(200))

    def __repr__(self):
        return f"<Record {self.key}={self.value}>"


# === Функции преобразования и хеширования ===
def string_to_number_ascii(s: str, base: int = 256) -> int:
    v = 0
    for ch in s:
        v = v * base + (ord(ch) % base)
    return v


def hash_division(v: int, table_size: int) -> int:
    return v % table_size


def hash_extract_bits(v: int, out_bits: int, positions=None) -> int:
    if positions:
        out = 0
        for i, pos in enumerate(positions):
            bit = (v >> pos) & 1
            out |= bit << i
        return out
    else:
        mask = (1 << out_bits) - 1
        return v & mask


def hash_square(v: int, out_bits: int) -> int:
    v2 = v * v
    total_bits = v2.bit_length()
    start = max(0, (total_bits - out_bits) // 2)
    return (v2 >> start) & ((1 << out_bits) - 1)


# === Словарь названий операций ===
OPERATION_NAMES = {
    "search_equal": "Поиск по совпадению",
    "find_max": "Поиск максимума",
    "find_min": "Поиск минимума",
    "all_greater": "Поиск всех больших",
    "all_less": "Поиск всех меньших",
    "interval": "Поиск по интервалу",
    "nearest_greater": "Поиск ближайшего большего",
    "nearest_less": "Поиск ближайшего меньшего",
    "nearest_abs": "Поиск ближайшего по абсолютной величине",
}


# === Операции над данными ===
def op_find_max(records, key_func):
    if not records:
        return []
    max_val = max(key_func(r) for r in records)
    return [r for r in records if key_func(r) == max_val]


def op_find_min(records, key_func):
    if not records:
        return []
    min_val = min(key_func(r) for r in records)
    return [r for r in records if key_func(r) == min_val]


# === Роуты ===
@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            key = request.form.get("key")
            value = request.form.get("value")
            new_record = Record(key=key, value=value)
            db.session.add(new_record)
            db.session.commit()
        elif action == "clear":
            Record.query.delete()
            db.session.commit()
        return redirect(url_for("index"))

    memory = Record.query.all()
    return render_template("index.html", memory=memory)


def get_hash_function(method, table_size=None, out_bits=None, positions=None):
    """Возвращает функцию для вычисления хеша"""

    def calc_hash(num):
        if method == "division":
            return hash_division(num, int(table_size))
        elif method == "extract":
            pos_list = [int(p) for p in positions.split(",")] if positions else None
            return hash_extract_bits(num, int(out_bits), pos_list)
        elif method == "square":
            return hash_square(num, int(out_bits))
        return None

    return calc_hash


@app.route("/hash", methods=["POST"])
def hash_table():
    """Роут для отображения таблицы хешей"""
    method = request.form.get("method")
    out_bits = request.form.get("out_bits")
    positions = request.form.get("positions")
    table_size = request.form.get("table_size")

    records = Record.query.all()
    calc_hash = get_hash_function(method, table_size, out_bits, positions)

    # --- Основная таблица для отображения ---
    table = []
    for r in records:
        num = string_to_number_ascii(r.key)
        table.append(
            {"key": r.key, "value": r.value, "numeric": num, "hash": calc_hash(num)}
        )

    return render_template(
        "hash_table.html",
        method=method,
        table=table,
    )


@app.route("/run", methods=["POST"])
def run():
    method = request.form.get("method")
    operation = request.form.get("operation")
    query_key = request.form.get("query_key") or ""
    low = request.form.get("low")
    high = request.form.get("high")
    out_bits = request.form.get("out_bits")
    positions = request.form.get("positions")
    table_size = request.form.get("table_size")

    records = Record.query.all()

    # Преобразование строки в число (универсально)
    def key_func(r):
        return string_to_number_ascii(r.key)

    # --- Выбор хеш-функции ---
    calc_hash = get_hash_function(method, table_size, out_bits, positions)

    # --- Логика выполнения операции ---
    result_records = []

    if operation == "search_equal":
        result_records = [r for r in records if r.key == query_key]

    elif operation == "find_max":
        if records:
            max_num = max(key_func(r) for r in records)
            result_records = [r for r in records if key_func(r) == max_num]

    elif operation == "find_min":
        if records:
            min_num = min(key_func(r) for r in records)
            result_records = [r for r in records if key_func(r) == min_num]

    elif operation == "all_greater":
        q_val = string_to_number_ascii(query_key)
        result_records = [r for r in records if key_func(r) > q_val]

    elif operation == "all_less":
        q_val = string_to_number_ascii(query_key)
        result_records = [r for r in records if key_func(r) < q_val]

    elif operation == "interval":
        if low and high:
            low_v = string_to_number_ascii(low)
            high_v = string_to_number_ascii(high)
            result_records = [r for r in records if low_v <= key_func(r) <= high_v]

    elif operation == "nearest_greater":
        q_val = string_to_number_ascii(query_key)
        greater = [r for r in records if key_func(r) > q_val]
        if greater:
            result_records = [min(greater, key=lambda r: key_func(r) - q_val)]

    elif operation == "nearest_less":
        q_val = string_to_number_ascii(query_key)
        lesser = [r for r in records if key_func(r) < q_val]
        if lesser:
            result_records = [max(lesser, key=lambda r: q_val - key_func(r))]

    elif operation == "nearest_abs":
        q_val = string_to_number_ascii(query_key)
        result_records = (
            [min(records, key=lambda r: abs(key_func(r) - q_val))] if records else []
        )

    # --- Готовим данные для шаблона ---
    results = []
    for r in result_records:
        num = string_to_number_ascii(r.key)
        results.append(
            {"key": r.key, "value": r.value, "numeric": num, "hash": calc_hash(num)}
        )

    operation_name = OPERATION_NAMES.get(operation, operation)

    return render_template(
        "results.html",
        method=method,
        operation=operation,
        operation_name=operation_name,
        results=results,
    )


# === Создание базы при первом запуске ===
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
