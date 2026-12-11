# -*- coding: utf-8 -*-
"""知识范围思维导图（markmap 语法）与学习计划。全部为作者整理。"""

MINDMAPS = [
dict(id="mm-all", title="总览：LLM 推理 / AI Infra 面试知识地图", md="""
# LLM 推理与 AI Infra
## 推理基础
- Prefill / Decode 与 roofline
- TTFT / TPOT / 吞吐 / goodput
- KV Cache 大小、显存组成
- FLOPs 估算、shape 推导
## 模型结构
- MHA / MQA / GQA / MLA
- RoPE、RMSNorm、SwiGLU
- MoE：路由、负载均衡、共享专家
- 稀疏注意力（DSA）、线性注意力
## 推理引擎
- PagedAttention、continuous batching
- Chunked prefill、调度与抢占
- 前缀缓存：block hash vs RadixAttention
- vLLM V1、SGLang overlap scheduler
- 结构化输出、多 LoRA、多模态
## 加速技术
- 量化：W/A/KV，AWQ、GPTQ、SmoothQuant、FP8、FP4
- 投机解码：EAGLE、Medusa、n-gram、MTP
- KV 压缩：低精度、token 淘汰、稀疏注意力、分层存储
- CUDA Graph、算子融合、torch.compile
## 分布式与部署
- TP / PP / DP / CP / EP
- 长上下文：AllGather vs Ring Attention、Chunked PP
- 集合通信与通信量计算
- PD 分离、Mooncake、AF 分离
- DBO 计算通信重叠、EPLB
## GPU 与算子
- SM、warp、内存层次、Tensor Core、TMA
- GEMM / GEMV 优化
- FlashAttention 1/2/3、FlashDecoding
- Triton / CUDA 手撕：直方图、scan、GEMM、reduce
- 显存分配器、算子融合判断、Ampere→Hopper 迁移
## 稳定性与服务化
- OOM、hang、NCCL 超时排查
- 限流、降级、流式、abort
- 压测与 SLO
## GPU 调度与云平台
- device plugin、GPU Operator、DRA
- MIG / MPS / 时间片 / HAMi
- Gang 调度、Volcano、Kueue、拓扑感知
- 弹性扩缩容、冷启动、故障隔离
## 系统设计
- 大规模 LLM Serving
- 模型路由（快 / 便宜）
- MaaS 多租户平台
- RAG、Agent 平台
"""),
dict(id="mm-engine", title="推理引擎：vLLM 与 SGLang", md="""
# 推理引擎
## KV 管理
- 分页：block table、block_size
- 引用计数、写时复制
- 抢占：recompute / swap
- 分层存储：GPU → CPU → SSD
## 调度
- Continuous batching
- Token budget：max_num_batched_tokens
- Chunked prefill（混批）
- 调度策略：SGLang 默认 FCFS，可选 LPM（最长前缀优先）、DFS-weight
- KV 不足：SGLang retract + new_token_ratio，vLLM 抢占 + recompute
- CPU 与 GPU 重叠（overlap / 异步调度）
## 前缀缓存
- vLLM：块级链式哈希 + LRU
- SGLang：Radix tree，token 粒度
- 多模态：图像哈希占位
## 执行
- CUDA Graph（按 batch 预捕获）
- torch.compile、分段图
- Attention 后端：FlashAttention、FlashInfer、FlashMLA
- 采样：top-k / top-p、约束解码
## 扩展
- 新模型接入：模型类、权重加载、注册
- 多 LoRA：SGMV / Punica
- 投机解码：草稿、验证、KV 回滚
- PD 分离：KV connector、传输引擎
## 面试必会的源码路径
- 请求从 API 到调度器到 worker 的完整链路
- 一个 step 内发生了什么
- 请求结束时资源如何释放
"""),
dict(id="mm-dist", title="分布式推理与大规模部署", md="""
# 分布式推理
## 并行策略
- TP：列并行 + 行并行，每层 2 次 all-reduce
- PP：stage、micro-batch、气泡
- DP：多副本，DP-attention
- CP：ring attention、zigzag
- EP：dispatch / combine all-to-all
## 通信
- all-reduce = reduce-scatter + all-gather
- ring vs tree，NVLink vs IB
- 通信量公式与瓶颈判断
- 计算通信重叠（DBO、按层流水）
## MoE 部署
- EPLB 冗余专家
- 节点受限路由
- Grouped GEMM、DeepEP
## 解耦架构
- PD 分离：KV 传输、P/D 配比
- Mooncake：以 KV 为中心的调度
- AF 分离：attention 与专家分开扩
- 异构部署：prefill 算力卡、decode 带宽卡
## DeepSeek 推理系统
- prefill EP32 / decode EP144 量级
- 双 micro-batch 重叠
- MLA + DP-attention
"""),
dict(id="mm-gpu", title="GPU 体系结构与算子开发", md="""
# GPU 与算子
## 硬件
- SM、warp、occupancy
- 寄存器 → 共享内存/L1 → L2 → HBM
- Tensor Core：WGMMA、FP8、FP4
- TMA、thread block cluster
- NVLink / NVSwitch / PCIe
## 性能模型
- roofline、算术强度
- compute / memory / latency / launch bound
- wave quantization、split-K
## 关键算子
- GEMM：分块、流水、swizzle
- GEMV：向量化、warp 规约
- softmax / layernorm / rmsnorm 融合
- FlashAttention 1/2/3、FlashDecoding
- 量化 GEMM：Marlin、FP8 block scale
## 工具
- Nsight Systems：时间线
- Nsight Compute：SOL、stall
- compute-sanitizer：越界与竞争
- torch.profiler
## 编程方式
- CUDA C++、warp shuffle、原子操作
- Triton：block 编程、autotune
- CUTLASS / CuTe
"""),
dict(id="mm-sched", title="GPU 管理调度与云原生平台", md="""
# GPU 调度与云平台
## 设备接入
- device plugin：ListAndWatch / Allocate
- nvidia-container-toolkit
- GPU Operator：驱动、DCGM、MIG manager
- DRA：ResourceClaim
## GPU 共享
- MIG：硬隔离、固定规格
- MPS：共享 SM、弱隔离
- 时间片：无显存隔离
- 软件虚拟化：HAMi、cGPU
## 调度
- Gang：Volcano PodGroup、Kueue 作业准入
- 队列、配额、借用、抢占
- 拓扑感知：NVLink 域、NUMA、RDMA 轨道
- binpack 与 spread
## 弹性与成本
- 按排队 / KV 使用率扩缩容
- 冷启动：镜像、权重分发、预热
- 潮汐复用：在线推理与离线任务
## 可靠性
- XID 错误、ECC、NVLink 错误
- 慢节点检测、自动隔离
- 训练检查点与恢复
## 云产品
- 阿里云：PAI、ACK 灵骏
- 火山引擎：机器学习平台、方舟、EIC
- Google：GKE GPU/TPU、Cloud TPU、XLA
"""),
]

# 12 周计划：每周 15–20 小时（在职可拉长到 16–20 周）
WEEKS = [
dict(w=1, theme="推理基础与性能模型", learn=["Transformer 推理全流程与 shape", "roofline、prefill/decode 瓶颈", "KV Cache 与显存估算", "GPU 体系结构入门"],
     do=["L2 计算器", "手算 3 个模型的 KV 与 TPOT 下界"], read=["《Attention Is All You Need》", "NVIDIA Hopper 架构白皮书（SM 与内存层次部分）"],
     out="能 5 分钟讲清 prefill/decode 差异并当场算 KV"),
dict(w=2, theme="CUDA / Triton 与 FlashAttention", learn=["CUDA 编程模型、合并访存、共享内存", "Triton 基础", "online softmax、FlashAttention 1/2/3、FlashDecoding"],
     do=["L3 三个 kernel", "CUDA 版 softmax + warp shuffle"], read=["FlashAttention 1/2/3 论文", "Triton 官方教程（softmax、layernorm、matmul）"],
     out="白板写出 online softmax 和 FA 的分块循环"),
dict(w=3, theme="vLLM：PagedAttention 与调度", learn=["PagedAttention、block table", "continuous batching、chunked prefill", "V1 调度器、抢占、前缀缓存"],
     do=["L1 跑通 vLLM 并压测", "L5 分页分配器", "读 vLLM V1 调度器与 KV cache manager 源码"], read=["PagedAttention（SOSP'23）", "Orca（OSDI'22）", "Sarathi-Serve（OSDI'24）"],
     out="画出一个请求在 vLLM 里的完整生命周期"),
dict(w=4, theme="SGLang：RadixAttention 与运行时", learn=["RadixAttention、调度策略（默认 FCFS，可选 LPM）、retract", "overlap scheduler", "结构化输出、多模态、TP 下 ViT 复用"],
     do=["L1 跑通 SGLang，与 vLLM 对比", "L5 的 radix cache 部分", "读 SGLang scheduler 与 radix cache 源码"], read=["SGLang 论文（NeurIPS'24）", "SGLang 官方博客（大规模 EP、PD 分离部署）"],
     out="说清 vLLM 与 SGLang 的 5 个实质差异"),
dict(w=5, theme="量化", learn=["LLM.int8、SmoothQuant、AWQ、GPTQ", "FP8（E4M3/E5M2）、MXFP4、NVFP4", "W4A16 kernel 原理、FP8 KV"],
     do=["用 AWQ/GPTQ/FP8 量化同一模型，测精度（自选评测集）和吞吐", "L1 中打开 FP8 KV 重测"], read=["AWQ、GPTQ、SmoothQuant 论文"],
     out="能按场景推荐量化方案并给出自己的实测数字"),
dict(w=6, theme="投机解码与 MTP", learn=["拒绝采样与无损性证明", "Medusa、EAGLE 1/2/3、n-gram、lookahead", "MTP、接受率与加速比、高并发下的收益"],
     do=["L6", "在 SGLang 或 vLLM 打开 EAGLE 投机解码，测不同并发下加速比"], read=["Fast Inference via Speculative Decoding（2023）", "EAGLE 系列论文", "DeepSeek-V3 技术报告（MTP 部分）"],
     out="推导期望产出公式，并解释为什么高并发下收益下降"),
dict(w=7, theme="分布式并行与通信", learn=["Megatron TP、PP、CP、DP", "NCCL 集合通信与算法", "通信量计算与瓶颈判断"],
     do=["L8", "用 TP=1/2/4 部署同一模型，记录延迟与吞吐"], read=["Megatron-LM 论文", "Ring Attention 论文"],
     out="现场算任意配置下的通信量，完成模拟 2"),
dict(w=8, theme="MoE、MLA 与解耦架构", learn=["EP dispatch/combine、EPLB、DeepEP", "MLA 与矩阵吸收、DSA", "PD 分离、Mooncake、AF 分离、DBO"],
     do=["L10（条件允许时）", "手推 MLA 矩阵吸收"], read=["DeepSeek-V2/V3 技术报告", "DeepSeek-V3.2 报告（DSA）", "DistServe（OSDI'24）", "Mooncake（FAST'25）"],
     out="讲清 DeepSeek 推理系统的部署方式，完成模拟 6"),
dict(w=9, theme="Profiling 与稳定性", learn=["Nsight Systems / Compute", "CUDA Graph 原理与坑", "hang、NCCL 超时、OOM 的排查方法"],
     do=["L7", "故意制造 OOM、死锁并排查"], read=["Nsight 官方用户指南", "PyTorch CUDA 内存管理文档"],
     out="完成模拟 3，写一份自己的排查清单"),
dict(w=10, theme="GPU 调度与云原生平台", learn=["device plugin、GPU Operator、DRA", "MIG/MPS/时间片/HAMi", "Volcano、Kueue、拓扑感知、弹性扩缩容"],
     do=["L9 全部步骤"], read=["Kubernetes 设备插件与 DRA 文档", "Volcano、Kueue 文档", "目标公司的云平台技术博客"],
     out="完成模拟 7，能用自己测到的冷启动数字回答弹性问题"),
dict(w=11, theme="系统设计", learn=["LLM Serving 设计框架：澄清 → 估算 → 架构 → 深挖 → 权衡", "MaaS 多租户、模型路由、RAG/Agent 平台"],
     do=["每天一道设计题，按模拟 5 的结构自讲 30 分钟并录音复盘"], read=["Google SRE 书中关于负载均衡与过载的章节"],
     out="完成模拟 5，英文版至少练 2 次"),
dict(w=12, theme="冲刺与定向准备", learn=["把项目用 STAR 写成 3 个 2 分钟故事，每个都带数字", "按目标公司补针对性内容（见下表）"],
     do=["全部模拟面试做一遍并打分", "LeetCode 高频 100 题过一遍"], read=["目标公司近 3 个月的新面经（牛客、一亩三分地）"],
     out="每场模拟面试自评都达到“合格”以上"),
]

COMPANY_FOCUS = [
dict(c="字节跳动", focus="项目深挖（FP8、profile 数字）、GPU 微架构开放题、PagedAttention/前缀缓存、AI Infra 后端基础（GIL、IPC、all-reduce 开销、TP 切分）、LeetCode 中等题。Seed、火山引擎、Data 方向都有推理岗。",
     src=["BD1", "BD2", "BD3", "BD4"]),
dict(c="阿里巴巴 / 阿里云", focus="二面偏真实故障排查（TP + CUDA Graph、多卡通信、数值确定性、KV 传输）；阿里云 AI Infra 也有偏 Agentic RL 训练的方向（verl、奖励设计）。可读 RTP-LLM 公开论文了解阿里自研推理引擎。",
     src=["AL1", "AL2"]),
dict(c="腾讯", focus="混元推理团队一面整场问并行与通信量计算；还会有工程编码题。",
     src=["TX1"]),
dict(c="Google", focus="一亩三分地上近一年 AI/ML Infra 岗位帖子的话题：model serving、LLM 基础、系统设计、流水线并行；题库站点出现：大规模 LLM serving、快/便宜模型选择、多 GPU 矩阵乘、GRPO 流水线并行；MLE 有“实现 MHA 类”。英文表达和系统设计框架很重要。",
     src=["GG1", "GG2", "GG3", "GG4", "GG5", "GG6", "GG7"]),
dict(c="DeepSeek", focus="公开一手面经极少。能确认：单轮 1.5–2 小时、高强度、编程题按背景定制。二手笔试话题：手写 MHA、MoE 通信与负载均衡、PagedAttention 与投机解码、KV 压缩计算。重点准备 DeepSeek 自己的技术报告和开源仓库（FlashMLA、DeepEP、EPLB、3FS 等）。",
     src=["DS1", "DS2", "DS3"]),
dict(c="月之暗面 / 京东 / 其他", focus="月之暗面：推理两阶段、OOM 排查、MHA FLOPs、PagedAttention、FlashAttention、RMSNorm。京东：DeepSeek 部署、tree reduce、Mooncake、EP、PD 分离、GEMM vs GEMV。",
     src=["KM1", "JD1"]),
]
