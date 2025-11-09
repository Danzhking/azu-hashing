from flask import Flask

app = Flask(__name__)


def string_to_number_ascii(s: str, base: int = 256) -> int:
    v = 0
    for ch in s:
        v = v * base + (ord(ch) % base)
    return v


def hash_division(v: int, table_size: int) -> int:
    return v % table_size
