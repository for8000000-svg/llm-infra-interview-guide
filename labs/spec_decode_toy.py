"""Lab 6：投机解码的拒绝采样（numpy 版），并用统计验证“输出分布与目标模型一致”。
面试追问“为什么投机解码不改变分布”时，能写出这段就够了。
用法：python spec_decode_toy.py
"""
import numpy as np

rng = np.random.default_rng(0)
V = 8  # 玩具词表


def softmax(x):
    e = np.exp(x - x.max())
    return e / e.sum()


# 用固定的“上下文 -> 分布”函数模拟目标模型 p 和草稿模型 q（q 故意与 p 不同）
W_p = rng.normal(size=(V, V))
W_q = W_p + rng.normal(scale=0.8, size=(V, V))


def p_dist(prev):
    return softmax(W_p[prev])


def q_dist(prev):
    return softmax(W_q[prev])


def speculative_step(prev, k=4):
    """草稿猜 k 个 token，目标模型一次“并行”验证，返回本步接受的 token 列表。"""
    drafts, qs, ctx = [], [], prev
    for _ in range(k):
        q = q_dist(ctx)
        t = rng.choice(V, p=q)
        drafts.append(t); qs.append(q); ctx = t
    out, ctx = [], prev
    for t, q in zip(drafts, qs):
        p = p_dist(ctx)                       # 真实系统里这 k+1 个 p 来自一次前向
        if rng.random() < min(1.0, p[t] / q[t]):
            out.append(t); ctx = t            # 接受
        else:
            resid = np.maximum(p - q, 0)      # 被拒：从残差分布 norm(max(p-q,0)) 重采
            out.append(rng.choice(V, p=resid / resid.sum()))
            return out
    out.append(rng.choice(V, p=p_dist(ctx)))  # 全部接受：白送一个 bonus token
    return out


def check_first_token_distribution(prev=3, trials=200_000):
    counts = np.zeros(V)
    for _ in range(trials):
        counts[speculative_step(prev)[0]] += 1
    emp = counts / trials
    print("目标分布 p :", np.round(p_dist(prev), 3))
    print("投机采样经验:", np.round(emp, 3))
    print("最大偏差   :", np.abs(emp - p_dist(prev)).max())


def acceptance_stats(steps=20_000, k=4):
    lens = [len(speculative_step(rng.integers(V), k)) for _ in range(steps)]
    print(f"k={k} 时平均每次目标前向产出 {np.mean(lens):.2f} 个 token")


if __name__ == "__main__":
    check_first_token_distribution()
    acceptance_stats()
