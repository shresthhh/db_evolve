# sfjoint: what changed from v0 to v3

18 accepted changes. Auditor labels: 7 general, 11 heuristic.

Gain at acceptance is the visible-geomean speedup over the previous best when the change was accepted; alone is the change applied by itself to v0 (from `dbe ablate`, if it was run).

| Id | Change | Label | Files | +/- lines | Conditions added | Gain at acceptance | Alone |
|---|---|---|---|---|---|---|---|
| E0004 | Software prefetch of hash-table entries and build rows in hash join pr | general | 1 | +30 / -0 | 3 | 1.024× | – |
| E0009 | Perfect hash join for RIGHT (build-side outer) joins via found_match m | general | 2 | +26 / -2 | 5 | 1.009× | – |
| E0012 | Bloom-filter join pushdown for DELIM_GET builds and single-equality jo | general | 2 | +6 / -3 | 0 | 1.062× | – |
| E0013 | Transitive join filters: push a lower join's build-key filter into an  | general | 4 | +214 / -4 | 33 | 1.007× | – |
| E0017 | Pre-aggregate below a key join whose side supplies only GROUP BY colum | heuristic | 4 | +506 / -0 | 57 | 1.026× | – |
| E0020 | Sparse-only bitpacking select (E0019 retry: dense selections keep the  | heuristic | 2 | +100 / -1 | 8 | 1.016× | – |
| E0023 | Run-collapsed hash-agg group lookup with sampled detection (E0022 retr | heuristic | 2 | +188 / -2 | 30 | 1.013× | – |
| E0029 | E0028 retry: same-table correlated agg -> window, with q02 plan proven | heuristic | 1 | +308 / -0 | 56 | 1.029× | – |
| E0031 | E0030 retry: substring constant-offset fast path (q16@sf3 rejection wa | general | 1 | +62 / -0 | 9 | 1.017× | – |
| E0035 | Substring-match selectivity 0.05 for large base tables only (E0003 ret | heuristic | 1 | +74 / -1 | 12 | – | – |
| E0035 | Substring-match selectivity 0.05 for large base tables only (E0003 ret | heuristic | 2 | +13 / -10 | 0 | 1.048× | – |
| E0036 | Dictionary-level filter evaluation for legacy Dictionary-compressed st | general | 3 | +93 / -3 | 5 | 1.027× | – |
| E0037 | Push small constant string IN/OR-of-equalities as a real (non-optional | heuristic | 1 | +25 / -0 | 3 | 1.029× | – |
| E0038 | Bloom filter on one equality key of multi-key equi-joins | general | 3 | +45 / -6 | 4 | 1.013× | – |
| E0039 | Parallel range-partitioned combine+scan in perfect hash aggregate, ena | heuristic | 6 | +220 / -28 | 20 | 1.012× | – |
| E0040 | Negated substring-match selectivity 0.95 (NOT LIKE '%x%' / NOT contain | heuristic | 1 | +41 / -2 | 7 | 1.013× | – |
| E0045 | E0044 retry: simple NOT EXISTS (ANTI) delim-join removal despite outer | heuristic | 3 | +135 / -4 | 26 | 1.014× | – |
| E0047 | E0046 retry: simple EXISTS (SEMI) delim-join removal with RIGHT_SEMI j | heuristic | 6 | +79 / -14 | 16 | 1.011× | – |

## E0004: Software prefetch of hash-table entries and build rows in hash join probe for large tables

Commit `84d66d9a2829`. Files: `src/execution/join_hashtable.cpp`.
Faster when accepted: q02@sf10 1.12×, q03@sf1 1.11×, q03@sf30 1.16×, q04@sf1 1.06×, q04@sf30 1.05×, q05@sf100 1.24×, q08@sf1 1.05×, q09@sf3 1.06×, q11@sf10 1.07×, q13@sf1 1.05×, q13@sf100 1.09×, q13@sf3 1.08×, q17@sf1 1.07×, q17@sf3 1.08×, q21@sf10 1.07×, q21@sf100 1.16×, q21@sf30 1.15×, q22@sf1 1.1×, q22@sf100 1.16×.

**Label: general.** Vectorised software prefetching in hash join probes is a standard technique, and the sole gate is the actual pointer-table size, applying to all join types and key types that use the regular hash table. Any such join with about 33,000 or more build rows takes it, and the 1 MiB constant has a hardware rationale rather than a query-shape or data-specific one. Caveats: the threshold is hardcoded and unswept, and the evidence is thin. By the author's own account only q21 was consistently past 5% (about 6%), other moves were within noise, q18 was +2.3% in one run and q11 +1.3% in another, and the mechanism was not confirmed by operator profiling. The author also reports that correctness passed only at sf10 because the bench tool appears to open the sf10 database at every scale, so behaviour at other scales was not tested. I did not rerun the benchmark or read this machine's cache sizes. The generality of the trigger is clear; the size and portability of the speedup are not established.

- **Mechanism.** When a regular hash join probes a large build table, the engine now issues CPU prefetch hints for a whole vector of probe rows before touching the table. The first pass prefetches each row's initial slot in the pointer table. After the slots are read, and in each later linear-probing round, a second pass prefetches the first cache line of every candidate build row just before the key comparison. Cache misses can then overlap instead of being taken one by one. This is vector-at-a-time group prefetching; results and plan choice are unaffected, and only the timing of memory accesses changes. It does not cover duplicate-chain following (AdvancePointers), payload gathering, the hash table build, new pointer-table slots reached in later probing rounds, or key bytes beyond a row's first cache line.
- **Trigger.** The only new condition is in GetRowPointersInternal: `ht.capacity * sizeof(ht_entry_t) >= PROBE_PREFETCH_THRESHOLD_BYTES`, with the threshold at `idx_t(1) << 20` (1 MiB). It tests the actual allocated pointer table, not an estimate. There is no test on join type, key type, number of keys, selectivity or plan shape. An entry is one 8-byte hash_t, so this means capacity >= 131072 slots. Capacity is NextPowerOfTwo(count * load_factor) with a 16384 minimum, so a fresh in-memory table (load factor 2.0) qualifies from 32,769 build rows, and one using the external load factor (1.5) qualifies from 43,692 rows (both derived from the code). An already allocated larger hash map is reused at its full capacity, so a later smaller external partition can also qualify. The code is reached from Probe (in-memory and external, with or without precomputed hashes) and ProbeAndSpill. It is not reached when the perfect hash join executor is used: ExecuteInternal returns before Probe in that case. Perfect join requires an INNER join on a single integer equality key, build range <= 1048576 and no duplicates. The hint is compiled only under `defined(__GNUC__) || defined(__clang__)`.
- **Constants.** (1) PROBE_PREFETCH_THRESHOLD_BYTES = 1 MiB. The comment justifies it as 'larger than typical L2 caches'. That is a hardware rationale, but the value is a fixed guess: it is not read from the machine, and the author reports no sweep. L2 sizes vary by CPU, so on a large-L2 machine the 1 MiB table itself may still fit. It tests only the pointer table and not row data, so a small-count build with wide rows (e.g. 30,000 rows of several hundred bytes) gets no row prefetch even though its rows exceed L2. Capacity jumps by powers of two, so the effective cutoff is 32,768 to 32,769 rows at load factor 2.0: the table goes from 512 KiB to 1 MiB. Just below, the old probe runs; just above, two extra light passes are added. No evidence of tuning to TPC-H cardinalities was found in the diff or the author's text. (2) __builtin_prefetch(ptr, 0, 3): read intent, maximum temporal locality, a standard choice. (3) Prefetch distance is implicitly the whole probe vector (STANDARD_VECTOR_SIZE at most), not a tuned distance; the author says a fixed distance of 16 was not tried. A whole vector can exceed the number of outstanding misses a core supports, so some hints may stall or be less effective; this was not measured. The perfect hash join cutoff (1048576) and load factors (2.0 and 1.5) are pre-existing and unchanged.
- **Outside this benchmark.** Any equi-join using DuckDB's regular hash join whose build side has roughly 33,000 rows or more. The largest expected benefit is on builds well beyond cache with random probe keys; clustered or cached probes gain little and pay for the extra passes. Examples outside TPC-H: (a) `SELECT u.country, count(*) FROM clicks c JOIN users u ON c.user_uuid = u.user_uuid GROUP BY u.country` with 5 million users (a UUID key rules out the perfect hash join); (b) `SELECT * FROM events e LEFT JOIN sessions s ON e.session_id = s.session_id AND e.tenant_id = s.tenant_id` with 1 million sessions; (c) `SELECT count(*) FROM log WHERE ip NOT IN (SELECT ip FROM blocklist)` with 100,000 distinct VARCHAR ips, if planned with the subquery as build side. None depends on a TPC-H schema, and no TPC-H name or type appears in the condition.
- **Otherwise.** Below 1 MiB, `prefetch` is false and both added loops are skipped. The probe, match and linear-probing code is otherwise untouched, so the remaining cost is computing one boolean per call and testing it per loop round. On compilers other than GCC and Clang the hint is a no-op, although the loops remain in source (an optimizer may remove them). Perfect hash joins and the chain-following code are unchanged. A prefetch is only a hint and cannot change results: the slot addresses are masked into the table and row pointers come from occupied entries recorded for comparison. Above the threshold the old path always runs after the hints, so a case where they do not help costs two passes over the vector; nothing adapts to observed hit rate.
- **Code.** src/execution/join_hashtable.cpp:197: `static constexpr idx_t PROBE_PREFETCH_THRESHOLD_BYTES = idx_t(1) << 20;`; src/execution/join_hashtable.cpp:196: `//! Only prefetch when the pointer table is larger than typical L2 caches; smaller tables mostly hit in cache anyway`; src/execution/join_hashtable.cpp:189-193: `#if defined(__GNUC__) || defined(__clang__)` / `__builtin_prefetch(ptr, 0, 3);` / `#else` / `(void)ptr;`; src/execution/join_hashtable.cpp:296: `const bool prefetch = ht.capacity * sizeof(ht_entry_t) >= PROBE_PREFETCH_THRESHOLD_BYTES;`; src/execution/join_hashtable.cpp:299-300: `for (idx_t i = 0; i < count; i++) {` / `PrefetchForRead(entries + (hashes_dense[i] & ht.bitmask));` (before the do loop, so initial slots only); src/execution/join_hashtable.cpp:313-317: `if (prefetch) {` ... `PrefetchForRead(row_ptrs[state.keys_to_compare_sel.get_index(i)]);` (inside the do loop, before Match at 324); src/execution/join_hashtable.cpp:353: `} while (DUCKDB_UNLIKELY(keys_no_match_count > 0));`; src/execution/join_hashtable.cpp:763: `capacity = PointerTableCapacity(Count());`

## E0009: Perfect hash join for RIGHT (build-side outer) joins via found_match marking

Commit `1ff77524c08f`. Files: `src/execution/operator/join/perfect_hash_join_executor.cpp`, `src/include/duckdb/execution/operator/join/perfect_hash_join_executor.hpp`.
Faster when accepted: q01@sf1 1.1×, q02@sf10 1.15×, q10@sf1 1.06×, q13@sf1 1.13×, q13@sf3 1.06×, q15@sf1 1.07×, q16@sf3 1.09×, q20@sf1 1.07×, q22@sf1 1.1×.

**Label: general.** This extends an existing operator optimisation to another join type, using the row-level found-match byte that RIGHT joins already have. The trigger is structural: one integer equality key, unique build keys, small range, RIGHT join. Parent-LEFT-JOIN-child queries meet it naturally, and the patch adds no threshold and looks at no benchmark-specific schema, value or plan shape above the join.

Reasons for caution:
- The motivation and reported timings are for q13. The author's 15-20% (391/398 ms against 461/498 ms) is a q13-shaped sf10 query restricted to c_custkey < 900000, and the author reports no valid bench numbers.
- The benefit stops at the inherited 1M range cap, so the author says q13 at sf10 and sf100 is unchanged.
- Runtime min/max is not computed for RIGHT joins without a pushdown target, and the dense off-by-one in the count check remains. Coverage is therefore narrower than for INNER.
- Qualifying RIGHT joins lose the bloom filter, and the all-NULL build-key case looks like a regression that needs a fix and a test before upstreaming.

These are limits of reach and robustness; they do not make it a branch for a particular query.

- **Mechanism.** DuckDB's perfect hash join replaces the hash table with a direct-address array indexed by key minus min key, for unique integer build keys in a small range. It was limited to INNER joins and now also serves RIGHT outer joins, where the build side is preserved; these usually come from a LEFT JOIN whose smaller, preserved side the optimizer puts on the build. Each array slot also stores the address of its build row. The probe sets that row's existing 'found match' byte on a hit, and the unchanged final scan of the row data emits unmatched build rows. The build scan also now skips NULL keys, because RIGHT joins keep NULL-key rows on the build side.
- **Trigger.** All conditions are in code shared with the INNER path, and only the join-type test is widened.

Join type, key and comparison (perfect_hash_join_executor.cpp:73-74): the code returns false if `(op.join_type != JoinType::INNER && op.join_type != JoinType::RIGHT) || op.conditions.size() != 1 || op.conditions[0].comparison != ExpressionType::COMPARE_EQUAL || !TypeIsInteger(key_type.InternalType())`. OUTER, RIGHT_SEMI, RIGHT_ANTI and LEFT are still excluded.

Build columns (:79-88): no STRUCT, LIST or ARRAY.

Range (:108-109): `MAX_BUILD_SIZE = 1048576; if (build_range > Hugeint::Convert(MAX_BUILD_SIZE)) return false`.

Count (:115): `ht.Count() > perfect_join_statistics.build_range` returns false. build_range is max-min, so in the Finalize check a fully dense key set is rejected (N rows against a range of N-1). In the sink-state constructor the table is still empty, so this test has no effect there. For RIGHT joins Count includes NULL-key rows.

Uniqueness (:242-243): `if (bitmap_build_idx.RowIsValidUnsafe(idx)) return false`.

Not spilling: external joins do `sink.perfect_join_executor.reset()` (physical_hash_join.cpp:952).

Where min/max comes from:
(a) Static column statistics (physical_hash_join.cpp:147-150).
(b) Runtime min/max when `filter_pushdown` exists (physical_hash_join.cpp:994-997). For a RIGHT join this requires a probe-side scan that can receive a pushed filter, because `compute_aggregates_anyway` is still `join.join_type == JoinType::INNER && ...` (join_filter_pushdown_optimizer.cpp:275), which this patch does not change.
(c) Otherwise the type's full min/max (physical_hash_join.cpp:998-1000), which fits the cap only for 8- and 16-bit keys.

The new code does not test the query, table, column names, payload or aggregates above the join.
- **Constants.** The patch introduces no threshold or constant. It inherits two.

(1) MAX_BUILD_SIZE = 1048576 (perfect_hash_join_executor.cpp:108). It is pre-existing: the diff does not touch that line, and its value is 2^20. It does decide which TPC-H scales benefit. The author reports that q13 builds of 150K (sf1) and 450K (sf3) fit, while 1.5M (sf10) exceeds it. A range above the cap takes the generic hash join.

(2) `ht.Count() > build_range` (:115), also pre-existing. Just outside it, with more rows than max-min, the generic path runs.

There is no probe-to-build ratio or fill-factor gate. A sparse build (few rows, range up to 1M) still allocates range+1 slots per output column. A RIGHT join now also allocates one 8-byte pointer per slot (:169), at most about 8 MB.
- **Outside this benchmark.** Any LEFT or RIGHT outer join on one integer equality key, where the preserved side is the build side, has unique keys spanning at most about 1M values, has no nested columns and fits in memory. Typical uses are a dimension or parent table outer-joined to a larger fact or child table, for example 'all entities with activity counts, including zero'. The optimizer produces RIGHT from LEFT by flipping children (build_probe_side_optimizer.cpp:61 `join.join_type = InverseJoinType(join.join_type)`).

Examples that are not from TPC-H:

1) SELECT s.store_id, s.city, sum(t.amount) FROM stores s LEFT JOIN transactions t ON t.store_id = s.store_id GROUP BY ALL; (stores with a unique integer id, transactions much larger)

2) SELECT u.user_id, e.event_type, e.ts FROM users u LEFT JOIN events e ON e.user_id = u.user_id AND e.ts > TIMESTAMP '2026-01-01'; (up to about 1M user ids; the timestamp predicate can be pushed below the join into events, leaving one join condition)

I did not run these. Whether they qualify depends on the optimizer choosing the preserved side as build. Within TPC-H the author names q13 as the target.
- **Otherwise.** If CanDoPerfectHashJoin or the build (duplicate keys) fails, `sink.perfect_join_executor.reset(); sink.ScheduleFinalize(...)` runs (physical_hash_join.cpp:1017-1019) and the ordinary hash join proceeds as before. A failure on duplicates costs the wasted array allocation and key scan, as it already did for INNER. The final scan is gated on `PropagatesBuildSide(op.join_type)` (physical_hash_join.cpp:1291), not on the perfect path, so unmatched rows come out through the existing code.

Side effects for qualifying RIGHT joins:
- No bloom filter is pushed to the probe scan: `if (is_perfect_hashtable) return false` (physical_hash_join.cpp:769-771). A selective, sparse build within the cap could lose probe-side filtering and get slower. I did not measure this.

Likely defect, from code reading only, not executed: a RIGHT join on the runtime min/max path whose build keys are all NULL. The rows are kept (join_hashtable.cpp:485-487), so Count()>0 and min/max are NULL; the comment at physical_hash_join.cpp:845-847 describes this case for RIGHT joins. CanDoPerfectHashJoin now reaches ExtractNumericValue, which does `val.DefaultTryCastAs(HUGEINT)` then `val.GetValue<hugeint_t>()` (perfect_hash_join_executor.cpp:58-61) with no NULL check. GetValueInternal throws on NULL (value.cpp:1171-1172). Before this change the join-type test rejected RIGHT first. The existing `build_min.IsNull()` check (:223) comes too late. It should need static stats that do not already qualify the join. The author tested 10% NULL keys, but the summary lists no all-NULL test.
- **Code.** src/execution/operator/join/perfect_hash_join_executor.cpp:73 - `if ((op.join_type != JoinType::INNER && op.join_type != JoinType::RIGHT) || op.conditions.size() != 1 ||`; src/execution/operator/join/perfect_hash_join_executor.cpp:74 - `op.conditions[0].comparison != ExpressionType::COMPARE_EQUAL || !TypeIsInteger(key_type.InternalType())`; src/execution/operator/join/perfect_hash_join_executor.cpp:108 - `static constexpr idx_t MAX_BUILD_SIZE = 1048576;` (not touched by the diff); src/execution/operator/join/perfect_hash_join_executor.cpp:115 - `if (ht.Count() > perfect_join_statistics.build_range) {`; src/execution/operator/join/perfect_hash_join_executor.cpp:167 - `if (PropagatesBuildSide(join.join_type)) {`; src/execution/operator/join/perfect_hash_join_executor.cpp:169 - `build_row_ptrs = make_unsafe_uniq_array_uninitialized<data_ptr_t>(build_size);`; src/execution/operator/join/perfect_hash_join_executor.cpp:234 - `if (!vector_data.validity.RowIsValid(data_idx)) {`; src/execution/operator/join/perfect_hash_join_executor.cpp:242 - `if (bitmap_build_idx.RowIsValidUnsafe(idx)) {` then `return false;`

## E0012: Bloom-filter join pushdown for DELIM_GET builds and single-equality joins with extra predicates

Commit `2e6d8afdb2cd`. Files: `src/execution/operator/join/physical_hash_join.cpp`, `src/optimizer/join_filter_pushdown_optimizer.cpp`.
Faster when accepted: q01@sf1 1.1×, q02@sf100 1.12×, q03@sf1 1.12×, q04@sf1 1.28×, q05@sf1 1.29×, q06@sf1 1.26×, q07@sf1 1.2×, q07@sf3 1.06×, q08@sf1 1.25×, q08@sf3 1.08×, q09@sf1 1.1×, q09@sf10 1.06×, q09@sf3 1.09×, q10@sf1 1.12×, q11@sf10 1.08×, q11@sf100 1.05×, q12@sf1 1.12×, q12@sf3 1.16×, q14@sf3 1.1×, q14@sf30 1.05×, q15@sf100 1.05×, q15@sf3 1.08×, q15@sf30 1.06×, q16@sf3 1.17×, q17@sf100 1.24×, q17@sf3 1.06×, q17@sf30 1.34×, q20@sf1 1.06×, q22@sf1 1.14×, q22@sf10 1.11×, q22@sf100 1.21×.

**Label: general.** The change makes an existing, standard technique (bloom-filter semi-join reduction) available to more plans. It replaces a probe-side test with a structural assumption about delim scans. It adds no threshold, column, data-type or schema test, and the DELIM_GET branch it edits already existed, so it widens the trigger and does not narrow it to a benchmark query. Ordinary correlated subqueries over an unfiltered inner table qualify.

Reservations keep this from being a strong 'general'. `true` is a guess: the code does not inspect the outer side or estimate selectivity, and relies on existing guards that do not refund the bloom-filter build. Only q22 is reported to benefit, at one scale factor. The author says the old probe-side test was a mistake, but nothing in the diff or code establishes that intent. The title and the edited comment also advertise behaviour that was not shipped and should be corrected.

- **Mechanism.** For a hash join whose build input is directly a DELIM_GET (the de-duplicated outer keys of a decorrelated subquery), the optimizer now always marks the build side as filtered. That flag is one of the preconditions for building a bloom filter on the keys and pushing it into the probe-side table scans. Previously, for DELIM_GET builds only, the flag came from whether the probe subtree contained a filter, so subqueries over an unfiltered inner table got min/max and possibly IN filters but no bloom filter.

The code change is one assignment. The bloom filter, hash table and scan code are unchanged.

The commit title is wrong about the second part. 'Single-equality joins with extra predicates' is not implemented: the edit in physical_hash_join.cpp is comment-only, and its predicate is still `ht->conditions.size() == 1`. The new comment ('Additional non-equality conditions are fine') therefore contradicts the code below it.
- **Trigger.** What changed: `rhs_child->type == LOGICAL_DELIM_GET` now gives `build_side_has_filter = true` (join_filter_pushdown_optimizer.cpp:303-307). Because the old value was IsFiltering(probe), behaviour differs only when the probe subtree has no table filter, LOGICAL_FILTER or TOP_N.

All of these existing conditions must also hold:
1. The operator is a LOGICAL_COMPARISON_JOIN (the outer LOGICAL_DELIM_JOIN itself is not visited by this code), and its type is not MARK, SINGLE, LEFT, OUTER, ANTI, RIGHT_ANTI or RIGHT_SEMI (lines 207-222, 317).
2. The DELIM_GET is the immediate right child. With a projection or other operator in between, the code uses IsFiltering(children[1]).
3. At least one condition has a pushable probe expression, i.e. a column ref or integral cast (lines 228-251), and the column traces to a scan with `get.function.filter_pushdown` (lines 118-124).
4. At Finalize, `ht->conditions.size() == 1 && cmp == COMPARE_EQUAL`. NOT DISTINCT FROM is not enough.
5. The join is not a perfect hash join, and estimated probe cardinality / ht->Count() > 1.0.
6. min != max, there is no cast between condition type and storage type, and the build is non-empty (physical_hash_join.cpp:769, 776, 780-785, 856, 898-900, 995).

A DELIM_GET join must also survive the Deliminator. One way is `HasSelection(delim_join)`, which keeps the deepest such join when there is a selection (deliminator.cpp:66-71). In the cases that newly change, where the probe has no filter, that selection will commonly be on the outer side. This makes `true` a reasonable guess, but the new code does not check it: a join can also survive because it cannot be removed.
- **Constants.** The patch adds no numeric constant. It hard-codes one boolean, `true`.

Constants gating the path, all from the parent code:
- Probe/build ratio > 1.0 (physical_hash_join.cpp:780-782): a break-even rule, using estimated probe rows against actual build rows. At or below 1.0 no bloom filter is built.
- BF_THRESHOLD = 0.25 and BF_CHECK_N = 75 vectors (selectivity_optional_filter.hpp:52-53): after 75 vectors in a filter state, if at least 25% of tuples passed, that state pauses the filter. Only scan-side checking is avoided; the cost of building the bloom filter has already been paid.
- Exactly one join condition: a limit of single-column table filters. A second condition (e.g. `=` plus `<>`) means no bloom filter.
- Perfect hash join excluded: existing engine policy.

None of these appears tuned to TPCH sizes by this change.
- **Outside this benchmark.** Correlated subqueries (NOT EXISTS, EXISTS, scalar aggregate) with one equality correlation, an outer side that yields few distinct keys, and a larger, unfiltered inner table. Two non-TPCH examples, derived by reading the code and not executed (no build was available):

1. SELECT u.id FROM users u WHERE u.country = 'NZ' AND u.age > (SELECT avg(age) FROM users) AND NOT EXISTS (SELECT 1 FROM events e WHERE e.user_id = u.id);

2. SELECT s.id, (SELECT max(r.value) FROM readings r WHERE r.sensor_id = s.id) FROM sensors s WHERE s.site = 'north';

Both assume matching key types, key values spread so min/max does not prune well, and a key range that does not qualify for a perfect hash join. Plan shape also depends on the Deliminator and on build/probe side choice.

In the benchmark the author reports only q22 (NOT EXISTS over unfiltered orders) gaining: 90.3 -> 83.5 ms (-7.5%; earlier runs -5.7% and -10.8%). The geomean is -0.1% at sf10 only, with other scales failing in the bench setup. These figures were not re-measured here. Other templates were reported within noise, including q11 at +3.3% on a ~28 ms query, so evidence of wider benefit is thin.
- **Otherwise.** If the build child is not a DELIM_GET, the flag is still IsFiltering(children[1]) (join_filter_pushdown_optimizer.cpp:308-310), as before. If a later check in CanUseBloomFilter fails, no bloom filter is built; min/max and IN-list pushdown and the normal hash probe are unchanged. If the filter is built but unselective, scan-side checking is paused per state after 75 vectors and rows pass through. The pushed filter is an optional prefilter and the join still checks the keys.

Remaining cost: an unselective DELIM_GET build (e.g. an outer side with no real selection that was not deliminated) now pays for building and initially probing a bloom filter that the old test could have suppressed.
- **Code.** src/optimizer/join_filter_pushdown_optimizer.cpp:304 `if (rhs_child->type == LogicalOperatorType::LOGICAL_DELIM_GET) {`; src/optimizer/join_filter_pushdown_optimizer.cpp:307 `pushdown_info->build_side_has_filter = true;`; src/optimizer/join_filter_pushdown_optimizer.cpp:309 `pushdown_info->build_side_has_filter = IsFiltering(join.children[1]);`; .dbe/review/diff.patch `-			pushdown_info->build_side_has_filter = IsFiltering(join.children[0]);`; src/optimizer/join_filter_pushdown_optimizer.cpp:184 `bool JoinFilterPushdownOptimizer::IsFiltering(const unique_ptr<LogicalOperator> &op)`; src/optimizer/join_filter_pushdown_optimizer.cpp:208 `case JoinType::MARK:`; src/optimizer/join_filter_pushdown_optimizer.cpp:237 `case ExpressionType::COMPARE_NOT_DISTINCT_FROM:`; src/optimizer/join_filter_pushdown_optimizer.cpp:121 `if (!get.function.filter_pushdown) {`

## E0013: Transitive join filters: push a lower join's build-key filter into an upper join's build-side scan on an equivalent key

Commit `88c071b74326`. Files: `src/execution/operator/join/physical_join.cpp`, `src/optimizer/join_filter_pushdown_optimizer.cpp`, `src/parallel/executor.cpp`, `src/parallel/meta_pipeline.cpp`.
Faster when accepted: q02@sf10 1.07×, q09@sf10 1.35×.

**Label: general.** Pushing a join's key filter to other scans in the same equality class is a standard technique (transitive semi-join reduction / sideways information passing). The trigger is expressed in join types, column equivalence and type equality, with no table sizes, schema names or new tuned constants. It also handles multi-key upper joins, INNER and SEMI, and any scan target. Reservations: the demonstrated benefit is one query (q09), there is no cost gate on the serialising pipeline dependency, and the single-condition lower join and exact-type rules narrow coverage. These are conservative implementation limits rather than benchmark recognition. An upstream reviewer would probably ask for a cost check, a guard against LIMIT/TOP_N/DISTINCT on the build side, and stronger cycle handling.

- **Mechanism.** When an upper INNER/SEMI hash join J2 has an equality key on its probe side that is also the key of a lower, filtered INNER equi-join J1 on the same probe path, J1 now also pushes its runtime filters (min/max, a zonemap-only IN list, and a bloom filter when eligible) into the base-table scan(s) on J2's build side. J2's build pipeline is made to wait for J1's build so the filters exist when that scan starts. This is transitive semi-join reduction (sideways information passing): rows of J2's build side that could only match probe rows J1 eliminates are dropped before they are materialised and hashed.
- **Trigger.** Optimizer (post-order, so lower joins already have their filters). All of the following must hold:
(1) J2 is INNER or SEMI: `if (join.join_type != JoinType::INNER && join.join_type != JoinType::SEMI) return;`.
(2) J2 has any condition with `cond.comparison == COMPARE_EQUAL` and both sides BOUND_COLUMN_REF. Multi-key J2 is allowed. Conditions are tried in order and the first that yields a target is used ("one transitive filter per join suffices").
(3) Following the probe column down children[0] through LOGICAL_FILTER, LOGICAL_PROJECTION (plain column ref only) and LOGICAL_COMPARISON_JOIN (of any join type, probe side only), a J1 is found with `join.join_type == JoinType::INNER && info && info->build_side_has_filter && info->join_condition.size() == 1`. That condition must be COMPARE_EQUAL between two column refs of equal type, and the traced binding must equal its left or right ref. Aggregates, delim joins, unions and compressed-materialization function projections stop the search.
(4) Types match exactly: `cond.left->return_type != key_type || cond.right->return_type != key_type` -> skip, and `target.columns[0].storage_type != key_type` -> skip.
(5) The existing GetPushdownFilterTargets finds a LogicalGet with filter_pushdown under J2's build side.
`build_side_has_filter` is computed only if J1 already has a scan target of its own (`if (!pushdown_info->probe_info.empty())`). It is true if any descendant of J1's build has a table filter, FILTER or TOP_N, or if J1's build is a DELIM_GET.

Pipelines: the wait is added if J1 became a HASH_JOIN, the meta-pipeline is not in a recursive CTE, the sibling is a JOIN_BUILD with the same parent pipeline, and a pipeline in that sibling has a TABLE_SCAN source whose DynamicTableFilterSet pointer equals one of J1's. Scans deeper than the sibling's own pipelines (for example below an aggregate) get the filter but not the wait, so whether it takes effect there depends on timing.

Runtime: filters come from the pre-existing finalize code, for in-memory J1 builds with Count()>0. An external J1 pushes none. The bloom filter additionally needs J1 to have exactly one condition, not be a perfect hash join, and have estimated probe cardinality > build count.
- **Constants.** The change adds no numeric thresholds. It inherits these, all outside the diff:
- Bloom filter requires `build_to_probe_ratio > 1.0` (J1 estimated probe rows / J1 hash table rows). At or below 1 only min/max/IN filters are pushed. The ratio looks at J1's probe, not at the size of J2's build scan that now receives the filter, so it is not a cost model for the new target.
- BF_THRESHOLD 0.25 / BF_CHECK_N 75 and MIN_MAX_THRESHOLD 0.75 / MIN_MAX_CHECK_N 30: parameters of the runtime SelectivityOptionalFilter wrapper, which per its name and the code comment lets an unselective optional filter be disabled. I did not trace its update logic.
- dynamic_or_filter_threshold, default 50: above this the IN list is not generated. The IN list is optional and used for zonemap pruning only.
The limits added here are structural: exactly one filtered condition in J1, exact type equality, and one transitive filter per J2. The first follows the single-column bloom filter restriction, the type rule protects bloom hash agreement, and neither appears fitted to data sizes. Just outside them the plan simply gets no transitive filter.
There is no cost gate on the new pipeline dependency. J2's build waits for J1's build even if the pushed filter is only min/max or turns out unselective. For q02 and q11 the author reports changes of both signs (q02 +8.1% to -6.8%, q11 +9.2% to -4.0%) and calls them noise.
- **Outside this benchmark.** Chains or stars where one key is shared by a filtered dimension, the probe (fact) table and a second large table that the optimizer put on an upper build side. Common in schemas with composite keys or several tables keyed on the same entity.
Example 1: SELECT s.store_id, sum(s.qty * i.unit_cost) FROM sales s JOIN products p ON s.product_id = p.product_id JOIN inventory i ON i.product_id = s.product_id AND i.store_id = s.store_id WHERE p.brand LIKE '%acme%' GROUP BY s.store_id; -- products filter reaches the inventory scan, if products is joined below inventory and inventory is a build side.
Example 2: SELECT e.ts, d.payload FROM events e JOIN users u ON e.user_id = u.id JOIN user_devices d ON d.user_id = e.user_id WHERE u.country = 'NZ'; -- users' key filter reaches user_devices.
Whether it fires depends on join order and build-side choice; these examples were not executed. In this workload the author demonstrates one beneficiary, q09 (partsupp scan filtered by p_partkey). The gain is large only when J1 is selective and J2's build scan is large. For J2 joins whose probe equality set has no filtered lower join, nothing changes.
- **Otherwise.** If no lower join qualifies, nothing is added to any probe_info and the old join filters are used unchanged. Without a matching dynamic filter set no extra dependency is added, and the executor and AddRecursiveDependencies checks normally find nothing, so old scheduling applies. These checks inspect pipeline dependencies generically, so they run for every plan.
When the path does fire, two existing scheduling rules are relaxed. AddRecursiveDependencies returns early for that join, skipping all its breadth-first-prevention dependencies. The waiting build is excluded from the sibling Combine/PrepareFinalize/Finalize synchronisation, so the TemporaryMemoryManager no longer sees its memory need together with its siblings'; this may matter for near-memory-limit queries and was not measured.
Cycle freedom relies on these guards. VerifyScheduledEvents checks only under DEBUG, so a missed cycle would not be detected in release.
Semantic risk from reuse: GetPushdownFilterTargets recurses through LIMIT, TOP_N and DISTINCT (already so in the base commit), and is now applied to a join's build side, where a small LIMIT/TOP_N subquery is a likely shape. A filter applied below TOP_N can change which rows survive. Such a scan often starts before the filter exists, because deeper scans get no wait, so any effect would be timing dependent. This was identified by reading, not reproduced, and the author's spot check did not list it.
- **Code.** src/optimizer/join_filter_pushdown_optimizer.cpp:386: `if (join.join_type != JoinType::INNER && join.join_type != JoinType::SEMI) {`; src/optimizer/join_filter_pushdown_optimizer.cpp:390: `if (cond.comparison != ExpressionType::COMPARE_EQUAL ||` (and both sides BOUND_COLUMN_REF, 391-392); src/optimizer/join_filter_pushdown_optimizer.cpp:344: `if (expr.GetExpressionClass() != ExpressionClass::BOUND_COLUMN_REF) { return nullptr;` (projections must be plain column refs); src/optimizer/join_filter_pushdown_optimizer.cpp:355: `if (join.join_type == JoinType::INNER && info && info->build_side_has_filter &&` / 356: `info->join_condition.size() == 1) {`; src/optimizer/join_filter_pushdown_optimizer.cpp:370: `if (!BindingIsOutput(*join.children[0], binding)) {` (probe side only); src/optimizer/join_filter_pushdown_optimizer.cpp:402: `if (cond.left->return_type != key_type || cond.right->return_type != key_type) {`; src/optimizer/join_filter_pushdown_optimizer.cpp:415: `if (target.columns[0].storage_type != key_type) {`; src/optimizer/join_filter_pushdown_optimizer.cpp:425: `lower_join->filter_pushdown->probe_info.push_back(std::move(get_filter));`

## E0017: Pre-aggregate below a key join whose side supplies only GROUP BY columns (late dimension join)

Commit `553904dfadcf`. Files: `src/include/duckdb/optimizer/late_dimension_join.hpp`, `src/optimizer/CMakeLists.txt`, `src/optimizer/late_dimension_join.cpp`, `src/optimizer/optimizer.cpp`.
Faster when accepted: q01@sf1 1.07×, q02@sf30 1.09×, q03@sf1 1.08×, q04@sf1 1.13×, q07@sf3 1.05×, q10@sf10 1.36×, q10@sf100 1.34×, q10@sf30 1.33×, q11@sf100 1.08×, q15@sf3 1.11×, q16@sf3 1.09×, q20@sf1 1.07×, q22@sf1 1.45×.
Numeric constants in added code: `0.5`, `0.9`.

**Label: heuristic.** The transformation is eager (partial) aggregation below a join, a well-known technique. It is expressed over generic plan shapes, supports several decomposable aggregates, and uses relative thresholds with no table names, column names or row counts. Queries outside TPC-H with entity -> header -> detail joins can take it, so it is not literally a Q10 branch.

It is not 'general', because the gating is narrow. It matches only the exact nesting J1(X, J2(D,Y)), which depends on join order, and not the more common D-joined-directly-to-the-fact case. It requires at least two VARCHAR group columns from D, chosen after experiments on TPC-H customer/nation columns, in place of a payload-width or cost model. The 0.9 and 0.5 cut-offs are hand-picked on estimates. Of the 22 TPC-H queries only Q10 appears to fire, and its shape (seven customer/nation group columns) is what the tests fit. That puts it at the narrow end of heuristic; a maintainer would likely ask for a width or cost-based criterion and matching at any join position.

- **Mechanism.** The change adds a logical-plan pass, run immediately after join ordering, that does partial (eager) aggregation below one specific join. If a join order attached a 'dimension' subtree D to Y first and then joined X (Agg <- J1(X, J2(D,Y))), and D supplies nothing but GROUP BY columns and J2 keys, then D's join is pulled above a new pre-aggregate: Proj <- Agg_final(G) <- J2(D, Agg_pre(Y join keys + non-D groups; partial aggs) <- J1(X,Y)). Wide D strings are therefore not carried through the big join or hashed once per input row. Partial count/count_star are re-aggregated with sum (then cast back to BIGINT), sum with sum, and min/max with themselves.

The rewrite does not check that D's key is unique, despite 'key join' in the title. It does not need to: each D match multiplies the partial just as it would multiply the rows, and a final aggregate is always kept.
- **Trigger.** All of these must hold:
(1) Aggregate: LOGICAL_AGGREGATE_AND_GROUP_BY with non-empty groups, at most one grouping set, no grouping functions. Every aggregate is count/count_star (BIGINT), sum over integral or DECIMAL, or min/max on constant-size types, with no DISTINCT, FILTER or ORDER BY. avg, sum(DOUBLE) and every other aggregate reject the whole query, unless an earlier pass has already decomposed it.
(2) Only projections (non-volatile) may sit between the aggregate and J1. A LOGICAL_FILTER there blocks it.
(3) J1 and one direct child J2 are both plain INNER comparison joins: `join_type == JoinType::INNER && !conditions.empty() && expressions.empty() && duplicate_eliminated_columns.empty() && !filter_pushdown && !HasProjectionMap() && has_estimated_cardinality`. J2 additionally has no predicate. Either child position works for J2 and for D.
(4) J2 must be a direct child of J1. Neither a D joined at the very top (Agg <- J1(D, ...)) nor a D two or more joins down is matched, so firing depends on the join order chosen.
(5) D's columns appear in no J1 condition or predicate and no aggregate argument. A group expression is either wholly over D or does not touch D.
(6) `if (!valid || d_string_groups < 2) continue;`: at least two VARCHAR group expressions from D.
(7) J2 conditions are = or IS NOT DISTINCT FROM, with a bare column reference on the Y side.
(8) `double(j2.estimated_cardinality) < 0.9 * double(y.estimated_cardinality)` skips: J2 must not be estimated to filter Y.
(9) `groups_estimate > 0.5 * j1_cardinality` skips. groups_estimate is the product of base-table distinct counts of the Y keys and non-D groups, capped at J1's estimate. Every such key or group must be a plain column that resolves to a LogicalGet with a non-zero distinct count, otherwise it skips.

The pass is nested inside the JOIN_ORDER optimizer step, so it has no switch of its own. Disabling join_order disables it.
- **Constants.** - `d_string_groups < 2` (line 265): the most workload-sensitive constant. It is a proxy for payload width. The author's notes say one short string (n_name) at about 4x reduction was 'neutral (263-289 vs 256-272ms)', which led to the two-string guard; c_name+n_name at about 10x reduction gained about 10%. It is thus set from experiments on TPC-H columns, not from a cost model or string-length statistics. One very long string column does not qualify; two CHAR(1)-like VARCHARs do. Wide non-VARCHAR dimension columns (BLOB, nested, many numerics) do not count. Just outside: old plan.
- `0.9` J2/Y ratio (line 292): a conservative hand-picked version of 'J2 does not filter Y'. A filtered dimension estimated below 90% keeps the old plan. There is no upper limit, so a fan-out D passes (correct; cost not considered). A cliff on an estimate.
- `0.5` groups/J1 ratio (line 326): requires an estimated 2x reduction. Hand-picked, although the author's data show break-even nearer 4x for narrow payloads, so it is not derived from a cost model. Distinct counts are unfiltered base-table NDVs multiplied as if independent and capped at J1's estimate, which overestimates groups (usually conservative). Underestimating NDV or overestimating J1 could make an unprofitable rewrite fire.
- Constant-size min/max (line 196): from a measured ~10% slowdown for VARCHAR min/max (1077 vs 980ms); a type-class test, principled.
There are no absolute row-count thresholds, so nothing depends directly on a scale factor.
- **Outside this benchmark.** Snowflake-style reports where a small fact-header table (Y) is joined to a descriptive entity (D) before the larger detail table (X), grouped by several string attributes of that entity, with sum/count/min/max over X or Y. These examples are constructed from the code and were not run:

1) SELECT u.user_id, u.name, u.email, count(*), sum(e.bytes) FROM events e JOIN sessions s ON e.session_id = s.session_id JOIN users u ON s.user_id = u.user_id WHERE s.start_day = DATE '2026-01-01' GROUP BY u.user_id, u.name, u.email;
 Fires if the optimizer joins sessions with users first and then events, NDV(s.user_id) is at most half the estimated join output, and `bytes` is an integer or decimal.

2) SELECT st.store_name, st.city, p.paid_by, sum(p.amount) FROM payments p JOIN invoices i ON p.invoice_id = i.id JOIN stores st ON i.store_id = st.id GROUP BY ALL;
 Same caveats; amount must be DECIMAL or integer.

Not covered although equally natural: a plain two-table star query (fact JOIN customer GROUP BY c.name, c.city), because there is no J1 above J2; avg aggregates; sum over DOUBLE; a D with a selective filter; a single wide string.

In TPC-H, reading the query texts and the guards, only Q10 (c_custkey, c_name, c_acctbal, c_phone, n_name, c_address, c_comment; sum(decimal)) appears able to qualify. Q3, Q5, Q18 and Q21 have fewer than two string groups from a dimension; Q16 uses count(DISTINCT); Q7 groups by two different nation instances plus a computed year; Q8 and Q9 have a non-column o_year group. The author's timings agree: only q10 moved beyond noise.
- **Otherwise.** If any condition fails, TryRewrite returns false before mutating the plan and the plan from the join-order optimizer is used unchanged. Groups and aggregates are worked on as copies, and the plan is first mutated (moving J1's child out) after the final-aggregate binding checks. The cost when not firing is a plan walk plus copying groups and aggregates for each grouped aggregate. There is no runtime fallback: if the group or J2 estimates are wrong, the extra hash aggregation runs anyway, with the final aggregate on top.
- **Code.** src/optimizer/optimizer.cpp:206 `RunOptimizer(OptimizerType::JOIN_ORDER, [&]() {`; src/optimizer/optimizer.cpp:210 `LateDimensionJoin late_dimension_join(*this);` (inside the JOIN_ORDER lambda, no own switch); src/optimizer/late_dimension_join.cpp:64 `return join.join_type == JoinType::INNER && !join.conditions.empty() && join.expressions.empty() &&`; src/optimizer/late_dimension_join.cpp:150 `while (child_ref.get()->type == LogicalOperatorType::LOGICAL_PROJECTION) {` (only projections are looked through); src/optimizer/late_dimension_join.cpp:189 `if (name == "count_star" || name == "count") {`; src/optimizer/late_dimension_join.cpp:196 `!TypeIsConstantSize(bound.return_type.InternalType())) {` (min/max guard); src/optimizer/late_dimension_join.cpp:204 `if (!input_type.IsIntegral() && input_type.id() != LogicalTypeId::DECIMAL) {` (sum guard); src/optimizer/late_dimension_join.cpp:220 `for (idx_t j2_candidate = 0; j2_candidate < 2 && !found; j2_candidate++) {` (J2 must be a direct child of J1)

## E0020: Sparse-only bitpacking select (E0019 retry: dense selections keep the baseline path)

Commit `57ddde4c4303`. Files: `src/storage/compression/bitpacking.cpp`, `src/storage/table/standard_column_data.cpp`.
Faster when accepted: q01@sf1 1.12×, q02@sf10 1.1×, q03@sf1 1.16×, q03@sf30 1.06×, q06@sf1 1.11×, q07@sf1 1.1×, q08@sf1 1.06×, q14@sf10 1.06×, q14@sf3 1.07×, q14@sf30 1.07×, q16@sf3 1.09×, q17@sf10 1.05×, q17@sf30 1.08×, q19@sf3 1.07×.

**Label: heuristic.** The technique is general and standard: late materialisation inside the decoder, added through an existing codec extension point that other codecs already use. The trigger is runtime density, codec and validity state, with no plan shape, schema or query recognised, and ordinary non-TPC-H queries reach it, so it is not a special case. It is labelled heuristic because its usefulness depends on one hand-picked cut-off (1/8), added after a q10 regression. By a simple estimate, almost no blocks are skipped near that cut-off for scattered rows, so the threshold is not a derived break-even. The mixed-NULL exclusion is a limit of existing validity codecs; TPC-H's NULL-free columns avoid it, so the benefit may be narrower on nullable real-world data. The evidence is also modest: the author reports 3-10% on q03/q14/q17 over two noisy runs with a stated ~5% noise band, and I did not run any benchmark. Upstream would likely accept the idea with a measured or mode-aware threshold.

- **Mechanism.** When a table filter (or deletions) leaves few rows of a vector, scans of the remaining bitpacked columns now materialise only the surviving rows instead of decoding the whole vector (up to 2048 rows) and slicing it. FOR-encoded data is still unpacked in whole 32-value blocks, but blocks with no surviving row are skipped. CONSTANT and CONSTANT_DELTA values are computed only for the selected rows. DELTA_FOR still decodes every block, because the running delta needs it, so there the only saving is in what is copied out. The output is a compacted flat vector rather than a lazy slice over a full vector. The code fills the existing `select` hook of the compression interface, which RLE, constant, FSST, dict_fsst and uncompressed strings already implement.
- **Trigger.** All conditions are decided per vector and per column at scan time. The optimizer and plan shape are not consulted.
1. The vector takes the partial-scan branch, the else of `if (count == max_count && !has_filters)` (row_group.cpp:740), and the column carries no pushed-down filter itself: `if (has_filters && filter_info.ColumnHasFilters(i)) { ... continue; }` (row_group.cpp:810). Filter columns are not covered, since bitpacking registers no `filter` callback and they are fully decoded.
2. At least one row survives; fully filtered vectors are skipped earlier (row_group.cpp:792).
3. The gate is `if (!has_select || !validity_has_select || !scan_entire_vector || dense_bitpacked_select)` -> old path (standard_column_data.cpp:118). It therefore requires:
 - has_select: the column's compression function has a `select`. The column-level pointer is cleared when segments mix codecs (column_data.cpp:639-642), so every segment of the column in that row group must be bitpacked.
 - validity_has_select: the validity codec has a `select`. Only constant validity (numeric_constant.cpp:213) and empty validity (empty_validity.hpp:39) provide one. Uncompressed validity defines ValiditySelect but does not register it (validity_uncompressed.cpp:601-606), and Roaring has none (common.cpp:337-340). Columns with NULLs mixed into the row group therefore normally do not qualify.
 - scan_entire_vector: no updates on the column and the vector does not cross a segment boundary (column_data.cpp:121, 129).
 - sparse: not `sel_count * 8 >= target_count`, that is, strictly fewer than 1/8 of the vector's rows selected (standard_column_data.cpp:116-117).
4. Inside BitpackingSelect the selection must be strictly increasing, else it does a full scan plus gather (bitpacking.cpp:880-893). With `force_fetch_row` (a verification option) SelectVector uses FetchRow instead (column_data.cpp:234).
Types: every type bitpacking supports (BOOL, signed/unsigned 8- to 128-bit integers, and types stored as them such as DATE, TIMESTAMP and DECIMAL).
- **Constants.** - 8 (selected fraction < 1/8, standard_column_data.cpp:117): the only tuned constant. The code gives no derivation, only "for dense selections a regular scan followed by a (lazy) slice is cheaper". The author says it "stops the q10-style regression that retired E0019", so it was introduced in response to a TPC-H regression. The material shows no sweep of alternative values and no microbenchmark. It is a density ratio, so it does not scale with table size. At or above 1/8 the vector takes the old path. Just below it, with randomly scattered rows, the chance a 32-value block has no selected row is (7/8)^32, about 1.4% (my estimate), so almost no blocks are skipped. Block skipping becomes substantial only at much lower density (about 36% of blocks at 1/32, about 73% at 1%) or with clustered survivors. Nothing in the material shows 1/8 is the break-even point. It applies regardless of mode or bit width, and to bitpacking only.
- 32 (BITPACKING_ALGORITHM_GROUP_SIZE, bitpacking.hpp:29) and 2048 (BITPACKING_METADATA_GROUP_SIZE, bitpacking.cpp:24, derived from STANDARD_VECTOR_SIZE): pre-existing storage-format constants, not introduced here.
No table names, column names, cardinalities or scale-dependent sizes appear in the change.
- **Outside this benchmark.** Any selective scan of a checkpointed table that also reads non-filter integer, date or decimal columns without mixed NULLs. The filter may be a constant predicate or a join filter pushed into the scan, provided it rejects more than 7/8 of a vector that is not entirely rejected.
Example 1, scattered point lookups: `SELECT user_id, amount_cents, created_at FROM payments WHERE merchant_id = 4711;` with payments not clustered on merchant_id. Vectors holding a few matches skip most FOR blocks for the other bitpacked columns.
Example 2, join filter from a small build side: `SELECT s.region_id, sum(e.duration_ms) FROM events e JOIN sessions s ON e.session_id = s.id WHERE s.is_fraud GROUP BY s.region_id;` where the filter pushed from sessions keeps about 1% of events; duration_ms takes the new path if bitpacked with no NULLs in the row group.
Not helped: filters keeping 12.5% or more of rows in each vector, the filter columns themselves, columns with scattered NULLs, recently updated or unchecked-pointed columns, strings, and ALP/RLE/uncompressed data. Little help on DELTA_FOR columns such as sorted keys with irregular gaps.
- **Otherwise.** When the gate fails, StandardColumnData::Select calls the unchanged ColumnData::Select: full Scan, then `result.Slice(sel, s_count)` (column_data.cpp:358-362). Before this change every bitpacked column went that way because bitpacking had no select callback, so dense vectors behave as before apart from the added compression-type and density check. Other codecs are unaffected because the density test requires COMPRESSION_BITPACKING. The switch is per vector, so one column can mix both paths in one query. Non-increasing selections are handled inside BitpackingSelect by a full scan into a temporary vector and a gather; no scan in the code I read appears to produce one, so this looks defensive. The scan state advances exactly vector_count rows in either case.
- **Code.** src/storage/table/standard_column_data.cpp:116-118: `bool dense_bitpacked_select = compression && compression->type == CompressionType::COMPRESSION_BITPACKING && sel_count * 8 >= target_count; if (!has_select || !validity_has_select || !scan_entire_vector || dense_bitpacked_select)`; src/storage/table/standard_column_data.cpp:114-115: `bitpacking only benefits from a specialized select for sparse selections - for dense selections a regular scan followed by a (lazy) slice is cheaper`; src/storage/table/standard_column_data.cpp:110: `bool validity_has_select = validity_compression && validity_compression->select;`; src/storage/table/column_data.cpp:358-362: `Scan(transaction, vector_index, state, result); result.Slice(sel, s_count);` (fallback); src/storage/table/column_data.cpp:121-133: `if (HasUpdates()) { ... return ScanVectorType::SCAN_FLAT_VECTOR; }` and `if (remaining_in_segment < scan_count)`; src/storage/table/column_data.cpp:639-642: `compression in the segment is mixed - clear the compression pointer` / `compression.reset();`; src/storage/table/column_data.cpp:234: `if (state.scan_options && state.scan_options->force_fetch_row)`; src/storage/table/row_group.cpp:740: `if (count == max_count && !has_filters)`

## E0023: Run-collapsed hash-agg group lookup with sampled detection (E0022 retry)

Commit `4aa1b9387268`. Files: `src/execution/aggregate_hashtable.cpp`, `src/include/duckdb/execution/aggregate_hashtable.hpp`.
Faster when accepted: q05@sf1 1.07×, q06@sf1 1.05×, q06@sf3 1.06×, q18@sf1 1.19×, q18@sf10 1.1×, q18@sf30 1.07×, q19@sf3 1.06×.
Numeric constants in added code: `256`.

**Label: heuristic.** The technique is principled and query-agnostic. It exploits runs of equal keys in clustered input, in the same spirit as the existing constant and dictionary fast paths. It decides at runtime from the data, has no schema, query-shape or statistics test, supports multi-column keys and any aggregate, and has a clean fallback.

It is not labelled "general" for three reasons. First, activation depends on four hand-picked, unswept literals (64, 32, 2, 256) plus a 2x run rule. Second, the FLAT, all-valid, fixed-width gates exclude VARCHAR keys and any chunk with a dictionary- or constant-vector key column, which narrows the real coverage. Third, the only demonstrated gain is one template (q18), whose lineitem data is physically clustered on the group key as generated. On a randomly ordered table the same query would gain nothing.

It is not "special_case": non-TPC-H queries that qualify are easy to construct, and the 2x threshold is not fitted to lineitem's average run of about 4. Upstream acceptance looks plausible, perhaps with different constants and back-off on the second-stage rejection.

- **Mechanism.** Before hashing a chunk of GROUP BY keys, the hash-aggregate table now tests whether equal keys sit next to each other, i.e. whether the input is clustered or run-length-like. It compares each row bitwise with its predecessor, first on a 64-row sample and then on the whole chunk. If at least half of the sampled pairs match and runs average 2 or more rows, only the first row of each run is hashed and probed or inserted. Each run head's group address is then copied to all rows of its run. The aggregate update is unchanged and still scatters per row. Only the hash, probe and key-compare work is saved.

The diff touches only the hash-aggregate sink; it changes no planner, statistics or storage code.
- **Trigger.** The code is reached from `GroupedAggregateHashTable::AddChunk` through `TryAddCompressedGroups`. It runs only when the chunk is not all-constant and is not a single non-STRUCT DICTIONARY column. `return TryAddRunGroups(groups, payload, filter);` replaces `return optional_idx()`. Callers are the radix hash-aggregate sink, the pre-existing recursive-CTE distinct call and, via the `AggregateType` overload, whichever others use AddChunk. `Combine`, as the code stands, is not changed by the diff.

There is no test on table, column, aggregate function, plan shape, cardinality or statistics. Per chunk, all of these must hold:
1. `count < SAMPLE_SIZE || count > STANDARD_VECTOR_SIZE || groups.ColumnCount() == 0` is false, so the chunk has 64 rows up to one full vector.
2. `dict_state.run_skip > 0` is false, so detection is not in back-off.
3. No group column satisfies `vec.GetVectorType() != VectorType::FLAT_VECTOR || RunCompareWidth(vec) == 0 || !FlatVector::Validity(vec).CheckAllValid(count)`. All columns must be flat, fixed-width (BOOL, INT8..INT128, UINT8..UINT128, FLOAT, DOUBLE, INTERVAL by physical type) and free of NULLs in this chunk. One VARCHAR, constant-vector or dictionary-vector key column disqualifies the chunk.
4. At least 32 of the 63 adjacent pairs in the first 64 rows are equal: `sample_equal < SAMPLE_MIN_EQUAL` is false.
5. `head_count * 2 > count` is false, so average run length over the chunk is at least 2.

The FLAT requirement has a practical effect. `PhysicalFilter` slices its output into dictionary vectors when it drops rows, so keys arriving that way do not qualify even if clustered. I did not trace which join outputs or scan filter paths yield flat vectors.
- **Constants.** No constant is tied to a TPC-H row count, key range or column. All four are inline literals with no derivation in code or comments. The author reports no sweep over them.

- `SAMPLE_SIZE = 64`: small-prefix sampling heuristic, about 3% of a 2048-row vector if the default vector size is used. It is also the minimum chunk size. Chunks with fewer than 64 rows take the old path, even if perfectly clustered. Because it samples the prefix, a chunk whose first 64 rows have few repeats is missed even if the rest is clustered.
- `SAMPLE_MIN_EQUAL = 32`: about 51% of the 63 pairs, matching an average run of roughly 2. At 31 equal pairs the chunk takes the old path and counts as a bail-out. This threshold is comfortable for TPC-H lineitem by l_orderkey (average run about 4, so about 75% equal pairs). It does not sit suspiciously close to that value. Data with average runs just under 2 gets nothing.
- `head_count * 2 > count`: break-even rule of at least 2 rows per run, the same factor as the existing `DICTIONARY_THRESHOLD = 2` in TryAddDictionaryGroups. Just outside it, the full-chunk comparison is wasted and the normal path runs. This rejection does not increment `run_bailouts`, which step 1 has already reset to 0. An input that passes the sample but fails the chunk test therefore pays the full comparison on every such chunk, with no back-off.
- `MAX_BAILOUTS = 2`, `SKIP_CHUNKS = 256`: adaptive back-off. Two consecutive failed samples disable detection for the next 256 chunks on that hash table (about 524k rows at 2048 per vector). Overhead on unclustered input is therefore about 2 short samples per 258 chunks. The downside is that input turning clustered after an unclustered prefix loses the benefit for up to 256 chunks. 256 is a plausible choice, not derived.
- Supported byte widths 1/2/4/8/16: set by physical type sizes, not tuned. VARCHAR and nested types return 0 and use the old path. Float keys are compared bitwise, so -0.0/+0.0 split a run but still merge in the hash table.
- **Outside this benchmark.** Any hash GROUP BY whose fixed-width, non-NULL keys arrive as flat vectors and physically clustered with runs averaging 2 or more. Typical cases are a child/detail table stored in parent order, or append-only logs and time series grouped by a truncated timestamp.

Non-TPC-H examples:
1. `SELECT session_id, count(*), sum(bytes) FROM web_events GROUP BY session_id;` where events are loaded session by session, session_id is a non-NULL BIGINT, and there are too many sessions for the perfect-hash aggregate.
2. `SELECT device_id, date_trunc('minute', ts) AS m, avg(temp) FROM readings GROUP BY device_id, m;` with readings stored by device and time. Both keys are fixed-width (INTEGER/BIGINT plus TIMESTAMP), so the multi-column comparison applies.

Queries that do not benefit: VARCHAR keys; randomly ordered keys; keys whose vectors are dictionary-sliced by an upstream operator; nullable keys in chunks that contain a NULL; small dense key domains handled by another aggregate operator.

In the author's numbers only q18 (inner GROUP BY on clustered l_orderkey, by inference from the schema) clearly moved: -8.5% and -8.4% in two sf10 runs. q03 moved -3.1% in one run and other templates were within ±2.4%, which the author calls noise. These numbers come from issue.md and I did not rerun them.
- **Otherwise.** When any condition fails, `TryAddRunGroups` returns an invalid `optional_idx` and `AddChunk` continues with the original code: `groups.Hash(state.hashes)` followed by the 4-argument AddChunk. All rejections happen before the hash table is modified, so falling back is safe. Constant and single-column dictionary inputs still go to their original handlers first.

Cost on rejection, by reading: a type/validity loop per chunk for ineligible types; a 63-pair comparison for failed samples, limited by back-off; a full-chunk comparison for chunks that pass the sample but fail the 2x test, with no back-off.

When the path is taken, `FindOrCreateGroups` still handles the `skip_lookups` append mode, so each run appends one row instead of one per input row; correctness relies on the later merge, as before. `sink_count` is incremented before this path by the full chunk size, while the HLL sees only run-head hashes; the distinct estimate is unaffected, but the materialised count used in DecideAdaptation may be lower in append mode or after table resets. By reading, aggregates with order dependence see rows in the original order, since UpdateAggregates is called on the unmodified payload. There is no user setting to disable the path.
- **Code.** src/execution/aggregate_hashtable.cpp:695: `return TryAddRunGroups(groups, payload, filter);`; src/execution/aggregate_hashtable.cpp:688: `if (groups.AllConstant()) {`; src/execution/aggregate_hashtable.cpp:691: `if (groups.ColumnCount() == 1 && groups.data[0].GetVectorType() == VectorType::DICTIONARY_VECTOR &&`; src/execution/aggregate_hashtable.cpp:446: `static constexpr idx_t SAMPLE_SIZE = 64;`; src/execution/aggregate_hashtable.cpp:447: `static constexpr idx_t SAMPLE_MIN_EQUAL = 32;`; src/execution/aggregate_hashtable.cpp:448: `static constexpr idx_t MAX_BAILOUTS = 2;`; src/execution/aggregate_hashtable.cpp:449: `static constexpr idx_t SKIP_CHUNKS = 256;`; src/execution/aggregate_hashtable.cpp:452: `if (count < SAMPLE_SIZE || count > STANDARD_VECTOR_SIZE || groups.ColumnCount() == 0) {`

## E0029: E0028 retry: same-table correlated agg -> window, with q02 plan proven unchanged

Commit `77ee8f9381eb`. Files: `src/optimizer/deliminator.cpp`.
Faster when accepted: q01@sf1 1.13×, q04@sf1 1.08×, q10@sf1 1.08×, q16@sf1 1.07×, q17@sf1 1.71×, q17@sf10 1.74×, q17@sf100 1.76×, q17@sf3 1.43×, q17@sf30 1.79×.

**Label: heuristic.** The technique is principled and published (decorrelation to a window function). The code names no table, column or data size and has no tuned number, and ordinary non-TPC-H queries would trigger it, so it is not a literal query branch.

It is not "general" either. The accepted shape is close to a transcription of q17: exactly two outer relations as seen at the top join, unfiltered T on both sides, one key equal to the join column, one projection over one aggregate, and the aggregated column already read outside. Several of these limits go beyond soundness: single key, no identical filters, no extra subquery joins, T a direct child of the pre-reordering join. Combined, they exclude many realistic correlated-aggregate queries, and I expect q17 is the only TPC-H query that matches. The reported gain is q17 only (108.9 -> 61.3 ms).

There is also no cost model. Firing depends on the mere presence of some filter (HasSelection) rather than estimated selectivity, and the favourable case is the only one measured. An upstream version would plausibly be accepted with a cost guard and broader matching. This sits at the narrow end of "heuristic".

- **Mechanism.** For a correlated scalar aggregate over table T, keyed on c, the engine used to scan T a second time, join it to the distinct outer keys (DELIM_GET), aggregate, and join the result back. If the outer block already joins an unfiltered scan of the same T on the same column c, the Deliminator now replaces the DELIM_JOIN. The replacement is WINDOW(agg OVER (PARTITION BY outer key), unbounded frame) over the outer join result, with a projection on top. This removes the second scan, the aggregate and the join.

It is sound because, for each key in the outer result, the partition holds every T row with that key, each repeated the same number of times (once per matching row of the other side). Only min, max and exact-state avg are accepted, since uniform repetition does not change them. This is the known "WinMagic" / subquery-to-window technique, implemented as a rule-based rewrite for one narrow plan shape. There is no cost or cardinality check.
- **Trigger.** All of the following must hold, or the function returns early. All lines are in src/optimizer/deliminator.cpp.

1. The candidate is still a delim join after normal deliminator work: `candidate.op->type == LogicalOperatorType::LOGICAL_DELIM_JOIN` (102). For this shape that normally means HasSelection(delim_join) found a LOGICAL_FILTER, or a non-IS_NOT_NULL table filter, somewhere in the delim join (73, 420-445). Otherwise the DelimGet join is removed first and the rewrite never sees it.
2. The join type is SINGLE, LEFT or INNER (191-194), with no projection map and not delim_flipped (187).
3. `delim_join.conditions.size() != 1 || delim_join.duplicate_eliminated_columns.size() != 1` returns (198). The condition must be = or IS NOT DISTINCT FROM, between bare column refs, and its LHS must be the duplicate-eliminated column (203-212). So there is exactly one correlation column, with no expression or cast.
4. The RHS is exactly PROJECTION -> AGGREGATE (216-217), with one group and no multiple grouping sets or grouping functions (222). Below it is an INNER single-equality join (227-228) of a DELIM_GET and a plain scan. A HAVING clause, a filter, or any extra join in the subquery fails.
5. A plain scan has a base table and no table filters, projection ids, sampling or parameters (145-146). A pushed-down predicate on T therefore disables the rewrite, even if it is identical in both blocks.
6. The LHS root is itself an INNER COMPARISON_JOIN with one `=` between bare columns (266-274). One direct child must be a plain scan of the same table (277-281). The delim key must be one of the two join columns (285), and the subquery's correlation column must be T's outer join column (289). The other child is unrestricted. The rule runs before JOIN_ORDER (optimizer.cpp:181 vs 206), so with three or more outer tables it depends on T being a direct child of the top join in the pre-reordering tree.
7. The RHS side of the delim condition is the group column (303-306).
8. Every aggregate is `min`/`max` on a constant-size type (116-118), or `avg` on 8-64-bit integer physical types, which includes decimals stored that way (120-133). It must have one argument and no DISTINCT, FILTER or ORDER BY (112), and be non-volatile (315).
9. Every column the aggregate reads must also be read by the outer scan of T (MapScanBinding, 170-176 and 324-327). The outer query must reference the aggregated column itself.
10. RHS projection expressions are non-volatile and reference only the group or aggregate columns (348-364).
- **Constants.** There are no numeric thresholds and no tuned sizes. The restrictions are structural or type-based:

- Exactly 1 condition, 1 delim column and 1 group (198, 222). This is an implementation simplification, since the technique works for composite keys. A two-column correlation falls back to the old plan.
- No filters on T (145). Soundness needs equivalent filters on both scans, so requiring none is stricter than needed. The author lists "Allow identical table_filters on both scans" as a follow-up. Just outside it, `T.year = 2020` in both blocks takes the old plan.
- Fixed-size min/max only (118). This is a performance heuristic; the comment says variable-size inputs "are cheaper to aggregate per group than to window". No measurement in the issue supports it. VARCHAR min/max falls back.
- avg on integer physical types of at most 64 bits (122-133). This is a correctness choice to exclude inexact float sums. The state is exact, but Finalize computes double(sum)/double(count), so the `IsRepetitionInsensitive` claim is strictly exact only while the conversions are exact. With r-fold repetition and sums beyond 2^53, the last ulp could in principle differ. I did not reproduce this.
- sum and count are excluded. This is correct, because repetition changes them, but they are common in correlated subqueries.
- There is no threshold where one might be expected. Any filter in the delim join satisfies HasSelection, whatever its selectivity. With a barely selective predicate, the window must partition nearly all of T joined to X, where the old plan would hash-aggregate. The issue reports no measurement of that case, so a regression is possible. q17 is the favourable case, with about 1/1000 of parts selected.
- **Outside this benchmark.** Queries of the form "rows of T compared with their own group's avg/min/max, for groups chosen by a filter on a joined table". Examples constructed from the code and not executed:

1) SELECT e.id, e.salary FROM employees e JOIN departments d ON e.dept_id = d.id WHERE d.region = 'EMEA' AND e.salary > (SELECT avg(e2.salary) FROM employees e2 WHERE e2.dept_id = d.id);  -- salary INTEGER or DECIMAL

2) SELECT c.name, v.visit_time FROM visits v JOIN clients c ON v.client_id = c.id WHERE c.tier = 'gold' AND v.visit_time = (SELECT max(v2.visit_time) FROM visits v2 WHERE v2.client_id = c.id);

Natural near-misses that stay on the old path:
- the same query with salary DOUBLE
- with e.active = true in both blocks
- a correlated sum() or count()
- a two-column correlation
- an outer block without the second table (its LHS is not a join)
- an outer block where T is buried below another join
- max of a column the outer block does not read
- a subquery that joins T with a second table

Within TPC-H, reading the rule against the query texts, I expect only q17 to match. q02's subquery has four tables, and q20 uses sum with two correlation keys and a date filter. The author's EXPLAIN confirms q02 does not fire.
- **Otherwise.** If any test fails, the function returns before changing the plan. Expressions are copied before remapping, and the first mutation is at line 379, after the "All checks passed" comment at 369. The existing DELIM_JOIN plan is kept, and the prior deliminator loop (65-98) is not modified. The only added cost is a few pointer checks per remaining delim join. There is no runtime fallback: once the rewrite is applied the window plan is final. The existing WINDOW_SELF_JOIN rule (optimizer.cpp:199) runs later and turns such windows into self-joins, but it declines here because the window's child is a join, which its child check does not accept (window_self_join.cpp:101-118). `SET disabled_optimizers='deliminator'` turns the rewrite off together with the rest of the deliminator.
- **Code.** src/optimizer/deliminator.cpp:73 `if (!candidate.joins.empty() && HasSelection(delim_join)) {`; src/optimizer/deliminator.cpp:102 `if (candidate.op->type == LogicalOperatorType::LOGICAL_DELIM_JOIN) {`; src/optimizer/deliminator.cpp:112 `if (aggr.IsDistinct() || aggr.filter || aggr.order_bys || aggr.children.size() != 1) {`; src/optimizer/deliminator.cpp:116-118 `if (name == "min" || name == "max") { ... return TypeIsConstantSize(aggr.children[0]->return_type.InternalType());`; src/optimizer/deliminator.cpp:120 `if (name != "avg") {`; src/optimizer/deliminator.cpp:123 `// integer / decimal inputs have an exact sum state, so the average is unaffected by uniform repetition`; src/optimizer/deliminator.cpp:145-146 `if (!get.GetTable() || !get.table_filters.filters.empty() || !get.projection_ids.empty() || get.extra_info.sample_options ...`; src/optimizer/deliminator.cpp:171 `if (outer_ids[i] == inner_ids[inner_binding.column_index]) {` (aggregate input must already be read by the outer scan)

## E0031: E0030 retry: substring constant-offset fast path (q16@sf3 rejection was noise)

Commit `71dc30e1ba8d`. Files: `src/function/scalar/string/substring.cpp`.
Faster when accepted: q07@sf3 1.05×, q08@sf1 1.1×, q09@sf1 1.07×, q15@sf3 1.07×, q22@sf1 1.32×, q22@sf10 1.09×, q22@sf100 1.07×.

**Label: general.** This is standard constant-argument specialization plus an ASCII check, with boundaries set by function semantics and existing DuckDB limits, not by TPC-H sizes. It covers both arities, the Unicode, grapheme and ASCII callbacks, all positive offsets/lengths and long results; nothing keys on two-character slices or phone numbers. Reservations: the measured workload exercises it only through q22, and q22's 2-byte result is the best case for the inlining branch. The reported sf10 gain is modest and variable (-4.4% full run, -9.9% focused rerun, by the author's account; I did not run it), and non-ASCII-heavy data, for which no timing is reported, may incur a small extra scan. The trigger covers a broad, everyday SQL pattern, so evidence from one query does not make it a special case.

- **Mechanism.** When substring()/substring_grapheme() is called with a constant positive start (and constant positive length, if given), the engine now binds those once per vector and evaluates a unary kernel over the string column, instead of running a three- or two-argument executor that re-reads and re-validates offset/length for every row. Each row is sliced directly by byte position. If column statistics have not already proved the column ASCII, the kernel first checks the needed prefix for non-ASCII bytes and sends only offending rows to the old Unicode/grapheme code. Results of at most 12 bytes are built directly as inlined strings rather than through allocate-empty, memcpy, finalize; longer results still copy through the existing slice routine, so there is no zero-copy. This specializes a constant-argument scalar function; it does not change plans or string representation.
- **Trigger.** All conditions are vector- or row-level tests in substring.cpp. There is no test on table, column, plan shape, cardinality or literal value beyond sign/range.
1. The input string vector is not constant: `if (input_vector.GetVectorType() == VectorType::CONSTANT_VECTOR) { return false; }` (286).
2. The offset, and the length when there are three arguments, is a non-null constant vector: `vector.GetVectorType() != VectorType::CONSTANT_VECTOR || ConstantVector::IsNull(vector)` returns false (274); `args.ColumnCount() == 3 && !GetPositiveConstant(args.data[2], length)` (294). A run-time constant vector qualifies as well as a literal.
3. `value > 0 && value <= SUPPORTED_UPPER_BOUND` (278).
4. Per row, in the Unicode/grapheme callbacks only (`check_ascii`): no byte in the first min(size, end + 1) has the high bit set (303-308). If one does, that row alone uses `OP::Substring`.
The ASCII callback (installed when `!StringStats::CanContainUnicode(child_stats[0])`, 372-373) uses the fast path with check_ascii=false (348).
TPC-H q22's `substring(c_phone FROM 1 FOR 2)` satisfies this; it is the only TPC-H query template in the repository that calls substring. The code does not test for the 1/2 values.
- **Constants.** No value is tuned to TPC-H sizes.
- `value > 0`: semantic boundary. Positive offset/length makes start=offset-1 and end=start+length with no negative-direction logic. Zero or negative values take the old path.
- `SUPPORTED_UPPER_BOUND` = uint32 max: pre-existing DuckDB limit (line 16). Larger constants take the old path, which throws OutOfRange as before. The author wrote (0, 2^32]; the code's limit is 2^32-1.
- Default length uint32 max for two-argument calls: same value the old path passes (line 340).
- `string_t::INLINE_LENGTH` (12 bytes): DuckDB's existing inlined string layout. Above 12 bytes the result goes to SubstringSlice (allocation + copy), still inside the fast path, so savings per byte should be smaller there.
- `ascii_extra` = 1 for Unicode and grapheme, 0 for ASCII: the one-byte lookahead is the old grapheme rule for combining diacritics (line 208). Plain codepoint substring does not need it, so a row whose only non-ASCII byte is immediately after the slice goes to slow code unnecessarily, with a correct result.
- `& 0x80`: the UTF-8 non-ASCII bit.
- **Outside this benchmark.** Any projection, filter, join or grouping expression that takes a fixed-position prefix/infix of a string column. Examples not from TPC-H:
SELECT substring(log_line, 1, 10) AS day, count(*) FROM web_logs GROUP BY 1;
SELECT * FROM customers WHERE substring(zip_code, 1, 3) = '941';
SELECT substring(url, 9) FROM page_views;  -- two-argument form
The last can produce results over 12 bytes and gains mainly the executor/argument overhead. Not covered: column offsets such as substring(s, strpos(s, '-')), negative offsets such as substring(s, -4), zero or negative lengths, string subscripts s[i] handled by list_extract (which calls SubstringUnicode directly), and other functions such as left()/right() unless they are rewritten to substring (not verified). Data with many non-ASCII prefixes may be slightly slower: those rows pay the prefix check and then the full old routine (grapheme repeats its own ASCII check).
- **Otherwise.** If a vector-level condition fails, TrySubstringConstantPositive returns false before writing the result, and the previous Ternary/BinaryExecutor code runs unchanged (329-342, 351-364). If only a row fails the ASCII check, that row calls the previous OP::Substring from inside the new loop (307) and the rest of the vector stays on the fast path. NULL handling moves to UnaryExecutor. Dictionary inputs are still evaluated per row in this kernel, because UnaryExecutor::Execute is called with the default CAN_THROW_RUNTIME_ERROR. The fast path omits the per-row AssertInSupportedRange: offset/length bounds are checked once, and input size cannot exceed the uint32 string length.
- **Code.** src/function/scalar/string/substring.cpp:16 `SUPPORTED_UPPER_BOUND = NumericLimits<uint32_t>::Maximum()`; src/function/scalar/string/substring.cpp:274 `vector.GetVectorType() != VectorType::CONSTANT_VECTOR || ConstantVector::IsNull(vector)`; src/function/scalar/string/substring.cpp:278 `return value > 0 && value <= SUPPORTED_UPPER_BOUND;`; src/function/scalar/string/substring.cpp:286 `if (input_vector.GetVectorType() == VectorType::CONSTANT_VECTOR) {` (then returns false); src/function/scalar/string/substring.cpp:294 `if (args.ColumnCount() == 3 && !GetPositiveConstant(args.data[2], length))`; src/function/scalar/string/substring.cpp:299 `UnaryExecutor::Execute<string_t, string_t>(input_vector, result, args.size(), ...`; src/function/scalar/string/substring.cpp:304 `idx_t ascii_end = MinValue<idx_t>(input_size, end + ascii_extra);`; src/function/scalar/string/substring.cpp:306-307 `if (input_data[i] & 0x80) { return OP::Substring(result, input, offset, length);`

## E0035: Substring-match selectivity 0.05 for large base tables only (E0003 retry with size guard)

Commit `ef94a03edd62`. Files: `src/optimizer/join_order/relation_statistics_helper.cpp`.
Numeric constants in added code: `0.05`, `1000000`.

**Label: heuristic.** A lower default selectivity for positive substring predicates is a general idea, and the code tests no schema, table, column or join shape, so many non-TPCH queries would take the path. Both numbers, however, look fitted to this workload. 0.05 is nearly the 5/92 match rate of q09's colour predicate. The 1M-row guard separates TPCH part at sf3 (600k) from sf10 (2M) and has no relation to substring selectivity; a related commit blames the small-scale regression on the hash join's single-threaded finalize threshold instead. Only q09 at sf10 or larger is affected among the TPCH queries checked, and the commit message says sf1/sf3 could not be timed. It is close to the special_case boundary because of the guard; a maintainer could plausibly accept the selectivity constant, but should ask for the size guard to be removed or justified and for the contains overload check to be made explicit.

- **Mechanism.** The join-order optimizer's cardinality estimate for a base-table scan changes. Previously, any scan with non-optional filters and no usable equality estimate was assumed to keep 20% of rows. Now, if one of the pushed filters is a positive substring match (contains, or LIKE/ILIKE '%x%' with a constant pattern) and the table has at least 1,000,000 rows, the scan is assumed to keep 5%. No execution code changes; the effect is only through the plans chosen from the lower estimate. According to the commit message, in q09 this flips the lineitem/orders join so that it builds on the roughly 3.27M-row lineitem side and probes with the 15M-row orders scan. It is a fixed constant, with no sampling, string statistics or dependence on needle length.
- **Trigger.** All of the following must hold in RelationStatisticsHelper::ExtractGetStats:
(1) The scan has table filters: `!get.table_filters.filters.empty()` (relation_statistics_helper.cpp:187). The match must therefore have been pushed into the scan as an ExpressionFilter. This is done by FilterCombiner::TryPushdownGenericExpression, which requires `get.function.pushdown_expression` and references to exactly one column. Table scans accept every such expression (table_scan.cpp:893-894); Parquet and read_duckdb scans also register the hook.
(2) The filter is non-optional: `it.second->filter_type != TableFilterType::OPTIONAL_FILTER` (:209), and is an EXPRESSION_FILTER, alone or nested in a CONJUNCTION_AND (:109-123). OR and NOT forms are not recognised and fall to `default` or fail the BOUND_FUNCTION test (:81).
(3) The expression root is a function named `contains`, `~~`, `~~*`, `like_escape` or `ilike_escape` (:86-87). Its second child is a non-null BOUND_CONSTANT of type VARCHAR (:92-97).
(4) For contains: `!pattern.empty()` (:102). For the LIKE family: `pattern.size() < 3 || pattern.front() != '%' || pattern.back() != '%'` rejects, and at least one interior character must not be '%' or '_' (:69-76). An ordinary LIKE '%x%' is rewritten to contains by LikeOptimizationRule; multi-part patterns such as '%a%b%' stay as LIKE and also match.
(5) No equality filter produced an estimate: `!has_equality_filter && has_non_optional_filters` (:220).
(6) Size guard: `if (base_table_cardinality < SUBSTRING_MATCH_MIN_CARDINALITY) { default_selectivity = DEFAULT_SELECTIVITY; }` (:214-216), with the constant 1000000.
There is no join-shape, table-name or column-name test. The contains test matches by name only, and contains also has list, map and struct overloads (contains.cpp:128-139), so `contains(list_col, 'x')` would match too if pushed down. That is probably unintended.
- **Constants.** SUBSTRING_MATCH_SELECTIVITY = 0.05 (:64): a magic number with no derivation in the code. A lower selectivity for infix matches than for generic predicates is a common optimizer heuristic, but this value coincides with the benchmark data. TPCH p_name uses 5 words (`P_NAME_SCL 5`, dss.h:239) from a 92-word list (`COUNT|92`, dists_dss.h:433), so one colour matches about 5/92 = 5.4% of parts. For frequent needles it underestimates: a '%e%' pattern that keeps 95% of rows was off by about 5x and is now off by 19x. Needle length is ignored.

SUBSTRING_MATCH_MIN_CARDINALITY = 1,000,000 rows (:66): appears tuned to the benchmark's scales. TPCH part has 200,000 rows per scale factor (dbgen.cpp:603), so it has 200k rows at sf1, 600k at sf3 and 2M at sf10; the guard falls between sf3 and sf10. A base-table row count has no principled bearing on the selectivity of a LIKE predicate. The estimate is discontinuous: a 999,999-row table is estimated at about 200,000 rows and a 1,000,000-row table at 50,000. The commit title calls it an "E0003 retry with size guard", which suggests it was added after an unguarded attempt. A related commit elsewhere in this repository (3f6ec55, same title but a different change) says it "Removed the 1M-row size guard" and attributes the sf1/sf3 q09 regression to PhysicalHashJoin's single-threaded finalize below PARALLEL_CONSTRUCT_THRESHOLD = 1048576 (still present here, physical_hash_join.cpp:385). On that account, which I did not reproduce, the guard masks an execution-side problem rather than expressing a property of substring selectivity.

Interaction with DEFAULT_SELECTIVITY = 0.2 (relation_statistics_helper.hpp:57): the smallest selectivity is used, not a product, so other pushed filters do not lower it further. With an equality filter that has a distinct count, the 0.05 is ignored entirely (:219-220).

Pattern minimum size 3: simply the shortest '%x%'.
- **Outside this benchmark.** Any query that joins a base table of at least 1M rows filtered by a constant substring match, without a pushed equality filter that has distinct-count statistics. The class is broad in shape, and log, product and web-hit tables qualify. Examples:
(a) SELECT u.country, count(*) FROM page_views v JOIN users u ON v.user_id = u.id WHERE v.url LIKE '%/checkout/%' GROUP BY u.country; with page_views having 50M rows, its estimate goes from 10M to 2.5M.
(b) SELECT m.title, count(*) FROM movies m JOIN ratings r ON r.movie_id = m.id WHERE m.title ILIKE '%star%' GROUP BY m.title; with movies having 3M rows.
Whether such queries get faster depends on their true selectivity. If the substring is common (for example url LIKE '%http%'), the estimate is worse than before and the join order or build side may get worse; the 0.05 is not validated outside TPCH. A single-table scan with no join gets only a changed cardinality estimate.
Within the TPCH query files I searched, the only positive infix pattern on a table that reaches 1M rows at sf10 is q09's p_name LIKE '%green%'. q16's '%Customer%Complaints%' is on supplier (about 100k rows at sf10, below the guard), and q13's pattern is NOT LIKE, which is not recognised. The commit message reports only q09 gaining (-4.4% to -9.1% over four runs).
- **Otherwise.** Old estimate, unchanged. Below 1M rows default_selectivity is reset to 0.2 (:214-216). Unrecognised filters (NOT LIKE, prefix, suffix, OR, non-constant patterns, and so on) return DEFAULT_SELECTIVITY (:115, :126). An equality filter with a distinct count keeps its cardinality/distinct estimate (:219-220). Substring filters left as a LogicalFilter above the scan do not reach this code through table_filters and still get the separate 0.2 factor in relation_manager.cpp:372-374. Execution operators are untouched, so results cannot change; only plan choice can, in either direction.
- **Code.** src/optimizer/join_order/relation_statistics_helper.cpp:64 `static constexpr double SUBSTRING_MATCH_SELECTIVITY = 0.05;`; src/optimizer/join_order/relation_statistics_helper.cpp:66 `static constexpr idx_t SUBSTRING_MATCH_MIN_CARDINALITY = 1000000;`; src/optimizer/join_order/relation_statistics_helper.cpp:69 `if (pattern.size() < 3 || pattern.front() != '%' || pattern.back() != '%') {`; src/optimizer/join_order/relation_statistics_helper.cpp:86-87 `bool is_contains = fname == "contains"; bool is_like = fname == "~~" || fname == "~~*" || ...`; src/optimizer/join_order/relation_statistics_helper.cpp:92 `pattern_expr.GetExpressionClass() != ExpressionClass::BOUND_CONSTANT`; src/optimizer/join_order/relation_statistics_helper.cpp:109-123 `case TableFilterType::EXPRESSION_FILTER: ... case TableFilterType::CONJUNCTION_AND:`; src/optimizer/join_order/relation_statistics_helper.cpp:211 `default_selectivity = MinValue(default_selectivity, EstimateFilterSelectivity(*it.second));`; src/optimizer/join_order/relation_statistics_helper.cpp:214 `if (base_table_cardinality < SUBSTRING_MATCH_MIN_CARDINALITY) {`

## E0035: Substring-match selectivity 0.05 for large base tables only (E0003 retry with size guard)

Commit `3f6ec551aea5`. Files: `src/execution/operator/join/physical_hash_join.cpp`, `src/optimizer/join_order/relation_statistics_helper.cpp`.
Faster when accepted: q01@sf1 1.08×, q02@sf100 1.05×, q03@sf1 1.06×, q03@sf30 1.07×, q04@sf1 1.14×, q04@sf3 1.36×, q05@sf1 1.09×, q05@sf3 1.05×, q07@sf1 1.1×, q07@sf3 1.64×, q08@sf3 1.18×, q09@sf1 1.46×, q09@sf10 1.14×, q09@sf100 1.2×, q09@sf3 1.43×, q10@sf10 1.18×, q12@sf10 1.09×, q12@sf3 1.05×, q12@sf30 1.06×, q13@sf1 1.07×, q16@sf10 1.14×, q16@sf30 1.18×, q19@sf3 1.06×, q20@sf3 1.11×, q21@sf10 1.17×.
Numeric constants in added code: `262144`.

**Label: heuristic.** Neither part tests for benchmark tables or query shapes, and both reach ordinary non-TPCH queries. Lowering a parallel-build threshold and giving substring predicates their own default selectivity are standard techniques, and dropping the 1M-row guard makes the rule broader. But the values 0.05, 262,144 and 16 are unexplained constants. The threshold was found by diagnosing q09 at sf1/sf3 and lies just under its 327k-row build; 0.05 matches q09's filter closely. The substring rule reaches only q09 and q16 in this workload, has an abrupt 4x discontinuity versus prefix/suffix/NOT LIKE, and can mis-estimate common substrings. The join part alone is nearer to general; the bundle is heuristic.

- **Mechanism.** The change has two independent parts. (1) Planner: a pushed-down positive substring predicate (contains, or an infix LIKE/ILIKE with a constant pattern) is estimated at 5% selectivity instead of the 20% default. The parent commit already did this, but only for scans of at least 1M rows; this commit deletes that size guard, so small tables get the estimate too. (2) Executor: a non-perfect hash join whose in-memory build side has 262,144 to 1,048,575 rows now initialises its pointer table and (unless keys are skewed) inserts rows with multiple threads; before, it used one. Parallel insert tasks are also sized to ceil(chunks/threads), clamped to 16..64 chunks, instead of always 64.

The issue title ('large base tables only ... size guard') describes the opposite of this diff. The substring matcher itself came in with the parent commit. At sf10 the filtered part table in q09 has about 2M rows, so it was already above the removed guard and its scan estimate is unchanged against the parent; a q09@sf10 difference from this commit must come from the join part or noise. The author's 'against the current best' baseline is not necessarily the parent. I ran no benchmarks; all timings quoted are the author's.
- **Trigger.** SUBSTRING ESTIMATE
- The predicate is a function call: `expr.GetExpressionClass() != ExpressionClass::BOUND_FUNCTION` returns false, so NOT(contains), OR and similar wrappers do not match.
- Name: `fname == "contains"` or `fname == "~~" || fname == "~~*" || fname == "like_escape" || fname == "ilike_escape"`.
- Second argument is a non-NULL VARCHAR BOUND_CONSTANT. For contains, `!pattern.empty()`; otherwise pattern size >= 3, begins and ends with '%', and has some interior character other than '%' or '_'. So '%a%b%' qualifies.
- It must be a table filter of type EXPRESSION_FILTER, or inside CONJUNCTION_AND. Filters left outside the scan still use DEFAULT_SELECTIVITY. Native and parquet scans accept generic expression pushdown; the expression must reference one column.
- It only takes effect if no equality filter already changed the estimate: `if (!has_equality_filter && has_non_optional_filters)`. With several filters the minimum is used, not a product.
- Table-size condition: none after this commit.
- The first argument's type is not tested. The `contains` set also has list and map overloads, so contains(list_col, 'x') or contains(map_col, 'k') appears to match the same test (read from code, not run).

PARALLEL BUILD
- More than one thread; verify_parallelism off; `ht.Count() < PARALLEL_CONSTRUCT_THRESHOLD` false with the threshold now 262144; and for the insert step not KeysAreSkewed (> 0.33). The pointer-table init skips the skew check.
- Reached only when no perfect hash table is used: `if (!use_perfect_hash) { ... ScheduleFinalize }`, or from the external-join paths that call ScheduleFinalize. No join type, key type, table or schema test is added.
- The new task sizing applies to every parallel finalize, including builds above 1M rows.
- **Constants.** - 0.05 (SUBSTRING_MATCH_SELECTIVITY): a hard-coded guess, not derived from statistics, pattern length or samples. Constant defaults for LIKE are standard practice, but this value is undocumented and plausibly chosen for q09, where '%green%' matches roughly 5% of part. Just outside (prefix/suffix LIKE, NOT LIKE, strpos, OR of two LIKEs) stays at 0.2: a 4x jump across similar predicates. A common substring such as '%a%' is underestimated more than before.
- Removed 1,000,000-row guard: it was a workload-size gate. Removing it makes the rule less special. It now affects part at smaller scales and supplier in q16's '%Customer%Complaints%' subquery.
- Pattern size >= 3: the minimum for a '%x%' pattern; not tuned.
- 262,144 (was 1,048,576): 2^18, i.e. 128 vectors of 2048 rows. Picked after diagnosing q09 builds of 980k rows (sf3) and 327k rows (sf1); it lies just below the smaller one. The submitted material shows no threshold sweep, and no test of the atomic-insert overhead on small builds or low thread counts. At 262,143 rows the build is single-threaded as before. It does not scale with thread count, row width or key-match cost.
- MINIMUM_CHUNKS_PER_TASK = 16 (about 32k rows with full chunks): scheduling-granularity guess. A 262k-row build gives about 8 tasks, so on more than 8 threads not all are used, despite the comment 'spread the work over all threads'.
- CHUNKS_PER_TASK = 64 and skew 0.33: pre-existing. With the 64 cap, builds where chunks/threads >= 64 keep the old task size.
- The external source-side build still uses CHUNKS_PER_TASK=64 and keeps the comment 'Same task size as in HashJoinFinalizeEvent', which is now inaccurate.
- **Outside this benchmark.** Parallel build: any multi-threaded hash join with an unskewed, non-perfect build side of 262k to 1M rows. Example: SELECT u.country, count(*) FROM events e JOIN users u ON e.user_uuid = u.user_uuid GROUP BY u.country; with 600k users and VARCHAR/UUID keys (if users is the build side).
Substring estimate: join queries filtering a scan by a constant substring. Example: SELECT c.name, sum(o.total) FROM products p JOIN order_items o ON o.product_id = p.id JOIN categories c ON c.id = p.category_id WHERE p.title ILIKE '%wireless%' GROUP BY c.name; with products of any size. It can change the join order or build side. It can also hurt when the substring is common: WHERE url LIKE '%http%' is now estimated at 5% while nearly all rows match.
In the TPCH query files the positive infix patterns are q09 ('%green%') and q16 ('%Customer%Complaints%'); q13 is NOT LIKE and q02 is a suffix pattern, so neither triggers. (A q20 'forest%'-style prefix would not match either.) The join part can touch any TPCH query with a build in that size range.
- **Otherwise.** Non-matching filters keep DEFAULT_SELECTIVITY 0.2, and equality filters with distinct counts still override the default as before. A wrong estimate affects only planning and not results. Builds below 262,144 rows, one-thread runs and skewed builds (for the insert step) use the previous single-threaded code unchanged; perfect hash joins never reach it. Parallel insertion is the existing InsertHashes(..., parallel) path, so no new concurrency algorithm is introduced. Builds over 1M rows stay parallel, but their task size can now be smaller than 64 chunks when chunks/threads < 64. No new setting controls either part.
- **Code.** src/optimizer/join_order/relation_statistics_helper.cpp:64 `static constexpr double SUBSTRING_MATCH_SELECTIVITY = 0.05;`; src/optimizer/join_order/relation_statistics_helper.cpp:67 `if (pattern.size() < 3 || pattern.front() != '%' || pattern.back() != '%')`; src/optimizer/join_order/relation_statistics_helper.cpp:79 `if (expr.GetExpressionClass() != ExpressionClass::BOUND_FUNCTION)`; src/optimizer/join_order/relation_statistics_helper.cpp:84 `bool is_contains = fname == "contains";`; src/optimizer/join_order/relation_statistics_helper.cpp:85 `bool is_like = fname == "~~" || fname == "~~*" || fname == "like_escape" || fname == "ilike_escape";`; src/optimizer/join_order/relation_statistics_helper.cpp:90 `if (pattern_expr.GetExpressionClass() != ExpressionClass::BOUND_CONSTANT ||`; src/optimizer/join_order/relation_statistics_helper.cpp:119 `result = MinValue(result, EstimateFilterSelectivity(*child));`; src/optimizer/join_order/relation_statistics_helper.cpp:209 `default_selectivity = MinValue(default_selectivity, EstimateFilterSelectivity(*it.second));`

## E0036: Dictionary-level filter evaluation for legacy Dictionary-compressed string segments

Commit `51c1db372bc1`. Files: `src/include/duckdb/storage/compression/dictionary/decompression.hpp`, `src/storage/compression/dictionary/decompression.cpp`, `src/storage/compression/dictionary_compression.cpp`.
Faster when accepted: q03@sf1 1.12×, q04@sf1 1.07×, q04@sf3 1.06×, q05@sf1 1.12×, q05@sf3 1.09×, q06@sf3 1.06×, q07@sf3 1.06×, q07@sf30 1.07×, q08@sf30 1.07×, q09@sf3 1.08×, q10@sf10 1.14×, q10@sf100 1.13×, q10@sf30 1.15×, q14@sf30 1.05×, q17@sf10 1.06×, q18@sf30 1.07×, q19@sf10 1.2×, q19@sf3 1.11×, q19@sf30 1.23×, q21@sf30 1.05×, q22@sf10 1.05×.
Numeric constants in added code: `4096`.

**Label: general.** Evaluating a predicate on dictionary entries is a textbook columnar technique, and this engine already does it in DictFSSTFilter, from which the code is largely copied. The trigger is a storage-format property with no plan-shape, schema, literal or cardinality-estimate test. The one new constant (4096 entries) is an unjustified round cap, but it is far above the author's measured TPC-H dictionaries and only bounds up-front cost.

Two reservations keep this from being unqualified. First, the REQUIRES_VALIDITY choice means row groups mixing NULLs and values get nothing, which hides no cost on TPC-H but shrinks real-world reach. Second, it benefits only files below storage version 5; that is still the default here, but newer files use DICT_FSST. Neither is tuned to the benchmark's queries.

The speedups (q10 about -10%, q19 about -11%, q03 about -6%, full-run geomean -1.5%) are the author's figures and were not re-measured for this audit.

- **Mechanism.** Scans of VARCHAR segments stored with DuckDB's Dictionary compression (bit-packed codes plus a per-segment dictionary) now evaluate a pushed-down table filter once per distinct dictionary entry. Before, the scan emitted a dictionary vector and evaluated the filter on every row. The per-entry results are kept in a bool array for the segment scan. Each row is then selected by using its unpacked code as an index into that array, in a branchless loop that contains one predictable NULL-code check. This ports a technique the engine already has for its newer DICT_FSST format (DictFSSTFilter) to the older Dictionary format. It adds a dictionary-size cap, a cache keyed on the filter pointer, and the branchless selection loop. The optimizer and query plans are not changed.
- **Trigger.** There is no query, table, column or literal test in the code. All of these storage and scan conditions must hold:

1. **Dictionary column.** The column's uniform compression is Dictionary, which now registers `res.filter = DictionaryCompressionStorage::StringFilter`. A column whose segments use mixed compression has no column-level function (`compression.reset()`), so it does not qualify.

2. **Outer gate (pre-existing).** `if (!has_filter || !validity_has_filter || !scan_entire_vector || verify_fetch_row)` takes the old path. `scan_entire_vector` means no updates on the column and the whole target vector in one segment.

3. **Validity compression.** Dictionary stays REQUIRES_VALIDITY, so the validity column must itself have a filter callback. Among validity codecs only Constant provides one (`ConstantSelectValidity, ConstantFilterValidity`). In practice the column in that row group must be all non-NULL or all NULL. A row group that mixes NULL and non-NULL values never takes the path.

4. **Vector and dictionary size.** `scan_state.AllowDictionaryScan(vector_count) && scan_state.dictionary_size > 0 && scan_state.dictionary_size <= DICTIONARY_FILTER_MAX_SIZE`, where AllowDictionaryScan is `scan_count == STANDARD_VECTOR_SIZE && dictionary`.

5. **A table filter on the column.** Any filter type is accepted: comparison, AND/OR, IS [NOT] NULL, generic expression (e.g. LIKE), Bloom. A plain OptionalFilter is a no-op (`return scan_count;`), so the path runs but filters nothing.

The entry results are rebuilt when `!scan_state.filter_result || scan_state.filter_result_for.get() != &filter`.

**Storage version:** the writer emits Dictionary only when the storage version is below 5. The default serialization version in this tree is still 1 (`DEFAULT_SERIALIZATION_VERSION_INFO = 1`). 'Legacy' in the title therefore understates reach: files created with default settings still use this format.
- **Constants.** **DICTIONARY_FILTER_MAX_SIZE = 4096**
- This is the only constant the change adds. Its comment says only that evaluating every entry "only pays off for reasonably small dictionaries"; no measurement or derivation is given. It equals 2x the default 2048-row vector, so up-front work per segment is bounded to roughly two vectors of predicate evaluation. That origin is my inference.
- It is not a fit to TPC-H cardinalities: the author's measured columns l_returnflag (3 values) and l_shipinstruct (4) are far below it.
- The limit counts index_buffer_count, which includes the reserved NULL slot 0, so it allows 4095 real strings per segment.
- At 4097 the scan falls back to per-row evaluation. This is a hard cliff that depends only on dictionary size, not on rows per entry or on how many rows remain. DictFSSTFilter has no such literal in its body.
- There is also no minimum-rows check. A scan touching one vector of a segment (LIMIT, or very sparse prior filters) still pays for up to 4095 entry evaluations.

**STANDARD_VECTOR_SIZE**
- This is an existing engine constant, used because dictionary vectors are produced only for full vectors. The last partial vector of a row group uses the fallback.

**Storage version 5 and compression ratio 1.2**
- Both are pre-existing and only decide whether a column is stored as Dictionary.
- **Outside this benchmark.** Any selective predicate on a low-cardinality string column without NULLs in a native table written at storage version below 5, as long as it is pushed down as a real (non-optional) table filter. Equality, range and LIKE-style predicates all qualify, and expensive predicates should gain most because they run per distinct value. Examples outside TPC-H, assuming Dictionary compression was chosen:

`SELECT count(*) FROM http_logs WHERE method = 'POST' AND status_text >= 'Not';`

`SELECT country, avg(price) FROM orders_eu WHERE payment_type = 'invoice' GROUP BY country;`

`SELECT sum(bytes) FROM web_events WHERE user_agent_family LIKE '%Chrome%mobile%';`

**Not covered**
- Columns whose row group mixes NULLs and values, which is common in real data. TPC-H columns are all NOT NULL, so the benchmark never meets this limit.
- Columns with pending updates, vectors spanning two segments, FSST or other encodings, and Parquet.
- Files written at storage version 5 or later use DICT_FSST, which already had this optimisation.
- String IN/OR lists that reach the scan only as optional filters; the author says this too.
- **Otherwise.** If the outer gate fails, ColumnData::Filter runs unchanged: scan, ToUnifiedFormat, then FilterSelection per row. If the gate passes but the vector or dictionary-size test fails, StringFilter does the same scan and FilterSelection inline, followed by the Constant validity filter, so the old algorithm is preserved. The select and fetch callbacks are unchanged. The refactor of ScanToDictionaryVector into GetSelVec keeps the same logic.

Behaviour differences when the path is taken (from reading the code, not tested):
- A filter that can throw may be evaluated on dictionary values belonging only to deleted or already-filtered rows; the old path evaluated only selected rows. DictFSSTFilter has the same property.
- SelectivityOptionalFilter statistics, where such a filter reaches a string column, are updated per dictionary build instead of per row vector.
- A filter's entry results are fixed for the rest of that segment scan, including any no-op result from an inactive optional filter.
- **Code.** src/storage/compression/dictionary_compression.cpp:174: `static constexpr idx_t DICTIONARY_FILTER_MAX_SIZE = 4096;`; src/storage/compression/dictionary_compression.cpp:181: `if (scan_state.AllowDictionaryScan(vector_count) && scan_state.dictionary_size > 0 &&` (182: `scan_state.dictionary_size <= DICTIONARY_FILTER_MAX_SIZE) {`); src/storage/compression/dictionary_compression.cpp:184: `if (!scan_state.filter_result || scan_state.filter_result_for.get() != &filter) {`; src/storage/compression/dictionary_compression.cpp:223: `approved_tuple_count += scan_state.filter_result[dict_offset];`; src/storage/compression/dictionary_compression.cpp:234: `StringScan(segment, state, vector_count, result);` (inline fallback); src/storage/compression/dictionary_compression.cpp:253: `res.filter = DictionaryCompressionStorage::StringFilter;`; src/storage/compression/dictionary_compression.cpp:75: `if (storage_manager.GetStorageVersion() >= 5) {` / `// dict_fsst introduced - disable dictionary`; src/include/duckdb/storage/compression/dictionary/decompression.hpp:29: `return scan_count == STANDARD_VECTOR_SIZE && dictionary;`

## E0037: Push small constant string IN/OR-of-equalities as a real (non-optional) ConjunctionOr table filter

Commit `e460138f8951`. Files: `src/optimizer/filter_combiner.cpp`.
Faster when accepted: q01@sf1 1.07×, q02@sf10 1.16×, q04@sf1 1.12×, q05@sf1 1.15×, q06@sf1 1.13×, q07@sf1 1.07×, q08@sf1 1.07×, q10@sf1 1.12×, q12@sf1 1.25×, q12@sf10 1.11×, q12@sf3 1.06×, q12@sf30 1.08×, q14@sf10 1.06×, q17@sf1 1.07×, q17@sf3 1.07×, q19@sf10 1.18×, q19@sf3 1.11×, q19@sf30 1.18×.

**Label: heuristic.** Fully pushing short string IN/OR equality predicates into the scan is a standard technique, and the trigger is syntactic and natural, with no reference to TPC-H schema, data or sizes; stock q12 and q19 use it through `l_shipmode IN (...)`. It is not 'general' because it is gated by an unjustified cap of 16 and a VARCHAR-only restriction, with no selectivity, encoding or dictionary-size check, so its payoff depends on selective lists or on dictionary-coded columns like `l_shipmode`. The generic OR evaluator it now relies on was not made robust: it deduplicates quadratically and can yield unordered selections. The author measured only sf10 hot (geomean -4.6%; q19 -16.6%, q12 -9.3%), and the summary says sf1, sf3, sf30 and sf100 were not valid checks and that plans were not compared. The idea would likely be accepted upstream, but with a fixed OR evaluator (ordered, linear) and possibly a different cap or a real IN filter.

- **Mechanism.** Short predicates of the form `string_col IN (const, ...)` or `string_col = c1 OR string_col = c2 ...` are now pushed into the table scan as a mandatory OR-of-equalities filter, and the predicate above the scan is removed. Before, only an optional (zone-map pruning) filter was pushed, and a FILTER operator re-evaluated the predicate on materialised strings; the FILTER was lowered to an OR chain for up to 4 constants, or a MARK join for 5 or more (`src/optimizer/in_clause_rewriter.cpp:60`). Dictionary-compressed segments with at most 4096 entries now evaluate the predicate once per dictionary entry and map the result through the codes. Other encodings use the existing per-row `CONJUNCTION_OR` code in `ColumnSegment::FilterSelection`, and other columns are then read only for surviving rows. A side effect is that the join-order estimator now counts the filter as non-optional, applying default selectivity (0.2) when no equality filter or smaller estimate applies. The two pieces that make the scan evaluation fast (the dictionary filter from E0036 and the generic OR evaluation) are in other code; this diff only changes the optimizer's decision.
- **Trigger.** Reached from `PushdownGet` only if the scan supports `filter_pushdown` and has no table filters yet (pushdown_get.cpp:84,95).

IN path (`TryPushdownInFilter`): expression is `COMPARE_IN`; child 0 is a plain `BOUND_COLUMN_REF` (filter_combiner.cpp:525); column is not a pushdown extract (531); every list item is a `VALUE_CONSTANT` and non-NULL (539-548); single-item lists and dense integer ranges are already handled earlier (557, 572); then `type.id() == LogicalTypeId::VARCHAR && in_list.size() <= MAX_PUSHED_EQUALITY_DISJUNCTION` (583).

OR path (`TryPushdownOrClause`): `CONJUNCTION_OR` where each child is column-vs-constant comparison (either side) on the same column (626-648). `conj.children.size() <= MAX_PUSHED_EQUALITY_DISJUNCTION` (616), every constant non-NULL (653 clears the flag), and for every child `comparison_type == COMPARE_EQUAL`, constant type VARCHAR and column type VARCHAR (671-675).

The trigger uses no table size, selectivity, distinct count, dictionary size, encoding or table/column name test. The dictionary benefit additionally requires `AllowDictionaryScan` and `dictionary_size <= DICTIONARY_FILTER_MAX_SIZE` in the scan (dictionary_compression.cpp:181-182), which predates this change. Parquet scans that support filter pushdown also receive the filter, since the rule is not limited to native storage.
- **Constants.** MAX_PUSHED_EQUALITY_DISJUNCTION = 16 (filter_combiner.cpp:35): a hand-picked cap. The diff and the author's summary give no derivation. It plausibly limits the generic scan path, which evaluates each equality in turn and deduplicates matches with a nested linear search (column_segment.cpp:419-439). It is not tightly fitted to TPC-H: the stock q12 and q19 `l_shipmode` lists have 2 values each. With 17 or more values, the old optional `InFilter` plus FILTER/MARK-join path is used, so there is a hard step at 16/17.

Type restriction to VARCHAR (583, 671-675): chosen for regression risk; the author says numeric IN lists were left out because of 'the issue's regression risk'. A non-dense integer list such as q16's `p_size IN (49, 14, ...)` keeps the old path.

DICTIONARY_FILTER_MAX_SIZE = 4096 (dictionary_compression.cpp:174) is an earlier constant from E0036; segments above it fall back to scan plus generic filter.

DEFAULT_SELECTIVITY = 0.2 (relation_statistics_helper.hpp:57) is existing. It now also applies here because the filter is no longer `OPTIONAL_FILTER` (relation_statistics_helper.cpp:207-218); it is applied only if no other filter lowered the estimate. The 0.2 is independent of list length, so a selective list is overestimated and a list covering most rows is underestimated.
- **Outside this benchmark.** Any scan filtering a string column by a short constant list: status, category, country, event type, log level. No TPC-H schema or data dependence.

Example 1: `SELECT user_id, sum(amount) FROM payments WHERE status IN ('failed', 'refunded') GROUP BY user_id;`
Example 2: `SELECT count(*) FROM logs WHERE level = 'ERROR' OR level = 'FATAL';`
Example 3 (formerly a MARK join): `SELECT * FROM orders WHERE country IN ('DE','FR','IT','ES','NL','BE','AT');`

Not covered: numeric lists, lists over expressions (`lower(x) IN (...)`, `substring(...) IN (...)`), NOT IN, lists of 17 or more, and OR chains containing NULL or other comparisons.

Gains are expected mainly for selective lists or dictionary-encoded columns. A non-dictionary segment with a list matching most rows may lose: the dedup loop compares each new match to all earlier ones (column_segment.cpp:430-434), up to about 2 million comparisons for a 2048-row vector if every row matches.

Likely defect outside the benchmark (found by reading, not executed): that same loop appends matches child by child, so on the generic path `sel` can come out unordered (e.g. all 'a' rows, then all 'b' rows). `RLESelect` throws `InternalException("Error in RLESelect - selection vector indices are not ordered")` on an unordered selection (rle.cpp:444-445). It would be reachable when the string column is FSST, uncompressed or otherwise lacks a filter callback and another projected column is RLE with validity select support and is read through `Select` (standard_column_data.cpp:118-124). Output order within a vector could also differ from insertion order. The small-dictionary path is safe, as it emits rows in input order (dictionary_compression.cpp:205-224). The unordered OR code predates this change, but this change makes it commonly reachable.
- **Otherwise.** IN lists failing the type or size check continue to the unchanged `OptionalFilter(InFilter)` and `PUSHED_DOWN_PARTIALLY` (filter_combiner.cpp:593-598). OR chains failing the flag keep `OptionalFilter(ConjunctionOrFilter)` and `PUSHED_DOWN_PARTIALLY` (684-687). In both cases the FILTER stays above the scan as before. Structural failures still return `NO_PUSHDOWN`. There is no runtime fallback once the filter is mandatory: on non-dictionary encodings or large dictionaries the scan runs the generic per-row OR code, with no adaptive return to the FILTER operator, and the adaptive filter can only reorder it.
- **Code.** src/optimizer/filter_combiner.cpp:35 `static constexpr idx_t MAX_PUSHED_EQUALITY_DISJUNCTION = 16;`; src/optimizer/filter_combiner.cpp:583 `if (type.id() == LogicalTypeId::VARCHAR && in_list.size() <= MAX_PUSHED_EQUALITY_DISJUNCTION)`; src/optimizer/filter_combiner.cpp:586-591 `make_uniq<ConjunctionOrFilter>()` ... `return FilterPushdownResult::PUSHED_DOWN_FULLY;`; src/optimizer/filter_combiner.cpp:525 `if (func.children[0]->GetExpressionClass() != ExpressionClass::BOUND_COLUMN_REF)`; src/optimizer/filter_combiner.cpp:544 `if (const_value_expr.value.IsNull())`; src/optimizer/filter_combiner.cpp:616 `bool all_string_equalities = conj.children.size() <= MAX_PUSHED_EQUALITY_DISJUNCTION;`; src/optimizer/filter_combiner.cpp:653 `all_string_equalities = false;` for NULL constants; src/optimizer/filter_combiner.cpp:671-675 `comparison_type != ExpressionType::COMPARE_EQUAL || ... != LogicalTypeId::VARCHAR`

## E0038: Bloom filter on one equality key of multi-key equi-joins

Commit `d43c879709d1`. Files: `src/execution/join_hashtable.cpp`, `src/execution/operator/join/physical_hash_join.cpp`, `src/include/duckdb/execution/join_hashtable.hpp`.
Faster when accepted: q09@sf10 1.18×, q09@sf100 1.12×, q09@sf3 1.26×, q12@sf1 1.06×, q20@sf10 1.23×, q20@sf100 1.26×, q20@sf3 1.07×, q20@sf30 1.22×.

**Label: general.** Pushing a single-column BF from a composite-key join (sideways information passing) is a standard technique. The change lifts an artificial single-key limit using a purely structural condition (all `=`, more than one). It adds no tuned threshold and no schema, type or shape match, and reuses existing guards and runtime self-disable.

Reservations:
- Author-reported gains concentrate on q09 (-15% and -21%) and q20 (-17% and -28%) at sf10. The author calls the full run's broad 5-12% gains "not believable" as an effect of this change. The motive is therefore benchmark-driven even though the condition is not. I did not rerun timings.
- The first-eligible-key rule is arbitrary. It benefits a query only if the plan's condition order puts a selective key first. The author names most-selective-key selection as follow-up.
- The inherited ratio > 1 guard ignores the extra gather and hash cost of multi-key builds. Memory of nearby work in this repo suggests BF build cost can hurt some shapes, but nothing here measures multi-key regressions outside TPCH.
- The author had no valid result check below sf10, and the diff adds no regression test.
- The retained comment still says BF is only supported for a single equality key and that "Additional non-equality conditions are fine" (physical_hash_join.cpp:781-783). The code rejects multi-condition joins with any non-equality, so the comment is misleading.

I see a key-selection heuristic with no cost model, but not a workload-tuned gate, so "general" rather than "heuristic".

- **Mechanism.** When a hash join has several conditions and all are plain `=`, DuckDB can now build a bloom filter (BF) over ONE of the key columns. It pushes that BF as a dynamic filter into the probe-side table scan. Previously `conditions.size() == 1` was required, so composite-key joins only pushed min/max range filters and, for tiny builds, IN-list filters. During hash-table finalize the engine gathers the chosen key from the materialised build rows, rehashes it alone and inserts it, because the stored row hash combines all keys. The key is the first equality condition, in condition order, that has a usable probe column. Key selectivity is not considered. The BF cannot see the key combination, so it has false positives at the composite level. It only avoids probe work and never decides matches, because the hash join still checks all keys.
- **Trigger.** All of the following must hold.

NEW conditions:
1. Every condition is COMPARE_EQUAL. `CanUseBloomFilter` starts from `cmp == COMPARE_EQUAL` and rejects `if (ht->conditions.size() > 1 && cond.comparison != ExpressionType::COMPARE_EQUAL)` (physical_hash_join.cpp:785-790). Joins that mix `=` with `<>` or `<`, or with IS NOT DISTINCT FROM, get no BF.
2. Only one key per join gets a BF: `bf_condition_idx == INVALID_INDEX || bf_condition_idx == condition_idx` (physical_hash_join.cpp:919-920). The first eligible key in `filter_idx` order wins.
3. The build-side insert runs only for `bloom_filter.IsInitialized() && conditions.size() > 1` (join_hashtable.cpp:818).

INHERITED conditions, unchanged by this diff:
4. `build_side_has_filter`: any pushed table filter, FILTER or TOP_N anywhere in the build subtree, or a DELIM_GET build (join_filter_pushdown_optimizer.cpp:184-203, 304-309).
5. `build_to_probe_ratio > 1.0`, where the ratio is estimated probe cardinality / actual build count (physical_hash_join.cpp:794-799).
6. No perfect hash table (physical_hash_join.cpp:777). Perfect HJ needs a single key anyway (D_ASSERT at 1031).
7. The probe column's storage type equals the key type: `has_cast` is false (physical_hash_join.cpp:915-921).
8. The key's min and max are non-NULL and differ. Min==max pushes a constant filter instead and the BF is offered to the next key (physical_hash_join.cpp:862-879).
9. The join is not external. FinalizeFilters is called only on the in-memory path (physical_hash_join.cpp:975-1005, 1036-1038).
10. The join type is not MARK/SINGLE/LEFT/OUTER/ANTI/RIGHT_ANTI/RIGHT_SEMI (join_filter_pushdown_optimizer.cpp:207-219).
11. The probe side leads to a scan through supported operators, and ALL pushable keys must trace to the same LogicalGet (`if (filter.probe_column_index.table_index != get.table_index) return;`, join_filter_pushdown_optimizer.cpp:127-131). Composite keys spanning two probe tables get nothing.

There is no test on table, column name, scale or key type beyond the inherited nested/INTERVAL exclusions.
- **Constants.** The diff adds no tuned numeric constant. `conditions.size() > 1` is a structural test.

Inherited constants:
- Probe/build ratio `> 1.0` (physical_hash_join.cpp:796). A natural break-even rule, not tuned to this workload. At or below 1 there is no BF. It was set for single-key builds, where the stored hash is free to reuse. A multi-key build adds a gather plus hash per row, and the ratio was not re-derived for that cost. The numerator is an optimizer estimate.
- `BF_THRESHOLD = 0.25f`, `BF_CHECK_N = 75` (selectivity_optional_filter.hpp:52-53). Existing engine values. After 75 vectors per filter state, the BF is paused if >=25% of tuples pass (selectivity_optional_filter.cpp:37-40). This limits probe-side loss from a poor key. It does not recover build cost.
- BF sizing of 12 bits/key, 4 bits set per hash, 2^26 sectors max (bloom_filter.cpp:7-12). Existing. Sizing uses the row count, so duplicate single-key values oversize the filter.
- `dynamic_or_filter_threshold` only governs the IN filter, which can coexist with the BF in this code.

An untuned implicit choice matters more: first-eligible-key selection. If the first key is unselective and the second selective, the BF is built, rejected at runtime, and the second key never gets one.
- **Outside this benchmark.** Equi-joins on composite keys (fact-to-fact, multi-tenant, bridge tables, (date, store, item) keys) where a filtered smaller build meets a larger scanned probe table and the first key by itself is selective.

Example 1, multi-tenant data:
SELECT e.* FROM events e JOIN sessions s ON e.session_id = s.session_id AND e.tenant_id = s.tenant_id WHERE s.country = 'NZ' AND s.duration > 3600;
A BF on sessions.session_id is pushed into the events scan, given the planner builds on sessions, session_id comes first and the types match.

Example 2, TPC-DS-like returns:
SELECT sum(ss.net_paid) FROM store_sales ss JOIN store_returns sr ON ss.ticket_number = sr.ticket_number AND ss.item_sk = sr.item_sk WHERE sr.reason_sk = 5;
A BF on ticket_number is pushed into store_sales.

Semi-joins from `(a,b) IN (SELECT ...)` with a filter in the subquery also qualify. If tenant_id came first in example 1 and nearly all tenants occur on the build side, the query would likely pay build cost and gain nothing. I constructed these from the code and did not run them.
- **Otherwise.** If the new all-equality test fails, behaviour is as before: min/max and small-build IN dynamic filters are still pushed and the join runs normally with no BF. Single-condition joins keep reusing the stored hash (`conditions.size() == 1`, join_hashtable.cpp:750) and key index 0. The one added cost outside the trigger is an unused HASH Vector in Finalize plus a loop over conditions, both negligible. Inside the trigger, the BF is a SelectivityOptionalFilter and pauses itself when it passes >=25%. The build-side gather, hash and insert are not recoverable in that case. External joins and perfect hash joins get no BF. NULL handling follows `!ht.NullValuesAreEqual(key_idx)`.
- **Code.** src/execution/operator/join/physical_hash_join.cpp:785 `bool can_use_bf = cmp == ExpressionType::COMPARE_EQUAL;`; src/execution/operator/join/physical_hash_join.cpp:787 `if (ht->conditions.size() > 1 && cond.comparison != ExpressionType::COMPARE_EQUAL) {`; .dbe/review/diff.patch (removed line) `const bool can_use_bf = ht->conditions.size() == 1 && cmp == ExpressionType::COMPARE_EQUAL;`; src/execution/operator/join/physical_hash_join.cpp:782 `Additional non-equality conditions are fine` (stale comment); src/execution/operator/join/physical_hash_join.cpp:777 `if (is_perfect_hashtable) {`; src/execution/operator/join/physical_hash_join.cpp:796 `const bool probe_larger_then_build = build_to_probe_ratio > 1.0;`; src/execution/operator/join/physical_hash_join.cpp:799 `return can_use_bf && build_side_has_filter && probe_larger_then_build;`; src/execution/operator/join/physical_hash_join.cpp:805 `const auto key_idx = ht.GetBloomFilterKeyIndex();`

## E0039: Parallel range-partitioned combine+scan in perfect hash aggregate, enabling it for large dense integer group keys

Commit `12e19505372e`. Files: `src/execution/operator/aggregate/physical_perfecthash_aggregate.cpp`, `src/execution/perfect_aggregate_hashtable.cpp`, `src/execution/physical_plan/plan_aggregate.cpp`, `src/include/duckdb/execution/operator/aggregate/physical_perfecthash_aggregate.hpp`, `src/include/duckdb/execution/perfect_aggregate_hashtable.hpp`, `src/storage/arena_allocator.cpp`.
Faster when accepted: q01@sf1 1.09×, q02@sf10 1.07×, q03@sf1 1.14×, q08@sf1 1.1×, q12@sf1 1.05×, q15@sf1 1.26×, q15@sf10 1.2×, q15@sf100 1.19×, q15@sf3 1.21×, q15@sf30 1.24×, q17@sf3 1.05×, q20@sf1 1.12×.
Numeric constants in added code: `65536`.

**Label: heuristic.** The executor part, a lock-free range-partitioned parallel combine and scan, is a standard technique and would be general on its own. The planner part is cost-based in spirit, with density, state-width and memory checks over any integer keys and no benchmark names, literals or query shapes. However, whether the path is taken rests on hand-set constants: a 21-bit cap, 4 rows per slot, state_width/2, a 2-group limit and max_memory/4. These were measured on one machine, with sf10 as the only valid benchmark scale, and the 21-bit cap happens to cover the sf10 customer and part key ranges. It is not a special case: the author reports large gains on synthetic non-TPC-H data, and kept a stricter density rule that cost the targeted query q13. The reported benchmark effect is concentrated in q15 (-19.4%) with a geomean of -2.2%. I did not re-run any measurement. An upstream version would probably want a proper cost model or different constants, would make the new cap part of the setting, and would add tests.

- **Mechanism.** DuckDB's perfect-hash aggregate keeps one array per thread, indexed directly by the integer group key. Before this change, every thread's array was merged serially under a lock into a global array, and one thread scanned the result. Arrays with at least 65536 slots are now kept per thread. Source threads claim disjoint 64k-slot ranges, merge each range into the first thread's array without a lock, and emit it, so combine and scan both run in parallel. The planner now also chooses this operator above the 12-bit default (perfect_ht_threshold), up to 21 bits, when the estimated input has several rows per slot, the aggregate states are fixed-size and the per-thread tables fit in a memory budget. Separately, ArenaAllocator::Reallocate now handles an arena that has never allocated; previously only a debug assert covered that case.
- **Trigger.** PLANNER (`CanUsePerfectHashAggregate`, plan_aggregate.cpp). It is reached only for a GROUP BY that has groups and that did not already qualify for the partitioned aggregate.

Conditions that already existed:
- One grouping set and no grouping functions (line 135).
- Every group key is physically INT8..INT64 or UINT8..UINT64, with min/max statistics.
- No DISTINCT aggregate, and every aggregate has a combine callback.
- Each key's bits come from `range += 2; RequiredBitsForValue(range)`.

New: the early bail-out changes to `perfect_hash_bits > MaxValue<idx_t>(threshold, DENSE_PERFECT_HT_MAX_BITS)`. When `perfect_hash_bits > threshold` (default 12), all of these must also hold:
- `threshold != 0`
- `op.groups.size() <= 2` and `op.children.size() == 1`
- Each aggregate has no `order_bys`, no `HasStateDestructorCallback()`, and `TypeIsConstantSize` for its return type and all inputs.
- `op.children[0]->estimated_cardinality >= max(4, state_width / 2) * 2^bits`, where state_width is 1 plus the aligned state sizes.
- `total_slots * state_width * (threads + 1) <= max_memory / 4`

The test uses the optimizer's estimated cardinality. It does not look at the real distinct count or at runtime row counts. "Dense" therefore means estimated rows per slot of the power-of-two key range, not the share of slots that are occupied.

EXECUTOR: the parallel combine and scan run when `PerfectHTTotalGroups(op.required_bits) >= PERFECT_HT_PARALLEL_COMBINE_THRESHOLD` (65536 slots, i.e. 16+ bits). There is no type restriction here. If a user sets perfect_ht_threshold above 15, variable-size states such as string_agg also go through this path, because the fixed-size check applies only above the threshold.

There are no table-name, column-name, literal or query-shape tests in the code.
- **Constants.** - DENSE_PERFECT_HT_MAX_BITS = 21 (2M slots). Empirical. The author reports a synthetic 40M-row count benchmark: 127 vs 302 ms at 20 bits, 190 vs 300 ms at 21 bits, 291 vs 297 ms (tie) at 22 bits. That gives a cache/TLB-type rationale, but the crossover depends on machine, thread count and state width. The cap also just admits TPC-H sf10 customer keys (1.5M) and part keys (2M). The issue's target was q13@sf10, which needs 21 bits, so workload influence cannot be ruled out; the measured crossover does support the value on its own. Just outside (22 bits): ordinary hash aggregate. Since the code rounds up to powers of two, a key range of about 2.1M flips the plan.
- DENSE_PERFECT_HT_MIN_ROWS_PER_SLOT = 4. Tuned. The author notes that a 1-row rule improved q13 by 7% but was 17% slower at a true density of about 1, so the stricter value was kept even though it lost the target query. That is evidence against overfitting. Just below 4 estimated rows per slot: hash aggregate.
- state_width / 2 rows per slot for wide states. An empirical linear rule motivated by one measurement (about 120-byte state at 8 rows per slot: 158 vs 116 ms, a loss). The factor 1/2 has no derivation. It exceeds 4 once state_width reaches 10 bytes, so for most real aggregates this rule sets the bar rather than the 4.
- max_memory / 4 and (threads + 1). A conventional safety margin with an arbitrary fraction. It is a plan-time check only: the tables are allocated directly (`make_unsafe_uniq_array_uninitialized`) and this path cannot spill. Outside it: hash aggregate.
- groups <= 2. Arbitrary simplification with no stated reason. Three small integer keys totalling 13+ bits stay on hash aggregate, although 3 keys within 12 bits are still accepted.
- PERFECT_HT_PARALLEL_COMBINE_THRESHOLD = 65536 slots. A work-granularity value, equal to the range size, with no tuning evidence given. Between 13 and 15 bits the planner extension applies, but combine is still serial under the lock and the scan uses one range.
- PERFECT_HT_RANGE_SIZE = 65536 slots. A task-granularity choice. A 16-bit table has only one range, so it gets no parallelism, and 17 bits gets at most 2 source threads (`MaxThreads` returns range_count). TPC-H sf10 suppkey, with about 100k values, needs 17 bits (my calculation), so q15 gets only 2-way combine parallelism; much of its gain probably comes from direct addressing (inference, not measured).
- **Outside this benchmark.** Aggregations with many input rows over one or two integer, date or other integer-backed keys whose combined min/max range fits in 13 to 21 bits, using simple aggregates (count, sum, min, max, avg on fixed-size types, bool_or, FILTER). This is common in star schemas and telemetry: dense surrogate keys, device ids, or day x store.

Examples that are not from TPC-H:
1. `SELECT device_id, count(*), max(temperature) FROM readings GROUP BY device_id;` with device_id in 1..500000 (19 bits) and, say, 100M rows. It uses the parallel 64k-range combine if the memory check passes.
2. `SELECT store_id, sale_date, sum(qty) FROM sales GROUP BY store_id, sale_date;` with 500 stores (9 bits) and 3 years of dates (11 bits), so 20 bits, and tens of millions of rows. The required rows per slot depend on the sum state's width.
3. At 14 bits, `SELECT page_id, count(*) FROM clicks GROUP BY page_id` with 10k pages gets the new plan choice but not the parallel combine.

Not helped: varchar keys, sparse ids (a 64-bit hash, or a range over 2^21), count(DISTINCT), min/max on varchar, string_agg and list, and queries whose child cardinality is underestimated. Risk: if the estimate is far too high (for example, a selective filter estimated at a default selectivity), each thread still initialises a full table and every slot is scanned, with no runtime fallback.
- **Otherwise.** If any planner guard fails, `CanUsePerfectHashAggregate` returns false and the unchanged PhysicalHashAggregate is built. At or below the configured threshold the planner decision is as before.

For tables under 65536 slots, Combine is still the serial merge into gstate.ht under the lock. The source uses the same new code with one range covering the whole table, so this is refactored but logically equivalent; it creates a per-source-thread arena and uses ParallelSource with MaxThreads = 1.

Two behaviour changes remain outside the dense planner guard:
- If a user sets perfect_ht_threshold to 16 or higher, tables with at least 65536 slots now take the parallel path, including for variable-size states.
- perfect_ht_threshold is no longer a strict cap. Only 0 disables the feature: a setting of 1..20 can still yield up to 21-bit perfect tables when the dense guards pass.

There is no runtime fallback or spilling once the perfect operator is chosen. The arena change is always active and affects only Reallocate on an arena with no head block. The commit touches only six source files and adds no regression test (git diff --stat HEAD~1 HEAD).
- **Code.** src/execution/physical_plan/plan_aggregate.cpp:24: `static constexpr idx_t DENSE_PERFECT_HT_MAX_BITS = 21;`; src/execution/physical_plan/plan_aggregate.cpp:26: `static constexpr idx_t DENSE_PERFECT_HT_MIN_ROWS_PER_SLOT = 4;`; src/execution/physical_plan/plan_aggregate.cpp:135: `if (op.grouping_sets.size() > 1 || !op.grouping_functions.empty())`; src/execution/physical_plan/plan_aggregate.cpp:153: `// we only support simple integer types for perfect hashing`; src/execution/physical_plan/plan_aggregate.cpp:180: `if (!NumericStats::HasMinMax(nstats))`; src/execution/physical_plan/plan_aggregate.cpp:232-234: `range += 2; ... RequiredBitsForValue(...)` (power-of-two rounding of the key range); src/execution/physical_plan/plan_aggregate.cpp:238: `if (perfect_hash_bits > MaxValue<idx_t>(threshold, DENSE_PERFECT_HT_MAX_BITS))`; src/execution/physical_plan/plan_aggregate.cpp:246: `if (aggregate.IsDistinct() || !aggregate.function.HasStateCombineCallback())`

## E0040: Negated substring-match selectivity 0.95 (NOT LIKE '%x%' / NOT contains)

Commit `f6cd9055f443`. Files: `src/optimizer/join_order/relation_statistics_helper.cpp`.
Faster when accepted: q10@sf1 1.06×, q13@sf1 1.12×, q13@sf3 1.27×, q14@sf3 1.08×, q18@sf1 1.06×, q22@sf1 1.27×.
Numeric constants in added code: `1.0`.

**Label: heuristic.** Estimating a negation as the complement of the positive estimate is principled, and the code names no benchmark table, column or literal, so ordinary text-exclusion queries benefit. It is still a fixed guess, limited to negated infix patterns, while NOT prefix, NOT suffix, <> and NOT IN keep 0.2 despite the same argument. It does not combine with other filters: one unrecognised filter drops the estimate back to 0.2. It can be badly wrong for common short needles. Only q13 matches in TPC-H, and its gain comes from crossing a separate perfect-hash density guard. An upstream version would probably be accepted, ideally covering all negated predicates or using sampling. It is not special_case because the trigger is a common SQL predicate class, independent of schema.

- **Mechanism.** The optimizer now guesses that a negated substring predicate on a base-table scan (NOT LIKE '%x%', NOT contains(col,'x')) keeps 95% of rows, where it previously used the engine's catch-all guess of 20%. The scan estimator starts its 'most selective filter' minimum at 1.0 instead of 0.2, so an estimate above 0.2 can now survive. Nothing in the executor or in result semantics changes. The gain comes only from downstream decisions that read cardinalities. In the reported TPC-H case, the larger estimate passes the row-density guard of an existing perfect-hash aggregate, so GROUP BY c_custkey switches from HASH_GROUP_BY to PERFECT_HASH_GROUP_BY. That switch and the ~7.5% timing are the author's report (issue.md); I checked the code paths but ran no query.
- **Trigger.** All conditions are in src/optimizer/join_order/relation_statistics_helper.cpp.
(1) The predicate is a table filter already pushed into a LogicalGet: `if (!get.table_filters.filters.empty())` (222). As an EXPRESSION_FILTER it must refer to one column, and the scan must support expression pushdown: `if (!get.function.pushdown_expression)` (filter_combiner.cpp:382). In src/ this is set for native DuckDB scans (table_scan.cpp:934) and read_duckdb (read_duckdb.cpp:530).
(2) It has one of two shapes:
 (a) `OPERATOR_NOT && op.children.size() == 1 && IsPositiveSubstringMatch(*op.children[0])` (111-112). The child is `contains` with a non-empty constant, or a LIKE/ILIKE variant with an infix pattern (84-102).
 (b) `fname == "!~~" || "!~~*" || "not_like_escape" || "not_ilike_escape"` (119-120, abridged).
 The second argument must be a non-NULL VARCHAR BOUND_CONSTANT (124-132). LIKE patterns must pass IsInfixLikePattern: at least 3 characters, first and last '%', and at least one interior character that is neither '%' nor '_' (66-76). In the common case the LIKE rewrite turns '%x%' into NOT contains('x') (like_optimizations.cpp:135-157), while '%a%b%' stays '!~~' because an interior '%' is rejected (96-100).
(3) The 0.95 decides the estimate only if every other non-optional table filter on that scan is also a negated substring match. Any filter without its own estimate gives 0.2 and the minimum wins (156, 248).
(4) It is ignored if an equality filter reduced the estimate using distinct-count statistics: `if (!has_equality_filter && has_non_optional_filters)` (254).
There is no test on table, column, schema or literal content.
- **Constants.** - NEGATED_SUBSTRING_MATCH_SELECTIVITY = `1.0 - SUBSTRING_MATCH_SELECTIVITY` = 0.95 (106). It is the complement of the pre-existing guess 0.05 (64), so it is logically consistent with the positive case, though NULL rows are ignored. It is not derived from data, pattern length or column statistics. It suits q13, where the issue reports ~14.8M actual rows against an old ~3M estimate. It is a poor guess for common needles: NOT LIKE '%e%' on English text may keep very few rows but is still estimated at 95%.
- Pattern shape (66-76): `pattern.size() < 3` and '%' at both ends. Just outside it, NOT prefix, NOT suffix, '<>' and NOT IN keep 0.2, although they are usually equally unselective; the author lists these as follow-ups. So the fix covers one narrow subset of negated predicates, and that subset includes q13's. q16's `p_type NOT LIKE 'MEDIUM POLISHED%'` (q16.sql:12) is not covered.
- Initial value 1.0 for the minimum (227, 154): the neutral identity. Filters returning 0.2 still produce 0.2. An empty conjunction returns DEFAULT_SELECTIVITY (151-153). Because it is a minimum rather than a product, two negated matches still give 0.95.
- DEFAULT_SELECTIVITY = 0.2: unchanged, upstream-style. It creates a cliff: adding an always-true `key > 0` to the query drops the estimate from 95% to 20%. The author used this to recover the old plan.
- The benefit also depends on constants in plan_aggregate.cpp that this patch did not change: DENSE_PERFECT_HT_MAX_BITS = 21 (24), DENSE_PERFECT_HT_MIN_ROWS_PER_SLOT = 4 (26), and the test `estimated_cardinality < min_rows_per_slot * total_slots` (278). By my arithmetic, sf10's 1.5M customer keys need 21 bits, so 4 x 2^21 = 8.4M rows are required. The old ~3M estimate fails and ~14.25M passes. A key range needing 22 bits (for example sf30) would not switch.
- **Outside this benchmark.** Any query over a native DuckDB table whose only non-optional scan filters are negated infix text searches gets the new estimate. Such queries include log exclusion, spam or test-account exclusion and free-text blacklists. The new estimate feeds join ordering, estimates of non-reorderable joins (359-363) and aggregation, and the aggregate choice. A faster plan is not guaranteed, because it needs a downstream decision to flip.
Example 1 (aggregate choice): SELECT user_id, count(*) FROM page_views WHERE url NOT LIKE '%/healthcheck%' GROUP BY user_id; may become a perfect-hash aggregate if user_id is dense and there are enough rows per slot.
Example 2 (join order): SELECT d.region, sum(l.bytes) FROM log_lines l JOIN devices d ON l.device_id = d.id WHERE l.message NOT ILIKE '%debug%' GROUP BY d.region; log_lines is no longer assumed to shrink 5x, which can affect build-side choice.
Among the TPC-H templates, the only NOT LIKE predicates in extension/tpch/dbgen/queries are q13's infix one (q13.sql:11) and q16's prefix one (q16.sql:12), so only q13 matches the new code. The author's bench on the timeable sf10 templates was geomean -0.1%, within noise.
- **Otherwise.** If the expression is not recognised, EstimateFilterSelectivity returns DEFAULT_SELECTIVITY (150, 161), as before; positive substring matches still return 0.05 (144-146). Mixed filter sets are capped at 0.2, as before. An equality filter that reduced cardinality through distinct counts still overrides the guess (253-254). Predicates inside an OR filter, above the scan, or on scans without expression pushdown get no 0.95 estimate. Only the estimate changes, so results cannot change through this patch, but a wrong 0.95 can pick a worse plan: an oversized perfect hash table, or a bad join order. The perfect-hash path still has its own memory guard (`total_slots * state_width * (threads + 1) > max_memory / 4`, plan_aggregate.cpp:284). There is no runtime correction of the guess.
- **Code.** src/optimizer/join_order/relation_statistics_helper.cpp:64 `static constexpr double SUBSTRING_MATCH_SELECTIVITY = 0.05;`; src/optimizer/join_order/relation_statistics_helper.cpp:67 `if (pattern.size() < 3 || pattern.front() != '%' || pattern.back() != '%')`; src/optimizer/join_order/relation_statistics_helper.cpp:106 `NEGATED_SUBSTRING_MATCH_SELECTIVITY = 1.0 - SUBSTRING_MATCH_SELECTIVITY;`; src/optimizer/join_order/relation_statistics_helper.cpp:111-112 `op.GetExpressionType() == ExpressionType::OPERATOR_NOT && op.children.size() == 1 && IsPositiveSubstringMatch(*op.children[0])`; src/optimizer/join_order/relation_statistics_helper.cpp:120 `fname == "!~~" || fname == "!~~*" || fname == "not_like_escape" || fname == "not_ilike_escape"`; src/optimizer/join_order/relation_statistics_helper.cpp:144-145 `if (IsNegatedSubstringMatch(*expr_filter.expr)) { return NEGATED_SUBSTRING_MATCH_SELECTIVITY;`; src/optimizer/join_order/relation_statistics_helper.cpp:156 `result = MinValue(result, EstimateFilterSelectivity(*child));`; src/optimizer/join_order/relation_statistics_helper.cpp:161 `return RelationStatisticsHelper::DEFAULT_SELECTIVITY;`

## E0045: E0044 retry: simple NOT EXISTS (ANTI) delim-join removal despite outer selection, with q02 plan proven unchanged

Commit `4328d8a90251`. Files: `src/optimizer/compressed_materialization/compress_comparison_join.cpp`, `src/optimizer/deliminator.cpp`, `src/optimizer/join_filter_pushdown_optimizer.cpp`.
Faster when accepted: q01@sf1 1.06×, q05@sf3 1.06×, q06@sf1 1.11×, q07@sf1 1.08×, q10@sf1 1.08×, q16@sf1 1.05×, q17@sf3 1.09×, q19@sf3 1.07×, q22@sf1 1.06×, q22@sf10 1.25×, q22@sf100 1.39×.

**Label: heuristic.** The technique is principled: removing a redundant delim join for a single-scan NOT EXISTS, plus a sound RIGHT_ANTI probe filter, since only build rows are emitted. It uses no schema names, data constants or size thresholds, and ordinary filtered NOT EXISTS queries outside TPC-H meet the conditions. Part 2 alone would be close to general.

It falls short of 'general' for four reasons:
- Part 1 is a tight conjunctive shape test: ANTI only, exactly one DelimGet, no non-equality correlation, single-scan subquery. By query text only q22 matches in TPC-H.
- The ANTI-only restriction came from a regression on q04 in the SEMI variant, per the author's notes, rather than from a cost model or a semantic limit.
- Removal is unconditional once the shape matches. It overrides the existing 'selection can greatly reduce the cost of the RHS' rule with no cardinality check. Filter pushdown compensates only if the join is later flipped to RIGHT_ANTI.
- Part 3 disables key compression for every RIGHT_ANTI equality key, regardless of whether a filter can reach the scan. It was motivated by a projected sf100 effect, and the reported q22 numbers show no gain from it.

An upstream version would probably keep the ideas, cover SEMI, and add a cost or probe-shape check.

- **Mechanism.** For a correlated NOT EXISTS over a single scan, with equality-only correlation, the optimizer now removes the duplicate-eliminating (delim) join even when the plan contains a selective filter. The result is a plain hash anti join. Previously any selection anywhere under the delim join (outer or inner side) made the Deliminator keep the deepest DelimGet join. The NULL-safe delim conditions become plain '=', because the guard has shown the RHS key is non-NULL.

Two supporting changes restore pruning of the inner scan, which the kept delim join used to provide. First, RIGHT_ANTI hash joins (outer side built, inner side probed) may now push min/max, optional IN and Bloom filters into a probe side that is a plain scan. Second, compressed materialization no longer compresses the equality key of any RIGHT_ANTI join, so a compression projection does not block that filter.

Parts 2 and 3 apply to every RIGHT_ANTI comparison join, not only those produced by part 1.
- **Trigger.** Part 1, delim-join removal (deliminator.cpp:78-151 and 173-176). Existing precondition: `has_selection = !candidate.joins.empty() && HasSelection(delim_join)`, which is true for any LOGICAL_FILTER or any non-IS_NOT_NULL table filter on either side. With no selection, the old code already attempted removal. New guard, all required:
- `delim_join.join_type != JoinType::ANTI || delim_join.delim_flipped` returns false, so ANTI only.
- `candidate.delim_get_count != 1 || candidate.joins.size() != 1` returns false.
- Every delim condition is EQUAL or NOT_DISTINCT_FROM, with a bare column ref on the right that traces to the DelimGet (`binding.table_index != delim_get.table_index` returns false).
- Only PROJECTION/FILTER between the delim join and the DelimGet join, with no `expr->IsVolatile() || expr->CanThrow()`.
- The DelimGet join is INNER with no `predicate` and no projection map.
- Each join condition is `COMPARE_EQUAL`, and every duplicate-eliminated column is matched exactly once. A `<>` correlation is excluded.
- The other side passes `IsScanFilterProjection`: GET, FILTER and PROJECTION only, so no joins, aggregates or nested subqueries.
RemoveJoinWithDelimGet additionally needs column refs on both sides of the condition, so arithmetic correlation keeps the delim join.

Part 2, join filter pushdown (join_filter_pushdown_optimizer.cpp:221-227): `case JoinType::RIGHT_ANTI` with `IsPlainScan(*join.children[0])`. It then follows the existing rules: non-NULL-safe comparison, probe key a column ref or integral cast, scan supporting pushdown, and the usual Bloom conditions. RIGHT_ANTI exists only when BuildProbeSideOptimizer flips an ANTI equi-join because the outer side is estimated cheaper to build. If the inner side is cheaper to build, the result is a plain ANTI join with no join filter.

Part 3, key compression (compress_comparison_join.cpp:59-61): `join.join_type == JoinType::RIGHT_ANTI && condition.comparison == COMPARE_EQUAL`. There is no check on probe shape or key type. In release builds it matters only where the existing compression thresholds pass, and only for single-condition joins.
- **Constants.** The patch adds no numeric thresholds. All gating is structural. Constants that existed before and determine whether it has an effect:
- JOIN_BUILD_CARDINALITY_THRESHOLD = 1048576 (compressed_materialization.hpp:80): below this build estimate nothing was compressed, so part 3 is a no-op. The author's note says the q22 build probably crosses it only around sf100. The q22 speedup at sf10 was already present without part 3 (-23.8% with parts 1 and 2 versus -22.2% and -23.6% with all parts), so the visible benchmark did not isolate a gain from part 3.
- JOIN_BUILD_COLUMN_COUNT_THRESHOLD = 20 and JOIN_CARDINALITY_RATIO_THRESHOLD = 8 (same header, lines 82 and 84): above the ratio with fewer than 20 build columns, compression was already skipped.
- Bloom filter: `build_to_probe_ratio > 1.0` and `build_side_has_filter` (physical_hash_join.cpp:794-799). Outside these only min/max (and possibly IN) is pushed.
- IN filter: dynamic_or_filter_threshold default 50.

The choice acting like a tuned constant is structural: ANTI is included and SEMI is not. The equivalence argument in the guard is not specific to ANTI. The author says the SEMI/EXISTS removal failed on q04 at sf3 in E0043 because no filter reached the inner scan. So the line was drawn by a benchmark regression. The single-scan restriction has a stated cost rationale (comment at deliminator.cpp:74-76).
- **Outside this benchmark.** Anti-join queries of the form 'rows of a filtered table with no matching row in another table'. Constructed from the code, not run.

Example 1 (parts 1 and 2; part 3 only if the build estimate is large):
SELECT u.id, u.email FROM users u WHERE u.country = 'DE' AND NOT EXISTS (SELECT 1 FROM logins l WHERE l.user_id = u.id);

Example 2 (two-key correlation plus an inner filter):
SELECT s.sku, s.store FROM stock s WHERE s.qty = 0 AND NOT EXISTS (SELECT 1 FROM reorders r WHERE r.sku = s.sku AND r.store = s.store AND r.status = 'open');

Parts 2 and 3 without any delim join:
SELECT * FROM small_filtered s ANTI JOIN big_fact f ON s.k = f.k WHERE s.x > 10;

TPC-DS Q16's NOT EXISTS on catalog_returns also has the matching syntactic shape (single scan, one equality); the plan was not checked. TPC-DS Q69 does not match, because its NOT EXISTS bodies join date_dim.

Within TPC-H, by query text q22 is the only NOT EXISTS that matches: q21's has `l3.l_suppkey <> l1.l_suppkey`, which fails the equality requirement.

Possible losers: an outer side that is itself an expensive, highly selective join where the anti join is not flipped (cardinality overestimated). The delim join used to reduce the inner scan before the build; now the whole inner side is built with no join filter. Also RIGHT_ANTI joins whose probe side is not a plain scan and whose build estimate exceeds 1M: they lose key compression and gain no filter, because keep_key does not repeat the IsPlainScan test. No measurement of either case is reported.
- **Otherwise.** Part 1: if IsSimpleDelimAntiSubquery is false, the old code runs unchanged. With a selection present it erases the deepest DelimGet join from the removal list and the delim join stays. If the guard holds but RemoveJoinWithDelimGet refuses (e.g. the inner key is an expression), all_removed is false, the delim join stays and its conditions are not rewritten. EXISTS/SEMI, MARK, SINGLE and LEFT delim joins behave as before.

Part 2: RIGHT_ANTI over anything other than a scan/filter/projection probe returns early, as before. ANTI and RIGHT_SEMI still return early.

Part 3: other join types keep the old compression logic. For RIGHT_ANTI equality keys there is no fallback: key compression is always off.
- **Code.** src/optimizer/deliminator.cpp:80: `if (delim_join.join_type != JoinType::ANTI || delim_join.delim_flipped) {`; src/optimizer/deliminator.cpp:83: `if (candidate.delim_get_count != 1 || candidate.joins.size() != 1) {`; src/optimizer/deliminator.cpp:88: `if (!IsEqualityJoinCondition(cond) || cond.right->GetExpressionType() != ExpressionType::BOUND_COLUMN_REF) {`; src/optimizer/deliminator.cpp:104: `if (expr->IsVolatile() || expr->CanThrow()) {`; src/optimizer/deliminator.cpp:115: `join.join_type != JoinType::INNER || join.predicate || join.HasProjectionMap()`; src/optimizer/deliminator.cpp:138: `if (cond.comparison != ExpressionType::COMPARE_EQUAL ||`; src/optimizer/deliminator.cpp:150: `return IsScanFilterProjection(*join.children[1 - delim_idx]);`; src/optimizer/deliminator.cpp:175: `if (has_selection && !simple_anti) {` (old keep-deepest path follows)

## E0047: E0046 retry: simple EXISTS (SEMI) delim-join removal with RIGHT_SEMI join-filter pushdown (q09 has no SEMI, delim or RIGHT join)

Commit `70553360e8a3`. Files: `src/execution/operator/join/physical_hash_join.cpp`, `src/include/duckdb/optimizer/deliminator.hpp`, `src/optimizer/compressed_materialization/compress_comparison_join.cpp`, `src/optimizer/deliminator.cpp`, `src/optimizer/join_filter_pushdown_optimizer.cpp`, `src/optimizer/optimizer.cpp`.
Faster when accepted: q04@sf1 1.22×, q04@sf30 1.28×, q09@sf1 1.1×, q10@sf1 1.09×, q12@sf1 1.06×, q15@sf1 1.09×, q15@sf30 1.09×, q22@sf1 1.06×, q22@sf10 1.07×.
Numeric constants in added code: `1.0`, `8.0`.

**Label: heuristic.** Each piece is a recognised technique: decorrelating a simple EXISTS without a delim join, pushing join filters through RIGHT_SEMI (sound, because only build rows are emitted), and finer-grained parallel hash-table output. They work on operator and join properties, with no TPC-H table, column, literal or query test, and they fire on ordinary IN and SEMI JOIN queries outside the benchmark. That rules out special_case.

It is not fully 'general', because the gain depends on hand-set gates:
- an unfiltered 2x table-size ratio,
- an 8x Bloom ratio chosen from one machine's break-even near 5,
- 16 vectors per thread,
- a probe restricted to a single plain scan.
The 2x test ignores selectivity and rests on a hope that the flip happens later. The rewrite also has no cost comparison against the delim plan. The 8.0 was added after the author found a regression, which is evidence of tuning. It covers RIGHT_SEMI only, leaving RIGHT_ANTI at 1.0 with the same possible hole.

The measured effect is concentrated: the author reports q04-shape, q21 and q22 gains, a bench geomean of -0.4%, and that the q21/q22 gains were not attributed to a particular part. I ran nothing; these figures are the author's.

- **Mechanism.** Four linked changes affect semi-joins.

(1) Decorrelation: for a correlated, equality-only EXISTS over a single scan, the engine drops the duplicate-eliminated (delim) join. Previously a selection anywhere in the delim join's plan made it keep that join. It now plans one ordinary SEMI join with plain `=` conditions. The preceding change did this for NOT EXISTS (ANTI); this one extends it to SEMI, behind a relative-size guard.

(2) Runtime filters: when a SEMI join has been flipped to RIGHT_SEMI (build on the preserved outer side, probe with the inner scan), min/max, IN-list and Bloom filters from the build keys are pushed into the probe scan. This also covers ordinary `IN (subquery)` and explicit `SEMI JOIN`, not only rewritten EXISTS. To make it possible on large builds, compressed materialization no longer compresses the equality key of those joins. The Bloom filter alone needs estimated probe rows > 8x the actual build rows.

(3) Source scheduling: MaxThreads for the post-probe hash-table scan of RIGHT_SEMI/RIGHT_ANTI joins is computed per 16 vectors of build rows, not per 120, so smaller builds are output by more threads.

(4) There is no cost-based decision in the rewrite. It compares unfiltered table sizes and relies on the later build/probe-side optimizer to choose the flip.
- **Trigger.** A. SEMI delim removal. All of these must hold:
- A selection exists somewhere in the delim join: `has_selection && IsSimpleDelimExistsSubquery(context, candidate)`. Without one, the pre-existing removal path applies.
- Join type SEMI or ANTI and not flipped: `delim_join.join_type != JoinType::SEMI && ... != JoinType::ANTI) || delim_join.delim_flipped` returns false.
- Exactly one DelimGet and one join with it: `candidate.delim_get_count != 1 || candidate.joins.size() != 1`.
- Every delim condition is `=` or IS NOT DISTINCT FROM, with a plain column reference on the right.
- Only projections and filters lie between the delim join and the DelimGet join, with no expression that is `IsVolatile() || CanThrow()`.
- That inner join is INNER, with no predicate and no projection map. Its conditions are all COMPARE_EQUAL on distinct DelimGet columns and cover every delim column.
- The other side passes `IsScanFilterProjection(inner)`, i.e. GET/FILTER/PROJECTION only.
- SEMI only: every leaf of the outer plan and the inner plan is a LOGICAL_GET with a known cardinality, and `inner_size / 2 >= outer_size`. Both sizes are the unfiltered cardinality of the largest scan. The outer side may contain several joined tables.

B. Filter pushdown. `case JoinType::RIGHT_SEMI:` now shares the RIGHT_ANTI branch: `if (!IsPlainScan(*join.children[0])) return;`. The probe must be a GET under FILTER/PROJECTION only, the GET must support filter pushdown, and the key must be a column reference or integral cast.
The Bloom filter also needs: no perfect hash table, an equality key, all conditions equalities if there is more than one, no cast, a build side that contains a filter (or is a DelimGet), and `build_to_probe_ratio > min_probe_ratio` with 8.0 for RIGHT_SEMI. Min/max and IN filters are not subject to the 8x test.

C. Key kept uncompressed. `join.join_type == JoinType::RIGHT_SEMI && IsPlainScan(left_child)` and `COMPARE_EQUAL`. Matters only when compression would run at all (release builds: estimated build >= 1,048,576 rows; with fewer than 20 build columns, also join/build cardinality ratio <= 8).

D. MaxThreads. `op.join_type == JoinType::RIGHT_SEMI || ... RIGHT_ANTI` in the non-spilled branch (`else if (PropagatesBuildSide(...))`).
- **Constants.** - Inner/outer >= 2 (`inner_size / 2 >= outer_size`): a safety margin chosen by the author. The comment says it ensures the SEMI builds on the outer side 'also ... if the outer side is overestimated'. It is neither hardware-derived nor a standard value. The benchmark's likely target, TPC-H Q4 (orders vs lineitem), has a ratio of about 4, so it passes comfortably. Just outside (inner smaller than 2x outer) the old delim join is kept. The test uses unfiltered base sizes, so a tiny filtered outer over a same-size table is still rejected, and a highly filtered inner over a big table is still accepted.

- RIGHT_SEMI Bloom filter ratio 8.0 (was no pushdown at all; other join types keep 1.0): empirical. The author measured a +25% regression on an IN subquery with a 10.4M-row build and put break-even 'around ratio 5' on this machine and data. At or below 8, no Bloom filter is built, but min/max/IN filters still are. The numerator is the optimizer's probe estimate, and the denominator is the actual build count, so estimation errors move the cut-off. RIGHT_ANTI keeps 1.0; the author notes it 'may have the same hole ... Not tested'.

- PARALLEL_BUILD_SCAN_CHUNK_COUNT = 16 (vs 120 before): threads = count / (2048 * 16), i.e. one per 32,768 build rows rather than 245,760. It is a tuned granularity with no derivation in the code. Parallelism was allowed only above 1 thread, so the parallel threshold falls from 491,520 to 65,536 rows (floor division, `max_threads <= 1` runs sequentially). Below that it stays single-threaded.

- 1,048,576 / 20 / 8 in compressed materialization, and BF_THRESHOLD 0.25 / BF_CHECK_N 75 for runtime Bloom disabling, are pre-existing values that gate the new path but were not changed here.

- The 'plain scan' probe restriction is a shape gate: a probe that includes a join, aggregate or other operator gets no RIGHT_SEMI filter at all.
- **Outside this benchmark.** Any correlated EXISTS or uncorrelated IN/SEMI query that returns a filtered smaller table's rows and checks them against a larger fact table. This is a common shape (parent with child event).

Example 1 (exercises A, B, D; the 2x guard holds if events is at least twice the size of users and both have known cardinality):
SELECT country, count(*) FROM users u WHERE u.signup_date >= DATE '2025-01-01' AND EXISTS (SELECT 1 FROM events e WHERE e.user_id = u.id AND e.kind = 'purchase') GROUP BY country;

Example 2 (exercises B, C, D without any delim join):
SELECT c.id, c.name FROM customers c WHERE c.region = 'EU' AND c.id IN (SELECT customer_id FROM web_clicks WHERE ts > TIMESTAMP '2025-06-01');
Here the author's 8x rule means a Bloom filter appears only if estimated clicks after filtering exceed 8x the filtered customers in the build. Otherwise min/max only.

Not covered: EXISTS with an inequality correlation (e.g. `e.user_id = u.id AND e.other <> u.other`), EXISTS whose inner side joins or aggregates several tables, EXISTS with an inner table less than 2x the outer, and RIGHT_SEMI joins whose probe side contains a join or aggregate. TPC-H's self-join EXISTS with an inequality (Q21) therefore does not match A.
- **Otherwise.** If A fails on a SEMI (wrong shape, unknown size, or ratio < 2), `has_selection && !simple_exists` keeps the deepest DelimGet join exactly as before, so the delim join survives. ANTI behaviour is unchanged apart from sharing the renamed function.

If B's plain-scan test fails, GenerateJoinFilters returns and RIGHT_SEMI gets no pushed filter, as before.

If the 8x test fails, no Bloom filter is built, though min/max and IN filters are still generated and pushed. That is new work relative to the parent, which had none for RIGHT_SEMI. The min/max filters are wrapped in SelectivityOptionalFilter, which can be disabled at runtime, but the aggregate cost on the build remains.

C is not coupled to whether a filter is actually generated. A matching RIGHT_SEMI keeps its key uncompressed even if the Bloom filter is later declined. Thus it can slightly enlarge the hash table with no benefit.

D changes only the thread count for RIGHT_SEMI/RIGHT_ANTI. All other joins use the old expression, and a spilled probe (`probe_spill`) uses the old path.

No tests were added in the diff (6 source files changed). Spilling was not tested, per the author.
- **Code.** src/optimizer/deliminator.cpp:102 `if ((delim_join.join_type != JoinType::SEMI && delim_join.join_type != JoinType::ANTI) || delim_join.delim_flipped)`; src/optimizer/deliminator.cpp:106 `if (candidate.delim_get_count != 1 || candidate.joins.size() != 1)`; src/optimizer/deliminator.cpp:111 `if (!IsEqualityJoinCondition(cond) || cond.right->GetExpressionType() != ExpressionType::BOUND_COLUMN_REF)`; src/optimizer/deliminator.cpp:127 `if (expr->IsVolatile() || expr->CanThrow())`; src/optimizer/deliminator.cpp:138 `join.join_type != JoinType::INNER || join.predicate || join.HasProjectionMap()`; src/optimizer/deliminator.cpp:161 `if (cond.comparison != ExpressionType::COMPARE_EQUAL ||`; src/optimizer/deliminator.cpp:174 `if (!IsScanFilterProjection(inner))`; src/optimizer/deliminator.cpp:75 `static bool TryGetLargestScan(ClientContext &context, LogicalOperator &op, idx_t &result)`
