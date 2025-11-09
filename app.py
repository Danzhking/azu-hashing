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

    def key_func(r):
        return string_to_number_ascii(r.key)

    # Пример — просто отображаем рассчитанные хеши
    results = []
    for r in records:
        num = string_to_number_ascii(r.key)
        if method == "division":
            hash_val = hash_division(num, int(table_size))
        elif method == "extract":
            pos_list = [int(p) for p in positions.split(",")] if positions else None
            hash_val = hash_extract_bits(num, int(out_bits), pos_list)
        elif method == "square":
            hash_val = hash_square(num, int(out_bits))
        else:
            hash_val = None

        results.append(
            {"key": r.key, "value": r.value, "numeric": num, "hash": hash_val}
        )

    return render_template("results.html", method=method, results=results)


# === Создание базы при первом запуске ===
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
