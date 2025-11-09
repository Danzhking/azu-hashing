from flask import Flask

app = Flask(__name__)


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


from dataclasses import dataclass
from typing import List


@dataclass
class Record:
    key: str
    value: str


def op_find_max(records: List[Record], key_func):
    if not records:
        return []
    max_val = max(key_func(r) for r in records)
    return [r for r in records if key_func(r) == max_val]


def op_find_min(records: List[Record], key_func):
    if not records:
        return []
    min_val = min(key_func(r) for r in records)
    return [r for r in records if key_func(r) == min_val]
