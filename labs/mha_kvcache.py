"""Lab 4：手写支持 GQA 和 KV Cache 的 Multi-Head Attention（PyTorch）。
对应真题：Google MLE“实现 MHA 类”、DeepSeek 笔试“手写完整 MHA”、月之暗面“估算 MHA 计算量”。
自测：增量 decode（逐 token + KV Cache）的结果必须与一次性 forward 一致，并与 SDPA 对齐。
用法：python mha_kvcache.py   （需要 torch，CPU 即可）
"""
import math
import torch
import torch.nn as nn
import torch.nn.functional as F


class Attention(nn.Module):
    def __init__(self, hidden: int, n_heads: int, n_kv_heads: int | None = None):
        super().__init__()
        self.nh = n_heads
        self.nkv = n_kv_heads or n_heads
        assert n_heads % self.nkv == 0
        self.d = hidden // n_heads
        self.q_proj = nn.Linear(hidden, self.nh * self.d, bias=False)
        self.kv_proj = nn.Linear(hidden, 2 * self.nkv * self.d, bias=False)
        self.o_proj = nn.Linear(self.nh * self.d, hidden, bias=False)

    def forward(self, x, cache=None):
        """x: [b, s, hidden]；cache: (k, v) 形状 [b, nkv, T_past, d] 或 None。返回 (out, new_cache)。"""
        b, s, _ = x.shape
        q = self.q_proj(x).view(b, s, self.nh, self.d).transpose(1, 2)            # [b, nh, s, d]
        k, v = self.kv_proj(x).view(b, s, 2, self.nkv, self.d).unbind(dim=2)
        k, v = k.transpose(1, 2), v.transpose(1, 2)                                  # [b, nkv, s, d]
        if cache is not None:
            k = torch.cat([cache[0], k], dim=2)
            v = torch.cat([cache[1], v], dim=2)
        new_cache = (k, v)
        T = k.shape[2]
        rep = self.nh // self.nkv
        k = k.repeat_interleave(rep, dim=1)                                          # GQA：广播 KV 头
        v = v.repeat_interleave(rep, dim=1)
        scores = (q @ k.transpose(-1, -2)) / math.sqrt(self.d)                       # [b, nh, s, T]
        # 第 i 个新 token 的绝对位置是 T - s + i，只能看到 <= 该位置的 key
        mask = torch.ones(s, T, dtype=torch.bool, device=x.device).triu(diagonal=T - s + 1)
        scores = scores.masked_fill(mask, float("-inf"))
        attn = torch.softmax(scores.float(), dim=-1).to(q.dtype)
        out = (attn @ v).transpose(1, 2).reshape(b, s, self.nh * self.d)
        return self.o_proj(out), new_cache


def mha_flops(b, s, h):
    """一层注意力的 FLOPs（乘加记 2）：QKV+O 投影 8bsh^2，QK^T 与 PV 共 4bs^2h。"""
    return 8 * b * s * h * h + 4 * b * s * s * h


if __name__ == "__main__":
    torch.manual_seed(0)
    b, s, h, nh, nkv = 2, 10, 64, 8, 2
    attn = Attention(h, nh, nkv).eval()
    x = torch.randn(b, s, h)
    with torch.no_grad():
        full, _ = attn(x)
        cache, outs = None, []
        prefill, cache = attn(x[:, :4], cache)                 # 先 prefill 4 个 token
        outs.append(prefill)
        for t in range(4, s):                                   # 再逐个 decode
            o, cache = attn(x[:, t:t + 1], cache)
            outs.append(o)
        inc = torch.cat(outs, dim=1)
        print("增量 decode 与整段 forward 最大误差:", (full - inc).abs().max().item())
        # 与 PyTorch SDPA 对齐（把 KV 头展开后用 is_causal）
        q = attn.q_proj(x).view(b, s, nh, -1).transpose(1, 2)
        k, v = attn.kv_proj(x).view(b, s, 2, nkv, -1).unbind(2)
        k = k.transpose(1, 2).repeat_interleave(nh // nkv, 1)
        v = v.transpose(1, 2).repeat_interleave(nh // nkv, 1)
        ref = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        ref = attn.o_proj(ref.transpose(1, 2).reshape(b, s, h))
        print("与 SDPA 最大误差:", (full - ref).abs().max().item())
    print("FLOPs(b=1, s=4096, h=4096) = %.2f TFLOPs" % (mha_flops(1, 4096, 4096) / 1e12))
