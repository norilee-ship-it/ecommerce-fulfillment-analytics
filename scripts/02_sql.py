import duckdb
from pathlib import Path
import os
os.chdir(Path(__file__).resolve().parents[1])
# 物化订单表，移走 CSV 后数据库仍可独立查询。
db=duckdb.connect("data/olist.duckdb")
db.execute("create or replace table orders as select * from read_csv_auto('data/processed/orders.csv',sample_size=-1)")
db.execute(Path('sql/metrics.sql').read_text(encoding='utf-8-sig'))
for name in ['regions','monthly','stages','experience','summary']:
    df=db.sql('select * from '+name).df()
    df.to_csv(f'reports/{name}.csv',index=False)
    if name!='experience':print(df.head(4).to_string(index=False))
print(db.sql("select count(*),sum(price)/100 from orders where order_status='delivered'").fetchall())
db.close()

