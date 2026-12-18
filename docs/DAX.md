# Power BI 度量值

    全部订单 = COUNTROWS(Orders)

    有效订单 = SUM(Orders[valid])

    延期单 = SUM(Orders[late])

    准时率 = DIVIDE([有效订单]-[延期单],[有效订单])

    延期率 = DIVIDE([延期单],[有效订单])

    平均天数 = AVERAGE(Orders[days])

    履约P90 = PERCENTILEX.INC(FILTER(Orders,Orders[valid]=1),Orders[days],0.9)

    有效评分 = CALCULATE(COUNT(Orders[score]),Orders[valid]=1)

    差评数 = CALCULATE([有效评分],KEEPFILTERS(Orders[score]<=2))

    差评率 = DIVIDE([差评数],[有效评分])

    可展示差评率 = IF([有效评分]>=30,[差评率])

    评价覆盖率 = DIVIDE([有效评分],[有效订单])

    平均评分 = CALCULATE(AVERAGE(Orders[score]),Orders[valid]=1)

    商品额 BRL = CALCULATE(SUM(Orders[price]),Orders[order_status]="delivered")/100

    确认天数 = AVERAGE(Orders[approval])

    准备天数 = AVERAGE(Orders[prep])

    运输天数 = AVERAGE(Orders[transit])