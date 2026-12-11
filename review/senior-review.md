# LLM 推理 / AI Infra 面试指南：资深级审查报告

审查对象：当前已发布的面试指南（题库 179 题、按面试者 43 场、8 场模拟面试、10 个实验、12 周计划）。
审查角度：候选人已经熟悉 SGLang 和 Kubernetes，目标是资深（社招高级 / 专家）岗位。
审查日期：2026-12-11。

> 状态：已于 2026-12-11 按本报告修改网站（第 5 节列出的全部改动）。

> 说明：结论按严重程度排序。“位置”里的编号和网站“按专题”页的题号一致（例如“三、推理引擎 第 9 题”）。
> 我核对了 SGLang 官方参数文档（默认调度策略、page size、retract 相关参数）和 Kubernetes 1.34 的 DRA 公告；
> 其余判断来自公开论文、官方文档和源码常识。凡是写着“以当前源码为准”的地方，面试前请自己打开源码确认一遍，
> 这两个项目迭代很快。

---

## 0. 结论速览

- **技术准确性问题 17 处**：P0（会被资深面试官当场指出、或让你得出错误结论）2 处，P1（过时或不完整，会扣分）4 处，P2（细节或表述）11 处。
- **深度**：题库约 60% 是校招 / 实习难度。对资深候选人，真正拉开差距的是：SGLang 源码级机制（retract、overlap 的边界情况、DP attention 的 idle batch、PD 分离的握手）、带数字的 trade-off、生产事故复盘、多节点推理在 K8s 上的落地（LWS、DRA、Kueue 拓扑感知），以及成本与 SLO。这些现在几乎没有。
- **最该先做的 5 个改动**：
  1. 修正 SGLang 前缀缓存 / 调度的两道题：默认策略是 FCFS，不是“按最长前缀优先”（P0）。
  2. 修正 `kv_calc.py` 里 MoE 模型 decode 带宽的算法：大 batch 下会低估约 16 倍（P0）。
  3. 更新“vLLM vs SGLang”对比和 K8s GPU 调度题（DRA 已 GA、CDI 注入），删掉已经不成立的“SGLang 独有”说法（P1）。
  4. 新增约 25 道资深题（第 2 节），每题带答案要点和 3 层追问链；同时把约 30 道初级题标成“快速过”。
  5. 模拟面试新增 4 场资深场次，学习计划从 12 周压成 6 周（第 3 节），实验换成 5 个资深实验（第 4 节）。

---

## 1. 技术准确性问题

### P0：必须改

**P0-1　SGLang 的默认调度不是“缓存感知 / 最长前缀优先”**

- 位置：按专题 · 三、推理引擎 第 9 题（Prefix Cache 的 vLLM/SGLang 区别）、第 10 题（RadixAttention 原理）；模拟 1 第 5 题的“好答案”；学习计划第 4 周“cache-aware 调度”。
- 问题：两道题的答案都写成 SGLang 会“优先调度命中多的请求”“按最长共享前缀优先排序”，读起来像是默认行为。SGLang 当前参数文档里 `--schedule-policy` 的默认值是 `fcfs`，`lpm`（longest prefix match）、`dfs-weight` 等缓存感知策略要显式打开。熟悉 SGLang 的面试官一定会追问“你们线上用的是哪个 policy、为什么”。
- 改法：
  - 第 9、10 题改为：RadixAttention 负责**复用**（最长前缀匹配、token 粒度、引用计数锁定、LRU 淘汰叶子）；**调度顺序**由 `--schedule-policy` 决定，默认 FCFS，可选 LPM / DFS-weight / LOF / priority 等。
  - 补一句 LPM 的代价：每次调度要对等待队列逐个做前缀匹配，队列很长时开销大，还可能让没有共享前缀的请求饥饿（我印象中源码在等待队列很长时会退回 FCFS，阈值以当前 `schedule_policy.py` 为准）。
  - 补充：真正大规模提升命中率的手段通常在**路由层**（sgl-router 的 cache-aware 路由，在路由器里维护各实例的近似前缀树），而不是单实例内的排序。

**P0-2　`labs/kv_calc.py` 对 MoE 模型的 decode 带宽算错了**

- 位置：实验 L2（`labs/kv_calc.py` 第 33 行 `bytes_per_step = m.active_b * 1e9 * w_bytes + ...`），以及按专题 · 一、第 1 题“decode 的强度约等于 batch size”这句话在 MoE 上的延伸。
- 问题：脚本假设每个 decode step 只读“激活参数”那么多权重。这只在 batch=1 时成立。MoE 每个 token 选不同的专家，batch 里 T 个 token 一起算时，被触达的专家数约为 `E·(1−(1−k/E)^T)`。DeepSeek-V3（256 个路由专家、top-8）：
  - T=1：8 个专家（3%）
  - T=8：约 57 个（22%）
  - T=64：约 222 个（87%）
  - T≥512：几乎全部

  脚本里的示例是 DeepSeek-V3、batch 64、8 卡 H200、FP8。按正确算法每步要读约 585 GB 权重，单卡带宽 4.8 TB/s，8 卡合计下界约 15 ms/step；脚本按 37B 激活参数算，只有约 1 ms，**低估约 16 倍**。面试里如果拿这个数字去估算 DeepSeek 部署的卡数，结论会差一个数量级。
- 改法：把权重读取量改成“非专家参数 + 被触达的专家参数”。示例代码：

```python
def weight_bytes_per_step(m, tokens_per_step, w_bytes):
    if m.n_experts == 0:                       # 稠密模型
        return m.params_b * 1e9 * w_bytes
    touched = m.n_experts * (1 - (1 - m.top_k / m.n_experts) ** tokens_per_step)
    expert_b = m.routed_expert_params_b * touched / m.n_experts
    return (m.non_expert_params_b + expert_b) * 1e9 * w_bytes
```

  DeepSeek-V3 可填：路由专家参数约 654B，其余约 17B，`n_experts=256, top_k=8`。顺带把这个“触达专家数”公式加进题库，作为 MoE decode 的必考追问：**MoE 的 decode 在大 batch 下更像稠密模型，这正是大 EP 的理由**（每卡专家少、每个专家攒到的 token 多）。

### P1：应该改

**P1-1　“vLLM vs SGLang”对比已经过时**

- 位置：三、推理引擎 第 11 题；第 17 题（overlap scheduler）里对 vLLM 的描述；学习计划第 4 周“说清 5 个实质差异”。
- 问题：答案把 overlap 调度、xgrammar 约束解码、DeepSeek 大规模 EP + PD 分离列为 SGLang 的优势。到 2026 年这些两边都有：vLLM V1 有异步调度（async scheduler）、默认 xgrammar、基于 NIXL 的 PD 分离、DeepEP + EPLB 的 wide-EP。资深面试官会认为这是“看了一年前的博客”。
- 改法：差异改成仍然成立的几点，并要求能举源码证据：
  - 前缀缓存的数据结构（radix tree、token 粒度、默认 page_size=1 vs vLLM 按块哈希）和随之而来的 kernel 选择；
  - SGLang 的 KV 不足处理是 **retract**（按预估输出长度预留，不够时撤回 decode 请求）、vLLM 是 **抢占 + recompute**；
  - 调度器进程模型（SGLang 每个 TP rank 一个 scheduler 进程、rank0 收请求后广播；vLLM V1 是 EngineCore 进程 + worker）；
  - 路由层（sgl-router 的 cache-aware 路由 vs vLLM 生态的 production-stack / llm-d 等）；
  - 默认值和运维习惯（参数名、指标、DP attention 的用法）。
- 再加一句：结论要落到“我们的负载是什么样、我会选哪个、换的成本是什么”，而不是罗列功能。

**P1-2　CP 卡数从 2 加到 4 时“每卡接收的 KV 总量基本不变”不对**

- 位置：四、分布式推理 第 20 题。
- 问题：ring attention 里每卡要收齐其余 N−1 段的 K/V，接收量是全序列 KV 的 (N−1)/N：N=2 时 1/2，N=4 时 3/4，是增加的，而每卡计算量减半。正是“通信占比随 N 上升”这一点决定了 CP 的上限。
- 改法：改成“每卡接收量从 1/2 升到 3/4，每卡计算量减半，所以单块计算更难盖住传输”，再给一个判断式：单块注意力时间 ≈ `4·(L/N)²·d·heads / 算力`，单块传输时间 ≈ `2·(L/N)·kv_heads·d·bytes / 带宽`，前者 ≥ 后者才能完全重叠，可以看出序列越长越容易满足。

**P1-3　NVLink 和 PCIe 的带宽对比口径不一致**

- 位置：九、系统设计 第 3 题（跨两张 GPU 的矩阵乘）。
- 问题：“NVLink 900GB/s vs PCIe 64GB/s”把 H100 NVLink 的**双向总带宽**和 PCIe Gen5 x16 的**单向**带宽放在一起比，夸大了约 2 倍。
- 改法：统一口径，单向：NVLink4 约 450 GB/s，PCIe Gen5 x16 约 64 GB/s（双向分别约 900 和 128）。系统设计题里面试官会看你是否注意口径。

**P1-4　K8s GPU 调度题停在“DRA 是新方向”**

- 位置：十、GPU 管理调度 第 3 题（device plugin）、第 4 题（共享方案）；模拟 7 第 1 题；实验 L9。
- 问题：DRA 的结构化参数版本已在 Kubernetes 1.34 GA（2025 年 9 月）；NVIDIA 也有 DRA driver（GPU、以及给 GB200 多节点 NVLink 用的 ComputeDomain）。设备注入现在推荐 CDI，而不是环境变量 `NVIDIA_VISIBLE_DEVICES`。对“熟悉 K8s 的资深候选人”，这一题答成“device plugin + 整数计数”会被认为没跟上。
- 改法：
  - device plugin 题补上它的局限（只能整数计数、调度器看不到设备属性、无法表达共享和拓扑）以及 DRA 怎么解决：ResourceSlice 上报设备和属性，DeviceClass + CEL 选择器，ResourceClaim / ResourceClaimTemplate 申请，调度器自己根据结构化参数判断可行性，claim 可以被多个 Pod 共享。
  - 共享方案题补：MPS 也能限制显存（`CUDA_MPS_PINNED_DEVICE_MEM_LIMIT`）；MIG 可以通过 DRA 按需切分（以当前 DRA driver 文档为准）。
  - 注入链路改成：kubelet → device plugin / DRA driver → CDI spec → 容器运行时。

### P2：细节，顺手改

| 编号 | 位置 | 问题 | 改法 |
|---|---|---|---|
| P2-1 | 三、第 4 题（vLLM 调度）、第 5 题（抢占） | 写成“抢占优先级最低的请求”。默认 FCFS 策略下抢占的是 running 队列最后加入的请求；只有 priority 策略才按优先级 | 两种策略分开写 |
| P2-2 | 三、第 9 题 | vLLM 块哈希只写了“父块哈希 + token” | 补 extra keys：LoRA id、多模态哈希、`cache_salt`（多租户隔离前缀缓存，防止时序侧信道） |
| P2-3 | 三、第 18 题（结构化输出） | “SGLang 的 compressed FSM 跳跃式解码”是早期 outlines 后端的特性，默认 xgrammar 路径基本不用 | 改为：xgrammar 的 token mask 预计算 + 与 GPU 前向重叠；jump-forward 作为历史方案提一句 |
| P2-4 | 五、第 1 题（投机解码） | “SGLang 以 EAGLE 系列为主”不完整 | SGLang 当前支持 EAGLE、EAGLE3、NEXTN（MTP）、STANDALONE（独立草稿模型）、NGRAM |
| P2-5 | 二、第 4 题（MLA decode 强度） | 没说 TP 的影响 | 补：TP 按头切后，每卡只有 n_heads/TP 个头复用同一份 latent KV，强度按 TP 倍数下降，而且每卡都要存完整 latent KV；这是 DeepSeek 用 DP attention 的直接原因 |
| P2-6 | 四、第 17 题（DeepSeek 部署） | 只给了 decode EP144 | 注明出处：DeepSeek 推理系统概览（开源周）是 prefill EP32 / decode EP144；V3 技术报告写的是 decode 320 卡规模。两处数字不同，面试时说清来源 |
| P2-7 | 六、第 5 题（FP8 KV） | 只说“默认 1.0 有风险” | 补：vLLM 可以在线计算 KV scale（`--calculate-kv-scales`，以当前版本参数为准），以及 per-head scale 和 attention 后端的支持矩阵 |
| P2-8 | 十、第 8 题（故障检测） | “XID 63/64 ECC 页退役”是 V100 时代说法 | A100 及以后是 row remapping（63 记录、64 失败），另有 94/95（可隔离 / 不可隔离的 ECC 错误） |
| P2-9 | 十、第 10 题（云厂商） | TPU 只写到 v5e/v6e | 补 TPU v7（Ironwood），以及 vLLM 的 TPU 后端 |
| P2-10 | 实验 L9 `03-vllm-deployment.yaml` | 注释说“固定版本”，代码却是 `:latest`；没有模型缓存卷；没有 `/dev/shm`（改成 TP>1 时 NCCL 会出问题）；用 readinessProbe 的 initialDelay 等模型加载，不如 startupProbe | 固定镜像 tag；加 HF 缓存 PVC、`emptyDir: {medium: Memory}` 挂 `/dev/shm`；加 startupProbe（failureThreshold × period 覆盖最长加载时间） |
| P2-11 | 实验 L8 `allreduce_bench.py` | `torch.cuda.set_device` 在 `init_process_group` 之后 | 先 set_device 再 init（或传 `device_id`），避免 NCCL 通信器建在错误的卡上 |

其余答案（roofline 拐点、KV 公式、MLA 576 维、FA 1/2/3、online softmax、ring all-reduce 2(N−1)/N、TP=2/4 的 64MB/96MB、PP 气泡公式、EPLB、Mooncake、NVFP4/MXFP4 格式、SmoothQuant 公式、GSPO、ZeRO-1 显存、6ND 估算、时间片 ConfigMap、Volcano Job、KEDA 的 `vllm:num_requests_waiting` 指标）我逐条核过，没有发现问题。

---

## 2. 深度：资深面试官真正会问什么

### 2.1 现有题目哪些偏初级

对资深候选人，下面这些题建议在网站上标成“快速过（≤1 分钟）”，不再占模拟面试时间：

- 一、基础：第 7（为什么没有 Q Cache）、8（shape 变化）、9（三种架构）、10（RMSNorm）、11（Llama 演进）
- 七、GPU：第 11（GIL）、12（view/expand）、13（torchrun 参数）、14（浮点相等）
- 六、量化：第 9（量化 vs 蒸馏）、第 8（V100 部署）
- 十二、手撕：LeetCode 类全部（资深岗通常只有 1 道，且更偏系统实现）
- 模拟 1（实习一面）整场、模拟 4 的前两段

保留但**要求更深答案**的题（面试官会从这里往下挖）：TP 越大越快吗、PD 分离、前缀缓存、CUDA Graph、扩缩容、GPU 共享。

### 2.2 新增资深题（建议 25 道，分 5 组）

每题格式：问题 → 答案要点 → 追问链（面试官通常连追 3 层）。

#### A. SGLang 源码与运行时（你的主场，面试官会挖到实现）

**A1. 讲一个请求在 SGLang 里的完整生命周期，涉及哪些进程、哪些数据结构？**
- 要点：HTTP / Engine 入口 → TokenizerManager（主进程，tokenize、多模态预处理）→ ZMQ → Scheduler 进程（每个 TP rank 一个，rank0 收请求后广播给其他 rank）→ 调度出 `ScheduleBatch` → 下发给 worker 的 `ModelWorkerBatch` → `ForwardBatch`（ModelRunner 内部，含 forward mode：extend / decode / idle 等）→ 采样 → DetokenizerManager（独立进程，增量 detokenize）→ 回到 TokenizerManager 流式返回。
- 追问：① detokenize 为什么要独立进程，增量 detokenize 怎么处理多字节字符被切开？② DP attention 下请求怎么分到各 DP rank？③ 哪一步最容易成为 CPU 瓶颈，你怎么测出来？

**A2. SGLang 在 KV 不够时怎么办？和 vLLM 的抢占有什么不同？**
- 要点：准入时按 `new_token_ratio` 给 running 请求预留未来 decode 需要的 token（不是按 max_new_tokens 全额预留）；decode 时如果仍然不够，就 **retract** 一部分 decode 请求：放回等待队列、释放 KV（前缀可以留在 radix tree 里），并调高 `new_token_ratio`，之后逐步衰减。`--schedule-conservativeness` 越大，预留越保守，retract 越少但并发越低。vLLM V1 是边跑边分配块，不够时抢占并 recompute。
- 追问：① 线上 retract 频繁有什么症状（吞吐锯齿、TTFT 抖动），你看哪些日志 / 指标？② 预估输出长度过于乐观和过于保守各有什么代价？③ 能不能用请求级的输出长度预测来做更好的准入？

**A3. RadixCache 的实现细节和线上问题**
- 要点：节点存一段 token 及对应的 KV 索引；`lock_ref` 保护正在使用的路径；只淘汰 `lock_ref=0` 的叶子（LRU）；`page_size>1` 时匹配和插入按页对齐，尾部不满一页的部分不进缓存；HiCache 把树扩展到 host 内存和外部存储（写回策略、预取）。
- 追问：① 多租户共享一个实例时，前缀缓存会带来什么安全问题（时序侧信道能推断别人的 prompt），怎么隔离？② 命中率怎么观测（返回的 cached_tokens、服务端指标），命中率突然下降你先查什么？③ 开 LPM 后为什么有的请求 P99 变差？

**A4. overlap scheduler 带来哪些正确性边界情况？**
- 要点：GPU 跑第 i 步时 CPU 已经在准备第 i+1 步，第 i 步的输出 token 用占位符（future token ids）引用，结果回来后再填入。边界情况：停止条件（EOS、stop string）要晚一步才知道，会多算一个 token；结构化输出的 grammar mask 依赖上一个 token；投机解码的接受长度不确定；请求被 abort 的时机。（各特性与 overlap 的兼容情况以当前源码为准，SGLang 在持续把投机解码等特性改造成可重叠的版本。）
- 追问：① 为什么多算一个 token 通常可以接受？② 关掉 overlap 吞吐会掉多少，什么情况下你会关？③ vLLM V1 的 async scheduling 和它思路有什么异同？

**A5. SGLang 的 CUDA Graph：怎么捕获、什么时候走不了 graph、DP attention 下有什么坑？**
- 要点：decode 按若干 batch size 档位预捕获（`--cuda-graph-max-bs` 等参数），实际 batch padding 到最近档位；extend / prefill 一般不走（或走分段 graph）；graph 占额外显存，档位越多越占。DP attention 下各 DP rank 的 batch 不同，但 MoE 层要一起做集合通信，所以要先同步各 rank 的 token 数再统一 padding；没有请求的 rank 也要跑 **idle batch** 参与通信，否则其他 rank 会卡住。
- 追问：① 某个 rank 没跑 idle batch 会出现什么现象，怎么定位？② batch 落在 graph 档位之外时，延迟曲线长什么样？③ graph 显存和 KV 池怎么平衡？

**A6. SGLang 的 PD 分离：请求怎么在 P、D 之间走？失败怎么处理？**
- 要点：路由器同时选一个 prefill 和一个 decode 实例；decode 侧先为该请求预分配 KV 空间，通过 bootstrap 机制把目标地址告诉 prefill；prefill 计算完（或按层）用传输后端（Mooncake transfer engine、NIXL 等）直接写入 decode 的显存；decode 收齐后开始生成。（握手细节以当前 SGLang PD 文档为准。）
- 追问：① P 节点在传输中途挂了，D 侧预分配的 KV 怎么回收、请求怎么重试？② 给定模型和 prompt 长度，估算 KV 传输时间（例：Llama-3-70B 每 token 320 KB，8K prompt 约 2.6 GB，走 400 Gb/s 网卡约 50 ms）并和 prefill 时间比较。③ P:D 比例怎么定、怎么动态调？

**A7. DeepSeek 类模型在 SGLang 上的 DP attention + EP：每层的数据怎么流动？**
- 要点：attention 部分每个 DP rank 处理自己的请求（KV 不复制）；进入 MoE 前把 token 按路由结果 dispatch 到专家所在 rank（DeepEP 的 normal / low-latency 两种模式分别对应 prefill 和 decode），算完 combine 回来；可叠加 two-batch overlap 把 all-to-all 藏到计算后面；EPLB 做冗余专家和重排。
- 追问：① 为什么 decode 用 low-latency 模式（纯 RDMA、可 CUDA Graph），代价是什么（预留显存大）？② 某个 DP rank 请求特别多时，全局会怎样（大家等最慢的 rank）？DP 间负载均衡怎么做？③ EPLB 重排专家时线上怎么不停服？

#### B. 性能、SLO 与成本

**B1. 一个 70B 服务要求 P99 TTFT < 1 s、P99 TPOT < 50 ms，goodput 不达标，你怎么系统地调？**
- 要点：先按请求拆时延（排队、prefill、decode、网络）；画“并发—P99”曲线找拐点；按顺序调：调度参数（max running requests、chunked prefill 大小、graph 档位）→ 前缀缓存与路由 → 长短请求分池 → 量化 → 投机解码（低并发开、高并发关）→ PD 分离。每一步只改一个变量，用同一份回放流量。
- 追问：① TTFT 和 TPOT 互相冲突时怎么取舍（chunk 大小）？② 如何证明瓶颈在调度而不在 kernel？③ 你会把哪个指标设为自动扩缩容的信号？

**B2. P99 TPOT 周期性出现尖刺，可能是什么？**
- 要点：长 prompt 插入（chunk 太大）、retract / 抢占后的重算、batch 落在 graph 档位外、Python GC、detokenize 或日志阻塞、KV 传输或 NCCL 抖动、GPU 降频、同机其他进程。方法：开逐步日志（每步 batch 组成、token 数、耗时），把尖刺和 batch 组成对齐做回归，再用 nsys 抓尖刺那一步。
- 追问：① 尖刺正好每 N 秒一次，你先怀疑什么？② 如何在线上低开销地持续采集逐步数据？③ 修掉后怎么防回归？

**B3. 怎么算每百万 token 的成本？为什么输出 token 比输入贵？**
- 要点：成本 = 每小时 GPU 费用 ÷（每秒产出 token × 3600）× 10⁶。例：8 张 H100、每卡每小时 2.5 美元，满足 SLO 时输出 2 万 token/s，约 0.28 美元 / 百万输出 token。输入 token 在 prefill 里成批计算、吃算力、每 token 很便宜；输出 token 每步都要读一遍权重和 KV、受带宽限制、batch 有上限，所以贵。前缀缓存命中的输入几乎不花算力，这就是“缓存输入打折”的来源。
- 追问：① 投机解码、量化、PD 分离分别怎样改变这个公式？② 峰谷差 3 倍时怎么降低单位成本（混部、离线批处理填谷）？③ 如何把成本分摊到租户？

**B4. MoE decode 在什么 batch 下从“只读激活参数”变成“几乎读全部专家”？对部署意味着什么？**
- 要点：触达专家数 `E·(1−(1−k/E)^T)`；DeepSeek-V3 在 T≈64 时已触达约 87%。意味着：单机放全量专家时大 batch decode 被权重带宽卡死；大 EP 把专家分散到很多卡，每卡读的权重少、每个专家攒到的 token 多，GEMM 更饱满。
- 追问：① EP 越大越好吗（all-to-all 延迟、负载不均、故障域）？② 冗余专家放多少？③ 和 AF 分离的关系？

#### C. 生产事故与稳定性

**C1. 灰度新版本后，少量请求输出乱码或重复，怎么查？**
- 要点：先缩小：只在大 batch 出现？只在命中前缀缓存时出现？只在某些卡 / 节点？二分开关：关 radix cache、关 CUDA Graph、关自定义 all-reduce、换 attention 后端、FP8 KV 换回 BF16。常见根因：FP8 KV scale 缺失、graph 捕获后 buffer 被复用、多模态占位哈希冲突导致错误复用前缀、tokenizer / chat template 版本不一致、batch 不变性问题、自定义 all-reduce 的竞争。
- 追问：① 怎么构造可复现的最小用例（固定 seed、greedy、录制请求回放）？② 如何在线上低成本发现这类问题（金丝雀请求对比、输出熵监控）？③ 复盘里你会改哪些发布流程？

**C2. 一个跨两节点的 TP16 服务，某个 worker 卡住，整组请求全部超时。怎么做故障检测和自愈？**
- 要点：NCCL watchdog 超时 + flight recorder 转储；健康检查不能只看 HTTP 存活，要看“最近 N 秒有没有完成 forward step”；在 K8s 上用 LeaderWorkerSet，一个 Pod 失败时整组重建（RecreateGroupOnPodRestart），避免半组残留；网关层把该组摘流量，请求重试到其他组。
- 追问：① 为什么不能只重启那一个 Pod？② 重建一组要多久，怎么缩短（权重缓存、预热）？③ 如何防止健康检查误杀正在跑超长 prefill 的实例？

**C3. 前缀缓存命中率从 60% 掉到 10%，可能原因？**
- 要点：路由策略变了（不再按前缀 / 会话粘性）、扩容后缓存被打散、system prompt 里加了时间戳或随机 ID、chat template 改动、缓存被大量长请求挤掉（容量不足）、多模态哈希变化。
- 追问：① 怎么在不改业务的前提下把时间戳挪出前缀？② 扩容后如何让缓存快速恢复（预热、HiCache / 全局 KV 池）？③ 命中率和 TTFT 的关系怎么量化？

#### D. Kubernetes 与 GPU 集群（你的主场之二）

**D1. DRA 和 device plugin 的本质区别？什么时候值得迁移？**
- 要点：见 P1-4 的改法。迁移价值：需要按属性选卡（显存、型号、NVLink 域）、需要共享或动态切分（MIG）、多节点 NVLink（GB200 的 ComputeDomain）。代价：驱动和调度器版本要求、与现有 extended resource 共存、监控和配额体系要跟着改。
- 追问：① ResourceClaim 和 ResourceClaimTemplate 的区别？② 调度器怎么在 DRA 下保证不超卖？③ 你会怎么灰度迁移一个在线集群？

**D2. 把一个需要跨两节点的推理服务（例如 DeepSeek-V3 TP16 或大 EP）部署到 K8s，你怎么设计？**
- 要点：LeaderWorkerSet 定义“一组 = 1 leader + N worker”，按组扩缩容和滚动更新；gang 和拓扑放置（Kueue 拓扑感知调度或 Volcano），保证同组在同一 NVLink / IB 交换域；网络：RDMA 网卡（SR-IOV / Multus 或 hostNetwork）、NCCL 环境变量、`/dev/shm`；worker 启动后等 leader 的地址；就绪探针放在 leader 上。
- 追问：① 滚动更新时一组 16 卡，集群只剩 8 卡空闲怎么办（maxSurge、分批、先缩后扩）？② 一组里一张卡 XID 掉了，流程是什么？③ 拓扑约束过严导致长时间 Pending，怎么权衡？

**D3. 设计一个千卡、多团队共享的训练 + 推理集群调度方案。**
- 要点：Kueue：ClusterQueue 按团队配额、cohort 内借用与回收、按卡型分 ResourceFlavor、公平共享；在线推理高优先级可抢占离线训练（训练要有检查点）；拓扑感知放置；碎片治理（整机池 / 碎卡池、定期整理）；指标：排队时间、配额使用率、碎片率、被抢占次数。
- 追问：① 借用的资源被回收时，正在跑的作业怎么办？② 训练要整机 8 卡，但碎片很多，怎么在不伤在线服务的情况下腾出整机？③ 如何防止某团队用“小作业”长期霸占？

**D4. LLM 推理的弹性扩缩容和冷启动，给出你的拆解和数字。**
- 要点：信号用排队数、KV 使用率、TTFT P99，而不是 CPU / GPU util；加滞后与冷却防抖；PD 分离时 P、D 分开扩。冷启动拆成：调度 + 节点（若需扩节点，分钟级）→ 镜像拉取（预拉、镜像懒加载）→ 权重获取（本地 NVMe 缓存、P2P 分发、流式加载）→ 加载到显存 → CUDA Graph 捕获 / 编译（缓存编译产物）→ 预热。进阶：GPU 进程快照恢复（CUDA checkpoint）。
- 追问：① 你测过每一段多久吗？最大头是哪段？② 缩容时正在处理的长请求怎么办（优雅退出、连接排空）？③ 缩到零值得吗？

**D5. GPU 节点健康检测与自愈闭环怎么做？**
- 要点：被动信号（XID、NVLink / ECC 错误、温度功耗、NCCL 超时、step 时间异常）+ 主动诊断（DCGM diag，在空闲时跑）；分级处理：打污点不再调度 → 排空 → 诊断 → 修复或报修 → 回池；推理和训练处理不同（推理摘流量即可，训练要检查点恢复）。
- 追问：① 哪些 XID 需要立刻摘除，哪些可以观察？② 慢卡（没报错但慢 20%）怎么发现？③ 误判的代价怎么控制？

#### E. 资深系统设计

**E1. 为 671B 级 MoE 模型设计一个满足 P99 TPOT 50 ms 的 PD 分离推理集群，估算 P、D 各需要多少卡。**
- 要点：先给假设（QPS、输入输出长度、前缀命中率）；prefill 按算力估（每 token 约 2×激活参数 FLOPs，加注意力）；decode 按“每步读多少权重 + KV”估，并用 B4 的触达专家公式；按 SLO 反推每个 D 组最大 batch；KV 传输带宽是否够；冗余与峰值余量。
- 追问：① 输入长度分布从 2K 变成 32K，哪一侧先崩？② 用 H20（带宽高、算力低）做 D 侧划算吗？③ 降级方案是什么？

**E2. 设计跨实例的全局 KV 缓存（前缀复用）。**
- 要点：分层存储（GPU → 主机内存 → SSD / 远端池）；索引放在哪（路由器里的近似前缀树，或独立元数据服务按块哈希）；传输与重算的分界：传输时间 = KV 字节 / 带宽，重算时间 = prefill 时间。例：Llama-3-70B 10K token 的 KV 约 3.2 GB，25 GB/s 网络约 0.13 s；8 张 H100 prefill 这 10K token 约 0.3 s，传输更划算。还要考虑多租户隔离、失效、一致性。
- 追问：① 短前缀为什么不值得取远端？② 缓存放 SSD 时读放大怎么处理？③ 如何评估这个系统的收益（命中率 × 节省的 prefill 时间 × 成本）？

**E3. 设计多 LoRA / 多模型共享的推理服务。**
- 要点：同一基座多 LoRA：按 adapter 分批、SGMV / BGMV kernel、adapter 显存池与换入换出；多基座：按流量冷热分层，冷模型共享 GPU 或按需加载；路由按模型和 adapter 粘性。
- 追问：① 一个 batch 里 50 个不同 adapter 时性能怎么变？② adapter 换入换出的延迟怎么藏？③ 租户自带 adapter 的安全隔离？

### 2.3 现有题目的“资深版答法”

以下题目保留，但参考答案建议在末尾加一段“资深追问”：

| 题目 | 资深追问要补的内容 |
|---|---|
| 四、第 2 题 TP 越大越快吗 | 给数字：70B 在 8×H100 上 TP4×DP2 vs TP8 的吞吐 / 延迟对比怎么测、结论随 batch 怎么翻转 |
| 四、第 10 题 PD 分离 | 什么时候**不**做 PD 分离（短输入、命中率高、规模小）；KV 传输与 prefill 时间的 break-even |
| 三、第 7 题 chunked prefill | chunk 大小同时影响 TTFT 和 TPOT，给出调参方法；与 PD 分离是替代还是互补 |
| 七、第 10 题 CUDA Graph | 档位选择、显存代价、DP attention 下的 padding 与 idle batch |
| 十、第 7 题 扩缩容 | 冷启动分段数字、优雅缩容、PD 分开扩 |
| 九、第 1 题 大规模 serving | 加成本模型、容量估算公式、故障域设计 |

---

## 3. 模拟面试与学习计划（面向已有经验的候选人）

### 3.1 模拟面试

- **删掉或改为选做**：模拟 1（实习一面）、模拟 4 的前两段（KV / PagedAttention 快问快答）。
- **保留并加深**：模拟 2（并行专场，加“给 70B 选配置并证明”）、模拟 3（故障排查，非常贴近资深面）、模拟 5（系统设计，加成本和故障域）、模拟 6（DeepSeek 深挖）、模拟 7（GPU 调度，按 D 组题升级）。
- **新增 4 场**：
  1. **SGLang 源码深挖（60 分钟）**：A1 → A2 → A4 → A5 → A7，最后让你现场讲一个你改过或读过的 SGLang PR。评分看能否说到函数 / 参数级别并讲清设计动机。
  2. **资深系统设计：MoE PD 分离集群 + 成本（60 分钟）**：E1 → B3 → B4 → C2。评分看估算是否自洽、能否主动讲故障域和降级。
  3. **事故演练（45 分钟，面试官逐步给线索）**：C1 或 C2 作为主线，每 5 分钟追加一条日志或监控截图，考察假设驱动和止损顺序（先止血再根因）。
  4. **K8s 多节点推理平台（60 分钟）**：D2 → D1 → D3 → D4。评分看是否能落到具体 API（LWS、ResourceClaim、ClusterQueue）和取舍。
- **新增行为面**（资深必考，题库目前没有）：主导过的技术决策（选型、重构）及衡量方式；跨团队推动；一次失败的上线和你的复盘；如何培养团队成员。建议准备 3 个故事，每个都有数字。
- **评分标准升级**：现在的 1–5 分对资深偏松。建议“4 分”要求同时满足：结论正确、给出数字或公式、主动讲出至少一个 trade-off 或失败模式；“5 分”再要求能给出验证方法或线上经验。

### 3.2 学习计划：12 周压成 6 周

| 周 | 主题 | 重点 | 产出 |
|---|---|---|---|
| 1 | 自查与数字 | 用题库做一遍诊断；把 roofline、KV、通信量、MoE 触达专家、成本公式背成“可心算” | 一页“常用数字表” |
| 2 | SGLang 源码 + vLLM V1 对照 | scheduler、retract、radix cache / HiCache、overlap、CUDA Graph、DP attention；对照 vLLM 的 scheduler / KV manager / async scheduling | 新模拟 1 达到 4 分 |
| 3 | 分布式与 MoE | EP / DeepEP 两种模式、TBO、EPLB、PD 分离握手与传输、CP / CPP | 资深实验 S2；模拟 2、6 |
| 4 | K8s 平台 | DRA、LWS、Kueue（配额、借用、拓扑感知）、弹性与冷启动、故障自愈 | 资深实验 S3、S4；新模拟 4 |
| 5 | 系统设计与事故 | E1–E3、C1–C3；英文版系统设计至少 2 次 | 新模拟 2、3 |
| 6 | 冲刺 | 项目故事 3 个、行为面、目标公司定向（看近 3 个月面经） | 全部资深模拟 ≥4 分 |

原计划的第 1 周（基础）、第 2 周（CUDA / Triton 入门）、第 5 周（量化）压缩进第 1 周的自查；如果目标岗位是算子 / kernel 方向，再单独加 2 周 CUDA。

---

## 4. 资深级实验（替换或补充现有 L1–L10）

**S1. SGLang 调度参数的 SLO 帕累托实验（约 1 天，1–2 卡）**
- 用带共享前缀的混合负载（多轮对话 + 长文档 + 短问答），扫描 `schedule-policy`（fcfs / lpm）× `chunked-prefill-size` × `max-running-requests` × 投机解码开关。
- 产出：P99 TTFT–P99 TPOT–吞吐的帕累托前沿；每个点附上服务端日志里的 retract 次数和缓存命中 token 数；写出“我们这种负载该用哪组参数，为什么”。

**S2. PD 分离与混部的盈亏点（约 1 天，2–4 卡）**
- 同一模型分别跑混部和 1P1D；用突发长 prompt 流量压测；测 KV 传输时间、TTFT / TPOT 分布。
- 产出：按 prompt 长度和并发画出“PD 分离更好”的区域，并和第 2 节 A6 的估算公式对照。

**S3. LWS 多节点推理 + 故障注入（约 1 天，2 节点或用 2 个 Pod 模拟）**
- 用 LeaderWorkerSet 部署 TP 跨 Pod 的 SGLang；写一个“最近 N 秒有没有完成 forward step”的健康检查；注入故障（kill worker、`kill -STOP` 让它卡住、断网）。
- 产出：每种故障的检测时间、恢复时间、请求损失数；对比只靠 HTTP 探针时的表现。

**S4. DRA 动手（约半天，不需要 GPU）**
- 在 kind 集群（1.34+）里装 Kubernetes 官方的 DRA 示例驱动，写 DeviceClass、带 CEL 选择器的 ResourceClaimTemplate、两个 Pod 共享一个 claim；再和 device plugin 的写法对比。
- 产出：一页对比表和你会如何灰度迁移的方案（对应 D1）。

**S5. 前缀感知路由与全局 KV（约 1 天，2–4 卡）**
- 起 2–4 个 SGLang 实例，前面分别放 sgl-router 的轮询和 cache-aware 策略；回放多轮对话流量；再打开 HiCache。
- 产出：命中率、TTFT、实例间负载不均程度的对比；扩容一个实例后命中率的恢复曲线（对应 C3、E2）。

同时修正现有实验：L2（`kv_calc.py`，见 P0-2）、L8（P2-11）、L9 的 YAML（P2-10），L9 增加一个 DRA 版本和一个 LWS 版本的清单。

---

## 5. 如果同意修改，具体会改哪些地方

1. `scripts/questions.py`、`scripts/extra.py`：修正第 1 节列出的 17 处；给 2.3 表里的题加“资深追问”。
2. 新增 `scripts/senior.py`：第 2.2 节的 25 道新题（标为“整理者补充 · 资深”，不混进“面经原题”），一问一答页面新增“资深”模式。
3. `scripts/mock.py`：新增 4 场资深模拟 + 行为面清单，调整评分标准；模拟 1 和模拟 4 前两段标为“选做”。
4. `scripts/plan.py`：新增“6 周资深版”计划（保留原 12 周版作为另一条路线）。
5. `labs/`：修 `kv_calc.py`、`allreduce_bench.py`、`03-vllm-deployment.yaml`；新增 S1–S5 的说明和清单（`labs/k8s/05-lws-*.yaml`、`06-dra-*.yaml`）。
6. 网站上把初级题标成“快速过”，按专题页加筛选“只看资深题”。
7. 重新生成网站，在浏览器里检查后推送到 GitHub。
