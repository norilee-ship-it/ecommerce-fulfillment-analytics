"""分层比较是观察性分析，不能证明修改承诺日期能降低差评。"""
import pandas as pd, numpy as np, seaborn as sns, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import mannwhitneyu
from pathlib import Path
import os
os.chdir(Path(__file__).resolve().parents[1])
f=pd.read_csv("data/processed/orders.csv").query("valid==1").sort_values("order_purchase_timestamp")
rows=[]
for label,col,z in [('末次','score',f),('首次','first_score',f),('签收后','after_score',f),('每人首单','score',f.drop_duplicates('customer_unique_id'))]:
    x,y=[z.loc[z.late==k,col].dropna() for k in [0,1]]
    test=mannwhitneyu(x,y,method="asymptotic",alternative="two-sided")
    rows.append([label,len(x),len(y),x.mean(),y.mean(),(x<=2).mean(),(y<=2).mean(),2*test.statistic/len(x)/len(y)-1,test.pvalue])
res=pd.DataFrame(rows,columns="口径 准时评分数 延期评分数 准时均分 延期均分 准时差评率 延期差评率 秩二列相关 双侧p".split())
print(res.round(5).to_string(index=False))
res.to_csv('reports/tests.csv',index=False,encoding='utf-8-sig')
# 天数向下取整。按整天、州、下单月精确分层，只保留两组各至少五条评分的单元。
z=f.dropna(subset=['score']).copy()
z['day']=np.floor(z.days)
z['bad']=z.score.le(2).astype(int)
for cols in [['day'],['day','customer_state','month']]:
    q=z.groupby(cols+['late']).bad.agg(['size','mean']).unstack().dropna()
    q=q[q['size'].min(axis=1)>=5]
    print(cols,len(q),q['size'][1].sum(),np.average(q['mean'][1]-q['mean'][0],weights=q['size'][1]))
    q.to_csv('reports/by_'+str(len(cols))+'.csv')
plt.rcParams['font.sans-serif']=['Microsoft YaHei']
plt.rcParams['axes.unicode_minus']=False
fig,axes=plt.subplots(2,2,figsize=(13,8),layout='constrained')
for ax in axes.flat:ax.spines[['top','right']].set_visible(False)
x=pd.read_csv('reports/experience.csv')
m=x.pivot(index='wait',columns='promise',values='negative')[['提前','当天','延期']]
n=x.pivot(index='wait',columns='promise',values='rated')[m.columns]
sns.heatmap(m.mask(n<30),annot=True,fmt='.1%',cmap='YlOrRd',ax=axes[0,0],cbar=False)
axes[0,0].set(title='相近等待时长下的差评率（不足 30 条留白）',xlabel='',ylabel='实际天数')
reg=pd.read_csv('reports/regions.csv').head(8).iloc[::-1]
axes[0,1].barh(reg.state_code,reg.delayed,color='#087e81')
axes[0,1].set_title('延期订单最多的八个州（单）')
for k,label,color in [(0,'按期','#087e81'),(1,'延期','#d76035')]:
    v=z[z.late==k]
    axes[1,0].plot(v.score.value_counts(normalize=True).sort_index()*100,marker='o',label=label,color=color)
    axes[1,1].plot(v.groupby('day').bad.mean().where(v.groupby('day').size()>=30).loc[:45]*100,label=label,color=color)
for ax in axes[1]:ax.legend()
axes[1,0].set(title='各星级占组内评价的比例',xlabel='星级',ylabel='%')
axes[1,1].set(title='按实际等待整天比较差评率（每天每组至少 30 条）',xlabel='等待天数',ylabel='%')
fig.savefig('reports/insights.png',dpi=150)
