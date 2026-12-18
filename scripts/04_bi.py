"""生成可编辑的 Power BI Desktop 项目（PBIP）。首次打开需刷新。"""
import json,uuid
from pathlib import Path
root=Path(__file__).resolve().parents[1]
out=root/'reports/BI'
def save(name,obj):
    f=out/name;f.parent.mkdir(exist_ok=True,parents=True)
    f.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
save('Olist.pbip',dict(version='1.0',artifacts=[dict(report=dict(path='Olist.Report'))],settings=dict(enableAutoRecovery=False)))
save('Olist.Report/definition.pbir',dict(version='4.0',datasetReference=dict(byPath=dict(path='../Olist.SemanticModel'))))
save('Olist.SemanticModel/definition.pbism',dict(version='1.0',settings={}))
fields='order_id month customer_state wait promise order_status'.split()
nums='valid stage delay late days price score approval prep transit'.split()
measures={'全部订单':'COUNTROWS(Orders)','有效订单':'SUM(Orders[valid])','延期单':'SUM(Orders[late])','准时率':'DIVIDE([有效订单]-[延期单],[有效订单])','延期率':'DIVIDE([延期单],[有效订单])','平均天数':'AVERAGE(Orders[days])','履约P90':'PERCENTILEX.INC(FILTER(Orders,Orders[valid]=1),Orders[days],0.9)','有效评分':'CALCULATE(COUNT(Orders[score]),Orders[valid]=1)','差评数':'CALCULATE([有效评分],KEEPFILTERS(Orders[score]<=2))','差评率':'DIVIDE([差评数],[有效评分])','可展示差评率':'IF([有效评分]>=30,[差评率])','评价覆盖率':'DIVIDE([有效评分],[有效订单])','平均评分':'CALCULATE(AVERAGE(Orders[score]),Orders[valid]=1)','商品额 BRL':'CALCULATE(SUM(Orders[price]),Orders[order_status]="delivered")/100','确认天数':'AVERAGE(Orders[approval])','准备天数':'AVERAGE(Orders[prep])','运输天数':'AVERAGE(Orders[transit])'}
def model(name,cols,source):
    return dict(name=name,columns=[dict(name=x,sourceColumn=x,dataType='double' if x in nums else 'dateTime' if x=='purchase_date' else 'string') for x in cols],partitions=[dict(name=name,mode='import',source=dict(type='m',expression=source))])
source='let Raw = Csv.Document(File.Contents("'+str(root/'data/processed/orders.csv')+'"),[Delimiter=",",Encoding=65001,QuoteStyle=QuoteStyle.Csv]), Headers = Table.PromoteHeaders(Raw), Clean = Table.ReplaceValue(Headers,"",null,Replacer.ReplaceValue,Table.ColumnNames(Headers)), Typed = Table.TransformColumnTypes(Clean,{'+','.join('{"'+x+'", type number}' for x in nums)+',{"purchase_date", type date}},"en-US") in Typed'
orders=model('Orders',fields+nums+['purchase_date'],source)
orders['measures']=[dict(name=k,expression=v,formatString='0.00%' if k.endswith('率') else '#,0' if k in ['全部订单','有效订单','延期单','有效评分','差评数'] else '#,0.00') for k,v in measures.items()]
dates=model('Calendar',['purchase_date','Month'],'let d=Table.FromList(List.Dates(#date(2016,9,1),800,#duration(1,0,0,0)),Splitter.SplitByNothing(),{"purchase_date"}), t=Table.TransformColumnTypes(d,{{"purchase_date",type date}}) in Table.AddColumn(t,"Month",each Date.ToText([purchase_date],"yyyy-MM"))')
states=model('Region',['State'],'let t=Table.Distinct(Table.SelectColumns(Orders,{"customer_state"})) in Table.RenameColumns(t,{{"customer_state","State"}})')
rels=[dict(name=str(uuid.uuid4()),fromTable='Orders',fromColumn=a,toTable=b,toColumn=c) for a,b,c in [('purchase_date','Calendar','purchase_date'),('customer_state','Region','State')]]
save('Olist.SemanticModel/model.bim',dict(compatibilityLevel=1601,model=dict(defaultPowerBIDataSourceVersion='powerBI_V3',culture='en-US',tables=[orders,dates,states],relationships=rels)))
(root/'docs/DAX.md').write_text('# Power BI 度量值\n\n'+'\n\n'.join(f'    {k} = {v}' for k,v in measures.items()),encoding='utf8')
pages=[]
def chart(kind,title,x,y,w,h,**roles):
    pro={};sel=[];sources={}
    for role,cols in roles.items():
        pro[role]=[]
        for col in cols.split('|'):
            ent={'State':'Region','Month':'Calendar'}.get(col,'Orders')
            ref=ent+'.'+col;alias=ent[0].lower();sources[ent]=alias
            pro[role].append(dict(queryRef=ref,**({'active':True} if role in ['Category','Rows','Columns'] else {})))
            sel.append({'Measure' if col in measures else 'Column':dict(Expression=dict(SourceRef=dict(Source=alias)),Property=col),'Name':ref})
    query=dict(Version=2,From=[dict(Name=v,Entity=k,Type=0) for k,v in sources.items()],Select=sel)
    def lit(v):return dict(expr=dict(Literal=dict(Value=v)))
    obj=dict(title=[dict(properties=dict(show=lit('true'),text=lit("'"+title+"'"),fontSize=lit('12D')))])
    pos=dict(x=x,y=y,z=len(vis),width=w,height=h,tabOrder=len(vis))
    sv=dict(visualType=kind,projections=pro,prototypeQuery=query,vcObjects=obj,drillFilterOtherVisuals=True)
    config=dict(name=uuid.uuid4().hex[:20],layouts=[dict(id=0,position=pos)],singleVisual=sv)
    vis.append(dict(**pos,config=json.dumps(config,ensure_ascii=False),filters='[]'))
for j,title in enumerate(['01  运营与交付','02  等待时间与评价']):
    vis=[]
    for x,key in [(12,'Month'),(262,'State')]:chart('slicer','购买月份' if x==12 else '客户州',x,8,240,110,Values=key)
    for n,m in enumerate((['全部订单','延期单','准时率','履约P90'],['有效评分','评价覆盖率','平均评分','差评率'])[j]):chart('card',m,516+190*n,8,182,110,Values=m)
    if j==0:
        chart('lineChart','按下单月统计准时率',10,130,650,280,Category='Month',Y='准时率')
        chart('barChart','各州延期订单量',670,130,600,280,Category='State',Y='延期单')
        chart('scatterChart','州级订单规模与延期率',10,420,650,290,Category='State',X='有效订单',Y='延期率',Size='延期单')
        chart('barChart','按承诺表现拆分各阶段均值（天）',670,420,600,290,Category='promise',Y='确认天数|准备天数|运输天数')
    else:
        chart('pivotTable','差评率矩阵（少于 30 条留空）',10,130,670,270,Rows='wait',Columns='promise',Values='可展示差评率')
        chart('columnChart','按评分统计订单数',690,130,580,270,Category='score',Y='有效评分')
        chart('columnChart','各延期天数的差评率',10,410,620,300,Category='delay',Y='可展示差评率')
        chart('tableEx','州级体验与履约对照',640,410,630,300,Values='State|有效评分|评价覆盖率|差评率|延期率')
    pages.append(dict(name='ReportSection'+str(j),displayName=title,ordinal=j,visualContainers=vis,config='{}',filters='[]',width=1280,height=720,displayOption=1))
save('Olist.Report/report.json',dict(config='{"version":"5.59","settings":{"useNewFilterPaneExperience":true}}',sections=pages,filters='[]',resourcePackages=[],layoutOptimization=0))

theme='CY24SU06'
for j,page in enumerate(pages):
    page['id']=j
    for n,v in enumerate(page['visualContainers']):
        v['id']=100*j+n+1
        v['z']=1000*(1+n)
cfg=dict(version='5.59',themeCollection=dict(baseTheme=dict(name=theme,version='5.55',type=2)),activeSectionIndex=0,defaultDrillFilterOtherVisuals=True,settings=dict(useNewFilterPaneExperience=True),objects={})
pkg=dict(resourcePackage=dict(name='SharedResources',type=2,items=[dict(type=202,path='BaseThemes/'+theme+'.json',name=theme)]))
save('Olist.Report/report.json',dict(id=0,config=json.dumps(cfg),sections=pages,filters='[]',resourcePackages=[pkg],layoutOptimization=0,publicCustomVisuals=[]))

