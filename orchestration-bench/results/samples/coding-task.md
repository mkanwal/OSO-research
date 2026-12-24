# A sample coding task: 3 steps, tight

`code-tight-003-0000`, made by our generator. "Tight" means each step builds on the ones before it.

## What an agent sees (steps hidden, as on the main ladder)

~~~text
TASK 1d2be8f2

Write Python 3, using only the standard library. The answer is a set of modules, called pieces.
The piece NAME is the module NAME.py. It must define a function NAME(xs) that takes a tuple of integers and returns a tuple of integers. A piece uses another one by importing it, for example `from other import other`. Imports must not form a circle. A name is lower-case, has at most 100 characters and must not be the name of a standard module. The final result is the piece `target`: its function target(xs) is tested on inputs you do not see, of 0 to 12 integers that may be negative.
A series is a list of integers that may be empty. Each rule makes a new series from older ones and leaves those as they were. After every rule, only the first 32 values are kept and each is replaced by its remainder modulo 1009, so that it lies from 0 to 1008. A remainder is never negative.

`target(xs)` returns series tama, as the task text defines it. How to split the work into pieces is up to you.

The rules, in no particular order:
- Series momu: add up the values at the same position: 19 times the one in series riva plus 26 times the one in series nofi, plus 91; the result is as long as the longest of them, and a missing value counts as 0.
- Series mevo: multiply every value of the input `xs` by 30, then add 60.
- Series nofi: start from series biro; drop every value for which some earlier value leaves the same remainder when divided by 7.
- Series riva: start from series ninu; add to each value 6 times the length of the longest run of neighbours that ends with it and in which the remainder when divided by 4 rises at every step (the value alone has length 1).
- Series tama: start from series lomi; add to each value 29 times the largest sum of a run of one or more neighbours that ends with it, where 606 is first taken off every value in the run.
- Series lomi: start from series momu; add to each value 18 times the number of earlier values whose remainder when divided by 5 is larger.
- Series ninu: start from series mevo; add to each value 24 times the number of places back to the nearest earlier value whose remainder when divided by 4 is at least as large (1 for the value just before; 0 if there is none).
- Series muvo: multiply every value of series riva by 2, then add 73.
- Series biro: start from series muvo; add to each value 30 times its place, counted from 1, when the values are ordered by remainder when divided by 5, smallest first; among equal remainders the one that stands later in the series comes first.

Examples:
target((8, 2)) == (886, 291)
target((9, 5, 1)) == (210, 474, 967)
target((150, 428, 631, -437)) == (319, 542, 223, 411)

=== goal target ===
`target(xs)` returns series tama, as the task text defines it.
=== end ===

ASK solve. Reply with one block per piece you add or replace: a line `=== piece NAME ===`, the text, a line `=== end ===`. The final result must be in the piece named `target`.
~~~

## Our own steps and solution (never shown to an agent)

### n01

`n01(xs)` returns the series that these rules make, one after the other. After every rule, keep the first 32 values, each modulo 1009.
1. Multiply every value of `xs` by 30, then add 60.
2. Add to each value 24 times the number of places back to the nearest earlier value whose remainder when divided by 4 is at least as large (1 for the value just before; 0 if there is none).
3. Add to each value 6 times the length of the longest run of neighbours that ends with it and in which the remainder when divided by 4 rises at every step (the value alone has length 1).

~~~python
from itertools import zip_longest


def n01(xs):
    x = [30 * p[0] + 60 for p in zip_longest(xs, fillvalue=0)]
    x = [v % 1009 for v in x[:32]]
    x = [v + 24 * next((i - j for j in range(i - 1, -1, -1) if x[j] % 4 >= v % 4), 0)
         for i, v in enumerate(x)]
    x = [v % 1009 for v in x[:32]]
    y, run = [], 0
    for i, v in enumerate(x):
        run = run + 1 if i and x[i - 1] % 4 < v % 4 else 1
        y.append(v + 6 * run)
    x = y
    x = [v % 1009 for v in x[:32]]
    return tuple(x)
~~~

### n02, builds on n01

`n02(xs)` returns the series that these rules make, one after the other. After every rule, keep the first 32 values, each modulo 1009.
1. Multiply every value of `n01(xs)` by 2, then add 73.
2. Add to each value 30 times its place, counted from 1, when the values are ordered by remainder when divided by 5, smallest first; among equal remainders the one that stands later in the series comes first.
3. Drop every value for which some earlier value leaves the same remainder when divided by 7.

~~~python
from itertools import zip_longest
from n01 import n01


def n02(xs):
    x = [2 * p[0] + 73 for p in zip_longest(n01(xs), fillvalue=0)]
    x = [v % 1009 for v in x[:32]]
    x = [v + 30 * (1 + sum(u % 5 < v % 5 or (u % 5 == v % 5 and j > i)
         for j, u in enumerate(x))) for i, v in enumerate(x)]
    x = [v % 1009 for v in x[:32]]
    x = [v for i, v in enumerate(x) if v % 7 not in [u % 7 for u in x[:i]]]
    x = [v % 1009 for v in x[:32]]
    return tuple(x)
~~~

### target, builds on n01, n02

`target(xs)` returns the series that these rules make, one after the other. After every rule, keep the first 32 values, each modulo 1009.
1. Add up the values at the same position: 19 times the one in `n01(xs)` plus 26 times the one in `n02(xs)`, plus 91; the result is as long as the longest of them, and a missing value counts as 0.
2. Add to each value 18 times the number of earlier values whose remainder when divided by 5 is larger.
3. Add to each value 29 times the largest sum of a run of one or more neighbours that ends with it, where 606 is first taken off every value in the run.

~~~python
from itertools import zip_longest
from n01 import n01
from n02 import n02


def target(xs):
    x = [19 * p[0] + 26 * p[1] + 91 for p in zip_longest(n01(xs), n02(xs), fillvalue=0)]
    x = [v % 1009 for v in x[:32]]
    x = [v + 18 * sum(u % 5 > v % 5 for u in x[:i]) for i, v in enumerate(x)]
    x = [v % 1009 for v in x[:32]]
    y, best = [], 0
    for v in x:
        best = max(best, 0) + v - 606
        y.append(v + 29 * best)
    x = y
    x = [v % 1009 for v in x[:32]]
    return tuple(x)
~~~

## How it is checked

- Our solution: final check says **ok**; the target rests on 3 of 3 pieces.
- 45 broken versions were made with the task, and all of them must fail. One of them (`drop-rule` in n02), put in place of our own n02: final check says **wrong**.
- The agent's own check before handing in uses only the examples above, and this mistake passes them: it would not notice. That is why the final check uses other, hidden inputs.

The broken piece:

~~~python
from itertools import zip_longest
from n01 import n01


def n02(xs):
    x = [2 * p[0] + 73 for p in zip_longest(n01(xs), fillvalue=0)]
    x = [v % 1009 for v in x[:32]]
    x = [v + 30 * (1 + sum(u % 5 < v % 5 or (u % 5 == v % 5 and j > i)
         for j, u in enumerate(x))) for i, v in enumerate(x)]
    x = [v % 1009 for v in x[:32]]
    return tuple(x)
~~~
