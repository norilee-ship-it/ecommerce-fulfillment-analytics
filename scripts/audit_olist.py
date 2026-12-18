"""Olist 数据质量审计。放在项目 scripts 目录，用项目 Python 执行。
仅生成汇总报告，不修改 CSV，不写回数据库。需要 pandas 以及 Python 标准库。
"""
from pathlib import Path
import hashlib
import re
from html import escape
from datetime import date
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
DOC = ROOT / "docs"
# 对比上次数据字典的指纹。检查前后再比一次，防止在审计期间更换文件。
def hashes():
    return {f.name: hashlib.file_digest(f.open("rb"), "sha256").hexdigest()
            for f in RAW.glob("*.csv")}

before = hashes()
dictionary = (DOC / "Olist_中文数据字典.md").read_text(encoding="utf8")
assert len(before) == 9 and all(v in dictionary for v in before.values()), "原始数据版本变化，请核查"

# 短表名、中文名和预期键。评价表的组合键是本批次的候选键，不能假定 review_id 唯一。
meta = {
 "orders": ("订单", "order_id"), "customers": ("客户", "customer_id"),
 "order_items": ("明细", "order_id order_item_id"),
 "order_payments": ("支付", "order_id payment_sequential"),
 "order_reviews": ("评价", "review_id order_id"), "products": ("商品", "product_id"),
 "sellers": ("卖家", "seller_id"), "geolocation": ("地理", ""),
 "translation": ("翻译", "product_category_name")}
tables = []
for name in meta:
    path = RAW / ("product_category_name_translation.csv" if name == "translation"
                  else f"olist_{name}_dataset.csv")
    # 先以文本读取，邮编前导零和金额原文都保留。只把真正的空字段识别为缺失。
    tables.append(pd.read_csv(path, dtype="string", encoding="utf-8-sig",
                              keep_default_na=False, na_values=[""]))
o,c,i,p,r,b,s,g,t = tables
K = "order_id"
cat = "product_category_name"
status = o.order_status

# 统一输出工具：报告中的每张表都直接取数，避免复制数字时发生错位。
parts = []
def h(title):
    parts.append(f"<h2>{escape(title)}</h2>")
def note(text):
    parts.append(f"<p>{escape(text)}</p>")
def table(cols, rows):
    df = pd.DataFrame(rows, columns=cols.split())
    parts.append(df.to_html(index=False, border=0, na_rep="—"))
def pct(a,n):
    return f"{a/n:.2%}" if n else "无样本"

# 1. 全字段概况。duplicated() 默认只统计第二次及以后出现的行。
overview, profile = [], []
for (label,key),df in zip(meta.values(),tables):
    keys = key.split()
    overview.append([label,len(df),len(df.columns),df.duplicated().sum(),key or "无指定键",
                     df[keys].isna().any(axis=1).sum() if keys else "—",
                     df.duplicated(keys).sum() if keys else "—"])
    for col,x in df.items():
        # 只比较临时字符串，绝不覆盖原列。空白与首尾空格两个检查可能重叠。
        rule = None
        if col.endswith("_id") and col != "order_item_id":
            rule = "[a-f0-9]{32}"
        elif col.endswith("_prefix"):
            rule = "[0-9]{5}"
        elif col.endswith("_state"):
            rule = "AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO"
        bad = (~x.str.fullmatch(rule)).sum() if rule else "—"
        profile.append([label,col,x.isna().sum(),pct(x.isna().sum(),len(x)),x.nunique(),
                        x.str.fullmatch(r"\s+").sum(),x.ne(x.str.strip()).sum(),bad])
assert len(profile)==52
h("01　九张表的完整性与唯一性")
table("表 行数 列数 整行重复 候选键 键缺失行 键重复",overview)
note("重复数按保留首次后的额外行计。地理位置表没有声明主键，坐标记录相同不等于不同业务订单重复。下文各规则可能命中同一行，不可直接相加。")
# 2. 用 isin 检查存在性，避免在多对多关联中意外把行数放大。
links=[]
def link(a,x,u,y,label):
    left,right=a[x],u[y]
    counts=right.value_counts()
    miss=left.notna() & ~left.isin(counts.index)
    links.append([label,len(left),left.isna().sum(),miss.sum(),left[miss].nunique(),
                  left.isin(counts[counts>1].index).sum(),counts.max()])
link(o,"customer_id",c,"customer_id","订单 → 客户")
link(c,"customer_id",o,"customer_id","客户 → 订单")
for df,label in [(i,"明细"),(p,"支付"),(r,"评价")]:
    link(o,K,df,K,"订单 → "+label)
    link(df,K,o,K,label+" → 订单")
link(i,"product_id",b,"product_id","明细 → 商品")
link(i,"seller_id",s,"seller_id","明细 → 卖家")
link(b,cat,t,cat,"商品 → 翻译")
for df,prefix in [(c,"customer"),(s,"seller")]:
    link(df,prefix+"_zip_code_prefix",g,"geolocation_zip_code_prefix",
         ("客户" if df is c else "卖家")+" → 地理")
h("02　关联覆盖与重复计数风险")
table("路径 左侧行数 左键为空 未匹配行 未匹配键数 匹配多行的左记录 右键最多行数",links)
note("未匹配只检查非空键。买家分析用 customer_unique_id，订单关联用 customer_id。跨表求和前分别将明细和支付汇总到订单，评价单独确定口径。按州分析直接用客户州代码。")
# 3. 每个节点保留独立的解析结果。格式错误、字段缺失和业务顺序冲突分别处理。
dates=[]
def parse(df,col):
    raw=df[col]
    ts=pd.to_datetime(raw,format="%Y-%m-%d %H:%M:%S",errors="coerce")
    dates.append([col,raw.isna().sum(),(raw.notna() & ts.isna()).sum(),ts.min(),ts.max()])
    return ts
a,d,e,f,due = [parse(o,col) for col in o.columns[3:]]
limit=parse(i,"shipping_limit_date")
created=parse(r,"review_creation_date")
answer=parse(r,"review_answer_timestamp")
sent=status.eq("delivered")
valid=sent & f.ge(a) & due.dt.normalize().ge(a.dt.normalize())
stage=valid & d.ge(a) & e.ge(d) & f.ge(e)
late=f.dt.normalize().gt(due.dt.normalize())
# 缺失按状态拆解。取消订单没有签收记录和已送达订单缺签收记录含义不同。
flags=pd.DataFrame({"订单":1,"无明细":~o[K].isin(i[K]),"无支付":~o[K].isin(p[K]),
 "无评价":~o[K].isin(r[K]),"缺确认":d.isna(),"缺交运":e.isna(),"缺签收":f.isna(),
 "有签收":f.notna()})
h("03　订单状态、时间完整性与履约样本")
table("订单状态 订单 无明细 无支付 无评价 缺确认 缺交运 缺签收 有签收",
      flags.groupby(status).sum().reset_index().values)
table("字段 空字段 解析失败 最早 最晚",dates)
checks=[]
def check(label,bad,base):
    n=int(base.sum());k=int((bad & base).sum())
    checks.append([label,n,k,pct(k,n)])
for label,x,y in [("确认早于下单",d,a),("交运早于确认",e,d),("签收早于交运",f,e),
                  ("签收早于下单",f,a),("预计日早于下单日",due.dt.normalize(),a.dt.normalize()),
                  ("评价作答早于问卷创建",answer,created)]:
    check(label,x.lt(y),x.notna() & y.notna())
# 将订单级时间映射到相应明细与评价，仅用来做对照，不把明细行当订单。
def mapped(frame,series):
    return frame[K].map(pd.Series(series.array,index=o[K]))
buy=mapped(i,a);received=mapped(r,f)
check("明细交运期限早于下单",limit<buy,limit.notna() & buy.notna())
check("评价作答早于签收",answer<received,answer.notna() & received.notna())
check("非已送达状态有签收记录",f.notna(),~sent)
table("检查项 可比较记录 命中数 命中率",checks)
note(f"按期判定样本 {valid.sum():,} 单，要求已送达、签收不早于下单且预计日不早于下单日。按日历日比较是否延期。进一步要求四个节点齐全有序时剩 {stage.sum():,} 单。节点倒序先排查系统登记延迟，不应用绝对值修正负时长。")
monthly=pd.DataFrame({"下单数":1,"可判定":valid,"已送达":sent}).groupby(a.dt.to_period("M")).sum()
table("边界月份 下单数 已送达 可判定",[[str(k),v.iloc[0],v.iloc[2],v.iloc[1]] for k,v in pd.concat([monthly.head(2),monthly.tail(3)]).iterrows()])
note("早期和末期可能只覆盖部分日期。应同时报告各月未完成占比，并对剔除边界月份后的趋势做敏感性检查。")
# 4. 数值范围与异常尾部。P99 是分布参考，超过它不代表错误。
nums=[]
def number(df,col):
    raw=df[col]; x=pd.to_numeric(raw,errors="coerce")
    nums.append([col,raw.isna().sum(),(raw.notna() & x.isna()).sum(),(x<0).sum(),
                 (x==0).sum(),x.min(),round(x.quantile(.99),3),x.max()])
    return x
seq=number(i,"order_item_id");payseq=number(p,"payment_sequential")
inst=number(p,"payment_installments");score=number(r,"review_score")
for col in b.columns[2:]:number(b,col)
lat=number(g,"geolocation_lat");lng=number(g,"geolocation_lng")
# 不用二进制浮点数比较货币。先验证格式，再精确转换为整数分，仅用于汇总核对。
def cents(df,col):
    number(df,col)
    assert df[col].str.fullmatch(r"-?\d+\.\d{2}").all()
    return df[col].str.replace(".","",regex=False).astype("Int64")
price=cents(i,"price"); freight=cents(i,"freight_value"); paid=cents(p,"payment_value")
h("04　数值范围与金额核对")
table("字段 空值 非数字 负值 零值 最小值 P99 最大值",nums)
for frame,x,label in [(i,seq,"商品件次"),(p,payseq,"支付序号")]:
    z=x.groupby(frame[K]).agg(["min","max","nunique"])
    note(f"{label}从 1 开始且连续的检查中，{((z['min']!=1)|(z['max']!=z['nunique'])).sum()} 单不符合要求。")
amount=(price+freight).groupby(i[K]).sum(min_count=1)
payments=paid.groupby(p[K]).sum(min_count=1)
delta=(payments-amount).reindex(o[K]).reset_index(drop=True)
abs_d=delta.abs()
bins=[("缺一侧或两侧金额",delta.isna()),("完全相等",abs_d==0),("相差 1 分",abs_d==1),
      ("相差 2–100 分",abs_d.between(2,100)),("相差超过 1 雷亚尔",abs_d>100)]
table("支付总额减商品与运费总额（绝对差） 全部订单 其中已送达",
      [[label,mask.sum(),(mask&sent).sum()] for label,mask in bins])
note(f"可对账 {delta.notna().sum():,} 单，支付偏高 {(delta>0).sum():,} 单，偏低 {(delta<0).sum():,} 单。最大绝对差 {abs_d.max()/100:,.2f} BRL。差额需查支付拆分、取消及调整记录，数据本身无法确认原因。缺一侧不能按零处理。")
table("支付方式 记录数 分期数为零 金额为零",[[k,len(v),(inst.loc[v.index]==0).sum(),(paid.loc[v.index]==0).sum()] for k,v in p.groupby("payment_type")])
note("免运费可能合理。零支付、未定义支付方式及零分期单独复核，不应自动删去同一订单的其他支付。分期期数不能再乘支付额。")
# 5. 同一订单可能有多条评价。仅检查是否有有效评分，不替订单选择最终评分。
h("05　评价覆盖与用户体验偏差")
good=score.isin([1,2,3,4,5])
rated=o[K].isin(r.loc[good,K])
conflict=score.groupby(r[K]).nunique().gt(1)
note(f"非 1–5 星或缺失评分 {(~good).sum()} 条。重复出现在多笔订单的评价编号 {r.groupby('review_id')[K].nunique().gt(1).sum():,} 个。同一订单存在不同评分的有 {conflict.sum():,} 单。")
table("履约组 可判定订单 有评分订单 评分覆盖率",[[label,m.sum(),(m&rated).sum(),pct((m&rated).sum(),m.sum())] for label,m in [("准时或提前",valid&~late),("延期",valid&late)]])
note("标题、正文可选，不应因缺少文字剔除有效星级。若研究签收体验，应另报签收前作答占比，并对首次、末次及仅签收后评分分别复算；同一评价跨订单复用时不能假定样本完全独立。")
# 6. 维表与地域。经纬度框只是巴西周边的宽松筛查，不能作为国界判定。
h("06　商品属性、客户、卖家与地理覆盖")
missing=b[cat].isna()
untranslated=b.loc[~missing & ~b[cat].isin(t[cat]),cat]
note(f"品类为空 {missing.sum():,} 个商品，涉及 {i.product_id.isin(b.loc[missing,'product_id']).sum():,} 条明细。另有非空但未匹配翻译的商品 {len(untranslated)} 个，涉及 {', '.join(untranslated.unique())}。保留葡语原文，分开标记缺品类和缺翻译。")
dims=b.iloc[:,5:].apply(pd.to_numeric,errors="coerce")
note(f"重量或尺寸缺失 {dims.isna().any(axis=1).sum()} 件商品，非正值 {dims.le(0).any(axis=1).sum()} 件。体积或重量分析单独标注，不影响其他订单指标。")
note(f"不同买家 {c.customer_unique_id.nunique():,} 人，多次出现的买家标识 {c.customer_unique_id.value_counts().gt(1).sum():,} 个。卖家名录中有 {(~s.seller_id.isin(i.seller_id)).sum()} 个未出现在明细中的卖家。买家重复出现可能是复购。")
prefix=g.geolocation_zip_code_prefix
note(f"地理表有 {prefix.nunique():,} 个邮编前缀，对应多个城市写法 {g.geolocation_city.groupby(prefix).nunique().gt(1).sum():,} 个，跨州 {g.geolocation_state.groupby(prefix).nunique().gt(1).sum():,} 个。全球坐标越界 {(lat.abs().gt(90)|lng.abs().gt(180)).sum()} 行；超出宽松范围（纬度 −35 至 6，经度 −75 至 −32）{(~lat.between(-35,6)|~lng.between(-75,-32)).sum()} 行。")
note("城市拼写、重音与同名地区需结合州核验。计算距离前先检查坐标和跨州冲突，再为每个有效前缀选择代表点。地理表重复行可能扭曲坐标均值，不直接与订单展开。")
h("附录　全部 52 个字段")
note("不同值数不含空值。格式检查覆盖 32 位小写十六进制 ID、5 位邮编前缀与巴西州代码；— 表示不适用。纯空白和首尾空白可重叠。")
table("表 字段 空值 空值率 不同值 纯空白 首尾空白 格式不符",profile)
assert hashes()==before
# 最后组装离线报告。导航只用于阅读，不需要联网或安装额外的渲染工具。
details=parts
parts=[]
h("清洗建议与验收顺序")
table("优先级 风险 下一阶段建议 验收方法",[
["高","关联后重复计数","订单、商品明细、支付、评价分别保留原粒度。先汇总再按单连接。","订单主表仍为 99,441 行，检查金额及唯一订单数。"],
["高","时间倒序与状态冲突","分别增加可判定、阶段完整和状态矛盾标记。不补造时间。","阶段时长非负，分段之和等于总耗时。"],
["高","评价时间与评分冲突","分别报告等待中反馈和签收后体验。同一订单多评分比较首次与末次结果。","每组同时报告有效订单数、评价覆盖率和差评率。"],
["中","金额与序号异常","保留原支付序号，核查断号。差 1 分独立列示，先复核超过 1 雷亚尔的订单。","按分对账，核对分档订单总量，不强制调平。"],
["中","缺失明细和品类","缺少明细按状态复核。缺品类单列未知，缺翻译保留葡语。","品类汇总可追溯至明细，不用未知品类替代实际商品。"],
["按需","地理记录冲突","州级分析暂不关联坐标，若做距离分析再核查跨州前缀与范围外坐标。","代表点表键唯一，未匹配单列。"]])
parts.extend(details)
# 把重点分母直接写到首页，避免把评价条数误解成订单数。
summary = f"""<header>OLIST　 /　DATA QUALITY　　{date.today()}　 ·　Pandas {pd.__version__}</header>
<h1>电商订单数据质量评估</h1>
<p>审计范围为 9 张原始表、52 个字段。全部 CSV 的 SHA-256 与中文数据字典一致，运行前后未变。按 CSV 引号规则读取，多行评论按一条记录统计。没有执行清洗或导出处理后的明细。</p>
<aside>建议按指标分别确定可用样本。{sent.sum():,} 笔已送达订单中，{valid.sum():,} 笔可判断是否按期，{stage.sum():,} 笔还可拆分全部阶段。若对整表统一要求节点完整有序，会额外损失 {(valid&~stage).sum():,} 笔可判断准时性的订单。</aside>
<p>另有 {(answer<received).sum():,} 条评价早于签收，不能直接解释为收货后的体验。{delta.notna().sum():,} 笔可对账订单中，{abs_d.gt(0).sum():,} 笔存在金额差异，差异不是损失估计。</p>"""
style="""body{font:16px/1.7 'Microsoft YaHei',sans-serif;color:#19354a;background:#f2f6f7;margin:auto;max-width:1140px}main{background:white;padding:4%}header,h2{color:#00756c}header{letter-spacing:1px}h2{margin-top:36px;font-size:21px}aside{background:#e1f5f0;padding:18px;border-left:4px solid #02786f}table{font-size:14px;width:100%;border-collapse:collapse}td,th{text-align:left;padding:8px;border-bottom:1px solid #dce8ea}th{background:#183d54;color:white;position:sticky;top:0}tr:nth-child(even){background:#f2f7f8}tr:hover{background:#fff1d8}a{color:#00675f;margin-right:16px;display:inline-block}main{overflow-wrap:anywhere}@media print{tr,h2{break-inside:avoid}h2{break-after:avoid}th{position:static;color:black}table{font-size:9pt}nav{display:none}}"""
nav=[]
for n,text in enumerate(parts):
    if text.startswith("<h2>"):
        nav.append(f'<a href="#sec{n}">{text[4:-5]}</a>')
        parts[n]=text.replace("<h2>",f'<h2 id="sec{n}">')
report=DOC/"Olist_数据质量评估报告.html"
report.write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Olist 数据质量评估</title><style>'+style+'</style><main>'+summary+'<nav>'+"".join(nav)+'</nav>'+"".join(parts)+'</main></html>',encoding="utf8")
print(report,len(profile),len(links),len(checks))

