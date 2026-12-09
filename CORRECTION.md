# Timeout sensitivity correction

The retry script now compares sets of ground facts after normalizing both
JSON lists and replay tuples. The previous comparison marked seven equal
successors as different because their Python container types differed.

The archived primary run remains 608 divergent pairs out of 1,743.
Among the 15 recovered comparisons, eight diverged and seven agreed.
The corrected fixed-cohort result is 616 of 1,758 (35.04%), an increase
of 0.16 percentage points over the primary run. The recovered plans,
timeout statuses, exact BFS results and A* validation records are unchanged.
