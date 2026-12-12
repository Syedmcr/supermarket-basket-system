# CRUD evidence: create, read, update and delete basket records

Each step calls a `BasketRepository` method on member 1808's basket of 21-07-2015 and then reads the basket back with `get_basket()` (read). Every change runs inside one `with connection:` transaction; all values are `?` parameters.

## 0. Before any change

| item | quantity |
|---|---|
| candy | 1 |
| rolls/buns | 1 |
| tropical fruit | 1 |

Table rows: {'members': 3898, 'items': 167, 'transactions': 14963, 'basket_items': 38006}

## 1. Create — `add_item(member, date, 'butter', '2')`

| item | quantity |
|---|---|
| butter | 2 |
| candy | 1 |
| rolls/buns | 1 |
| tropical fruit | 1 |

## 2. Update — `update_quantity(member, date, 'butter', '3')`

| item | quantity |
|---|---|
| butter | 3 |
| candy | 1 |
| rolls/buns | 1 |
| tropical fruit | 1 |

## 3. Delete — `delete_item(member, date, 'butter')`

| item | quantity |
|---|---|
| candy | 1 |
| rolls/buns | 1 |
| tropical fruit | 1 |

## 4. A new basket on another date, then deleting its only item

`add_item('1808', '02-01-2016', 'coffee')` creates the basket (a new `transactions` row):

| item | quantity |
|---|---|
| coffee | 1 |

Table rows: {'members': 3898, 'items': 167, 'transactions': 14964, 'basket_items': 38007}

`delete_item(...)` removes the item and, because the basket is now empty, the basket itself (the member is kept):

*No basket: member 1808 has no trip on 02-01-2016.*

Table rows: {'members': 3898, 'items': 167, 'transactions': 14963, 'basket_items': 38006}

## 5. Invalid changes are refused with a plain-English message and nothing is stored

| attempted change | message shown |
|---|---|
| unknown item | 'pomegranate' is not a known item. Check the spelling, or search the item names first. |
| quantity 0 | The quantity must be 1 or more (got 0). To remove the item, delete it instead. |
| impossible date | Sorry, that is an invalid date '31-02-2015' (expected a real date written as DD-MM-YYYY). |
| item not in the basket | 'butter' is not in member 1808's basket on 21-07-2015. |

Table rows afterwards: {'members': 3898, 'items': 167, 'transactions': 14963, 'basket_items': 38006} — the same as before step 1.
