#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Чтение GGUF-заголовка без внешних библиотек: версия, архитектура, метаданные,
количество тензоров и суммарный объём весов.

Использование: gguf_info.py <file.gguf> [--json]
"""
import json
import struct
import sys

T_U8, T_I8, T_U16, T_I16, T_U32, T_I32, T_F32, T_BOOL, T_STR, T_ARR, T_U64, T_I64, T_F64 = range(13)

FMT = {
    T_U8: ("<B", 1), T_I8: ("<b", 1), T_U16: ("<H", 2), T_I16: ("<h", 2),
    T_U32: ("<I", 4), T_I32: ("<i", 4), T_F32: ("<f", 4), T_BOOL: ("<?", 1),
    T_U64: ("<Q", 8), T_I64: ("<q", 8), T_F64: ("<d", 8),
}


def read_str(f):
    (n,) = struct.unpack("<Q", f.read(8))
    return f.read(n).decode("utf-8", "replace")


def read_val(f, t):
    if t == T_STR:
        return read_str(f)
    if t == T_ARR:
        (at,) = struct.unpack("<I", f.read(4))
        (cnt,) = struct.unpack("<Q", f.read(8))
        vals = []
        if at == T_STR and cnt > 8:
            for _ in range(cnt):
                read_str(f)
            return f"<{cnt} строк>"
        for _ in range(cnt):
            vals.append(read_val(f, at))
        return vals[:8] + (["..."] if len(vals) > 8 else [])
    fmt, size = FMT[t]
    (v,) = struct.unpack(fmt, f.read(size))
    return v


def main():
    path = sys.argv[1]
    as_json = "--json" in sys.argv
    with open(path, "rb") as f:
        magic = f.read(4)
        if magic != b"GGUF":
            print(f"ERROR: не GGUF (magic={magic!r})")
            return 2
        (ver,) = struct.unpack("<I", f.read(4))
        (n_tensors,) = struct.unpack("<Q", f.read(8))
        (n_kv,) = struct.unpack("<Q", f.read(8))

        meta = {}
        for _ in range(n_kv):
            k = read_str(f)
            (t,) = struct.unpack("<I", f.read(4))
            meta[k] = read_val(f, t)

        tensors = []
        for _ in range(n_tensors):
            name = read_str(f)
            (n_dims,) = struct.unpack("<I", f.read(4))
            dims = list(struct.unpack("<" + "Q" * n_dims, f.read(8 * n_dims)))
            (ttype,) = struct.unpack("<I", f.read(4))
            (off,) = struct.unpack("<Q", f.read(8))
            tensors.append({"name": name, "dims": dims, "type": ttype, "offset": off})

    arch = meta.get("general.architecture", "?")
    keys = {
        "архитектура": arch,
        "имя": meta.get("general.name"),
        "квантизация (file_type)": meta.get("general.file_type"),
        "слоёв (block_count)": meta.get(f"{arch}.block_count"),
        "контекст (context_length)": meta.get(f"{arch}.context_length"),
        "эмбеддинг": meta.get(f"{arch}.embedding_length"),
        "голов / KV-голов": (
            meta.get(f"{arch}.attention.head_count"),
            meta.get(f"{arch}.attention.head_count_kv"),
        ),
        "экспертов (expert_count)": meta.get(f"{arch}.expert_count"),
        "активных экспертов": meta.get(f"{arch}.expert_used_count"),
        "размер эксперта": meta.get(f"{arch}.expert_feed_forward_length"),
        "FFN": meta.get(f"{arch}.feed_forward_length"),
        "словарь": meta.get(f"{arch}.vocab_size") or len(meta.get("tokenizer.ggml.tokens", []) or []),
        "chat template": "есть" if "tokenizer.chat_template" in meta else "нет",
        "vision-ключи": [k for k in meta if k.startswith("clip.")][:6],
    }
    total_bytes = sum(
        __import__("math").prod(t["dims"]) * 1 for t in tensors
    )
    if as_json:
        print(json.dumps({"meta": {k: v for k, v in keys.items()}, "tensors": len(tensors),
                          "kv_count": n_kv, "version": ver}, ensure_ascii=False, indent=2, default=str))
    else:
        print(f"файл: {path}")
        print(f"GGUF версия: {ver}, KV-записей: {n_kv}, тензоров: {n_tensors}")
        for k, v in keys.items():
            print(f"  {k}: {v}")
        moe = [t for t in tensors if "expert" in t["name"].lower()]
        print(f"  тензоров с 'expert' в имени: {len(moe)}")
        if moe:
            print(f"  пример: {moe[0]['name']} dims={moe[0]['dims']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
