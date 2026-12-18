"""生成派生表。只读 raw，所有汇总先在本表完成，避免连接放大。"""
from pathlib import Path
import pandas as pd
import numpy as np
import duckdb
root=Path(__file__).resolve().parents[1]
out=root/'data/processed'
out.mkdir(exist_ok=True,parents=True)
def read(name):
    return pd.read_csv(root/f'data/raw/olist_{name}_dataset.csv')
o,c,i,p,r=map(read,['orders','customers','order_items','order_payments','order_reviews'])
k='order_id'
assert o[k].is_unique and c.customer_id.is_unique
f=o.merge(c[['customer_id','customer_unique_id','customer_state']],how='left',validate='1:1',on='customer_id')
# 金额用分汇总，保留支付缺失。两个一对多表不得直接横连。
for col in ['price','freight_value']:
    i[col]=(100*i[col]).round().astype(int)
f=f.join(i.groupby(k)[['price','freight_value']].sum(),on=k)
f=f.join((100*p.payment_value).round().groupby(p[k]).sum().rename('paid'),on=k)
f['delta_cent']=f.paid-f.price-f.freight_value
# 所有计算使用本地时间。按日判定延期，按连续天数测量实际耗时。
a,d,e,b,due=[pd.to_datetime(o[x]) for x in o.columns[3:]]
valid=o.order_status.eq('delivered')&b.ge(a)&due.dt.normalize().ge(a.dt.normalize())
stage=valid&d.ge(a)&e.ge(d)&b.ge(e)
f['purchase_date']=a.dt.date
f['month']=a.dt.strftime('%Y-%m')
f['valid']=valid.astype(int)
f['stage']=stage.astype(int)
f['days']=((b-a).dt.total_seconds()/86400).where(valid)
f['delay']=(b.dt.normalize()-due.dt.normalize()).dt.days.where(valid)
f['late']=f.delay.gt(0).astype(int).where(valid)
for name,span in zip(['approval','prep','transit'],[d-a,e-d,b-e]):
    f[name]=(span.dt.total_seconds()/86400).where(stage)
assert np.allclose(f.loc[stage,['approval','prep','transit']].sum(axis=1),f.days[stage])
f['wait']=pd.cut(f.days,[-1,3,7,14,21,np.inf],labels=['01 ≤3','02 3–7','03 7–14','04 14–21','05 >21'])
f['promise']=np.select([f.delay.lt(0),f.delay.eq(0),f.delay.gt(0)],['提前','当天','延期'],'不可判定')
# 保留三种评价口径。若最后时刻有冲突则主评分留空。
r['at']=pd.to_datetime(r.review_answer_timestamp)
r['received']=r[k].map(pd.Series(b.array,index=o[k]))
r=r[r.review_score.between(1,5)&r['at'].notna()].sort_values('at')
for name,u,which in [('score',r,'max'),('first_score',r,'min'),('after_score',r[r['at']>=r.received],'max')]:
    last=u[u['at'].eq(u.groupby(k)['at'].transform(which))]
    z=last.groupby(k).review_score.agg(['min','max'])
    f[name]=f[k].map(z['min'].where(z['min']==z['max']))
f['multi_score']=f[k].isin(r.groupby(k).review_score.nunique().loc[lambda x:x>1].index).astype(int)
f['early_review']=f[k].isin(r.loc[r['at']<r.received,k]).astype(int)
assert len(f)==99441 and f[k].is_unique and valid.sum()==96470 and stage.sum()==95082
f.to_csv(out/'orders.csv',index=False)
f[(valid&~stage)|f.delta_cent.abs().gt(0)|f.multi_score.eq(1)|f.early_review.eq(1)|~valid].to_csv(out/'review_queue.csv',index=False)
print(len(f),f.score[valid].count(),f.early_review.sum(),f.multi_score.sum())

