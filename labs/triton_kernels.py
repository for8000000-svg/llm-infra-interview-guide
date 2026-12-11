"""Lab 3：Triton 手撕题——online softmax、LayerNorm、大数组 reduction sum。
对应真题：AI infra 推理实习“Triton/CUDA 写 LayerNorm、大矩阵 reduction sum、online softmax”。
用法：python triton_kernels.py   （需要 NVIDIA GPU + triton）
练习建议：先自己写，再对照；之后用 triton.testing.do_bench 和 torch 实现比带宽（GB/s）。
"""
import torch
import triton
import triton.language as tl


@triton.jit
def online_softmax_kernel(X, Y, stride_x, stride_y, n_cols, BLOCK: tl.constexpr):
    row = tl.program_id(0)
    x_row = X + row * stride_x
    y_row = Y + row * stride_y
    # 每个 lane 维护自己的 (m, l)，最后再跨 lane 合并：一次遍历得到最大值和分母
    m_i = tl.full([BLOCK], float("-inf"), tl.float32)
    l_i = tl.zeros([BLOCK], tl.float32)
    for start in range(0, n_cols, BLOCK):
        offs = start + tl.arange(0, BLOCK)
        x = tl.load(x_row + offs, mask=offs < n_cols, other=float("-inf")).to(tl.float32)
        m_new = tl.maximum(m_i, x)
        m_safe = tl.where(m_new == float("-inf"), 0.0, m_new)   # 避免 (-inf) - (-inf) = nan
        l_i = l_i * tl.exp(m_i - m_safe) + tl.exp(x - m_safe)
        m_i = m_new
    m = tl.max(m_i, axis=0)
    l = tl.sum(l_i * tl.exp(m_i - m), axis=0)
    for start in range(0, n_cols, BLOCK):                        # 第二遍写出结果
        offs = start + tl.arange(0, BLOCK)
        mask = offs < n_cols
        x = tl.load(x_row + offs, mask=mask, other=float("-inf")).to(tl.float32)
        tl.store(y_row + offs, (tl.exp(x - m) / l).to(Y.dtype.element_ty), mask=mask)


def softmax(x, BLOCK=1024):
    y = torch.empty_like(x)
    online_softmax_kernel[(x.shape[0],)](x, y, x.stride(0), y.stride(0), x.shape[1], BLOCK=BLOCK)
    return y


@triton.jit
def layernorm_kernel(X, Y, W, B, stride, N, eps, BLOCK: tl.constexpr):
    row = tl.program_id(0)
    X += row * stride
    Y += row * stride
    acc = tl.zeros([BLOCK], tl.float32)
    for off in range(0, N, BLOCK):
        cols = off + tl.arange(0, BLOCK)
        acc += tl.load(X + cols, mask=cols < N, other=0.0).to(tl.float32)
    mean = tl.sum(acc, axis=0) / N
    acc = tl.zeros([BLOCK], tl.float32)
    for off in range(0, N, BLOCK):
        cols = off + tl.arange(0, BLOCK)
        x = tl.load(X + cols, mask=cols < N, other=0.0).to(tl.float32)
        x = tl.where(cols < N, x - mean, 0.0)
        acc += x * x
    rstd = 1.0 / tl.sqrt(tl.sum(acc, axis=0) / N + eps)
    for off in range(0, N, BLOCK):
        cols = off + tl.arange(0, BLOCK)
        mask = cols < N
        x = tl.load(X + cols, mask=mask, other=0.0).to(tl.float32)
        w = tl.load(W + cols, mask=mask, other=0.0).to(tl.float32)
        b = tl.load(B + cols, mask=mask, other=0.0).to(tl.float32)
        tl.store(Y + cols, ((x - mean) * rstd * w + b).to(Y.dtype.element_ty), mask=mask)


def layernorm(x, w, b, eps=1e-5, BLOCK=1024):
    y = torch.empty_like(x)
    layernorm_kernel[(x.shape[0],)](x, y, w, b, x.stride(0), x.shape[1], eps, BLOCK=BLOCK)
    return y


@triton.jit
def sum_kernel(X, OUT, N, BLOCK: tl.constexpr):
    pid = tl.program_id(0)
    offs = pid * BLOCK + tl.arange(0, BLOCK)
    x = tl.load(X + offs, mask=offs < N, other=0.0).to(tl.float32)
    tl.atomic_add(OUT, tl.sum(x, axis=0))      # 注意：原子加顺序不定 -> 结果非确定（面试常追问）


def big_sum(x, BLOCK=4096):
    out = torch.zeros(1, device=x.device, dtype=torch.float32)
    n = x.numel()
    sum_kernel[(triton.cdiv(n, BLOCK),)](x.reshape(-1), out, n, BLOCK=BLOCK)
    return out


if __name__ == "__main__":
    torch.manual_seed(0)
    x = torch.randn(4096, 5000, device="cuda", dtype=torch.float16)
    print("softmax 误差  :", (softmax(x) - torch.softmax(x.float(), -1).half()).abs().max().item())
    w, b = torch.randn(5000, device="cuda"), torch.randn(5000, device="cuda")
    ref = torch.nn.functional.layer_norm(x.float(), (5000,), w, b)
    print("layernorm 误差:", (layernorm(x, w, b).float() - ref).abs().max().item())
    print("sum 相对误差  :", ((big_sum(x) - x.float().sum()) / x.float().sum()).abs().item())
    ms = triton.testing.do_bench(lambda: softmax(x))
    print(f"softmax 有效带宽 ≈ {2 * x.numel() * x.element_size() / ms / 1e6:.0f} GB/s")
