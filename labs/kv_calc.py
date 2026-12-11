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
    n_experts: int = 0       # MoE：路由专家数（稠密模型填 0）
    top_k: int = 0           # MoE：每 token 选几个路由专家
    routed_b: float = 0.0    # MoE：全部路由专家的参数量（十亿）；其余参数每步都要读


def experts_touched(m: Model, tokens: int) -> float:
    """一个 decode step 里 tokens 个 token 一起算时，期望被触达的路由专家数。
    假设路由近似均匀独立：E·(1−(1−k/E)^T)。T=1 时等于 k，T 很大时趋近 E。"""
    if not m.n_experts:
        return 0.0
    return m.n_experts * (1 - (1 - m.top_k / m.n_experts) ** tokens)


def weight_bytes_per_step(m: Model, tokens: int, w_bytes: float) -> float:
    """decode 每步要从 HBM 读的权重字节数（整个模型，所有卡合计）。
    稠密模型：全部参数；MoE：非路由参数 + 被触达的路由专家。
    注意：不能简单用“激活参数”，那只在 batch=1 时成立，batch 一大几乎所有专家都会被读到。"""
    if not m.n_experts:
        return m.params_b * 1e9 * w_bytes
    touched = experts_touched(m, tokens)
    non_routed = m.params_b - m.routed_b
    return (non_routed + m.routed_b * touched / m.n_experts) * 1e9 * w_bytes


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
    # decode 每步需读：权重（batch 共享；MoE 按被触达的专家算）+ 每个请求的 KV
    w_step = weight_bytes_per_step(m, batch, w_bytes)
    bytes_per_step = w_step + kv_tok * ctx * batch
    step_s = bytes_per_step / (bw_tbs * 1e12 * n_gpu)
    print(f"== {m.name} | ctx={ctx} batch={batch} W={w_bytes}B KV={kv_bytes}B GPUs={n_gpu}")
    print(f"  KV/token      : {kv_tok/1024:.1f} KB")
    print(f"  权重          : {w_gb:.1f} GB")
    print(f"  KV 总量       : {kv_gb:.1f} GB")
    print(f"  合计 / 可用   : {total:.1f} GB / {hbm_gb*n_gpu:.0f} GB -> {'OK' if total < 0.9*hbm_gb*n_gpu else '放不下'}")
    if m.n_experts:
        t = experts_touched(m, batch)
        print(f"  触达专家      : {t:.1f}/{m.n_experts}（{100*t/m.n_experts:.0f}%），每步读权重 {w_step/1e9:.0f} GB"
              f"（若误用激活参数只有 {m.active_b*w_bytes:.0f} GB）")
    print(f"  带宽下界 TPOT : {step_s*1e3:.1f} ms/step, 吞吐上限 ≈ {batch/step_s:.0f} tok/s")


if __name__ == "__main__":
    llama8b = Model("Llama-3-8B", 8.0, 8.0, 32, 8, 128)
    llama70b = Model("Llama-3-70B", 70.6, 70.6, 80, 8, 128)
    # DeepSeek-V3：58 个 MoE 层 × 256 路由专家 × 3 个矩阵 × 7168 × 2048 ≈ 654B 路由参数
    dsv3 = Model("DeepSeek-V3 (MLA, MoE)", 671, 37, 61, 0, 0, mla_dim=576,
                 n_experts=256, top_k=8, routed_b=58 * 256 * 3 * 7168 * 2048 / 1e9)
    report(llama8b, 4096, 32, 2, 2, hbm_gb=80, bw_tbs=3.35)
    report(llama70b, 8192, 16, 1, 1, hbm_gb=80, bw_tbs=3.35, n_gpu=4)   # FP8 权重 + FP8 KV，TP4
    report(dsv3, 32768, 64, 1, 2, hbm_gb=141, bw_tbs=4.8, n_gpu=8)     # H200 x8, FP8 权重
    print("\nDeepSeek-V3 每步触达的路由专家数随 batch 的变化：")
    for t in (1, 8, 16, 64, 256, 512):
        print(f"  batch {t:>3}: {experts_touched(dsv3, t):6.1f} / 256")
