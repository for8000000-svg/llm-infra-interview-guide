# LLM 推理 / AI Infra 面试指南

整理阿里、字节、蚂蚁、百度、腾讯、美团、Google、DeepSeek 等公司近一年（以 2026 年为主）公开的 **大模型推理、SGLang / vLLM、GPU 管理调度、云平台** 方向面经，做成可以直接用来学习和练手的 HTML 站点：

| 页面 | 内容 |
| --- | --- |
| `docs/index.html` | 首页：统计、用法、说明 |
| `docs/interviewer.html` | **面试场景（一问一答）**：面试官一次问一题，你作答后看参考要点和追问、自评打分；可按面试者还原整场面试，也可按公司、专题随机抽题，或做错题重练；结束给分专题总结，可导出记录 |
| `docs/people.html` | **按面试者**：43 位面试者，每人按轮次和原帖提问顺序排列，保留上下文和追问逻辑 |
| `docs/interview.html` | 按专题的题库：13 个专题、204 道题（第十三章是 25 道资深专题题，带追问链），每题标出处；可按公司、面经原题 / 补充题、难度筛选（可隐藏标为“快速过”的基础题），练习模式隐藏答案；底部是来源表（A/B/C 可信度） |
| `docs/mock.html` | 13 场模拟面试（8 场按面经风格 + 5 场资深模拟：SGLang 源码、MoE 集群设计与成本、事故演练、K8s 多节点平台、行为面；计时、逐题展开、追问、评分标准、浏览器本地自评）+ 15 个实战实验（含 5 个资深实验，代码内嵌） |
| `docs/study-plan.html` | 5 张思维导图（markmap，可缩放折叠，附文字版）、面经覆盖统计、6 周资深版和 12 周完整版学习计划（可勾选进度）、各公司侧重点、面试前一周清单 |

## 在线查看

在仓库 Settings → Pages 里选择 `main` 分支的 `/docs` 目录，即可得到 GitHub Pages 网址。也可以直接下载仓库，用浏览器打开 `docs/index.html`（思维导图需要联网加载 markmap 脚本，离线时会自动显示文字版）。

## 目录结构

```
docs/        生成好的 HTML 页面
interviews/  按面试者整理的 Markdown（每人一个文件，GitHub 上可直接阅读）
scripts/   数据与生成脚本（改内容后运行 python3 scripts/build.py 重新生成）
  sources.py    面经来源（公司、标题、时间、链接、可信度）
  questions.py  题库与答案要点
  extra.py      第二轮扩充的来源、题目、公司侧重和模拟面试
  posts.py      按面试者整理：每篇面经的轮次和提问顺序
  mock.py       模拟面试剧本与实验清单
  plan.py       思维导图、12 周计划、公司侧重
  senior.py     资深级补充：快速过的基础题、资深追问、资深专题、资深模拟、6 周计划、资深实验
  build.py      生成 docs/
labs/      实战实验代码
  kv_calc.py            KV Cache / 显存 / decode 带宽下界计算器
  paged_radix_cache.py  迷你分页 KV 分配器 + Radix 前缀缓存
  spec_decode_toy.py    投机解码拒绝采样验证
  mha_kvcache.py        手写 MHA / GQA + KV Cache（PyTorch）
  triton_kernels.py     Triton：online softmax、LayerNorm、求和
  allreduce_bench.py    NCCL all-reduce 带宽测试（torchrun）
  k8s/                  GPU 时间片、Volcano gang 调度、vLLM 部署、KEDA 按排队扩缩容、LWS 多节点 SGLang、DRA 示例
review/    资深级审查报告（准确性问题清单与修改依据）
```

## 使用建议

1. 先看知识地图，对照自己的薄弱项定计划。
2. 每天在“面试场景”里做一场一问一答：先按面试者还原真实面经，再按公司随机抽题；低分题会进入错题重练。
3. 每周学一个主题，到题库开练习模式自测，再做对应实验。
4. 每两周做一场带追问的剧本模拟；面试前按公司筛选原题集中过一遍。

## 需要知道的局限

- **来源**：只收录实际打开过、或搜索结果直接列出的帖子本身。可信度 A = 一手面经、题目可见；B = 一手但只看到部分或只有话题；C = 二手汇总、转载或真实性无法确认。
- **覆盖不足**：DeepSeek 几乎没有公开一手面经（只能确认流程）；Google 的一亩三分地正文需登录，只拿到话题；GPU 调度 / 云平台方向几乎没有一手面经，第十章大部分是补充题；小红书、知乎不允许程序读取，没能直接收录（“小红书 AI Infra 一面”来自博客园转载）。
- **提问顺序**：多数面经按原帖顺序排列；有些帖子页面只显示一部分，或原帖没写顺序，卡片上会注明“部分原帖顺序”或“顺序未知”。
- **日期**：牛客很多帖子只写月日，年份按帖子编号和内容推断。
- **答案**：答案要点、补充题、模拟面试的追问与评分标准是整理者写的，可能有错，请对照论文和源码核实。
- **实验代码**：`kv_calc.py`、`paged_radix_cache.py`、`spec_decode_toy.py` 已实际运行通过；`mha_kvcache.py`、`triton_kernels.py`、`allreduce_bench.py` 需要 PyTorch / Triton / GPU，整理环境没有这些条件，只做过语法检查，请先跑自测；K8s YAML 需按自己的集群修改镜像和地址。

面经原文版权归原作者所有，本仓库只摘录题目要点并链接原帖。
