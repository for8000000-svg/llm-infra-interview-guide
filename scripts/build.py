# -*- coding: utf-8 -*-
"""把 scripts/ 里的数据生成 docs/ 下的静态 HTML。用法：python3 scripts/build.py"""
import html, json, os, re, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import sources, questions, mock, plan, extra, posts, senior  # noqa: E402

SOURCES = dict(sources.SOURCES); SOURCES.update(extra.EXTRA_SOURCES)
CRED_TEXT = sources.CRED_TEXT
SECTIONS = [dict(s, items=[dict(it) for it in list(s["items"]) + extra.EXTRA_ITEMS.get(s["id"], [])]) for s in questions.SECTIONS]
# 资深级调整（见 review/senior-review.md）：标出偏初级的题、给已有题追加“资深追问”、新增资深专题
def _find(sec, prefix):
    hits = [it for s in SECTIONS if s["id"] == sec for it in s["items"] if it["q"].startswith(prefix)]
    assert len(hits) == 1, (sec, prefix, len(hits))
    return hits[0]
for _sec, _p in senior.JUNIOR:
    _find(_sec, _p)["level"] = "basic"
for _sec, _p, _html in senior.ADDONS:
    _it = _find(_sec, _p)
    _it["ans"] = _it["ans"] + "<p><b>资深追问：</b>%s</p>" % _html
SECTIONS.append(dict(senior.SECTION, items=[dict(it) for it in senior.SECTION["items"]]))
MOCKS = list(mock.MOCKS) + extra.EXTRA_MOCKS + senior.MOCKS
LABS = mock.LABS + senior.LABS
FOCUS = list(plan.COMPANY_FOCUS) + extra.EXTRA_FOCUS
UPDATED = "2026-12-11"

# ---------- 校验 ----------
bad = []
for s in SECTIONS:
    for it in s["items"]:
        bad += [x for x in it["src"] if x not in SOURCES]
for m in MOCKS:
    bad += [x for x in m["style_src"] if x not in SOURCES]
for f in FOCUS:
    bad += [x for x in f["src"] if x not in SOURCES]
assert not bad, "未知来源 id: %s" % sorted(set(bad))
for lab in LABS:
    for f in lab["files"]:
        assert os.path.exists(os.path.join(ROOT, f)), f

e = html.escape

def companies_of(src):
    out = []
    for x in src:
        c = SOURCES[x]["company"]
        if c not in out:
            out.append(c)
    return out

CSS = """
:root{--bg:#fbfaf7;--fg:#1f2328;--muted:#5f6670;--line:#e3e0d8;--card:#fff;--acc:#b4532a;--acc2:#2f6f6a;--tag:#f1ede4;--real:#2f6f6a;--add:#8a6d1f}
@media (prefers-color-scheme:dark){:root{--bg:#16181b;--fg:#e6e3dc;--muted:#a3a7ad;--line:#2d3136;--card:#1d2024;--acc:#e08a5f;--acc2:#6fb8b0;--tag:#272b30;--real:#6fb8b0;--add:#d8b75a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.7 -apple-system,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",system-ui,sans-serif}
a{color:var(--acc)}code,pre{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.9em}
pre{background:var(--tag);padding:12px;border-radius:8px;overflow:auto;line-height:1.45}
header.top{position:sticky;top:0;z-index:10;background:var(--bg);border-bottom:1px solid var(--line)}
header.top nav{max-width:1100px;margin:auto;display:flex;gap:18px;align-items:center;padding:10px 20px;flex-wrap:wrap}
header.top nav a{text-decoration:none;color:var(--fg);font-weight:500}header.top nav a.on{color:var(--acc)}
header.top nav .brand{font-weight:700;margin-right:auto}
main{max-width:1100px;margin:auto;padding:24px 20px 80px}
h1{font-size:1.9em;line-height:1.3;margin:.2em 0 .4em}h2{margin-top:2em;padding-bottom:.3em;border-bottom:1px solid var(--line)}
.lead{color:var(--muted);font-size:1.05em}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:12px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
.stat{font-size:2em;font-weight:700;color:var(--acc)}
.tag{display:inline-block;background:var(--tag);border-radius:999px;padding:0 9px;font-size:.78em;margin:2px 4px 2px 0;color:var(--muted);text-decoration:none}
.tag.real{color:var(--real);border:1px solid var(--real)}.tag.add{color:var(--add);border:1px solid var(--add)}
.tag.cA{color:var(--real)}.tag.cC{opacity:.8}
.q{border-left:3px solid var(--line);padding:6px 0 6px 14px;margin:14px 0}.q.real{border-color:var(--real)}.q.add{border-color:var(--add)}
.q .qt{font-weight:600}.q details summary{cursor:pointer;color:var(--acc);font-size:.92em;margin-top:4px}
.q .ans{padding:8px 0 0}.hideans .q details{display:none}
.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;position:sticky;top:52px;z-index:5}
.toolbar input,.toolbar select{font:inherit;padding:4px 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg)}
.toc{columns:2;column-gap:30px}.toc a{display:block;text-decoration:none}
table{border-collapse:collapse;width:100%;font-size:.92em}th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
.note{background:var(--tag);border-radius:8px;padding:10px 14px}
.step{border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin:10px 0;background:var(--card)}
.step.hidden{display:none}.step .meta{color:var(--muted);font-size:.85em}
.timer{font-variant-numeric:tabular-nums;font-size:1.4em;font-weight:700}
button{font:inherit;border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:6px;padding:4px 12px;cursor:pointer}
button.pri{background:var(--acc);color:#fff;border-color:var(--acc)}
.markmap{position:relative;height:560px;border:1px solid var(--line);border-radius:10px;background:var(--card);margin:10px 0}
.markmap>svg{width:100%;height:100%}
.week{display:grid;grid-template-columns:70px 1fr;gap:10px}.week .wn{font-weight:700;color:var(--acc)}
.done{opacity:.55}ul.tight{margin:.2em 0;padding-left:1.2em}
.bar{height:10px;background:var(--tag);border-radius:5px;overflow:hidden;display:flex}.bar span{display:block;height:100%}
footer{color:var(--muted);font-size:.85em;margin-top:60px;border-top:1px solid var(--line);padding-top:14px}
@media (max-width:700px){.toc{columns:1}.toolbar{top:0;position:static}}
"""

NAV = [("index.html", "首页"), ("interviewer.html", "面试场景（一问一答）"), ("people.html", "按面试者"), ("interview.html", "按专题"), ("mock.html", "模拟面试与实战"), ("study-plan.html", "知识地图与学习计划")]

def page(fname, title, body, extra_head="", extra_js=""):
    nav = "".join('<a href="%s"%s>%s</a>' % (h, ' class="on"' if h == fname else "", t) for h, t in NAV)
    return """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>%s · LLM 推理 / AI Infra 面试指南</title>
<style>%s</style>%s</head><body>
<header class="top"><nav><span class="brand">LLM 推理 / AI Infra 面试指南</span>%s</nav></header>
<main>%s
<footer>更新于 %s。内容为个人学习整理，面经题目来自公开帖子并标注出处；答案要点、补充题、模拟面试的追问与评分标准为整理者所写，可能有错，欢迎对照原始资料。</footer>
</main>%s</body></html>""" % (e(title), CSS, extra_head, nav, body, UPDATED, extra_js)

def src_tags(src):
    out = []
    for x in src:
        s = SOURCES[x]
        out.append('<a class="tag c%s" href="interview.html#src-%s" title="%s · %s">%s·%s</a>' % (
            s["cred"], x, e(s["title"]), e(CRED_TEXT[s["cred"]]), e(s["company"]), x))
    return "".join(out)

# ---------- 统计 ----------
n_real = sum(1 for s in SECTIONS for it in s["items"] if it["src"])
n_add = sum(1 for s in SECTIONS for it in s["items"] if not it["src"])
n_q = n_real + n_add
used = set(x for s in SECTIONS for it in s["items"] for x in it["src"]) | set(x for m in MOCKS for x in m["style_src"])
company_q = Counter()
for s in SECTIONS:
    for it in s["items"]:
        for c in companies_of(it["src"]):
            company_q[c] += 1
src_by_cred = Counter(v["cred"] for v in SOURCES.values())
n_posts = sum(1 for k, v in SOURCES.items() if not k.startswith("RU"))

# ---------- interview.html ----------
def build_interview():
    comps = [c for c, _ in company_q.most_common()]
    opts = "".join('<option value="%s">%s（%d）</option>' % (e(c), e(c), company_q[c]) for c in comps)
    toc = "".join('<a href="#%s">%s <span class="tag">%d</span></a>' % (s["id"], e(s["title"]), len(s["items"])) for s in SECTIONS)
    parts = []
    for s in SECTIONS:
        items = []
        for i, it in enumerate(s["items"], 1):
            kind = "real" if it["src"] else "add"
            if not it["src"]:
                label = '<span class="tag add">整理者补充</span>'
            elif all(SOURCES[x]["cred"] == "C" for x in it["src"]):
                label = '<span class="tag real">面经原题（转载/汇总来源）</span>'
            else:
                label = '<span class="tag real">面经原题</span>'
            lvl = it.get("level", "")
            if lvl == "basic":
                label += '<span class="tag">对资深候选人偏基础，快速过</span>'
            elif lvl == "senior":
                label = '<span class="tag add">资深专题 · 整理者补充</span>'
            comps_attr = "|".join(companies_of(it["src"]))
            items.append('<div class="q %s" data-kind="%s" data-comp="%s" data-level="%s"><div class="qt">%d. %s</div><div>%s%s</div>'
                         '<details><summary>答案要点</summary><div class="ans">%s</div></details></div>' % (
                             kind, kind, e(comps_attr), lvl, i, it["q"], label, src_tags(it["src"]), it["ans"]))
        parts.append('<section id="%s"><h2>%s</h2><p class="lead">%s</p>%s</section>' % (s["id"], e(s["title"]), s.get("intro", ""), "".join(items)))
    rows = []
    for k in sorted(SOURCES, key=lambda k: (SOURCES[k]["company"], k)):
        v = SOURCES[k]
        rows.append('<tr id="src-%s"><td>%s</td><td>%s</td><td><a href="%s" rel="noopener" target="_blank">%s</a></td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
            k, k, e(v["company"]), e(v["url"]), e(v["title"]), e(v["date"]), e(v["site"]), "%s · %s" % (v["cred"], e(CRED_TEXT[v["cred"]]))))
    body = """<h1>面试题库：按面试内容整理</h1>
<p class="lead">共 %d 题，其中 <b>%d 题来自公开面经</b>（每题标出处，点标签跳到来源表），<b>%d 题为整理者补充</b>（多集中在面经覆盖不到的 GPU 调度、云平台方向，以及第十三章资深专题）。已经熟悉 SGLang / K8s 的资深候选人，可以在筛选里隐藏标为“快速过”的基础题，重点看第十三章和带“资深追问”的题。来源 %d 篇面经帖子 + %d 篇汇总帖，时间范围以 2025 年底到 2026 年为主。</p>
<div class="note"><b>覆盖不足的地方，请注意：</b>
<ul class="tight"><li><b>DeepSeek</b>：公开一手面经几乎没有，只能确认流程（单轮 1.5–2 小时、编程题按背景定制）；相关题目来自二手笔试帖，可信度低，主要靠读 DeepSeek 技术报告准备。</li>
<li><b>Google</b>：一亩三分地正文需要登录，这里只拿到话题和题库站的题面，细节有限。</li>
<li><b>GPU 管理调度 / 云平台</b>：几乎没有公开一手面经，第十章大部分是补充题。</li>
<li><b>小红书、知乎</b>：两个网站不允许程序读取页面，无法直接收录；“小红书 AI Infra 一面”等来自博客园的转载汇总（标为 C 级）。</li>
<li>牛客很多帖子只写月日不写年份，日期按帖子编号和内容推断。</li></ul></div>
<h2>目录</h2><div class="toc">%s<a href="#sources">来源表 <span class="tag">%d</span></a></div>
<div class="toolbar" style="margin-top:20px"><input id="kw" placeholder="搜索关键词，如 PagedAttention、EP、量化" size="28">
<select id="comp"><option value="">全部公司</option>%s</select>
<select id="kind"><option value="">原题 + 补充</option><option value="real">只看面经原题</option><option value="add">只看补充题</option></select>
<select id="lvl"><option value="">全部难度</option><option value="nobasic">隐藏“快速过”的基础题</option><option value="senior">只看资深专题</option></select>
<label><input type="checkbox" id="hide"> 练习模式（隐藏答案）</label><span id="cnt" class="tag"></span></div>
<div id="qs">%s</div>
<h2 id="sources">来源表</h2>
<p class="lead">可信度：A = 一手面经、题目可见；B = 一手但只看到部分或只有话题；C = 二手汇总、转载或真实性无法确认。只收录实际打开过或搜索结果直接列出的帖子本身。</p>
<div style="overflow:auto"><table><tr><th>ID</th><th>公司</th><th>标题</th><th>时间</th><th>站点</th><th>可信度</th></tr>%s</table></div>
""" % (n_q, n_real, n_add, n_posts, len(SOURCES) - n_posts, toc, len(SOURCES), opts, "".join(parts), "".join(rows))
    js = """<script>
const kw=document.getElementById('kw'),comp=document.getElementById('comp'),kind=document.getElementById('kind'),lvl=document.getElementById('lvl'),hide=document.getElementById('hide'),cnt=document.getElementById('cnt');
function f(){const k=kw.value.trim().toLowerCase(),c=comp.value,t=kind.value,l=lvl.value;let n=0;
document.querySelectorAll('.q').forEach(q=>{const lv=q.dataset.level;const ok=(!k||q.textContent.toLowerCase().includes(k))&&(!c||q.dataset.comp.split('|').includes(c))&&(!t||q.dataset.kind===t)&&(!l||(l==='senior'?lv==='senior':lv!=='basic'));q.style.display=ok?'':'none';if(ok)n++;});
document.querySelectorAll('#qs section').forEach(s=>{s.style.display=[...s.querySelectorAll('.q')].some(q=>q.style.display!=='none')?'':'none'});
cnt.textContent='显示 '+n+' 题';document.body.classList.toggle('hideans',hide.checked);}
[kw,comp,kind,lvl,hide].forEach(x=>x.addEventListener('input',f));f();
</script>"""
    return page("interview.html", "面试题库", body, extra_js=js)

# ---------- mock.html ----------
def read_file(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()

def build_mock():
    toc = "".join('<li><a href="#%s">%s</a></li>' % (m["id"], e(m["title"])) for m in MOCKS)
    blocks = []
    for m in MOCKS:
        steps = []
        for i, st in enumerate(m["steps"], 1):
            fol = "".join("<li>%s</li>" % f for f in st["follow"])
            steps.append("""<div class="step%s" data-i="%d"><div class="meta">第 %d 题 · 建议 %d 分钟</div><div class="qt"><b>%s</b></div>
<details><summary>面试官可能的追问</summary><ul class="tight">%s</ul></details>
<details><summary>考察点与好答案的样子</summary><p><b>考察：</b>%s</p><p><b>好答案：</b>%s</p></details>
<div>自评：<select data-key="%s-%d"><option value="">未评</option><option>1 答不上</option><option>2 答了一半</option><option>3 基本答对</option><option>4 答好并扛住追问</option><option>5 超出预期</option></select></div></div>""" % (
                "" if i == 1 else " hidden", i, i, st["t"], st["q"], fol or "<li>（无）</li>", st["look"], st["good"], m["id"], i))
        blocks.append("""<section id="%s"><h2>%s</h2><p>%s</p><p>风格依据：%s</p>
<div class="card"><span class="timer" data-min="%d">%02d:00</span> <button class="pri" data-act="start">开始计时</button> <button data-act="next">下一题</button> <button data-act="all">显示全部题目</button> <button data-act="reset">重置</button> <span class="tag score"></span></div>
<div class="steps">%s</div></section>""" % (m["id"], e(m["title"]), m["brief"], src_tags(m["style_src"]) or "整理者补充（无公开面经）", m["minutes"], m["minutes"], "".join(steps)))
    labs = []
    for lab in LABS:
        code = "".join('<details><summary>查看 %s</summary><pre><code>%s</code></pre></details>' % (e(f), e(read_file(f))) for f in lab["files"])
        labs.append("""<div class="card" id="%s"><h3>%s：%s <span class="tag">约 %d 小时</span></h3><p><b>目标：</b>%s</p>
<ol>%s</ol><p><b>完成标准：</b>%s</p>%s</div>""" % (lab["id"], lab["id"], e(lab["title"]), lab["hours"], lab["goal"], "".join("<li>%s</li>" % s for s in lab["steps"]), lab["check"], code))
    body = """<h1>模拟面试与实战练习</h1>
<p class="lead">%d 场模拟面试：模拟 1–8 按真实面经的风格和题目顺序编排；资深模拟 A–E 是给已经熟悉 SGLang / K8s 的资深候选人准备的（源码深挖、MoE 集群设计、事故演练、K8s 平台、行为面）。追问、考察点和评分标准由整理者撰写。建议找朋友扮演面试官，或自己限时口述并录音回听。自评分数只保存在你自己的浏览器里。</p>
<div class="note"><b>怎么用：</b>点“开始计时”，一次只看一道题，先口头作答再展开追问和评分标准；整场结束看平均分，低于 3 分的题回到题库对应专题复习。</div>
<ol>%s</ol>%s
<h2 id="labs">实战实验（%d 个）</h2>
<p class="lead">实验代码在仓库 <code>labs/</code> 目录。<b>说明：</b>kv_calc.py、paged_radix_cache.py、spec_decode_toy.py 已实际运行通过；mha_kvcache.py、triton_kernels.py、allreduce_bench.py 需要 PyTorch / Triton / GPU，整理时的环境没有这些条件，只做过语法检查，请在自己的 GPU 机器上先运行自测；K8s 的 YAML 需要按你的集群改镜像和地址（03、05 里的镜像版本号是占位，请改成你验证过的版本）。资深实验 S1–S5 面向已有经验的候选人，产出是可以在面试里直接引用的数据。</p>
%s""" % (len(MOCKS), toc, "".join(blocks), len(LABS), "".join(labs))
    js = """<script>
document.querySelectorAll('section[id^=m]').forEach(sec=>{
 const t=sec.querySelector('.timer'),steps=[...sec.querySelectorAll('.step')],score=sec.querySelector('.score');let left=+t.dataset.min*60,h=null;
 const show=()=>{t.textContent=String(Math.floor(Math.abs(left)/60)).padStart(2,'0')+':'+String(Math.abs(left)%60).padStart(2,'0');t.style.color=left<0?'var(--acc)':'';};
 const upd=()=>{const v=steps.map(s=>+(s.querySelector('select').value[0]||0)).filter(x=>x);score.textContent=v.length?('已评 '+v.length+' 题，平均 '+(v.reduce((a,b)=>a+b,0)/v.length).toFixed(1)):'';};
 sec.querySelectorAll('button').forEach(b=>b.onclick=()=>{const a=b.dataset.act;
  if(a==='start'){if(h){clearInterval(h);h=null;b.textContent='继续计时';}else{h=setInterval(()=>{left--;show();},1000);b.textContent='暂停';}}
  if(a==='next'){const n=steps.find(s=>s.classList.contains('hidden'));if(n)n.classList.remove('hidden');}
  if(a==='all')steps.forEach(s=>s.classList.remove('hidden'));
  if(a==='reset'){clearInterval(h);h=null;left=+t.dataset.min*60;show();steps.forEach((s,i)=>s.classList.toggle('hidden',i>0));sec.querySelector('[data-act=start]').textContent='开始计时';}});
 steps.forEach(s=>{const sel=s.querySelector('select'),k='llmguide-'+sel.dataset.key;try{sel.value=localStorage.getItem(k)||'';}catch(e){}
  sel.onchange=()=>{try{localStorage.setItem(k,sel.value);}catch(e){}upd();};});upd();});
</script>"""
    return page("mock.html", "模拟面试与实战", body, extra_js=js)

# ---------- study-plan.html ----------
def md_to_list(md):
    """markmap 的 markdown（# 标题 + - 列表）转嵌套 <ul>，作为思维导图加载失败时的文字版。"""
    out, stack = [], []
    for line in md.strip().splitlines():
        if not line.strip():
            continue
        m = re.match(r"^(#+)\s+(.*)", line)
        if m:
            lvl, txt = len(m.group(1)) - 1, m.group(2)
        else:
            m = re.match(r"^(\s*)-\s+(.*)", line)
            if not m:
                continue
            lvl, txt = 2 + len(m.group(1)) // 2, m.group(2)
        while stack and stack[-1] >= lvl:
            out.append("</li></ul>"); stack.pop()
        if not stack or stack[-1] < lvl:
            out.append("<ul class='tight'>"); stack.append(lvl)
        else:
            out.append("</li>")
        out.append("<li>%s" % e(txt))
    while stack:
        out.append("</li></ul>"); stack.pop()
    return "".join(out)

def build_plan():
    maps = []
    for mm in plan.MINDMAPS:
        maps.append("""<h3 id="%s">%s</h3><div class="markmap"><script type="text/template">
---
markmap:
  initialExpandLevel: 3
  maxWidth: 260
---
%s</script></div><details><summary>文字版（导图加载不出来时看这里）</summary>%s</details>""" % (mm["id"], e(mm["title"]), mm["md"].strip(), md_to_list(mm["md"])))
    # 覆盖统计
    srows = []
    mx = max(len(s["items"]) for s in SECTIONS)
    for s in SECTIONS:
        r = sum(1 for it in s["items"] if it["src"]); a = len(s["items"]) - r
        srows.append('<tr><td><a href="interview.html#%s">%s</a></td><td>%d</td><td>%d</td><td style="width:40%%"><div class="bar"><span style="width:%.0f%%;background:var(--real)"></span><span style="width:%.0f%%;background:var(--add)"></span></div></td></tr>' % (
            s["id"], e(s["title"]), r, a, 100 * r / mx, 100 * a / mx))
    crow = "".join('<tr><td>%s</td><td>%d</td></tr>' % (e(c), n) for c, n in company_q.most_common())
    sweeks = []
    for w in senior.WEEKS:
        sweeks.append("""<div class="card week" data-w="s%d"><div class="wn">第 %d 周<br><label><input type="checkbox"> 完成</label></div><div><b>%s</b>
<p><b>学：</b>%s</p><p><b>做：</b>%s</p><p><b>读：</b>%s</p><p><b>产出：</b>%s</p></div></div>""" % (
            w["w"], w["w"], e(w["theme"]), "；".join(w["learn"]), "；".join(w["do"]), "；".join(w["read"]), w["out"]))
    weeks = []
    for w in plan.WEEKS:
        weeks.append("""<div class="card week" data-w="%d"><div class="wn">第 %d 周<br><label><input type="checkbox"> 完成</label></div><div><b>%s</b>
<p><b>学：</b>%s</p><p><b>做：</b>%s</p><p><b>读：</b>%s</p><p><b>产出：</b>%s</p></div></div>""" % (
            w["w"], w["w"], e(w["theme"]), "；".join(w["learn"]), "；".join(w["do"]), "；".join(w["read"]), w["out"]))
    focus = "".join('<tr><td><b>%s</b></td><td>%s</td><td>%s</td></tr>' % (e(f["c"]), f["focus"], src_tags(f["src"])) for f in FOCUS)
    body = """<h1>知识地图与学习计划</h1>
<p class="lead">把所有面经题目归纳成知识范围（思维导图可拖动、缩放、点击折叠），再排成学习计划：已经有推理或 K8s 经验、目标是资深岗的，用 <a href="#plan6">6 周资深版</a>；从头系统学习的，用 <a href="#plan12">12 周完整版</a>。每周 15–20 小时。</p>
<h2>思维导图</h2>%s
<h2>面经覆盖统计</h2><p class="lead">绿色 = 面经原题，黄色 = 补充题。原题多的专题是面试高频区，优先复习。</p>
<table><tr><th>专题</th><th>原题</th><th>补充</th><th></th></tr>%s</table>
<h3>各公司出现的原题数</h3><table><tr><th>公司</th><th>题数</th></tr>%s</table>
<h2 id="plan6">6 周资深版计划</h2><p class="lead">适合已经熟悉 SGLang 和 Kubernetes 的候选人：第 1 周把基础快速过一遍，之后集中在源码、分布式、K8s 平台、系统设计和事故。资深模拟 A–E 和资深实验 S1–S5 在“模拟面试与实战”页。</p>%s
<h2 id="plan12">12 周完整版计划</h2><p class="lead">勾选“完成”会记在你的浏览器里。每周末用对应的模拟面试检验。在职的话拉长到 16–20 周。</p>%s
<h2>各公司侧重点</h2><table><tr><th>公司</th><th>从面经看到的侧重</th><th>依据</th></tr>%s</table>
<h2>面试前一周清单</h2><ul>
<li>资深岗：准备 3 个带数字的项目故事和一次事故复盘，能讲到你自己做的决定和取舍。</li>
<li>把自己项目的每个数字（基线、提升、测试条件）写在一页纸上，准备被追问“怎么测的”。</li>
<li>能白板写：online softmax、MHA/GQA + KV Cache、一种 CUDA/Triton 归约 kernel、LRU。</li>
<li>能当场算：KV 大小、decode 带宽下界、TP/EP 通信量、训练时间估算。</li>
<li>能画：vLLM 请求生命周期、PD 分离数据流、EP dispatch/combine、K8s GPU 调度链路。</li>
<li>做完至少 3 场模拟面试，平均自评 ≥ 3.5。</li></ul>
""" % ("".join(maps), "".join(srows), crow, "".join(sweeks), "".join(weeks), focus)
    head = '<script src="https://cdn.jsdelivr.net/npm/markmap-autoloader@0.18"></script>'
    js = """<script>
setTimeout(()=>{document.querySelectorAll('.markmap').forEach(d=>{if(!d.querySelector('svg')){d.style.display='none';const n=d.nextElementSibling;if(n&&n.tagName==='DETAILS')n.open=true;}});},5000);
document.querySelectorAll('.week').forEach(c=>{const cb=c.querySelector('input'),k='llmguide-week-'+c.dataset.w;try{cb.checked=localStorage.getItem(k)==='1';}catch(e){}
c.classList.toggle('done',cb.checked);cb.onchange=()=>{try{localStorage.setItem(k,cb.checked?'1':'0');}catch(e){}c.classList.toggle('done',cb.checked);};});
</script>"""
    return page("study-plan.html", "知识地图与学习计划", body, extra_js=head + js)

# ---------- index.html ----------
def build_index():
    comps = sorted(set(v["company"] for v in SOURCES.values()) - {"多家", "公司未注明"})
    body = """<h1>LLM 推理 / AI Infra 面试指南</h1>
<p class="lead">整理阿里、字节、蚂蚁、百度、腾讯、美团、Google、DeepSeek 等公司近一年（以 2026 年为主）公开的大模型推理、SGLang/vLLM、GPU 调度与云平台方向面经，按面试内容归类成题库，配上答案要点、模拟面试和动手实验，再归纳成知识地图和学习计划（6 周资深版和 12 周完整版）。第十三章是给已经熟悉 SGLang / K8s 的资深候选人准备的源码、性能、事故、平台和系统设计题。</p>
<div class="grid">
<div class="card"><div class="stat">%d</div>道题（%d 道面经原题 + %d 道补充）</div>
<div class="card"><div class="stat">%d</div>篇面经帖子 + %d 篇汇总帖，涉及 %d 家公司</div>
<div class="card"><div class="stat">%d</div>场模拟面试（带计时和自评）</div>
<div class="card"><div class="stat">%d</div>个实战实验 + %d 张思维导图</div></div>
<h2>从哪里开始</h2><div class="grid">
<a class="card" href="interviewer.html" style="text-decoration:none;color:inherit"><b>面试场景（一问一答）→</b><br>面试官一次问一题，你作答后看参考要点、追问并打分，结束给总结和错题。可还原某位面试者的整场面试。</a>
<a class="card" href="people.html" style="text-decoration:none;color:inherit"><b>按面试者 →</b><br>%d 位面试者，每人按轮次和原帖顺序排列，看得出面试官的追问逻辑。</a>
<a class="card" href="interview.html" style="text-decoration:none;color:inherit"><b>按专题题库 →</b><br>13 个专题（含资深专题），可按公司、原题/补充、难度筛选，练习模式可隐藏答案。</a>
<a class="card" href="mock.html" style="text-decoration:none;color:inherit"><b>模拟面试与实战 →</b><br>按真实面经风格编排的整场模拟、5 场资深模拟，以及 %d 个可动手的实验。</a>
<a class="card" href="study-plan.html" style="text-decoration:none;color:inherit"><b>知识地图与学习计划 →</b><br>思维导图、覆盖统计、6 周资深版和 12 周完整版计划、各公司侧重点。</a></div>
<h2>建议用法</h2><ol>
<li>先看知识地图，对照自己的薄弱项定计划。</li>
<li>每天用“面试场景”按面试者或按公司做一场一问一答，低分题会进入错题重练。</li>
<li>每周学完一个主题，到题库用练习模式自测，再做对应实验。</li>
<li>每两周做一场模拟面试；面试前一周按公司筛选原题集中过一遍。</li></ol>
<h2>涉及公司</h2><p>%s</p>
<h2>说明</h2><div class="note"><ul class="tight">
<li>题目出处都在题库页底部的来源表里，按可信度分 A/B/C 三级；答案要点、补充题、模拟面试的追问和评分标准是整理者写的，可能有错。</li>
<li>DeepSeek、Google 和 GPU 调度/云平台方向的公开一手面经很少，这部分以补充题和官方技术资料为主。</li>
<li>小红书、知乎不允许程序读取，没能直接收录。</li>
<li>需要 GPU 的实验代码只做过语法检查，使用前请先跑自测。</li></ul></div>
""" % (n_q, n_real, n_add, n_posts, len(SOURCES) - n_posts, len(comps), len(MOCKS), len(LABS), len(plan.MINDMAPS), len(PEOPLE), len(LABS),
       "".join('<span class="tag">%s</span>' % e(c) for c in comps))
    return page("index.html", "首页", body)

# ---------- 按面试者 ----------
BANK = {}
for _s in SECTIONS:
    for _i, _it in enumerate(_s["items"]):
        BANK["%s-%d" % (_s["id"], _i)] = dict(_it, sec=_s["id"], sec_title=_s["title"])

def build_people():
    out, seen = [], set()
    def person(src, role, order, rounds):
        s = SOURCES[src]
        used_refs = {q["ref"] for r in rounds for q in r["qs"] if q.get("ref")}
        rest = [k for k, it in BANK.items() if src in it["src"] and k not in used_refs]
        rounds = [dict(name=r["name"], qs=[dict(q) for q in r["qs"]]) for r in rounds]
        if rest:
            rounds.append(dict(name="原帖中的其它题（顺序未知）" if rounds else "面试（原帖顺序未知，按专题排列）",
                               qs=[dict(q=BANK[k]["q"], ref=k, ans=None, kind="code" if BANK[k]["sec"] == "coding" else "tech") for k in rest]))
        for r in rounds:
            for q in r["qs"]:
                if q.get("ref"):
                    q["ans_html"] = BANK[q["ref"]]["ans"]; q["sec"] = BANK[q["ref"]]["sec"]
                else:
                    q["ans_html"] = q["ans"]; q["sec"] = {"project": "project", "chat": "chat", "code": "coding"}.get(q["kind"], "other")
        n = sum(len(r["qs"]) for r in rounds)
        return dict(id=src, company=s["company"], role=role or s["title"], title=s["title"], date=s["date"], cred=s["cred"],
                    url=s["url"], site=s["site"], order=order, rounds=rounds, n=n)
    for p in posts.POSTS:
        out.append(person(p["src"], p["role"], p["order"], p["rounds"])); seen.add(p["src"])
    for k in SOURCES:
        if k in seen or k.startswith("RU"):
            continue
        if any(k in it["src"] for it in BANK.values()):
            out.append(person(k, None, "原帖顺序未知（题目按专题排列）", []))
    for i, p in enumerate(out, 1):
        p["no"] = "面试者 %02d" % i
    return out

PEOPLE = build_people()

def build_people_page():
    comps = []
    for p in PEOPLE:
        if p["company"] not in comps:
            comps.append(p["company"])
    opts = "".join('<option>%s</option>' % e(c) for c in comps)
    cards = []
    for p in PEOPLE:
        rs = []
        for r in p["rounds"]:
            qs = "".join('<div class="q %s"><div class="qt">%d. %s %s</div><details><summary>答案要点</summary><div class="ans">%s</div>%s</details></div>' % (
                "add" if q["kind"] in ("project", "chat") else "real", j, e(q["q"]),
                {"project": '<span class="tag">项目</span>', "chat": '<span class="tag">交流</span>', "code": '<span class="tag">手撕</span>'}.get(q["kind"], ""),
                q["ans_html"], ('<p class="meta"><a href="interview.html#%s">在专题题库中查看</a></p>' % q["sec"]) if q.get("ref") else "")
                for j, q in enumerate(r["qs"], 1))
            rs.append("<h4>%s</h4>%s" % (e(r["name"]), qs))
        cards.append("""<details class="card person" data-comp="%s"><summary><b>%s · %s</b> — %s <span class="tag c%s">%s 级</span> <span class="tag">%d 题</span></summary>
<p class="meta">%s · %s · <a href="%s" target="_blank" rel="noopener">原帖：%s</a> · 顺序：%s</p>
<p><a class="pri btn" href="interviewer.html#person=%s">▶ 用这场面试开始一问一答</a></p>%s</details>""" % (
            e(p["company"]), p["no"], e(p["company"]), e(p["role"]), p["cred"], p["cred"], p["n"],
            e(p["date"]), e(p["site"]), e(p["url"]), e(p["title"]), e(p["order"]), p["id"], "".join(rs)))
    body = """<h1>按面试者整理</h1>
<p class="lead">每张卡片是一位面试者在一篇面经里记录的面试，按轮次和原帖提问顺序排列，方便看出面试官的追问逻辑。共 %d 位面试者、%d 道题次（同一知识点会在多人的面试里重复出现）。</p>
<div class="note">原帖只显示了一部分或顺序不明时，卡片上会注明；“项目 / 交流”类问题给的是答题框架。题目文字是整理者转述，答案要点和专题题库共用。点“开始一问一答”可以用这一场做模拟面试。</div>
<div class="toolbar" style="margin-top:16px"><select id="pc"><option value="">全部公司</option>%s</select><input id="pk" placeholder="搜索题目" size="24"><button id="pe">全部展开</button><span class="tag" id="pn"></span></div>
%s""" % (len(PEOPLE), sum(p["n"] for p in PEOPLE), opts, "".join(cards))
    js = """<script>
const pc=document.getElementById('pc'),pk=document.getElementById('pk'),pn=document.getElementById('pn');
function f(){let n=0;const k=pk.value.trim().toLowerCase();document.querySelectorAll('.person').forEach(c=>{const ok=(!pc.value||c.dataset.comp===pc.value)&&(!k||c.textContent.toLowerCase().includes(k));c.style.display=ok?'':'none';if(ok){n++;if(k)c.open=true;}});pn.textContent=n+' 位面试者';}
pc.oninput=pk.oninput=f;document.getElementById('pe').onclick=()=>document.querySelectorAll('.person').forEach(c=>{if(c.style.display!=='none')c.open=true});f();
</script>"""
    return page("people.html", "按面试者", body, extra_js=js)

def build_interviewer():
    data = dict(
        sections=[dict(id=s["id"], title=s["title"]) for s in SECTIONS],
        bank=[dict(k=k, sec=it["sec"], q=it["q"], a=it["ans"], src=it["src"], comps=companies_of(it["src"])) for k, it in BANK.items()],
        people=[dict(id=p["id"], no=p["no"], company=p["company"], role=p["role"], cred=p["cred"], url=p["url"], order=p["order"],
                     rounds=[dict(name=r["name"], qs=[dict(q=q["q"], a=q["ans_html"], kind=q["kind"], sec=q["sec"], k=q.get("ref")) for q in r["qs"]]) for r in p["rounds"]])
                for p in PEOPLE],
        mocks=[dict(id=m["id"], title=m["title"], steps=[dict(q=st["q"], follow=st["follow"], look=st["look"], good=st["good"], t=st["t"]) for st in m["steps"]]) for m in MOCKS],
    )
    comps = [c for c, _ in company_q.most_common()]
    body = """<h1>面试场景：一问一答</h1>
<p class="lead">像真实面试一样，面试官一次只问一道题。你先在输入框里写下（或口头说出）答案，提交后再看参考要点和追问，给自己打分，然后进入下一题。结束时会汇总得分和需要回炉的题。所有记录只保存在你自己的浏览器里。</p>
<div class="card" id="setup">
<div class="row"><label>模式 <select id="mode">
<option value="person">按面试者：完整还原一场面经</option>
<option value="mock">剧本模拟：带追问和评分标准的整场面试</option>
<option value="company">按公司：随机抽题</option>
<option value="topic">按专题：随机抽题</option>
<option value="mixed">综合：全题库随机抽题</option>
<option value="wrong">错题重练：之前打分 ≤2 的题</option></select></label></div>
<div class="row" data-for="person"><label>面试者 <select id="person"></select></label></div>
<div class="row" data-for="mock"><label>剧本 <select id="mockSel"></select></label></div>
<div class="row" data-for="company"><label>公司 <select id="comp">%s</select></label></div>
<div class="row" data-for="topic"><label>专题 <select id="topic"></select></label></div>
<div class="row" data-for="company topic mixed wrong"><label>题数 <select id="count"><option>5</option><option selected>8</option><option>12</option><option>20</option></select></label>
<label><input type="checkbox" id="realOnly" checked> 只抽面经原题</label></div>
<div class="row"><label>每题限时 <select id="limit"><option value="0">不限时</option><option value="180">3 分钟</option><option value="300" selected>5 分钟</option><option value="480">8 分钟</option></select></label></div>
<button class="pri" id="go">开始面试</button> <span class="meta" id="hist"></span>
</div>
<div id="room" style="display:none">
<div class="toolbar"><b id="roomTitle"></b><span class="tag" id="prog"></span><span class="timer" id="clock"></span><button id="quit">结束并看总结</button></div>
<div id="chat"></div>
<div class="card" id="inputBox"><textarea id="ans" rows="6" placeholder="在这里写下你的回答（要点即可）。也可以口头回答后直接点提交。Ctrl+Enter 提交"></textarea>
<div style="margin-top:8px"><button class="pri" id="submit">提交回答</button> <button id="skip">不会，看答案</button></div></div>
<div class="card" id="scoreBox" style="display:none">这题你答得怎么样？
<button data-s="1">1 答不上</button> <button data-s="2">2 答了一半</button> <button data-s="3">3 基本答对</button> <button data-s="4">4 答好且扛住追问</button> <button data-s="5">5 超出预期</button></div>
</div>
<div id="summary" style="display:none"></div>
""" % "".join('<option>%s</option>' % e(c) for c in comps)
    css = """<style>
#setup .row{margin:8px 0;display:flex;gap:16px;flex-wrap:wrap;align-items:center}#setup select{font:inherit;max-width:100%;padding:4px 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg)}
#chat{margin:14px 0}.msg{max-width:88%;margin:10px 0;padding:10px 14px;border-radius:12px;border:1px solid var(--line)}
.msg.iv{background:var(--card)}.msg.me{background:var(--tag);margin-left:auto;white-space:pre-wrap}.msg.ref{background:var(--card);border-left:4px solid var(--real)}
.msg .who{font-size:.8em;color:var(--muted);margin-bottom:4px}textarea{width:100%;font:inherit;padding:8px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--fg)}
a.btn{display:inline-block;padding:4px 12px;border-radius:6px;background:var(--acc);color:#fff;text-decoration:none}.meta{color:var(--muted);font-size:.88em}
</style>"""
    js = "<script>const D=%s;</script>\n<script>%s</script>" % (json.dumps(data, ensure_ascii=False).replace("</", "<\\/"), INTERVIEWER_JS)
    return page("interviewer.html", "面试场景", body, extra_head=css, extra_js=js)

INTERVIEWER_JS = r"""
const $=id=>document.getElementById(id);
const LS={get(k,d){try{return JSON.parse(localStorage.getItem('llmguide-'+k))??d}catch(e){return d}},set(k,v){try{localStorage.setItem('llmguide-'+k,JSON.stringify(v))}catch(e){}}};
const secTitle=Object.fromEntries(D.sections.map(s=>[s.id,s.title]));secTitle.project='项目与经历';secTitle.chat='交流';secTitle.other='其它';
$('person').innerHTML=D.people.map(p=>`<option value="${p.id}">${p.no} · ${p.company} · ${p.role}（${p.rounds.reduce((a,r)=>a+r.qs.length,0)} 题）</option>`).join('');
$('mockSel').innerHTML=D.mocks.map(m=>`<option value="${m.id}">${m.title}</option>`).join('');
$('topic').innerHTML=D.sections.map(s=>`<option value="${s.id}">${s.title}</option>`).join('');
function showRows(){const m=$('mode').value;document.querySelectorAll('#setup .row[data-for]').forEach(r=>r.style.display=r.dataset.for.split(' ').includes(m)?'':'none');}
$('mode').oninput=showRows;
const h=new URLSearchParams(location.hash.slice(1));if(h.get('person')){$('mode').value='person';$('person').value=h.get('person');}if(h.get('mock')){$('mode').value='mock';$('mockSel').value=h.get('mock');}showRows();
const hist=LS.get('sessions',[]);if(hist.length)$('hist').textContent=`你已完成 ${hist.length} 场，最近一场平均 ${hist[hist.length-1].avg}`;
const shuffle=a=>{a=a.slice();for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]];}return a;};
const bankQ=b=>({q:b.q,a:b.a,sec:b.sec,k:b.k,round:secTitle[b.sec],src:b.src});
let S=null,timer=null;
function plan(){const m=$('mode').value,n=+$('count').value,real=$('realOnly').checked;let qs=[],title='';
 if(m==='person'){const p=D.people.find(x=>x.id===$('person').value);title=`${p.no} · ${p.company} · ${p.role}`;p.rounds.forEach(r=>r.qs.forEach(q=>qs.push({...q,round:r.name})));}
 else if(m==='mock'){const mk=D.mocks.find(x=>x.id===$('mockSel').value);title=mk.title;qs=mk.steps.map((s,i)=>({q:s.q,follow:s.follow,a:`<p><b>考察：</b>${s.look}</p><p><b>好答案的样子：</b>${s.good}</p>`,sec:'mock',round:`第 ${i+1} 题 · 建议 ${s.t} 分钟`}));}
 else{let pool=D.bank.filter(b=>!real||b.src.length);
  if(m==='company'){const c=$('comp').value;pool=pool.filter(b=>b.comps.includes(c));title=c+' 题目随机面';}
  if(m==='topic'){const t=$('topic').value;pool=D.bank.filter(b=>b.sec===t&&(!real||b.src.length));title=secTitle[t];}
  if(m==='mixed')title='综合随机面';
  if(m==='wrong'){const sc=LS.get('scores',{});pool=D.bank.filter(b=>sc[b.k]&&sc[b.k]<=2);title='错题重练';}
  qs=shuffle(pool).slice(0,n).map(bankQ);
  const order=['basics','attn','engine','dist','spec','quant','gpu','stability','sysdesign','sched','rl','coding'];
  if(m!=='topic')qs.sort((a,b)=>order.indexOf(a.sec)-order.indexOf(b.sec));}
 return {title,qs};}
function bubble(cls,who,html){const d=document.createElement('div');d.className='msg '+cls;d.innerHTML=`<div class="who">${who}</div>`+html;$('chat').appendChild(d);d.scrollIntoView({behavior:'smooth',block:'end'});return d;}
const esc=s=>s.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
function ask(){clearInterval(timer);const q=S.qs[S.i];$('prog').textContent=`第 ${S.i+1} / ${S.qs.length} 题`;
 let pre='';if(S.i===0||S.qs[S.i-1].round!==q.round)pre=`<div class="meta">【${esc(q.round||'')}】</div>`;
 bubble('iv','面试官',pre+esc(q.q));$('ans').value='';$('inputBox').style.display='';$('scoreBox').style.display='none';$('ans').focus();
 S.left=+$('limit').value;$('clock').textContent='';if(S.left){const tick=()=>{const l=S.left;$('clock').textContent=(l<0?'超时 ':'')+String(Math.floor(Math.abs(l)/60)).padStart(2,'0')+':'+String(Math.abs(l)%60).padStart(2,'0');$('clock').style.color=l<0?'var(--acc)':'';S.left--;};tick();timer=setInterval(tick,1000);}
 S.t0=Date.now();}
function reveal(skipped){clearInterval(timer);const q=S.qs[S.i],a=$('ans').value.trim();
 if(a)bubble('me','我',esc(a));else bubble('me','我',skipped?'（不会，先看答案）':'（口头作答）');
 let f='';if(q.follow&&q.follow.length)f=`<p><b>面试官可能接着追问：</b></p><ul class="tight">${q.follow.map(x=>'<li>'+x+'</li>').join('')}</ul>`;
 bubble('ref','参考要点',(q.a||'（这题没有参考答案）')+f);
 S.log.push({q:q.q,round:q.round,sec:q.sec,k:q.k,answer:a,secs:Math.round((Date.now()-S.t0)/1000)});
 $('inputBox').style.display='none';$('scoreBox').style.display='';}
function score(s){const L=S.log[S.log.length-1];L.score=s;if(L.k){const sc=LS.get('scores',{});sc[L.k]=s;LS.set('scores',sc);}
 S.i++;if(S.i<S.qs.length)ask();else finish();}
function finish(){clearInterval(timer);if(!S)return;const done=S.log.filter(x=>x.score);const avg=done.length?(done.reduce((a,b)=>a+b.score,0)/done.length).toFixed(1):'-';
 const by={};done.forEach(x=>{const t=x.sec==='mock'?'模拟剧本':(secTitle[x.sec]||x.sec);(by[t]=by[t]||[]).push(x.score);});
 const rows=Object.entries(by).map(([t,v])=>`<tr><td>${t}</td><td>${v.length}</td><td>${(v.reduce((a,b)=>a+b,0)/v.length).toFixed(1)}</td></tr>`).join('');
 const weak=done.filter(x=>x.score<=2).map(x=>`<li>${esc(x.q)}${x.sec&&secTitle[x.sec]?` <a href="interview.html#${x.sec}">复习专题</a>`:''}</li>`).join('')||'<li>没有低于 3 分的题，可以换一场更难的。</li>';
 const h=LS.get('sessions',[]);h.push({title:S.title,date:new Date().toISOString().slice(0,16).replace('T',' '),n:done.length,avg});LS.set('sessions',h.slice(-30));
 $('room').style.display='none';$('summary').style.display='';
 $('summary').innerHTML=`<h2>面试总结：${esc(S.title)}</h2><div class="grid"><div class="card"><div class="stat">${avg}</div>平均自评分</div><div class="card"><div class="stat">${done.length}</div>道题已作答</div><div class="card"><div class="stat">${Math.round(done.reduce((a,b)=>a+b.secs,0)/60)}</div>分钟</div></div>
 <h3>分专题得分</h3><table><tr><th>专题</th><th>题数</th><th>平均分</th></tr>${rows}</table><h3>需要回炉的题</h3><ul>${weak}</ul>
 <p><button class="pri" id="again">再来一场</button> <button id="export">导出本场记录（Markdown）</button></p>
 <h3>历史记录</h3><table><tr><th>时间</th><th>场次</th><th>题数</th><th>平均分</th></tr>${h.slice(-10).reverse().map(x=>`<tr><td>${x.date}</td><td>${esc(x.title)}</td><td>${x.n}</td><td>${x.avg}</td></tr>`).join('')}</table>`;
 const log=S.log,title=S.title;
 $('again').onclick=()=>{$('summary').style.display='none';$('setup').style.display='';};
 $('export').onclick=()=>{const md=`# ${title}\n\n`+log.map((x,i)=>`## ${i+1}. ${x.q}\n\n- 轮次：${x.round||''}\n- 自评：${x.score||'未评'}\n- 用时：${x.secs} 秒\n\n${x.answer||'（口头作答）'}\n`).join('\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([md],{type:'text/markdown'}));a.download='mock-interview.md';a.click();};
 S=null;}
$('go').onclick=()=>{const p=plan();if(!p.qs.length){alert('没有符合条件的题。错题重练需要先在别的模式里给题目打过分。');return;}
 S={title:p.title,qs:p.qs,i:0,log:[]};$('setup').style.display='none';$('summary').style.display='none';$('room').style.display='';$('chat').innerHTML='';$('roomTitle').textContent=p.title;
 bubble('iv','面试官','你好，我们开始吧。我一次问一道题，你先答，答完我们再看参考要点。');ask();};
$('submit').onclick=()=>reveal(false);$('skip').onclick=()=>reveal(true);
$('ans').onkeydown=e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey))reveal(false);};
document.querySelectorAll('#scoreBox button').forEach(b=>b.onclick=()=>score(+b.dataset.s));
$('quit').onclick=finish;
"""

def build_md():
    d = os.path.join(ROOT, "interviews")
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        if f.endswith(".md"):
            os.remove(os.path.join(d, f))
    idx = ["# 按面试者整理的面经\n", "每个文件是一位面试者的一场或几场面试，按轮次和原帖顺序排列；题目是整理者转述，答案要点为整理者所写。网页版带一问一答模式：`docs/interviewer.html`。\n",
           "| 编号 | 公司 | 岗位 / 轮次 | 题数 | 可信度 | 文件 |", "| --- | --- | --- | --- | --- | --- |"]
    for p in PEOPLE:
        fn = "%s-%s.md" % (p["no"].split()[-1], p["id"])
        lines = ["# %s · %s · %s\n" % (p["no"], p["company"], p["role"]),
                 "- 原帖：[%s](%s)（%s）" % (p["title"], p["url"], p["site"]), "- 时间：%s" % p["date"],
                 "- 可信度：%s（%s）" % (p["cred"], CRED_TEXT[p["cred"]]), "- 题目顺序：%s\n" % p["order"]]
        for r in p["rounds"]:
            lines.append("## %s\n" % r["name"])
            for j, q in enumerate(r["qs"], 1):
                lines.append("### %d. %s\n" % (j, q["q"]))
                lines.append("<details><summary>答案要点</summary>\n\n%s\n\n</details>\n" % q["ans_html"])
        with open(os.path.join(d, fn), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
        idx.append("| %s | %s | %s | %d | %s | [%s](%s) |" % (p["no"], p["company"], p["role"].replace("|", "/"), p["n"], p["cred"], fn, fn))
    with open(os.path.join(d, "README.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(idx) + "\n")


def main():
    out = os.path.join(ROOT, "docs")
    os.makedirs(out, exist_ok=True)
    for name, fn in [("index.html", build_index), ("interview.html", build_interview), ("mock.html", build_mock), ("study-plan.html", build_plan),
                     ("people.html", build_people_page), ("interviewer.html", build_interviewer)]:
        with open(os.path.join(out, name), "w", encoding="utf-8") as fh:
            fh.write(fn())
    open(os.path.join(out, ".nojekyll"), "w").close()
    build_md()
    print("面试者 %d 位，题次 %d" % (len(PEOPLE), sum(p["n"] for p in PEOPLE)))
    print("题目 %d（原题 %d，补充 %d）；来源 %d；模拟 %d；实验 %d" % (n_q, n_real, n_add, len(SOURCES), len(MOCKS), len(LABS)))
    print("公司题数", dict(company_q.most_common()))
    unused = sorted(set(SOURCES) - used - {x for f in FOCUS for x in f["src"]})
    print("未被引用的来源", unused)

if __name__ == "__main__":
    main()
