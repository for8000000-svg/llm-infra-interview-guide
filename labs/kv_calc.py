"""Lab 2：KV Cache / 显存 / decode 理论上限计算器（面试时要能心算，这里用来对答案）。
用法：python kv_calc.py
"""
from dataclasses import dataclass


@dataclass
class Model:
    name: str
    params_b: float          # 参数量（十亿），MoE 填总参数
    active_b: float          # 每 token 激活参数（十亿），稠密模型同 params_b
    layers: int
    kv_heads: int
    head_dim: int
    mla_dim: int = 0         # MLA：每层缓存的 latent + rope 维度（如 DeepSeek-V3 为 512+64）


def kv_bytes_per_token(m: Model, kv_bytes: float) -> float:
    if m.mla_dim:
        return m.layers * m.mla_dim * kv_bytes
    return 2 * m.layers * m.kv_heads * m.head_dim * kv_bytes


def report(m: Model, ctx: int, batch: int, w_bytes: float, kv_bytes: float,
           hbm_gb: float, bw_tbs: float, n_gpu: int = 1):
    w_gb = m.params_b * w_bytes
    kv_tok = kv_bytes_per_token(m, kv_bytes)
    kv_gb = kv_tok * ctx * batch / 1e9
    total = w_gb + kv_gb
    # decode 每步需读：激活参数的权重（batch 共享）+ 每个请求的 KV
    bytes_per_step = m.active_b * 1e9 * w_bytes + kv_tok * ctx * batch
    step_s = bytes_per_step / (bw_tbs * 1e12 * n_gpu)
    print(f"== {m.name} | ctx={ctx} batch={batch} W={w_bytes}B KV={kv_bytes}B GPUs={n_gpu}")
    print(f"  KV/token      : {kv_tok/1024:.1f} KB")
    print(f"  权重          : {w_gb:.1f} GB")
    print(f"  KV 总量       : {kv_gb:.1f} GB")
    print(f"  合计 / 可用   : {total:.1f} GB / {hbm_gb*n_gpu:.0f} GB -> {'OK' if total < 0.9*hbm_gb*n_gpu else '放不下'}")
    print(f"  带宽下界 TPOT : {step_s*1e3:.1f} ms/step, 吞吐上限 ≈ {batch/step_s:.0f} tok/s")


if __name__ == "__main__":
    llama8b = Model("Llama-3-8B", 8.0, 8.0, 32, 8, 128)
    llama70b = Model("Llama-3-70B", 70.6, 70.6, 80, 8, 128)
    dsv3 = Model("DeepSeek-V3 (MLA)", 671, 37, 61, 0, 0, mla_dim=576)
    report(llama8b, 4096, 32, 2, 2, hbm_gb=80, bw_tbs=3.35)
    report(llama70b, 8192, 16, 1, 1, hbm_gb=80, bw_tbs=3.35, n_gpu=4)   # FP8 权重 + FP8 KV，TP4
    report(dsv3, 32768, 64, 1, 2, hbm_gb=141, bw_tbs=4.8, n_gpu=8)     # H200 x8, FP8 权重
