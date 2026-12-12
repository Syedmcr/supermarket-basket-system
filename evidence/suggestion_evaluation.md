# Evidence: do the suggestions predict real purchases?

Method (`RecommendationEvaluator`): the co-occurrence graph learns only from baskets dated **before** a cutoff. Every later basket with two or more items is tested by hiding each of its items in turn; each method suggests items for the rest of the basket. A **hit** means the hidden item was among the first k suggestions; the hit rate is the share of test cases with a hit. Random guessing is the exact chance (k ÷ items not in the basket), not a simulation.

## Main result: learn before 1 Jul 2015, lift links in at least 20 shared baskets

11,484 baskets learned from, 3,479 tested, 9,929 test cases (skipped: 43 one-item baskets, 0 items never seen before the cutoff).

| method | hit rate top 1 (%) | hit rate top 3 (%) | hit rate top 5 (%) | hit rate top 10 (%) | suggestions given (avg) |
|---|---|---|---|---|---|
| Most popular items | 7.7 | 17.7 | 24.6 | 37.3 | 10.0 |
| Bought together most | 7.5 | 16.9 | 23.6 | 36.5 | 10.0 |
| Lift suggestions (the dashboard's) | 2.0 | 4.1 | 4.7 | 4.9 | 2.1 |
| Random guess | 0.6 | 1.8 | 3.0 | 6.1 |  |

- Best at 5: **Most popular items** found the hidden item 24.6% of the time, against 3.0% for a random guess.
- Using the basket does not help here: *bought together most* (23.6%) does no better than suggesting the most popular items to everyone (24.6%). Popular items such as whole milk are in so many baskets that they dominate both lists.
- The lift suggestions (4.7%) aim at a different goal: items bought with the basket *more often than chance*, which are the less obvious items worth recommending. They leave out the popular items shoppers buy anyway, and give only 2.1 suggestions on average (at most 10), because few links pass the lift and 20-basket tests.

## Does the cutoff change the answer? (hit rate in the top 5, %)

| learn before | baskets learned from | test cases | Most popular items | Bought together most | Lift suggestions (the dashboard's) | Random guess |
|---|---|---|---|---|---|---|
| 2015-01-01 | 7981 | 19901 | 23.9 | 22.1 | 0.7 | 3.0 |
| 2015-04-01 | 9722 | 14982 | 24.4 | 23.3 | 3.1 | 3.0 |
| 2015-07-01 | 11484 | 9929 | 24.6 | 23.6 | 4.7 | 3.0 |
| 2015-10-01 | 13251 | 4846 | 24.8 | 24.5 | 5.4 | 3.0 |

The ranking of the methods is the same at every cutoff: popularity first, bought-together close behind, lift well below both. With less training data the lift method passes even fewer links, so it gives almost no suggestions.

## The lift method's minimum shared baskets (learn before 1 Jul 2015)

| at least this many shared baskets | suggestions given (avg) | hit rate top 5 (%) | hit rate top 10 (%) |
|---|---|---|---|
| 1 | 10.0 | 0.4 | 0.8 |
| 5 | 9.3 | 3.0 | 6.9 |
| 20 | 2.1 | 4.7 | 4.9 |
| 50 | 0.5 | 1.5 | 1.5 |

Lowering the minimum gives more suggestions but does not make them predictive: with no minimum the lift method fills all 10 places yet scores below random guessing, because the highest lifts belong to rare pairs seen in only a handful of baskets. This is why the dashboard keeps a minimum, and why its lift suggestions are presented as cross-selling ideas rather than predictions.
