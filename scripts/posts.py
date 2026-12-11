# -*- coding: utf-8 -*-
"""按面试者（每篇面经 = 一位面试者的一场或几场面试）重排题目，保留轮次和提问顺序。
每道题：q = 原帖问题（整理者转述），ref = 题库里对应题目的键（专题id-序号，答案取自题库），
ans = 题库里没有对应题时整理者写的答案要点，kind = project / tech / code / chat。
order: "原帖顺序" = 按原帖逐条排列；"部分原帖顺序" = 页面只显示前半段，后半段按专题顺序补齐。
build.py 会把题库里引用了该来源、但这里没列出的题自动补到最后一轮“原帖中的其它题（顺序未知）”。
"""

PROJECT_ANS = ("按“背景 → 目标与指标 → 你负责的部分 → 方案和取舍 → 结果数字 → 没做好的地方”讲。准备好被追问："
               "基线是什么、测试条件（卡型、batch、输入输出长度）、收益里多少来自你、为什么不用另一种方案、线上有没有回归。")
ASK_ANS = "反问建议问具体的：团队负责哪一段推理栈、主要卡型和规模、自研还是基于开源引擎、新人前三个月做什么。"
INTRO_ANS = "1–2 分钟：方向、最相关的一两个项目（各一句话带数字）、为什么想做这个岗位。不要念简历。"

def Q(q, ref=None, ans=None, kind="tech"):
    return dict(q=q, ref=ref, ans=ans, kind=kind)

def P(q):
    return Q(q, ans=PROJECT_ANS, kind="project")

INTRO = Q("自我介绍", ans=INTRO_ANS, kind="chat")
ASK = Q("反问环节", ans=ASK_ANS, kind="chat")

POSTS = [
dict(src="BD1", role="字节 Data AI Infra 实习", order="原帖顺序", rounds=[
  dict(name="一面", qs=[INTRO,
    P("项目开展的流程是什么？你在其中负责哪些工作？"),
    Q("项目用的是什么推理框架？为什么选它？", ref="engine-14"),
    Q("FP8 KV Cache 是怎么设置的？", ref="quant-4"),
    Q("FP8 量化在 prefill 阶段有多少性能收益？", ref="basics-14"),
    Q("用什么工具 profile？怎么定位性能瓶颈？", ref="basics-13"),
    Q("你对 GPU 微架构和 CUDA 了解吗？", ref="gpu-0"),
    Q("在 SM 没有用满的情况下，增大矩阵乘的尺寸，为什么延时会增长？", ref="basics-11"),
    Q("除了 compute bound 和 memory bound，还有哪些 bound？怎么定位？", ref="basics-12"),
    Q("手撕：岛屿数量", ref="coding-0", kind="code"),
    ASK])]),
dict(src="BD2", role="字节校招 AI Infra 后端", order="原帖顺序", rounds=[
  dict(name="面试（帖子未标轮次）", qs=[
    P("项目拷打"),
    Q("大模型推理加速有哪些办法？", ref="quant-0"),
    Q("压缩、量化方法有哪些？量化有什么好处？", ref="quant-1"),
    Q("权重量化、激活量化、KV Cache 量化各有什么好处？", ref="quant-1"),
    Q("KV Cache 原理；了解 PagedAttention 吗？为什么效果好？", ref="engine-0"),
    Q("了解 Prefix Cache 吗？", ref="engine-8"),
    Q("一个 AI 应用（Agent）大致由哪些模块构成？",
      ans="模型调用层（提示词组装、多模型路由）、规划与循环（Agent Loop：思考 → 调工具 → 观察 → 再思考）、工具层（函数调用、MCP 接入、沙箱执行）、记忆（短期上下文、长期向量库/结构化存储）、知识检索（RAG）、状态与持久化（可恢复的执行）、安全（权限、审计、输出过滤）、评测与可观测性（链路追踪、成本统计）。"),
    Q("手撕：环上 0–9 共 10 个点，从 0 出发每步顺/逆时针走一格，n 步回到 0 的走法数", ref="coding-1", kind="code")])]),
dict(src="BD3", role="字节 AI Infra 实习", order="原帖顺序", rounds=[
  dict(name="面试（帖子未标轮次）", qs=[
    P("项目拷打"),
    Q("解释 Python 的全局解释器锁（GIL）", ref="gpu-10"),
    Q("Python 不同进程之间如何通信？", ref="gpu-10"),
    Q("all-reduce 的通信开销是多少？具体怎么算？", ref="dist-2"),
    Q("了解 tensor.view 和 tensor.contiguous 吗？", ref="gpu-11"),
    Q("张量并行里先列切和先行切有什么区别？", ref="dist-0"),
    Q("手撕：数值的整数次方", ref="coding-2", kind="code"),
    Q("手撕：graph fusion", ref="coding-3", kind="code")])]),
dict(src="BD4", role="字节 AI Agent 研发（AI 算力基础设施，Agent Infra / Runtime），27 秋招", order="原帖顺序", rounds=[
  dict(name="面试（帖子只写“这一轮”）", qs=[INTRO, P("项目经历（帖子未展开）"),
    Q("什么是 Agent Loop？构造一个 Agent Loop 需要哪些模块？",
      ans="Agent Loop：模型根据当前上下文决定下一步（直接回答或调用工具）→ 执行工具 → 把结果写回上下文 → 重复，直到结束条件（得到答案、步数/预算上限、需要人工确认）。模块：上下文与提示词管理、工具注册与调用（参数校验、超时、重试）、执行沙箱、记忆、状态持久化（可中断恢复）、终止与安全策略、日志追踪。"),
    Q("Agent Harness 最重要要解决什么问题？",
      ans="让模型的决策能可靠、安全地落地执行：工具调用的隔离与权限、长任务的状态持久化与断点恢复、上下文窗口管理（压缩、摘要）、错误处理与重试、可观测和可复现。核心是把不确定的模型输出包在确定的执行框架里。"),
    Q("了解哪些 Agent 框架？LangChain 和 LangGraph 的区别与关系？用 LangChain 构建 Agent 有哪些模块？",
      ans="LangChain 提供模型、提示词模板、工具、检索、记忆等组件和链式组合；LangGraph 是同一团队做的基于状态图的编排层，用节点和边显式描述循环、分支和持久化状态，适合复杂、可恢复的 Agent。LangChain 构建 Agent 的模块：LLM/ChatModel、Prompt、Tools、Agent（决策逻辑）、AgentExecutor（循环执行）、Memory、Retriever。其它框架：LlamaIndex、AutoGen、CrewAI、OpenAI Agents SDK 等。"),
    Q("Agent Memory 通常怎么分类？",
      ans="按时间：短期（当前会话上下文）与长期（跨会话）。按内容：情景记忆（发生过的事件）、语义记忆（事实知识）、程序记忆（技能和做事方式）。实现上：上下文窗口、摘要、向量检索、结构化存储（KV/数据库）。"),
    Q("对 MCP 了解多少？它主要解决什么问题？了解 Skill 吗？",
      ans="MCP（Model Context Protocol）是一套让模型应用以统一方式接入外部工具和数据源的协议（客户端/服务端，暴露 tools、resources、prompts），解决每个应用和每个工具都要单独对接的 M×N 问题。Skill 一般指打包好的指令、脚本和资源，让 Agent 在需要时加载特定能力。"),
    Q("对 E2B 了解多少？用过 E2B SDK 或类似沙箱方案吗？",
      ans="E2B 提供云端隔离沙箱（基于轻量虚拟机），让 Agent 安全地执行代码、操作文件。类似方案：Docker/gVisor/Firecracker 自建沙箱、各云厂商的代码解释器服务。要点：隔离级别、启动延迟（快照/预热池）、资源限制、网络与文件权限、会话保持。"),
    Q("平时主要用 Golang 吗？用过 MySQL、Redis 吗？", ans="如实回答，并准备一个真实使用场景（例如用 Redis 做缓存或限流、MySQL 存任务状态）以及遇到的问题。", kind="chat"),
    Q("MySQL 的四种事务隔离级别？",
      ans="读未提交、读已提交、可重复读（InnoDB 默认，配合 MVCC 和间隙锁基本避免幻读）、串行化。依次解决脏读、不可重复读、幻读。"),
    Q("从逻辑角度 MySQL 有哪些索引？除了主键还用过哪些？唯一索引能插入多个 NULL 吗？",
      ans="主键索引、唯一索引、普通索引、联合索引、全文索引（物理上分聚簇和二级索引）。InnoDB 的唯一索引允许多个 NULL，因为 NULL 之间不相等。"),
    Q("哪些情况会导致索引失效？联合索引什么时候失效？",
      ans="对索引列做函数或运算、隐式类型转换、前导模糊匹配（LIKE '%x'）、OR 连接的条件里有非索引列、优化器判断全表扫描更快。联合索引：不满足最左前缀、中间列用了范围查询后其右侧列无法再用于定位。"),
    Q("手撕：LRU Cache，并讲解题思路", ref="coding-4", kind="code"),
    ASK])]),
dict(src="AL1", role="阿里 AI Infra", order="原帖顺序（只看到二面摘要）", rounds=[
  dict(name="二面", qs=[
    Q("TP 并行加 CUDA Graph 的场景下出现稳定性和超时问题，排查思路是什么？", ref="stability-0"),
    Q("怎么用最小复现（TP=2）定位？TP=1 与更大 TP 的表现差异说明什么？", ref="stability-1"),
    Q("CUDA Graph 是触发条件还是根本原因？", ref="stability-2"),
    Q("多卡通信双方怎么准确判断缓冲区状态？", ref="stability-3"),
    Q("常规通信路径复现不了、只有特定路径报错时怎么分析？", ref="stability-4")])]),
dict(src="AL2", role="阿里云 AI Infra（政企，偏工程，Agentic RL）", order="原帖顺序（摘要）", rounds=[
  dict(name="一面（2026-08-23，90 分钟）", qs=[
    Q("面试前：根据简历定制的三道题，40 分钟内三选二作答（下面三题是帖子里提到的方向）", ans="提前把简历上每个项目可能被出成题的点准备好：奖励设计、训练框架、数据构造。作答时先写思路和取舍，再写细节。", kind="chat"),
    INTRO, P("实习经历与项目交流（第一段实习为何时间较短等）"),
    Q("讲解题目思路：过程奖励与结果奖励的区别与偏差处理", ref="rl-0"),
    Q("讲解题目思路：多轮对话 RL 的奖励设计与用户模拟器", ref="rl-1"),
    Q("讲解题目思路：verl 的 AgentLoop 设计", ref="rl-2")])]),
dict(src="TX1", role="腾讯混元 AI Infra（推理）", order="原帖顺序", rounds=[
  dict(name="一面 · 张量并行", qs=[
    Q("线性层、Attention、FFN 分别怎么做张量切分？列并行、行并行的切分逻辑和通信位置？", ref="dist-0"),
    Q("列并行切的是输入维度还是输出维度？行并行怎么切？", ref="dist-0"),
    Q("QKV 怎么做张量并行？Attention 头怎么分配到各卡？", ref="dist-0"),
    Q("FFN 两层怎么搭配切分？为什么工程上常把列并行和行并行组合使用？", ref="dist-0"),
    Q("TP 规模越大，推理一定越快吗？", ref="dist-1")]),
  dict(name="一面 · 集合通信", qs=[
    Q("TP 里 All-Reduce、Reduce-Scatter、All-Gather 各自作用？通信量怎么算？", ref="dist-2"),
    Q("给定张量形状，算出通信字节数；TP=2 和 TP=4 通信上有什么变化？", ref="dist-2"),
    Q("通信量与 batch、序列长度、hidden size 是什么关系？怎么判断系统已经进入通信瓶颈？",
      ans="TP 每层两次 all-reduce，每次数据量 = B×s×h×字节数，与 B、s、h 都成正比，与 TP 度基本无关（每卡发送约 2(N−1)/N 倍）。判断通信瓶颈：nsys 时间线上 NCCL kernel 占比高、计算 kernel 在等通信；增大 TP 后延迟不降反升；实测 busbw 接近链路上限；把通信换成空操作后时间显著下降。")]),
  dict(name="一面 · 数据并行", qs=[
    Q("DP 和 TP 的核心差异？什么场景优先扩 DP？", ref="dist-3"),
    Q("DP 是不是每卡一份完整模型？为什么能提升吞吐？能降低单请求延迟吗？单卡放不下模型能靠 DP 解决吗？", ref="dist-3"),
    Q("线上推理的 DP 和训练的 DP 实现有什么区别？",
      ans="训练 DP 每步要同步梯度（all-reduce），副本之间强耦合；推理 DP 通常是多个独立副本加负载均衡，副本间不通信（除非是 MoE 的 DP-attention + EP，此时 attention 部分 DP、专家部分跨卡通信）。推理 DP 的难点在路由：按前缀缓存命中、负载、KV 占用分发请求。")]),
  dict(name="一面 · 流水线并行", qs=[
    Q("PP 如何切分模型？为什么落地难？Stage 怎么划分？", ref="dist-4"),
    Q("micro-batch 是什么？气泡怎么来的？怎么减少？", ref="dist-4"),
    Q("各 stage 负载不均怎么办？为什么 PP 通常会拉高请求延迟？", ref="dist-4"),
    Q("你自己实现过流水线并行吗？", ans="如实回答。没做过可以说清楚自己理解的最小实现：按层切分到多个进程、用 send/recv 传激活、1F1B 调度，并说明打算如何验证（与单卡结果对齐、测气泡比例）。", kind="chat")]),
  dict(name="一面 · 上下文并行", qs=[
    Q("CP 为什么适合长文本？序列切开后跨卡 Attention 怎么算？", ref="dist-5")]),
  dict(name="一面 · 工程编码", qs=[
    Q("实现 QQ 空间好友动态推荐链路（数据管理、行为仿真、打分排序、TopN）", ref="coding-7", kind="code")])]),
dict(src="KM1", role="月之暗面 LLM 社招", order="原帖顺序", rounds=[
  dict(name="一面", qs=[INTRO, P("项目细节（约 40 分钟，帖子未记录具体问题）"),
    Q("大模型推理分哪两个阶段？各自关注什么？", ref="basics-0"),
    Q("推理出现 OOM 怎么排查？", ref="basics-5"),
    Q("输入 (b, s, h)，估算 MHA 的计算量", ref="basics-3"),
    Q("vLLM 的 PagedAttention 原理", ref="engine-0"),
    Q("FlashAttention 原理", ref="attn-5"),
    Q("为什么 RMSNorm 在大模型里比 LayerNorm 常见？", ref="basics-9")])]),
dict(src="JD1", role="京东大模型推理算法", order="原帖顺序（一面是作者记下的未答出点）", rounds=[
  dict(name="一面 · 知识点", qs=[
    Q("DeepSeek 是怎么部署的？", ref="dist-16"),
    Q("Tree reduce 和 ring reduce 的区别", ref="dist-13"),
    Q("Mooncake", ref="dist-10"),
    Q("EP 的 dispatch / combine", ref="dist-6"),
    Q("PD 分离；DeepSeek 的 dual pipeline 与 chunked prefill", ref="dist-9"),
    Q("多卡分布式训练与推理", ref="dist-17"),
    Q("GEMM 和 GEMV 的实现与优化区别", ref="gpu-2"),
    Q("Continuous batching", ref="engine-5"),
    Q("Chunked prefill", ref="engine-6"),
    Q("Offloading：资源不足时卸载暂时用不到的 KV 或未激活的专家", ref="dist-15"),
    Q("GPU 命中率（缓存命中）怎么看、怎么提高？",
      ans="可以理解为两层：GPU 内部 L1/L2 缓存命中率（ncu 的 memory workload 分析，靠合并访问、分块复用、调整访问顺序提高），和推理系统的前缀缓存 / KV 缓存命中率（请求路由按前缀亲和、合理的淘汰策略、多级缓存）。回答时先问清面试官指哪一种。")]),
  dict(name="一面 · 场景题", qs=[
    Q("分布式部署时 IO bound 怎么解决？", ref="dist-14"),
    Q("DeepSeek MoE 部署中 EP 和 TP 的优劣", ref="dist-6")]),
  dict(name="二面", qs=[
    Q("为什么有 KV Cache？为什么没有 Q Cache？", ref="basics-6"),
    Q("CUDA 方面除了 GEMM 还做过哪些优化或开发？", ref="gpu-3"),
    Q("学这些内容用了多久？以后的规划？", ans="说清楚学习路径和投入时间，给出能证明深度的产出（读过的源码、写过的 kernel、实验数据）。规划与岗位方向一致。", kind="chat")])]),
dict(src="X1", role="AI Infra 推理方向日常实习（公司未注明）", order="部分原帖顺序", rounds=[
  dict(name="面试", qs=[P("实习经历拷打"),
    Q("Encoder-only、Decoder-only、Encoder-Decoder 的优缺点和代表模型", ref="basics-8"),
    Q("Prefill / decode，结合 roofline 讲", ref="basics-0"),
    Q("NVIDIA 基础：grid、block、thread、warp、内存层次", ref="gpu-0")])]),
dict(src="X2", role="AI Infra（公司未注明，“攒人品版”）", order="部分原帖顺序", rounds=[
  dict(name="算法题部分", qs=[
    Q("手撕内存池，支持 new Foo[] / delete[]", ref="gpu-14", kind="code"),
    Q("C++ 怎么比较两个 float 是否相等？", ref="gpu-13"),
    Q("LRU", ref="coding-4", kind="code"),
    Q("岛屿个数", ref="coding-0", kind="code"),
    Q("二叉树层序遍历、汉明重量、K 覆盖区间", ref="coding-6", kind="code")])]),
dict(src="X3", role="大模型推理（某互联网二线公司，46 题）", order="部分原帖顺序", rounds=[
  dict(name="面试", qs=[INTRO,
    Q("了解 KV Cache 吗？简单介绍", ref="engine-0"),
    Q("KV Cache 大小怎么算？", ref="basics-2"),
    Q("MHA 和 GQA 的区别？GQA 下 KV Cache 能减少多少？", ref="attn-0"),
    Q("DeepSeek-V3 的注意力机制（MLA）", ref="attn-1")])]),
dict(src="X4", role="AI Infra 小厂实习", order="原帖顺序", rounds=[
  dict(name="面试（帖子未标轮次）", qs=[
    Q("vLLM 中 schedule 的具体流程", ref="engine-3"),
    Q("vLLM 中请求被抢占后怎么处理？", ref="engine-4"),
    Q("投机采样里草稿模型和主模型怎么交互？vLLM 和 SGLang 实现的区别？", ref="spec-0"),
    Q("GPTQ 和 SmoothQuant 的原理", ref="quant-2"),
    Q("DeepSeek-V3 的 EPLB 在推理中的应用", ref="dist-7"),
    Q("MLA 在 prefill 和 decode 的计算复杂度差异；了解矩阵吸收吗？", ref="attn-2"),
    Q("DeepSeek-V3.2 的创新点", ref="attn-4"),
    Q("SGLang 开 TP 时，多模态模型里 ViT 的图像 embedding 怎么在多进程间高效复用？", ref="engine-12")])]),
dict(src="X5", role="AI Infra / 数据岗（公司未注明，部分付费）", order="部分原帖顺序", rounds=[
  dict(name="工程 / 部署 / Infra", qs=[
    Q("vLLM 的核心优化是什么？", ref="engine-15"),
    Q("模型量化和蒸馏的区别", ref="quant-8"),
    Q("端侧部署的挑战",
      ans="算力、内存和功耗都受限，内存带宽尤其小；需要低比特量化（4bit 甚至更低）、小模型或蒸馏、算子针对 NPU/GPU/CPU 专门优化；碎片化的硬件和推理框架（llama.cpp、MLC、厂商 SDK）；发热降频；模型更新分发；隐私与离线能力是主要收益。"),
    Q("分布式训练的常见策略", ref="dist-17"),
    Q("GPU 显存怎么优化？", ref="basics-4"),
    Q("推理服务的限流和兜底", ref="stability-6"),
    Q("私有化部署的取舍；模型缓存怎么设计？", ref="sysdesign-5"),
    Q("用过哪些推理框架？", ref="engine-14"),
    Q("量化（INT8/INT4/FP8）原理；量化后的坑怎么规避？", ref="quant-6")]),
  dict(name="Token / 上下文 / 推理", qs=[
    Q("Token 是什么？怎么计费？", ref="sysdesign-6"),
    Q("KV Cache 的原理和作用", ref="engine-0"),
    Q("长上下文的注意力稀释；为什么标称上下文用到 60–70% 就开始下降？", ref="attn-10"),
    Q("用户点“停止生成”怎么立即终止推理、释放资源？流式中断重连怎么恢复？", ref="stability-7")])]),
dict(src="ZY1", role="卓驭科技 机器学习平台工程师", order="原帖顺序（概括）", rounds=[
  dict(name="一面（无八股、无代码题）", qs=[P("简历项目细问（交流式）"),
    Q("推理加速方案怎么选？", ref="engine-14"),
    Q("推理框架怎么选？vLLM、DeepSpeed-MII、SGLang 的体验", ref="engine-10"),
    Q("模型变大后会遇到哪些瓶颈？", ref="sched-0")])]),
dict(src="SH1", role="上海 AI Lab（后训练框架）", order="原帖顺序（摘要）", rounds=[
  dict(name="一面", qs=[P("项目追问（不算深入）"),
    Q("PPO、GRPO、DAPO 有什么区别？", ref="rl-5"),
    Q("了解 vLLM 和 SGLang 的实现原理吗？", ref="engine-10"),
    Q("ms-swift 和 verl 各自的设计优劣", ref="rl-2"),
    Q("如果要做多模型后训练任务，训练框架怎么设计？",
      ans="把角色（actor、critic、reward、reference、rollout 引擎）抽象成可独立放置和扩缩的 worker；rollout 用推理引擎（vLLM/SGLang）并支持权重热更新；训练用 FSDP/Megatron；控制器统一编排数据流（single-controller 如 verl 的 HybridFlow）；支持共置（同卡切换训练/推理以省显存）与分离部署；异步 rollout 处理长尾；数据与检查点管理、可观测性。")])]),
dict(src="ANT1", role="蚂蚁 AI Infra 暑期实习", order="原帖顺序（按此前完整读到的内容）", rounds=[
  dict(name="一面", qs=[INTRO, P("讲实习中解决过的问题（算子优化、量化、图优化）"),
    Q("怎么判断一个算子需不需要优化？", ref="gpu-21"),
    Q("一个没量化的模型，你怎么推进量化？", ref="engine-18"),
    Q("AWQ 多了量化反量化，为什么还能加速？", ref="quant-9"),
    Q("自己写的 timing 插件和 Nsight Systems / Compute 有什么区别？", ref="gpu-21"),
    Q("不同模型部署时量化方案有什么差异？", ref="quant-10"),
    Q("图优化怎么选、流程是怎样的？动态图转静态图再融合有什么开销？", ref="gpu-22"),
    Q("vLLM 的调度和 KV 管理；读过 KV Cache 量化的论文吗？", ref="attn-11"),
    Q("长轮次对话出现 OOM 或随机崩溃怎么排查？", ref="stability-9"),
    Q("手撕：复制带随机指针的链表", ref="coding-8", kind="code")])]),
dict(src="ANT2", role="蚂蚁 AI Infra 暑期实习", order="原帖顺序（按此前完整读到的内容）", rounds=[
  dict(name="二面", qs=[
    P("项目深挖：单算子替换成高性能库、多轮推理随机崩溃/OOM、算子融合"),
    Q("提升推理链路最有效的方式是什么？差距来自软件生态还是硬件上限？", ref="quant-0"),
    Q("怎么判断算子适合融合？依赖关系怎么看？", ref="gpu-22"),
    Q("profiling 时你看哪些东西？", ref="gpu-21"),
    Q("W8A8 和 W4A16 怎么选？为什么 4bit 权重时激活保持高精度？均匀和非均匀量化？", ref="quant-10"),
    Q("CUDA 脑暴：0–9 十个桶的直方图，从朴素版一路优化", ref="gpu-17", kind="code")])]),
dict(src="MT1", role="美团北斗 AI Infra 校招", order="原帖顺序（按此前完整读到的内容）", rounds=[
  dict(name="面试", qs=[
    Q("Transformer 和 RNN 相比的优势？参数和计算主要在哪？", ref="basics-15"),
    Q("CUDA core 和 Tensor Core 的区别；用过的 GPU 显存和带宽", ref="gpu-16"),
    Q("量化和量化算子", ref="quant-5"),
    Q("PD 分离", ref="dist-23"),
    Q("PagedAttention", ref="engine-0"),
    Q("手撕：K 个一组翻转链表", ref="coding-9", kind="code"),
    Q("手撕 CUDA：prefix sum kernel 并优化", ref="gpu-18", kind="code"),
    Q("手撕 CUDA：GEMM kernel 并优化", ref="gpu-19", kind="code")])]),
dict(src="BDU1", role="百度 AI Infra 实习", order="原帖顺序（按此前完整读到的内容）", rounds=[
  dict(name="一面", qs=[
    Q("FusedAttention 怎么实现？", ref="attn-14"),
    Q("FlashAttention 原理和数学推导", ref="attn-15"),
    Q("RMSNorm 和 LayerNorm 的区别", ref="basics-9"),
    Q("现场设计一个灵活高效的显存分配器", ref="gpu-20"),
    Q("Llama 有多少个 FC 层？Llama2 推理流程和每层算子", ref="basics-16"),
    Q("C++11、智能指针、模板成员函数、左右值", ref="coding-13"),
    Q("CUDA 编程方式；Tensor Core 和 CUDA Core 的区别", ref="gpu-16"),
    Q("手撕：LC128 最长连续序列、LC340", ref="coding-10", kind="code")])]),
dict(src="X6", role="AI Infra 人才库（公司未注明）", order="原帖顺序", rounds=[
  dict(name="面试", qs=[
    Q("给定训练 token 数，估算完整训练时间", ref="basics-17"),
    Q("Prefill 和 Decode 阶段各有哪些优化技术？", ref="quant-0"),
    Q("Two-batch overlap 是什么？什么时候反而拖慢？", ref="dist-22"),
    Q("Megatron-LM 里有哪些通信优化？",
      ans="TP 的 sequence parallel（把 all-reduce 拆成 reduce-scatter + all-gather，让 LayerNorm/Dropout 也按序列切开省显存）；梯度 all-reduce 与反向计算重叠（按 bucket 提前发）；分布式优化器（reduce-scatter 梯度、all-gather 参数）并与计算重叠；PP 的 interleaved 1F1B 减少气泡、P2P 通信与计算重叠；TP 通信与 GEMM 重叠（如 userbuffers / TP comm overlap）；MoE 的 all-to-all 重叠。"),
    Q("既然多机 PD 分离有 KV 传输开销，为什么还要做？", ref="dist-23"),
    Q("为什么预训练和后训练之间 Muon 和 AdamW 不能混用？",
      ans="帖子里的说法是不宜混用。常见解释：两种优化器把参数推向不同性质的解（Muon 对矩阵参数做正交化更新，更新的谱结构与 AdamW 不同），预训练用一种、微调换另一种时，学习率尺度和更新几何不匹配，容易损失预训练学到的结构或不稳定。Moonshot 的 Muon 报告也观察到优化器不一致时微调效果变差。属于前沿问题，答出“更新几何不同、需要重新调尺度、有实验证据”即可，不必绝对化。"),
    Q("怎么看跨 SM 的 PD 分离和 AF 分离？", ref="dist-23"),
    Q("CUDA 全局内存和共享内存访问要注意什么？", ref="gpu-24"),
    Q("DeepSeek-V3 的关键优化有哪些？",
      ans="模型侧：MLA 压缩 KV、DeepSeekMoE（细粒度专家 + 共享专家）、无辅助损失的负载均衡、MTP。训练侧：FP8 混合精度训练（细粒度分块缩放）、DualPipe 双向流水让计算和 EP 通信重叠、优化的跨节点 all-to-all。推理侧：PD 分离、大规模 EP、EPLB 冗余专家、MTP 投机解码。"),
    Q("DeepSeek 的 DSA、NSA 和 MoBA 的区别", ref="attn-13"),
    Q("NCCL 通信原语；all-reduce 更新参数要几步通信？", ref="dist-26"),
    Q("小数据量时 NVSHMEM（直接读对端显存再本地归约）比 ring all-reduce 好在哪？", ref="dist-26"),
    Q("超长序列训练的并行方案怎么设计？", ref="dist-18"),
    Q("一个 Ampere 上的算子移植到 Hopper，你会升级哪些部分？", ref="gpu-23")])]),
dict(src="ZP1", role="智谱 AI Infra", order="原帖顺序", rounds=[
  dict(name="一面", qs=[P("实习经历追问（做过 VLA 模型量化）"),
    Q("MinMax 和 Percentile 两种校准方法的区别", ref="quant-11"),
    Q("还了解哪些校准算法？（KL 散度、MSE）", ref="quant-11"),
    Q("你用过 SmoothQuant 和 AWQ：按量化粒度讲清 SmoothQuant 具体做了什么", ref="quant-12")])]),
dict(src="BDU2", role="百度 AI Infra（转载）", order="原帖顺序（转载）", rounds=[
  dict(name="二面", qs=[
    Q("PCP（上下文并行）用 AllGather 有什么问题？Ring Attention 怎么 overlap？", ref="dist-18"),
    Q("你说 TTFT 有 40% 收益，配置是什么？扩大 TP 的通信代价？", ref="dist-21"),
    Q("CP 按 token 切分时怎么做负载均衡？", ref="dist-18"),
    Q("CPP（chunked prefill + PP）如何协同、气泡怎么来？PP 和 TP 怎么选？CPP 用于 PD 分离还是混部？", ref="dist-20"),
    Q("P95 / P99 是什么？", ref="sysdesign-9"),
    Q("MTP 原理；什么时候关掉？", ref="engine-20"),
    Q("FlashAttention 的 online softmax，Q 和 KV 怎么切？", ref="attn-15"),
    Q("DeepSeek-V3.2 / V4 的架构（稀疏注意力、滑窗、KV 压缩）", ref="attn-13"),
    Q("Prefix cache；PD 分离和 chunked prefill 的关系；TBO 和 DP；continuous batching", ref="dist-22")])]),
dict(src="XHS1", role="小红书 AI Infra（转载）", order="原帖顺序（转载）", rounds=[
  dict(name="一面", qs=[
    Q("AllGather 和 Ring Attention 两种 CP 实现怎么选？", ref="dist-18"),
    Q("PCP 从 2 到 4 开销怎么变？", ref="dist-19"),
    Q("为什么长上下文（256K）选 CPP 而不是 PCP？PP16 怎么负载均衡？LM head 为什么放在最后一个 PP rank？", ref="dist-20"),
    Q("手撕：最大连续子数组和", ref="coding-11", kind="code")])]),
dict(src="MM1", role="MiniMax 大模型算法（转载）", order="原帖顺序（转载）", rounds=[
  dict(name="二面", qs=[
    Q("64×A100 训 70B 怎么选并行？ZeRO-3 长序列吞吐骤降怎么设计实验？", ref="dist-24"),
    Q("慢节点对 Ring All-Reduce 尾延迟的影响", ref="dist-25"),
    Q("10B 实时对话 P99 不达标，量化/连续批/PagedAttention/KV 淘汰的调参顺序", ref="stability-10"),
    Q("块大小 × 批大小 × P99 × 碎片的实验矩阵怎么设计？", ref="stability-10"),
    Q("MoE 负载不均怎么诊断？", ref="dist-8")])]),
dict(src="XAI1", role="xAI ML/Infra Engineer", order="原帖顺序（第二轮细节隐藏）", rounds=[
  dict(name="第一轮 · 编程", qs=[Q("补全 starter code：DP 和 FSDP 两种分布式矩阵乘（队列模拟通信，np.allclose 验证）", ref="dist-27", kind="code")]),
  dict(name="第二轮 · 深挖 + 现场编程", qs=[P("过往项目深挖"),
    Q("现场实现张量操作（细节未公开）", ref="coding-12", kind="code")])]),
]
