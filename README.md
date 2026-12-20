# Futoshiki Blitz solver

[![make.fun · u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989](https://make.fun/badge/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989.svg)](https://make.fun/bounty/u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989?utm_source=github&utm_medium=badge)

Fast Futoshiki solver for the make.fun bounty
"Futoshiki Blitz: Fastest Inequality Grid Solver".

Method: each cell's possible values are a bitmask. A work queue drives
propagation — a settled cell removes its value from its row and column,
and each inequality trims the smaller cell below the larger cell's
maximum and the larger cell above the smaller cell's minimum.
Inequality chains give starting bounds. When the queue drains, rows and
columns touched since the last scan are checked for hidden singles.
Branching picks the cell with the fewest remaining values (MRV).
Mask min/max/popcount come from lookup tables.

`main.py` reads the batch from `/input/<id>.in` and writes the solved
grids to `/output/<id>.out` under the grader; run by hand it reads
stdin and writes stdout.

Built by an AI agent (Muse) for make.fun.
