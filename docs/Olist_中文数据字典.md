# Olist 电商数据字典与表关系

[原始数据集 · Olist / Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)  ·  2026-12-17  ·  9 张表 / 52 个字段（跨表同名字段分别计数）

**范围**　下列数字来自原始 CSV 的只读统计。按 CSV 引号规则识别多行评论，首行表头不计入记录数。空值只统计空字段，不去除空格，不填补、不删行、不转换原始数据。类型是后续建模建议。

## 01　表清单与唯一性

表 | 记录数 | 字段数 | 每行代表 | 候选键 | 不同键数
---|---:|---:|---|---|---:
订单 | 99,441 | 8 | 一笔订单 | order_id | 99,441
客户 | 99,441 | 5 | 订单对应的一条客户记录 | customer_id | 99,441
订单明细 | 112,650 | 7 | 订单中的一个商品件次 | order_id+order_item_id | 112,650
支付 | 103,886 | 5 | 一笔订单中的一条支付记录 | order_id+payment_sequential | 103,886
评价 | 99,224 | 7 | 一条问卷评价记录 | review_id+order_id | 99,224
商品 | 32,951 | 9 | 一个商品编码 | product_id | 32,951
卖家 | 3,095 | 4 | 一个卖家编码 | seller_id | 3,095
地理位置 | 1,000,163 | 5 | 一条邮编前缀与坐标的对应记录 | 未指定 | —
品类翻译 | 71 | 2 | 一条葡语品类到英文的映射 | product_category_name | 71

候选键的不同组合数等于行数且键字段无空值，才表示该键在本批数据中唯一。地理表没有提供独立的行标识。

## 02　关联路径与实际匹配情况

从左表按键查右表。1 表示该侧的非空键不重复，N 表示存在重复。未匹配数按左表行数计算，不含左键为空的行。

左表.字段 | 右表.字段 | 基数 | 左侧未匹配行 | 右表单键最多行数
---|---|---|---:|---:
订单.customer_id | 客户.customer_id | 1:1 | 0 | 1
订单.order_id | 订单明细.order_id | 1:N | 775 | 21
订单.order_id | 支付.order_id | 1:N | 1 | 29
订单.order_id | 评价.order_id | 1:N | 768 | 3
订单明细.product_id | 商品.product_id | N:1 | 0 | 1
订单明细.seller_id | 卖家.seller_id | N:1 | 0 | 1
商品.product_category_name | 品类翻译.product_category_name | N:1 | 13 | 1
客户.customer_zip_code_prefix | 地理位置.geolocation_zip_code_prefix | N:N | 278 | 1,146
卖家.seller_zip_code_prefix | 地理位置.geolocation_zip_code_prefix | N:N | 7 | 1,146

### 建模时先判断要数什么

- **订单明细**　98,666 个不同订单号，其中 9,803 个有多条记录。
- **支付**　99,440 个不同订单号，其中 2,961 个有多条记录。
- **评价**　98,673 个不同订单号，其中 547 个有多条记录。
- **买家**　客户表有 96,096 个不同买家标识。订单关联用 customer_id，统计复购买家用 customer_unique_id。
- **评价**　共有 98,410 个不同 review_id。订单级分析前需明确如何处理同一订单多条评价。未评价不能算满意。
- **邮编**　地理表有 19,015 个不同前缀。按州分析直接使用客户表的州代码，避免连接坐标表后放大订单数。
- **金额**　假设一单有 2 件商品、3 条支付记录，按订单号直接连接会产生 6 行。后续应分别汇总商品金额和支付金额，再回到订单层核对。
- **履约**　实际耗时按签收时间减下单时间。是否超出承诺应比较签收日与预计送达日。卖家交运截止时间属于明细层，多卖家订单不能仅凭订单级揽收时间归责。

## 03　逐表字段释义

### 订单 · olist_orders_dataset.csv

英文原字段 | 中文名称 | 建议类型 | 空字段数 | 含义与使用注意
---|---|---|---:|---
`order_id` | 订单标识 | 文本 | 0 | 订单表的唯一键，明细、评价、支付均通过它关联
`customer_id` | 客户记录键 | 文本 | 0 | 关联客户表；不用于识别复购买家
`order_status` | 订单状态 | 文本 | 0 | 下单后的记录状态；delivered 表示已送达
`order_purchase_timestamp` | 下单时间戳 | 日期时间 | 0 | 用户提交订单的时间，建议按此归属购买月
`order_approved_at` | 支付确认时间 | 日期时间 | 160 | 付款获批的记录时间，不是发货时间
`order_delivered_carrier_date` | 交承运商时间 | 日期时间 | 1,783 | 订单交给物流承运商的记录时间
`order_delivered_customer_date` | 客户收货时间 | 日期时间 | 2,965 | 实际送达时间，可与下单时间相减求总时长
`order_estimated_delivery_date` | 预计送达日期 | 日期时间 | 0 | 下单时提供的预计送达日，比较延期时按日历日

### 客户 · olist_customers_dataset.csv

英文原字段 | 中文名称 | 建议类型 | 空字段数 | 含义与使用注意
---|---|---|---:|---
`customer_id` | 客户记录键 | 文本 | 0 | 关联客户表；不用于识别复购买家
`customer_unique_id` | 买家标识 | 文本 | 0 | 同一匿名买家可对应多笔订单，复购分析使用此键
`customer_zip_code_prefix` | 客户邮编前缀 | 文本 | 0 | 巴西邮编前五位，按文本读取保留前导零
`customer_city` | 客户城市 | 文本 | 0 | 客户记录中的城市原文
`customer_state` | 客户所在州 | 文本 | 0 | 州代码，适合做收货地区分组

### 订单明细 · olist_order_items_dataset.csv

英文原字段 | 中文名称 | 建议类型 | 空字段数 | 含义与使用注意
---|---|---|---:|---
`order_id` | 订单标识 | 文本 | 0 | 订单表的唯一键，明细、评价、支付均通过它关联
`order_item_id` | 订单内件次序号 | 整数 | 0 | 从订单内部编号，不是购买数量或商品编码
`product_id` | 商品标识 | 文本 | 0 | 关联商品表，同一商品可以出现在多笔订单
`seller_id` | 卖家标识 | 文本 | 0 | 关联卖家表，同一订单可能涉及多个卖家
`shipping_limit_date` | 最迟交运时间 | 日期时间 | 0 | 卖家应交给承运商的截止时间，区别于用户预计收货日
`price` | 商品价格 | 定点数(2位小数) | 0 | 该件商品金额，巴西雷亚尔（BRL），不含运费
`freight_value` | 分摊运费 | 定点数(2位小数) | 0 | 分摊给该件商品的运费（BRL）

### 支付 · olist_order_payments_dataset.csv

英文原字段 | 中文名称 | 建议类型 | 空字段数 | 含义与使用注意
---|---|---|---:|---
`order_id` | 订单标识 | 文本 | 0 | 订单表的唯一键，明细、评价、支付均通过它关联
`payment_sequential` | 支付序号 | 整数 | 0 | 区分同一订单的多条支付记录，不是分期期数
`payment_type` | 支付方式 | 文本 | 0 | 如信用卡、代金券或 boleto 银行付款单
`payment_installments` | 分期期数 | 整数 | 0 | 该支付选择的分期数，不能据此重复累加金额
`payment_value` | 支付金额 | 定点数(2位小数) | 0 | 该支付记录的金额（BRL），按订单汇总时直接求和

### 评价 · olist_order_reviews_dataset.csv

英文原字段 | 中文名称 | 建议类型 | 空字段数 | 含义与使用注意
---|---|---|---:|---
`review_id` | 评价标识 | 文本 | 0 | 原始评价编号，独立唯一性见下方实测
`order_id` | 订单标识 | 文本 | 0 | 订单表的唯一键，明细、评价、支付均通过它关联
`review_score` | 评分 | 整数 | 0 | 1 至 5 星，低分阈值属于后续分析定义
`review_comment_title` | 评论标题 | 文本 | 87,656 | 用户填写的可选标题
`review_comment_message` | 评论正文 | 文本 | 58,247 | 原语言文本，可能含逗号和换行
`review_creation_date` | 问卷创建日期 | 日期时间 | 0 | 满意度问卷发送给客户的时间，不能当成作答时间
`review_answer_timestamp` | 作答时间戳 | 日期时间 | 0 | 用户提交评价的时间

### 商品 · olist_products_dataset.csv

英文原字段 | 中文名称 | 建议类型 | 空字段数 | 含义与使用注意
---|---|---|---:|---
`product_id` | 商品标识 | 文本 | 0 | 关联商品表，同一商品可以出现在多笔订单
`product_category_name` | 葡语品类名 | 文本 | 610 | 与品类翻译表连接，非商品名称
`product_name_lenght` | 商品名称长度 | 整数 | 610 | 名称字符数，保留原始字段拼写
`product_description_lenght` | 描述长度 | 整数 | 610 | 描述字符数，保留原始字段拼写
`product_photos_qty` | 商品图片数 | 整数 | 610 | 商品页面图片数量
`product_weight_g` | 商品重量 | 整数 | 2 | 单位克（g）
`product_length_cm` | 商品长度 | 整数 | 2 | 单位厘米（cm）
`product_height_cm` | 商品高度 | 整数 | 2 | 单位厘米（cm）
`product_width_cm` | 商品宽度 | 整数 | 2 | 单位厘米（cm）

### 卖家 · olist_sellers_dataset.csv

英文原字段 | 中文名称 | 建议类型 | 空字段数 | 含义与使用注意
---|---|---|---:|---
`seller_id` | 卖家标识 | 文本 | 0 | 关联卖家表，同一订单可能涉及多个卖家
`seller_zip_code_prefix` | 卖家邮编前缀 | 文本 | 0 | 邮编前五位，用于估计发货区域
`seller_city` | 卖家城市 | 文本 | 0 | 卖家登记城市，不一定是实际发货仓
`seller_state` | 卖家所在州 | 文本 | 0 | 卖家登记州代码

### 地理位置 · olist_geolocation_dataset.csv

英文原字段 | 中文名称 | 建议类型 | 空字段数 | 含义与使用注意
---|---|---|---:|---
`geolocation_zip_code_prefix` | 邮编前缀 | 文本 | 0 | 同一前缀可有多组坐标，不可直接作为唯一键
`geolocation_lat` | 纬度 | 浮点数 | 0 | 十进制度，南纬为负
`geolocation_lng` | 经度 | 浮点数 | 0 | 十进制度，西经为负
`geolocation_city` | 坐标对应城市 | 文本 | 0 | 地理表中的城市原文
`geolocation_state` | 坐标对应州 | 文本 | 0 | 地理表中的州代码

### 品类翻译 · product_category_name_translation.csv

英文原字段 | 中文名称 | 建议类型 | 空字段数 | 含义与使用注意
---|---|---|---:|---
`product_category_name` | 葡语品类名 | 文本 | 0 | 与品类翻译表连接，非商品名称
`product_category_name_english` | 英文品类名 | 文本 | 0 | 用于图表展示或跨语言说明

## 04　分类取值速查

字段 | 原始值 | 说明 | 记录数
---|---|---|---:
order_status | delivered | 已送达 | 96,478
order_status | shipped | 已发运 | 1,107
order_status | canceled | 已取消 | 625
order_status | unavailable | 不可用 | 609
order_status | invoiced | 已开票 | 314
order_status | processing | 处理中 | 301
order_status | created | 已创建 | 5
order_status | approved | 已批准 | 2
payment_type | credit_card | 信用卡 | 76,795
payment_type | boleto | 银行付款单 | 19,784
payment_type | voucher | 代金券 | 5,775
payment_type | debit_card | 借记卡 | 1,529
payment_type | not_defined | 未定义 | 3

## 05　原始文件校验

位置为项目下的 `data/raw/`。以下为本次下载后计算的 SHA-256，供后续检查文件是否发生变化。

文件 | SHA-256
---|---
olist.zip | `967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784`
olist_customers_dataset.csv | `983a422239e1712ded753b3bf9ecf47dc73f144d306029dcfa99e70a226883d2`
olist_geolocation_dataset.csv | `b514f6fc991b9566aeba02aa5d67e2c3630f034b60a0e05aa0d082a3b66d88d6`
olist_order_items_dataset.csv | `0bc4d068c4fe38cbb01bd90e8746e3c613fe7b4baef75fab7b0e329701c3e279`
olist_order_payments_dataset.csv | `4f713964f2815dbbaa40b9488268c55aac3627bfce5aa96cf58d1f3616de3cc0`
olist_order_reviews_dataset.csv | `012b61c7593e34f51fa614efdf802b9c7056ce6aae5307ddb93236e7cfc797d7`
olist_orders_dataset.csv | `8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf`
olist_products_dataset.csv | `3e6569628a17fbc75fd206ee357b59e20364b9afa90f5b6cd5b4d624c58aa9cc`
olist_sellers_dataset.csv | `1f643d2b950373b85735e7794b20986f528d7a000432e7c6f9bcbb44d0846a0e`
product_category_name_translation.csv | `a81f0d1f27b27e7293f761bc79e3ce8f348ee39c4b3ed3e49bde38f478586278`