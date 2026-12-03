#!/usr/bin/env python3
"""Split GGUF weights into GPU (dense/attn) and CPU (MoE experts) parts, read-only."""
import struct, collections

P = "/home/konstantin/Hermes_Workspace/AI_Woodworking_Studio/models/qwen3.6-35b-a3b/Qwen3.6-35B-A3B-Q4_K_M.gguf"

BPW = {0: 4.0, 1: 2.0, 2: 18 / 32, 3: 20 / 32, 6: 22 / 32, 7: 24 / 32, 8: 34 / 32, 9: 36 / 32,
       10: 84 / 256, 11: 110 / 256, 12: 144 / 256, 13: 176 / 256, 14: 210 / 256, 15: 292 / 256,
       16: 66 / 256, 17: 74 / 256, 18: 98 / 256, 19: 50 / 256, 20: 18 / 32, 21: 110 / 256,
       22: 82 / 256, 23: 36 / 32, 24: 1.0, 25: 2.0, 26: 4.0, 27: 8.0, 28: 8.0, 29: 56 / 256, 30: 2.0}

f = open(P, "rb")
f.read(4); ver = struct.unpack("<I", f.read(4))[0]
n_tensors = struct.unpack("<Q", f.read(8))[0]
n_kv = struct.unpack("<Q", f.read(8))[0]

T = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}


def rd_str():
    n = struct.unpack("<Q", f.read(8))[0]
    return f.read(n).decode("utf-8", errors="replace")


def rd_val(t):
    if t == 8:
        return rd_str()
    if t == 9:
        at = struct.unpack("<I", f.read(4))[0]
        n = struct.unpack("<Q", f.read(8))[0]
        return [rd_val(at) for _ in range(n)]
    fmt = T[t]
    return struct.unpack("<" + fmt, f.read(struct.calcsize("<" + fmt)))[0]


meta = {}
for _ in range(n_kv):
    k = rd_str(); t = struct.unpack("<I", f.read(4))[0]; meta[k] = rd_val(t)

groups = collections.Counter()
tcount = collections.Counter()
for _ in range(n_tensors):
    name = rd_str()
    nd = struct.unpack("<I", f.read(4))[0]
    dims = struct.unpack("<%dQ" % nd, f.read(8 * nd))
    tt = struct.unpack("<I", f.read(4))[0]
    off = struct.unpack("<Q", f.read(8))[0]
    nelem = 1
    for d in dims:
        nelem *= d
    nbytes = nelem * BPW.get(tt, 1.0)
    if "ffn_exps" in name or "expert" in name:
        grp = "CPU: MoE-эксперты"
    elif "token_embd" in name or "output.weight" in name:
        grp = "GPU: эмбеддинги/lm_head"
    elif "attn" in name or "attention" in name:
        grp = "GPU: внимание"
    else:
        grp = "GPU: прочее (dense/норма)"
    groups[grp] += nbytes
    tcount[grp] += 1

total = sum(groups.values())
print("Тензоров:", n_tensors, " файл:", 20542732576 / 2**30, "ГиБ")
groups["GPU: expert-cache"] = 0
gpu = sum(v for k, v in groups.items() if k.startswith("GPU"))
cpu = sum(v for k, v in groups.items() if k.startswith("CPU"))
for k, v in groups.most_common():
    if v:
        print(f"  {k:28s} {v/2**30:7.2f} ГиБ  ({100*v/total:5.1f}%)  тензоров {tcount[k]}")
print(f"\n  ИТОГО GPU-часть: {gpu/2**30:.2f} ГиБ")
print(f"  ИТОГО CPU-часть: {cpu/2**30:.2f} ГиБ")

# KV cache estimate
L = meta.get("qwen35moe.block_count", 40)
Hkv = meta.get("qwen35moe.attention.head_count_kv", 2)
kd = meta.get("qwen35moe.attention.key_length", 256)
vd = meta.get("qwen35moe.attention.value_length", 256)
for ctx in (8192, 65536):
    vals = L * Hkv * (kd + vd) * ctx
    print(f"  KV q8_0 @ ctx {ctx}: ~{vals*34/32/2**30:.2f} ГиБ (если все {L} слоёв полного внимания)")
