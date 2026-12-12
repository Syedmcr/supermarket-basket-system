# Data structure and algorithm evidence: item co-occurrence graph

Items are nodes; an undirected link joins two items bought in the same basket, weighted by the number of baskets containing both. Stored as a weighted adjacency list (dictionary of dictionaries).

- Items (nodes): 167
- Links (edges): 6260
- Density: 0.45 of all possible pairs
- Time to build from the database (this run, includes fetching the records): 81 ms
- Time for one breadth-first search over the whole graph (min_weight 1): 2.72 ms

## Neighbour ranking — customers who bought whole milk also bought…  O(d + k log d) with the heap

| item | baskets together |
|---|---|
| other vegetables | 222 |
| rolls/buns | 209 |
| soda | 174 |
| yogurt | 167 |
| sausage | 134 |
| tropical fruit | 123 |
| root vegetables | 113 |
| bottled beer | 107 |
| bottled water | 107 |
| citrus fruit | 107 |

## Association-rule measures — whole milk's partners  O(1) per pair

Lift below 1 means bought together less often than chance would predict. The partners bought with whole milk most often have lift at or below 1: whole milk is simply in many baskets.

| partner | together | confidence (%) | lift |
|---|---|---|---|
| other vegetables | 222 | 9.4 | 0.77 |
| rolls/buns | 209 | 8.8 | 0.8 |
| soda | 174 | 7.4 | 0.76 |
| yogurt | 167 | 7.1 | 0.82 |
| sausage | 134 | 5.7 | 0.94 |
| tropical fruit | 123 | 5.2 | 0.77 |
| root vegetables | 113 | 4.8 | 0.69 |
| bottled beer | 107 | 4.5 | 1.0 |

## Strongest pairs by lift (bought together in at least 20 baskets)

| item | bought with | together | lift |
|---|---|---|---|
| citrus fruit | specialty chocolate | 21 | 1.65 |
| beverages | sausage | 23 | 1.54 |
| napkins | pastry | 26 | 1.52 |
| curd | sausage | 44 | 1.45 |
| bottled water | sugar | 22 | 1.37 |
| canned beer | white bread | 23 | 1.37 |
| brown bread | canned beer | 36 | 1.36 |
| chewing gum | yogurt | 21 | 1.36 |
| frankfurter | margarine | 24 | 1.32 |
| processed cheese | rolls/buns | 22 | 1.32 |

## Most common pairs  O(E + k log E) with the heap

| item | bought with | baskets together |
|---|---|---|
| other vegetables | whole milk | 222 |
| rolls/buns | whole milk | 209 |
| soda | whole milk | 174 |
| whole milk | yogurt | 167 |
| other vegetables | rolls/buns | 158 |
| other vegetables | soda | 145 |
| sausage | whole milk | 134 |
| tropical fruit | whole milk | 123 |
| other vegetables | yogurt | 121 |
| rolls/buns | soda | 121 |

## Most connected items (degree)  O(V + k log V) with the heap

| item | different items bought with it |
|---|---|
| whole milk | 155 |
| other vegetables | 153 |
| rolls/buns | 152 |
| soda | 150 |
| bottled water | 147 |
| tropical fruit | 147 |
| yogurt | 146 |
| sausage | 145 |
| canned beer | 142 |
| root vegetables | 142 |

## Breadth-first search over strong links only  O(V + E)

How many items are reached from an item when only links of at least `min_weight` shared baskets are followed. Low limits reach almost everything because popular 'hub' items link to nearly every product.

| start item | min_weight | items reached | first items reached |
|---|---|---|---|
| whole milk | 100 | 10 | other vegetables, rolls/buns, soda, yogurt, sausage, tropical fruit … |
| whole milk | 50 | 28 | other vegetables, rolls/buns, soda, yogurt, sausage, tropical fruit … |
| whole milk | 20 | 63 | other vegetables, rolls/buns, soda, yogurt, sausage, tropical fruit … |
| yogurt | 100 | 10 | whole milk, other vegetables, rolls/buns, soda, sausage, tropical fruit … |
| yogurt | 50 | 28 | whole milk, other vegetables, rolls/buns, soda, sausage, tropical fruit … |
| yogurt | 20 | 63 | whole milk, other vegetables, rolls/buns, soda, sausage, tropical fruit … |
| soda | 100 | 10 | whole milk, other vegetables, rolls/buns, yogurt, sausage, tropical fruit … |
| soda | 50 | 28 | whole milk, other vegetables, rolls/buns, sausage, yogurt, tropical fruit … |
| soda | 20 | 63 | whole milk, other vegetables, rolls/buns, sausage, yogurt, tropical fruit … |

## Priority queue (binary heap) for top-k rankings  O(n + k log n) instead of O(n log n)

`RankingHeap` builds a binary min-heap of all 6,260 item pairs with `heapq.heapify` (O(n)) and removes only the k best with `heappop` (O(log n) each). Sorting every pair first costs O(n log n) whatever k is. Average of 300 runs on this machine:

| k | sort all, then keep k (ms) | heap: build, then pop k (ms) | same result |
|---|---|---|---|
| 1 | 1.81 | 1.69 | yes |
| 10 | 1.81 | 1.72 | yes |
| 100 | 1.80 | 1.75 | yes |
| 1000 | 1.81 | 2.41 | yes |
| 6260 | 1.83 | 5.75 | yes |

What this shows: both give the same answer every time. For small k the two take about the same time on this dataset (the differences are within run-to-run noise): most of the time goes on working out each pair's sort key, which both methods do once per pair, and Python's sort is fast compiled code. When k approaches n (last rows) the heap is clearly slower, as the Big-O predicts. So with 6,260 pairs the heap's O(n + k log n) advantage is theoretical; it would only show on far larger data (millions of pairs) with small k, and a plain sort remains the better choice for a full ranking.

## Suggestions for a whole basket ("Often bought with this basket")

Member 2107's basket of 01-03-2015: bottled beer, brown bread, butter, coffee, frankfurter, margarine, soda, sugar. `suggest_for(basket, 5)` keeps items not in the basket that are linked to one of its items with lift above 1 in at least 20 shared baskets, ranked by the strongest lift. These come from patterns in all baskets, not a trained model.

| suggested item | because it is bought with | lift | basket items it links to |
|---|---|---|---|
| bottled water | sugar | 1.37 | 1 |
| canned beer | brown bread | 1.36 | 1 |
| beef | margarine | 1.28 | 2 |
| oil | soda | 1.25 | 1 |
| sausage | bottled beer | 1.22 | 2 |
