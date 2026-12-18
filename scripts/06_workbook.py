"""Generate an independent March 2018 Excel check from 05_excel.py outputs."""
from pathlib import Path
import json
import xlsxwriter

folder = Path(__file__).resolve().parents[1] / 'reports'
orders, items, late, [sql] = json.loads((folder / 'source.json').read_text())
with xlsxwriter.Workbook(folder / 'checks.xlsx') as book:
    title = book.add_format(dict(bold=True,font_color='white',bg_color='#15354B',font_size=14,valign='vcenter'))
    head = book.add_format(dict(bold=True,font_color='white',bg_color='#00776E'))
    stamp = book.add_format({'num_format':'yyyy-mm-dd hh:mm'})
    pct = book.add_format({'num_format':'0.00%'})
    amount = book.add_format({'num_format':'#,##0.00'})
    def sheet(name, heading, fields, widths):
        ws = book.add_worksheet(name)
        ws.hide_gridlines(2)
        ws.freeze_panes(3,1)
        ws.merge_range(0,0,0,len(widths)-1,heading,title)
        ws.set_row(0,30)
        ws.write_row(2,0,fields.split(),head)
        for j,w in enumerate(widths):
            ws.set_column(j,j,w)
        return ws

    check = sheet('Check','2018-03   /   Fulfillment audit','Metric Excel DuckDB Difference Result',[28,20,20,20,16])
    order = sheet('Orders','Order timestamps','Order State Placed Delivered Promised Eligible Late',[40,18,23,23,23,13,12])
    item = sheet('Items','Delivered merchandise','Order BRL',[40,22])
    queue = sheet('Follow-up','Late orders by delay','Order Region Delay Prep Transit Rating Pre-delivery Action Status',[40,11,12,12,12,10,16,22,17])
    eligible = delayed = 0
    for n,row in enumerate(orders,4):
        order.write_row(n-1,0,row[:2])
        for j,v in enumerate(row[2:],2):
            order.write(n-1,j,v,stamp)
        _,state,a,b,c = row
        ok = int(state=='delivered' and None not in (a,b,c) and b>=a and int(c)>=int(a))
        missed = int(ok and int(b)>int(c))
        eligible += ok
        delayed += missed
        order.write_formula(n-1,5,f'=--AND(B{n}="delivered",COUNT(C{n}:E{n})=3,D{n}>=C{n},INT(E{n})>=INT(C{n}))',None,ok)
        order.write_formula(n-1,6,f'=F{n}*--(INT(D{n})>INT(E{n}))',None,missed)
    for n,(key,money) in enumerate(items,3):
        item.write(n,0,key)
        item.write(n,1,money,amount)
    for n,row in enumerate(late,3):
        action = 'Review timing' if row[-1] else 'Check timestamps' if row[4] is None else 'Transit' if row[4]>row[3] else 'Preparation'
        queue.write_row(n,0,row+[action,'Open'])
    queue.autofilter(2,0,len(late)+2,8)
    queue.conditional_format(3,2,len(late)+2,2,{'type':'data_bar','bar_color':'#ED9C55'})
    end=len(orders)+3
    expected=[len(orders),eligible,delayed,1-delayed/eligible,round(sum(x[1] for x in items),2)]
    formulas=[f'=COUNTA(Orders!A4:A{end})',f'=SUM(Orders!F4:F{end})',f'=SUM(Orders!G4:G{end})','=IFERROR(1-B6/B5,"n.a.")',f'=ROUND(SUM(Items!B4:B{len(items)+3}),2)']
    for n,label in enumerate(['Orders','Eligible','Late','On-time rate','Merchandise (BRL)'],4):
        j=n-4
        assert abs(expected[j]-sql[j])<1e-6
        fmt=pct if n==7 else amount if n==8 else None
        check.write(n-1,0,label)
        check.write_formula(n-1,1,formulas[j],fmt,expected[j])
        check.write(n-1,2,sql[j],fmt)
        check.write_formula(n-1,3,f'=B{n}-C{n}',fmt,expected[j]-sql[j])
        check.write_formula(n-1,4,f'=IF(ABS(D{n})<0.000001,"OK","Review")',None,'OK')
