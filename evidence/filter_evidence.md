# Filter evidence: four criteria combined

`BasketRepository.search(item_text='milk', period=2015, min_size=5, min_item_total=100)` — items whose name contains 'milk', bought in 2015, in baskets of at least 5 different items, and only items bought at least 100 times in 2015 (this drops condensed milk, which the name filter alone would keep). Item and date filters run in SQL; basket size and popularity are applied in Python afterwards (filtering them in SQL would need subqueries, which the course does not cover).

```sql
SELECT transactions.basket_code, transactions.member_number, transactions.transaction_date, items.item_name, basket_items.quantity FROM basket_items JOIN transactions ON basket_items.transaction_id = transactions.transaction_id JOIN items ON basket_items.item_id = items.item_id WHERE items.item_name LIKE ? AND transactions.transaction_date BETWEEN ? AND ? ORDER BY transactions.transaction_date, transactions.member_number, items.item_name ;
```

Parameter values: `['%milk%', '2015-01-01', '2015-12-31']` · 322 record(s) in 300 basket(s)

| basket | member | date | basket size | matching items |
|---|---|---|---|---|
| 2851_2015-01-01 | 2851 | 2015-01-01 | 5 | whole milk |
| 3751_2015-01-01 | 3751 | 2015-01-01 | 5 | whole milk |
| 2573_2015-01-03 | 2573 | 2015-01-03 | 8 | whole milk |
| 3821_2015-01-03 | 3821 | 2015-01-03 | 6 | whole milk |
| 4324_2015-01-05 | 4324 | 2015-01-05 | 6 | whole milk |
| 4405_2015-01-06 | 4405 | 2015-01-06 | 5 | whole milk |
| 4911_2015-01-07 | 4911 | 2015-01-07 | 5 | uht-milk |
| 4981_2015-01-10 | 4981 | 2015-01-10 | 6 | whole milk |
| 2210_2015-01-13 | 2210 | 2015-01-13 | 5 | whole milk |
| 3247_2015-01-13 | 3247 | 2015-01-13 | 6 | uht-milk |
| 1943_2015-01-14 | 1943 | 2015-01-14 | 8 | uht-milk, whole milk |
| 4676_2015-01-15 | 4676 | 2015-01-15 | 6 | whole milk |
| 3581_2015-01-16 | 3581 | 2015-01-16 | 7 | whole milk |
| 1967_2015-01-20 | 1967 | 2015-01-20 | 5 | whole milk |
| 1353_2015-01-21 | 1353 | 2015-01-21 | 6 | butter milk |

(first 15 baskets shown)
