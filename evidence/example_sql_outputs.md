# Example SQL queries and outputs

Run against `evidence/basket.db` (the provided dataset after cleaning). Values are sent as `?` parameters, never written into the SQL.

## Most bought items

*Which items sell the most units?* — SQL skills: JOIN, GROUP BY, SUM, ORDER BY, LIMIT

```sql
SELECT items.item_name, SUM(basket_items.quantity) AS units
FROM basket_items
JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
JOIN items ON basket_items.item_id = items.item_id
GROUP BY items.item_name
ORDER BY units DESC, items.item_name
LIMIT ?;
```

Parameter values: `[10]` · 10 row(s) · 17.3 ms

| item | units |
|---|---|
| whole milk | 2502 |
| other vegetables | 1898 |
| rolls/buns | 1716 |
| soda | 1514 |
| yogurt | 1334 |
| root vegetables | 1071 |
| tropical fruit | 1032 |
| bottled water | 933 |
| sausage | 924 |
| citrus fruit | 812 |

## Items whose name contains…

*Which items match a word, and how many units of each sold?* — SQL skills: JOIN, LIKE, GROUP BY, SUM

```sql
SELECT items.item_name, SUM(basket_items.quantity) AS units
FROM basket_items
JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
JOIN items ON basket_items.item_id = items.item_id
WHERE items.item_name LIKE ?
GROUP BY items.item_name
ORDER BY units DESC;
```

Parameter values: `['%milk%']` · 4 row(s) · 10.4 ms

| item | units |
|---|---|
| whole milk | 2502 |
| uht-milk | 323 |
| butter milk | 263 |
| condensed milk | 98 |

## Items in at least N baskets

*Which items appear in many different baskets?* — SQL skills: JOIN, GROUP BY, COUNT, HAVING

```sql
SELECT items.item_name, COUNT(*) AS baskets
FROM basket_items
JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
JOIN items ON basket_items.item_id = items.item_id
GROUP BY items.item_name
HAVING COUNT(*) >= ?
ORDER BY baskets DESC, items.item_name;
```

Parameter values: `[1000]` · 7 row(s) · 10.8 ms

| item | baskets |
|---|---|
| whole milk | 2363 |
| other vegetables | 1827 |
| rolls/buns | 1646 |
| soda | 1453 |
| yogurt | 1285 |
| root vegetables | 1041 |
| tropical fruit | 1014 |

## Members with at least N trips

*Which members shop most often?* — SQL skills: GROUP BY, COUNT, HAVING, ORDER BY

```sql
SELECT member_number, COUNT(*) AS trips
FROM transactions
GROUP BY member_number
HAVING COUNT(*) >= ?
ORDER BY trips DESC, member_number;
```

Parameter values: `[9]` · 74 row(s) · 0.7 ms

| member_number | trips |
|---|---|
| 1379 | 11 |
| 2193 | 11 |
| 2271 | 11 |
| 3737 | 11 |
| 4338 | 11 |
| 1052 | 10 |
| 1275 | 10 |
| 1410 | 10 |
| 1574 | 10 |
| 1793 | 10 |
| 1908 | 10 |
| 2394 | 10 |
| 2524 | 10 |
| 2625 | 10 |
| 3082 | 10 |

(first 15 rows shown)

## One member's baskets

*What did one member buy on each trip?* — SQL skills: JOIN, WHERE, GROUP BY, COUNT, ORDER BY

```sql
SELECT transactions.basket_code, transactions.transaction_date, COUNT(*) AS different_items,
       SUM(basket_items.quantity) AS units
FROM basket_items
JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
JOIN items ON basket_items.item_id = items.item_id
WHERE transactions.member_number = ?
GROUP BY transactions.basket_code
ORDER BY transactions.transaction_date;
```

Parameter values: `[1808]` · 4 row(s) · 0.1 ms

| basket_code | date | different_items | units |
|---|---|---|---|
| 1808_2014-11-29 | 2014-11-29 | 2 | 2 |
| 1808_2014-12-15 | 2014-12-15 | 3 | 3 |
| 1808_2015-02-04 | 2015-02-04 | 2 | 2 |
| 1808_2015-07-21 | 2015-07-21 | 3 | 3 |

## Members who have no baskets

*Which registered members have no shopping trips left (e.g. after deletes)?* — SQL skills: LEFT JOIN, IS NULL

```sql
SELECT members.member_number
FROM members
LEFT JOIN transactions ON members.member_number = transactions.member_number
WHERE transactions.transaction_id IS NULL
ORDER BY members.member_number;
```

Parameter values: `[]` · 0 row(s) · 1.0 ms

No rows.

## Largest baskets

*Which shopping trips had the most different items?* — SQL skills: JOIN, GROUP BY, COUNT, ORDER BY, LIMIT

```sql
SELECT transactions.basket_code, transactions.member_number, transactions.transaction_date,
       COUNT(*) AS different_items
FROM basket_items
JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
JOIN items ON basket_items.item_id = items.item_id
GROUP BY transactions.basket_code
ORDER BY different_items DESC, transactions.basket_code
LIMIT ?;
```

Parameter values: `[10]` · 10 row(s) · 11.6 ms

| basket_code | member_number | date | different_items |
|---|---|---|---|
| 1780_2015-07-12 | 1780 | 2015-07-12 | 10 |
| 1290_2015-04-24 | 1290 | 2015-04-24 | 9 |
| 1366_2015-05-29 | 1366 | 2015-05-29 | 9 |
| 1669_2015-08-19 | 1669 | 2015-08-19 | 9 |
| 1757_2015-06-15 | 1757 | 2015-06-15 | 9 |
| 2086_2015-03-09 | 2086 | 2015-03-09 | 9 |
| 2393_2015-04-17 | 2393 | 2015-04-17 | 9 |
| 2433_2015-08-23 | 2433 | 2015-08-23 | 9 |
| 2465_2015-12-27 | 2465 | 2015-12-27 | 9 |
| 2560_2015-11-26 | 2560 | 2015-11-26 | 9 |

## Baskets containing an item

*Who bought a particular item, and when?* — SQL skills: JOIN, WHERE, ORDER BY, LIMIT

```sql
SELECT transactions.basket_code, transactions.member_number, transactions.transaction_date,
       basket_items.quantity
FROM basket_items
JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
JOIN items ON basket_items.item_id = items.item_id
WHERE items.item_name = ?
ORDER BY transactions.transaction_date DESC, transactions.member_number
LIMIT ?;
```

Parameter values: `['whole milk', 20]` · 20 row(s) · 0.9 ms

| basket_code | member_number | date | quantity |
|---|---|---|---|
| 1527_2015-12-30 | 1527 | 2015-12-30 | 1 |
| 1769_2015-12-30 | 1769 | 2015-12-30 | 1 |
| 2997_2015-12-30 | 2997 | 2015-12-30 | 1 |
| 1218_2015-12-29 | 1218 | 2015-12-29 | 1 |
| 2309_2015-12-29 | 2309 | 2015-12-29 | 2 |
| 2563_2015-12-29 | 2563 | 2015-12-29 | 1 |
| 3118_2015-12-29 | 3118 | 2015-12-29 | 1 |
| 4285_2015-12-29 | 4285 | 2015-12-29 | 1 |
| 2222_2015-12-28 | 2222 | 2015-12-28 | 1 |
| 2879_2015-12-28 | 2879 | 2015-12-28 | 1 |
| 4306_2015-12-28 | 4306 | 2015-12-28 | 1 |
| 4719_2015-12-28 | 4719 | 2015-12-28 | 1 |
| 2465_2015-12-27 | 2465 | 2015-12-27 | 1 |
| 3042_2015-12-27 | 3042 | 2015-12-27 | 1 |
| 4190_2015-12-27 | 4190 | 2015-12-27 | 1 |

(first 15 rows shown)

## Baskets per day between two dates

*How busy was each day in a period?* — SQL skills: WHERE, BETWEEN, GROUP BY, COUNT

```sql
SELECT transaction_date, COUNT(*) AS baskets
FROM transactions
WHERE transaction_date BETWEEN ? AND ?
GROUP BY transaction_date
ORDER BY transaction_date;
```

Parameter values: `['2015-12-01', '2015-12-31']` · 30 row(s) · 0.1 ms

| date | baskets |
|---|---|
| 2015-12-01 | 22 |
| 2015-12-02 | 22 |
| 2015-12-03 | 23 |
| 2015-12-04 | 17 |
| 2015-12-05 | 20 |
| 2015-12-06 | 17 |
| 2015-12-07 | 12 |
| 2015-12-08 | 23 |
| 2015-12-09 | 14 |
| 2015-12-10 | 12 |
| 2015-12-11 | 18 |
| 2015-12-12 | 16 |
| 2015-12-13 | 13 |
| 2015-12-14 | 20 |
| 2015-12-15 | 19 |

(first 15 rows shown)

## Busiest days

*Which days had the most shopping trips?* — SQL skills: GROUP BY, COUNT, ORDER BY, LIMIT

```sql
SELECT transaction_date, COUNT(*) AS baskets
FROM transactions
GROUP BY transaction_date
ORDER BY baskets DESC, transaction_date
LIMIT ?;
```

Parameter values: `[10]` · 10 row(s) · 0.8 ms

| date | baskets |
|---|---|
| 2014-08-28 | 39 |
| 2014-10-27 | 36 |
| 2014-05-30 | 35 |
| 2014-11-05 | 35 |
| 2014-04-03 | 34 |
| 2014-04-13 | 34 |
| 2015-01-21 | 34 |
| 2014-07-07 | 33 |
| 2014-09-21 | 32 |
| 2015-08-21 | 32 |
