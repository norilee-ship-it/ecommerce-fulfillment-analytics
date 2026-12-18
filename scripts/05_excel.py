"""独立核验 2018 年 3 月。Excel 直接根据三个时间戳判断可用性和延期。"""
import pandas as pd, os,json
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1])
o=pd.read_csv('data/raw/olist_orders_dataset.csv')
o=o[o.order_purchase_timestamp.str.startswith('2018-03')].copy()
i=pd.read_csv('data/raw/olist_order_items_dataset.csv')
i=i[i.order_id.isin(o.order_id[o.order_status=='delivered'])]
for x in ['order_purchase_timestamp','order_delivered_customer_date','order_estimated_delivery_date']:
    o[x]=(pd.to_datetime(o[x])-pd.Timestamp('1899-12-30')).dt.total_seconds()/86400
a=o[['order_id','order_status','order_purchase_timestamp','order_delivered_customer_date','order_estimated_delivery_date']]
f=pd.read_csv('data/processed/orders.csv').query("month=='2018-03' and late==1").sort_values('delay',ascending=False)
v=f[['order_id','customer_state','delay','prep','transit','score','early_review']]
m=pd.read_csv('reports/monthly.csv').query("month=='2018-03'")[['total','n','delayed','ontime','gmv']]
assert len(a)==7211 and len(v)==1328 and abs(i.price.sum()-m.gmv.iloc[0])<.001
Path('reports/source.json').write_text('['+','.join(x.to_json(orient='values',double_precision=14) for x in [a,i[['order_id','price']],v,m])+']',encoding='utf8')
