# Decisions log

This is the living decisions log for job_scraper. It answers questions a
session would otherwise have to re-derive: what was tried, what was rejected,
and what was measured rather than argued about. **Every package that lands a
decision appends to it** — this file never closes, unlike a plan.

It was extracted from `docs/REFACTOR-PLAN.md`'s own decisions log in SP0b
(2026-09-11), because that file is now a 6,000-line archive of finished work
and this is the roughly 800 lines of it a session actually needs at the start
of every session. The entries below are kept verbatim from that extraction —
this is a record, not prose to improve. Citations naming the package that
produced a decision (`WP8g`, `CU3`, ...) link to that package's full prompt and
result in `docs/REFACTOR-PLAN.md`, for the incident narrative behind the
one-line rule.

Read this file, `CLAUDE.md` and `docs/OPTIONAL-PLAN.md` at the start of every
session — see `CLAUDE.md`.

---

- Conditional hybrid-gated locations (cities too far to commute to daily,
  admitted only when the role is hybrid — `filtering.py`'s
  `build_hybrid_pattern`/`matches_rules`, `experience_filter.py`'s
  `_resolve_hybrid`) are a deliberate feature the owner wrote before this plan
  existed, not accidental scope creep. Keep it; do not propose deleting it as
  part of the filter-ladder cleanup in [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords).
- **Statuses after [WP5](REFACTOR-PLAN.md#wp5--sqlite-store-part-2-cut-over-and-delete-the-csv-store).** `'rejected'` covers both "a filter now excludes this
  stored row" and (from [WP5b](REFACTOR-PLAN.md#wp5b--replace-the-blocklist-everything-routine)) "the owner said no" — one status, deliberately,
  to stay inside the [WP4](REFACTOR-PLAN.md#wp4--sqlite-store-part-1-schema-and-dual-write) vocabulary. Consequence: nothing automatic ever flips
  `'rejected'` back, so loosening a rule does not resurrect rows it previously
  rejected (they are still in the table for manual revival). The automated
  re-filter pass (`pipeline.refilter_stored_jobs`) touches **only `'new'`
  rows** — `'seen'` is review history and must not be silently rewritten to
  `'rejected'`, or the seen-vs-rejected distinction the blocklist import
  preserves would erode run by run.
- **Delisting after [WP5](REFACTOR-PLAN.md#wp5--sqlite-store-part-2-cut-over-and-delete-the-csv-store)** is `jobs.misses`: reset on sighting, incremented per
  successful scrape of the source without a sighting, flipped to `'delisted'`
  at N consecutive misses (default 2, `--delist-after`). Only `'new'`/`'seen'`
  flip; shortlisted/rejected keep their status while misses accrue.
  `--allow-empty-delist` now means "this source genuinely emptied — delist its
  unreviewed jobs *now*", bypassing the threshold; without it a zero-row
  scrape still counts for nothing at all.
- **Drop-log rule strings are a contract, not log text ([WP8a](REFACTOR-PLAN.md#wp8a--drop-log-record-every-exclusion)).** The `rule`
  column in `run_exclusions` is what `--rule` filters on and what the per-rule
  counts group by, so changing a rule string silently splits one rule into two
  across the retention window and makes a before/after comparison lie. Add new
  rules freely; reword an existing one only deliberately. The filters attach
  the rule to the excluded job under `filtering.DROP_RULE_KEY`; a layer that
  forgets logs `unattributed` rather than dropping the row, because a missing
  row is the exact blindness the log exists to remove.
- **[WP7](REFACTOR-PLAN.md#wp7--llm-scoring-stage) follow-up (2026-08-17): scoring stays off, and API billing is not a
  substitute question.** The owner is not opening a Developer Platform account
  for now. A Claude Pro/subscription login is a separate product from the
  Anthropic API: subscription auth does not authenticate `anthropic.Anthropic()`
  and does not substitute for an `ANTHROPIC_API_KEY`, which is billed
  separately per token. Consequence: `rules.json`'s `scoring_enabled` (default
  `false`) is now authoritative and `--score` (replacing `--no-score`) forces
  the stage on for one run, overriding the config — but the stage stays off by
  default until the owner actually opens API billing, and `score_new_jobs` is
  now only ever called when scoring is wanted, so an intentionally-off stage
  never logs an ERROR. `anthropic` moved from a module-level import to a lazy
  one inside `score_new_jobs` (`job_scraper/scoring.py`), so a normal run
  never pays its import cost; kept installed (not commented out) in
  `requirements.txt` since `tests/test_scoring.py` mocks it and CI installs
  from that file. Do not delete `scoring.py`, the `score*` columns, or
  `scored_description_sha256` — they are the correct dormant state until
  billing is set up, and re-adding them later would mean a migration.
- **The gold set measures the ladder, it does not estimate the live
  population ([WP8c](REFACTOR-PLAN.md#wp8c--offline-evaluation-harness)).** `data/curated/labels.csv` was assembled from the drop
  log plus the review table, so it deliberately over-samples what the filters
  rejected. Its precision and recall are comparable *between two rule
  configurations over the same file* — which is the only comparison a rule
  change needs — and are not an estimate of what a real run yields. Anyone
  quoting "precision 0.257" as the scraper's precision is quoting it wrong.
- **`review` is the positive class and beta defaults to 2 ([WP8c](REFACTOR-PLAN.md#wp8c--offline-evaluation-harness)).** A false
  positive costs a line in a spreadsheet; a false negative costs a job the
  owner never learns exists, which is the "never lose data" priority in metric
  form. Any future metric added here keeps that asymmetry or states plainly
  that it does not.
- **Three causes hide behind "location drops" ([WP8d](REFACTOR-PLAN.md#wp8d--unresolvable-locations)/[WP8e](REFACTOR-PLAN.md#wp8e--extractor-location-gaps)).** Reading [WP8c](REFACTOR-PLAN.md#wp8c--offline-evaluation-harness)'s
  false-negative listing found that the 33 lost location jobs are not one bug.
  (1) The extractor captured no location at all — a genuine extractor fault,
  and [WP8e](REFACTOR-PLAN.md#wp8e--extractor-location-gaps). (2) The listing page never named the cities (`"2 locations"`), so
  the extractor is faithfully copying a placeholder and there is nothing on
  that page to capture. (3) The field names a region rather than a city:
  `filtering._GENERIC_LOCATION_TOKENS` lists `"home based"` but not
  `"home base"`, so `"Home base - EMEA"` reads as a city nobody has heard of.
  (2) and (3) share one root cause and are [WP8d](REFACTOR-PLAN.md#wp8d--unresolvable-locations) — `matches_rules` knows
  "empty" and "a specific city" and has no third state for "present, and not a
  place".
- **An unresolvable location defers to Layer 2, and fails closed ([WP8d](REFACTOR-PLAN.md#wp8d--unresolvable-locations)).**
  Owner's decision, 2026-08-19: treat it exactly as a conditional hybrid city
  is treated — pass Layer 0 with a pending reason, settle it against the
  fetched description in `_resolve_hybrid`'s image, and drop it when the
  description confirms nothing on the list. Consequence, and it is the point:
  this does **not** hand back the lost jobs. It stops them being killed by a
  placeholder string and gets them judged on the posting instead. The price is
  a detail fetch for jobs that previously died at Layer 0, which [WP8d](REFACTOR-PLAN.md#wp8d--unresolvable-locations) must
  measure and report rather than assume is small.
  **Amended by SP4f (2026-10-02), on the owner's SP4b Q3:** a home-based or
  worldwide field, and a home-based or remote one across a region in
  `remote_regions`, is no longer deferred. It is admitted at Layer 0 as remote,
  because a role that is not in one place rarely names a listed city and
  failing closed rejected 83 stored rows that way. Placeholders, bare countries,
  bare regions and regions outside `remote_regions` still defer and fail closed
  exactly as above.
- **The gold set measures Layer 0 changes and is blind to extractor changes
  ([WP8d](REFACTOR-PLAN.md#wp8d--unresolvable-locations)/[WP8e](REFACTOR-PLAN.md#wp8e--extractor-location-gaps)).** `labels.csv`'s `location` column holds what the extractor
  produced at labelling time. So `eval.py` scores a `filtering.py` change
  exactly, and reports *no improvement* for a fixed extractor — it is still
  replaying the old broken value. [WP8d](REFACTOR-PLAN.md#wp8d--unresolvable-locations) is therefore measurable with the
  harness and [WP8e](REFACTOR-PLAN.md#wp8e--extractor-location-gaps) is not, which is why they are separate packages in that
  order. Rows are keyed by `dedupe_key` and the review/discard judgement is
  about the job rather than the location string, so [WP8e](REFACTOR-PLAN.md#wp8e--extractor-location-gaps) needs the `location`
  column refreshed from the store, not the set re-labelled.
- **`non_place_locations` extends the code tokens, it does not replace them
  ([WP8d](REFACTOR-PLAN.md#wp8d--unresolvable-locations)).** Owner's decision, 2026-08-19: one new `rules.json` key, seeded with
  regions *and* bare country names, matched whole-word per segment. A
  `rules.json` without the key still recognises the `"N locations"` shape and
  `home based`, so the feature cannot be switched off by a config file that
  predates it. Consequence for anyone editing the list: a term only matters
  when striking it out leaves no letter behind in that segment, so adding
  `"Spain"` does not turn `Barcelona, Spain` into a placeholder.
- **A deferred state is not a recall win, and the eval report says so
  ([WP8d](REFACTOR-PLAN.md#wp8d--unresolvable-locations)).** `eval.py` flags `pending_location` jobs the way it already flags
  `pending_hybrid` ones. Layer 2 settles both and fails closed, and the harness
  makes no HTTP request, so the recall it reports over deferred jobs is a
  ceiling. On the 2026-08-19 gold set the entire 0.365 → 0.432 gain is
  provisional; quoting it as achieved recall is quoting it wrong.
- **`UNVERIFIED_KEY` replaces `hybrid_unverified` ([WP8d](REFACTOR-PLAN.md#wp8d--unresolvable-locations)).** Both fail-closed
  deferred states can be dropped by a network hiccup rather than a judgement,
  and neither may be persisted as `'rejected'`. One key on the job dict, not
  one per filter — a second flag is one `pipeline.py` forgets to check, and the
  cost of forgetting is a job permanently lost to a timeout.
- **An empty location field is a fourth Layer 0 outcome, not the third one
  wearing a different rule string ([WP8f](REFACTOR-PLAN.md#wp8f--empty-location-passthrough)).** [WP8d](REFACTOR-PLAN.md#wp8d--unresolvable-locations) gave `matches_rules` a state
  for "present, but names no place" (a placeholder like "2 Locations"),
  deferred to Layer 2 because the description might name a real city. An
  empty field is not that: there is no page text a Layer 2 fetch could read a
  location off, because none was ever captured. So [WP8f](REFACTOR-PLAN.md#wp8f--empty-location-passthrough) admits it outright at
  Layer 0, permanently, under its own `_LOCATION_EMPTY_ADMITTED_REASON` —
  deliberately *not* wired into `_HYBRID_PENDING_REASON`/
  `_UNRESOLVED_PENDING_REASON`'s machinery, so it costs no detail fetch and
  Layer 2 never goes looking for it. Consequence: `RULE_LOC_EMPTY` lost its
  only call site (`_location_drop_rule` returned it exclusively for an empty
  field, and `matches_rules` now intercepts every empty field before that
  function is ever reached) and was deleted, per [WP8a](REFACTOR-PLAN.md#wp8a--drop-log-record-every-exclusion)'s rule that a drop-log
  rule string going silent is a contract change to call out, not a private
  implementation detail.
  **Revised by SP4f (2026-10-02), on the owner's SP4b Q4:** the premise above
  ("no page text a Layer 2 fetch could read a location off") was false for every
  source with empty fields, because each one's detail page is read in full
  anyway (SP4b F5). An empty field is now deferred to Layer 5 under its own
  `_EMPTY_PENDING_REASON` and fails closed there, with drop rules of its own:
  `location: no location given, description names no listed place` and
  `..., could not read the description`. They are new rules, so the drop log
  keeps an empty field apart from a placeholder. `_LOCATION_EMPTY_ADMITTED_REASON`
  survives only for a rules.json with no `locations`, where there is nothing to
  settle against. The fetch-cost argument above still holds: a new job is
  fetched for its years whatever its location, so the deferral adds no request.
- **A wrong location and a missing one are the same bug wearing different
  clothes ([WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction)).** Found while reviewing [WP8f](REFACTOR-PLAN.md#wp8f--empty-location-passthrough), 2026-08-20. [WP8e](REFACTOR-PLAN.md#wp8e--extractor-location-gaps)'s population
  was "sources that captured no location", and [WP8f](REFACTOR-PLAN.md#wp8f--empty-location-passthrough) then admitted exactly that
  case. ISS is in the same population and neither package saw it, because its
  extractor does not return an empty string — it returns the literal word
  `"Title"`, a table header read as data, on all 33 of its rows in the gold
  set. An empty field now passes Layer 0; `"Title"` is judged as a city nobody
  has heard of and dropped under `RULE_LOC_UNLISTED_CITY`. Nine of those 33 are
  labelled `review`, so the leftover case costs as much as [WP8f](REFACTOR-PLAN.md#wp8f--empty-location-passthrough)'s whole gain.
  Consequence for the queue: [WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction) goes **before** [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords), and the `location`
  column refresh below stops being optional — see the next entry.
- **The gold set is a measuring instrument, and it needed recalibrating before
  [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords) (2026-08-24).** [WP8e](REFACTOR-PLAN.md#wp8e--extractor-location-gaps), [WP8f](REFACTOR-PLAN.md#wp8f--empty-location-passthrough) and [WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction) all changed what the extractors and
  Layer 0 produce, and `labels.csv` still held the old values, so the harness
  was scoring a filter that no longer existed. `scripts/refresh_label_locations.py`
  refreshed 63 locations; the owner re-judged the 13 rows that had been labelled
  `review` without one — eight of them turned out to be in Chennai, Gdansk, New
  York or London and were never wanted, while four BearingPoint roles turned out
  to be in Malmo and genuinely were. Four ISS rows could not be refreshed at all:
  the postings vanished before [WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction) fixed the extractor, so nothing can ever
  re-observe them, and they were corrected by hand from their surviving Gdansk
  siblings. Reconciling six jobs the edits had left labelled both ways took the
  set from 514 scored to 520. Net effect on the measurement, none of it earned by
  changing a filter: recall 0.554 -> 0.647. The lesson for any future extractor
  package: refresh and re-judge before quoting a number, because a stale gold set
  does not fail loudly — it just answers a question about last month's code.
- **`httpx` is declared because the test imports it, not because anthropic
  used to supply it (2026-08-21).** CI went red on every branch overnight, on a
  docs-only commit. `anthropic` 1.0.0 released and switched its HTTP client to
  `httpx2`; `requirements.txt` floats on `anthropic>=0.100.0`, so CI moved
  0.125.0 -> 1.0.0 and `tests/test_scoring.py`'s direct `import httpx` stopped
  resolving. Owner's decision: declare `httpx` rather than pin `anthropic<1.0.0`
  — every API surface `scoring.py` touches still exists in 1.0.0 and the suite
  passes against it, so pinning would freeze the SDK to hide a missing
  declaration. Two things worth remembering: a local `.venv` that predates a
  release will not reproduce this, so green locally is not green in CI; and
  `test_scoring` still builds its mock error from an `httpx.Response` while the
  SDK now speaks `httpx2` — it passes by duck-typing, and that mock is drifting
  from what the SDK would really raise. Worth folding into the [WP7](REFACTOR-PLAN.md#wp7--llm-scoring-stage) scoring code
  the next time anything touches it.
- **An extractor that fetches for itself cannot be fixture-captured ([WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction)).**
  The 2026-08-21 capture attempt failed with "extractor made no request".
  `capture_fixtures` hands the extractor a recording fetcher and keeps the first
  URL it asks for, so the contract is that an extractor uses the callable it is
  given. `successfactors_html` (and `niras`) break it: they build their own
  `fetch_rendered` and the recorder never fires. `workday` honours it, tests
  capability via `is_rendering_fetcher` rather than identity, and is the only
  dynamic extractor with fixtures (`busuu`, `path`) — which is the evidence, not
  a coincidence. Consequence: ISS's location bug was never catchable by a golden
  test, because ISS was never capturable. Unblocking that is [WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction) step 0, and
  the general lesson is that `strategy: dynamic` belongs to the caller, not to
  the extractor.
- **The `"Title"` was an accessibility label, not a table header ([WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction),
  2026-08-21).** The package was written guessing a header row, and the fixture
  disproved it. SuccessFactors ships two row layouts: the classic table (DSV and
  every static instance here) and the modern tile (ISS), and the tile layout
  introduces each field with a `span.sr-only` naming it. The title's label sits
  inside the title's own container, which is where `find_parent([… , "div"])`
  stopped — so the location was not merely mis-picked, it was never in the
  container being searched. That is why the minimal repair does not exist:
  strip the label and the location is empty; widen the container as well and it
  is `"Property Services"`, because the tile layout puts job category first. A
  positional "first text that is not the title" heuristic cannot read a
  label-per-field layout at all. Consequence for the next extractor bug of this
  shape: check what the container actually *contains* before assuming the
  heuristic picked the wrong item out of it, and prefer whatever the markup
  labels over whatever comes first — `workday.py` had already learnt this for
  its own two layouts.
- **A screen-reader label is never data, for any source ([WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction)).** The `sr-only`
  strip went into the shared fallback rather than the ISS branch, on the
  principle that a field label is not a location for DSV either — it merely does
  not appear in DSV's markup today. Cost of doing it generally: nothing
  measurable (DSV's job rows contain zero `sr-only` elements). Cost of doing it
  as an ISS special case: the next SuccessFactors site to ship the tile layout
  repeats all 33 lost rows before anyone notices.
- **Fixing a location bug does not license fixing the department beside it
  ([WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction)).** DSV's `department` holds a posting date; `span.jobFacility` is right
  there and would correct it. It was left alone, because `department` is part of
  `filtering._haystack` and [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords) is about to measure what each keyword costs
  against exactly that text. Correcting the field now would shift [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords)'s baseline
  underneath it for something this package was not sent to fix. The general form:
  when a field feeds the harness, improving it is a measurement change, and it
  belongs to the package doing the measuring.
- **Reasoning identifies the layout; only a fixture shows the data ([WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction),
  2026-08-21).** Four SuccessFactors sources, four fixtures captured in this
  package, and the score is stark: the layout was predicted correctly every
  time, and the *data* was wrong in three of four. ISS returned a label instead
  of a location; NIRAS returned the whole card instead of a title; Coloplast
  dropped 6 of 25 postings silently and blanked every department. Only
  novo_nordisk — the one predicted clean — was clean. Two of those bugs were
  invisible until the fetcher bypass was fixed, and the third was invisible
  until someone looked at the markup rather than at the gold set. The gold set
  can prove a source is *healthy enough to produce plausible strings*; it cannot
  show what the page held that never reached it. Consequence: treat "this source
  has no fixture" as an open question about correctness, not as a low-priority
  chore — and never let a paragraph of reasoning stand in for a capture when a
  capture is one command away.
- **Before honouring a fetcher, check what the caller actually passes ([WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction),
  2026-08-21).** Converting an extractor from "always render for myself" to
  "use what I am given" is only inert if the caller hands it a rendering
  fetcher. `successfactors_html` and `niras` both looked like the same two-line
  change; only `niras` carried the risk, because its comment said "Always use
  Playwright" and its docstring said the static HTML is just a filter shell. Had
  `sources.yaml` listed it `static`, the tidy-up would have turned a working
  source into zero jobs reported as "no vacancies" — priority 2's exact failure,
  on a source with no fixture to catch it. It is `dynamic`, so the change was
  safe, but the check is the point: the `strategy` entry is the precondition,
  not a detail. Both directions are now covered by construction — a plain
  fetcher is used as given rather than silently upgraded.
- **The labels refresh is a prerequisite for [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords), not housekeeping ([WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction)).**
  The rule three entries up still holds: `eval.py` replays `labels.csv`'s
  stored `location`, so a fixed extractor scores as no improvement until the
  column is refreshed from the store. [WP8e](REFACTOR-PLAN.md#wp8e--extractor-location-gaps) and [WP8f](REFACTOR-PLAN.md#wp8f--empty-location-passthrough) could both live with that,
  because neither needed the harness to see the fixed values. [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords) cannot: it
  prunes `title_exclude_keywords.csv` by measuring which keywords cost wanted
  jobs, and a wanted job still blocked at Layer 0 by a stale `"Title"` never
  reaches the keyword layer to be counted. Pruning on that evidence would keep
  a keyword whose real cost is higher than measured. So the order is [WP8g](REFACTOR-PLAN.md#wp8g--iss-location-extraction), then
  a real run, then the refresh, then [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords)'s baseline.
- **[WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords)'s original premise died with [WP7](REFACTOR-PLAN.md#wp7--llm-scoring-stage), and its prompt was rewritten
  (2026-08-20).** As first written, [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords) opened "with LLM scoring in place" and
  justified every deletion with "subsumed by the scorer". The scorer is off —
  `scoring_enabled` is `false`, and the [WP7](REFACTOR-PLAN.md#wp7--llm-scoring-stage) entry above says it stays off until
  the owner opens API billing — so deleting a layer today hands its job to
  nothing, not to the scorer. Consequences, all now in the rewritten prompt:
  `title_exclude_keywords.csv` is **not** deleted, because nothing replaces it;
  it is pruned against the harness instead. The two language layers are still
  deleted, but on the smaller and honest grounds that they cost complexity and
  buy almost nothing. Two of the prompt's three performance fixes were already
  done or overstated. If API billing is ever opened, revisit the keyword CSV:
  that is the moment the original argument becomes true.
- **Every per-rule cost the eval harness prints is an *attribution*, not a
  marginal cost ([WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords), 2026-08-27).** A rule is credited with a drop when it is
  the first configured term to match; removing it changes a verdict only if
  nothing further down the ladder also catches that job. On the [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords) baseline
  only 38 of 112 keywords changed any verdict when removed, and `SEA`, `AI` and
  `architect` — all named as costly — changed none. `Security`/`architect` and
  `architect`/seniority `Architect` mask each other exactly, so removing either
  half alone measures zero and removing both measures the real cost. **Never
  prune from the printed table.** Remove the rule, re-run, diff. This is also
  why [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords)'s step 3 could not be answered until step 2 had landed.
- **`Architect` was a genuine false positive; `Lead` was not ([WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords),
  2026-08-27).** The original prompt named both. The gold set supports only
  `Architect`: 4 of its 16 architect titles are labelled review, and "ASIC SoC
  **Security** Architect" is review while "ASIC SoC **System** Architect" is
  discard — a topic distinction the seniority layer was making by accident. It
  is narrowed to `Solution Architect` + `System Architect`, moved into
  `title_exclude_keywords.csv` where job families belong. For `Lead` the
  claimed example ("Lead Generation Analyst") **does not occur in the gold set
  at all**; 20 of 21 `\bLead\b` titles are discard and removing it returns 13
  unwanted jobs for zero wanted. Left alone. Do not re-propose it without new
  labelled evidence.
- **Do not reorder the filter ladder for speed. Measured and rejected
  (2026-08-27).** The idea is plausible and will be proposed again, so here are
  the numbers. The whole text ladder costs **79 ms for 8,000 postings**; real
  runs (10, 11, 12) take **211-238 seconds**. Filtering is ~0.035% of a run —
  everything else is HTTP. The intuitive reorder, cheap regex before expensive
  location parsing, is **slower**: 83.8 ms against 79.2 ms, because Layer 0
  discards 2,057 of the 8,000 up front and the title scan then only sees 5,943.
  More important than the timing: **order cannot change the outcome.** These
  layers are conjunctive predicates, so the kept set is an intersection and is
  order-independent — verified, identical survivors either way. What reordering
  *does* change is **attribution**, the one thing [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords) spent a package learning
  to read correctly. It would move the per-layer table and the drop log without
  changing a single verdict, and make future rows non-comparable with the
  ~49,000 already stored. Two orderings that matter are already right: Layer 2
  (detail) is last because it is the only one costing an HTTP request, and
  Layer 1d runs before it so already-rejected jobs never trigger a fetch
  (pinned by `test_logging_costs_no_extra_http_request`). Note also that 1a and
  1 are deliberately fused into one title scan in `apply_combined_title_filter`;
  separating them to reorder would give that up. **The real performance
  conversation is [WP9](REFACTOR-PLAN.md#wp9--playwright-reuse-and-http-caching)** — browser reuse and HTTP caching attack the four
  minutes, not the 79 milliseconds.
- **`rules.json` stayed untouched, so [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords) landed in two stages — both now done
  (2026-08-27).** The seniority list lives in the gitignored `rules.json`, which
  CLAUDE.md puts on the never-touch list. [WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords) therefore committed the keyword CSV
  and `rules.example.json` only, and left the owner one hand edit: drop
  `"Architect"` from `seniority_exclude_titles`. **The owner made that edit the
  same day, and it is verified: `seniority_exclude_titles` now holds 23 terms and
  no `Architect`, and `python -m job_scraper.eval` scores recall 0.868 against the
  520-row gold set.** So the live configuration is the 0.868 one, not the 0.824
  one. A later session measuring 0.824 is looking at a `rules.json` where the edit
  was lost or reverted — check the list before re-proposing the change.

  Worth keeping as a method note, since it cost a wrong answer in the [WP8h](REFACTOR-PLAN.md#wp8h--renumber-the-ladder)
  session: the plan said "one hand edit outstanding" and stayed saying it after
  the edit was made, so a later session repeated it as still pending. **A plan
  entry describing something the owner must do by hand is stale the moment they
  do it, and nothing updates it automatically.** Read the file — `rules.json` is
  never-touch for *writes*, and always readable for a check like this.

- **Playwright's sync API cannot share a browser between threads, at all**
  ([WP9](REFACTOR-PLAN.md#wp9--playwright-reuse-and-http-caching), verified rather than inferred). Every object is bound to the greenlet of
  the thread that made it, so touching a `Browser` from another thread raises
  "Cannot switch to a different thread" immediately. A context per worker thread
  therefore means a *browser* per worker thread. That is why rendered fetches
  left the Layer 5 detail pool for `http.RenderPool`'s own four threads, each
  owning one browser for the whole run: it is the only shape that bounds the
  browser count without serialising rendering. `chromium.launch_server()` — the
  one way to get a single Chromium behind several connections — does not exist
  on the sync API. Do not re-derive this by trying the shared-browser version.

- **The response cache ignores `no-store` deliberately** ([WP9](REFACTOR-PLAN.md#wp9--playwright-reuse-and-http-caching)). Six of fourteen
  sampled listing pages send `no-cache, no-store`; honouring it would re-download
  them every run, i.e. *more* load on other people's servers, which is backwards
  for priority 3. `cache_control=False` plus a 30-minute TTL, and conditional
  requests still go out with a stored ETag or Last-Modified. If a future session
  wonders why the polite-looking flag is off, this is why — it is the less polite
  setting here, not the more.

- **A cached listing cannot cost a stored job.** It returns the previous page,
  so stored jobs stay sighted and accrue no delisting misses. The worst case is
  a new posting found up to one TTL late. This is what makes caching compatible
  with priority 1, and it is the argument to re-check if anyone lengthens the
  TTL or starts caching rendered pages.

- **The 30-minute cache TTL is a considered number, not a default** ([WP9](REFACTOR-PLAN.md#wp9--playwright-reuse-and-http-caching), put to
  the owner and confirmed). Inside the window a run can serve a listing entirely
  from disk, so `source_health` records a successful scrape of a site that might
  be down — a bounded, milder cousin of the `stale_if_error` property below, and
  the one place the cache reports health it did not verify. Kept, on a timing
  argument: the only runs that hit the cache are ones fired within half an hour
  of the last, which is the rule-tweaking loop where the owner is at the keyboard
  and knows what just happened. A scheduled run finds the TTL long expired and
  revalidates against the site, so the unattended case — the one where a false
  health record would actually mislead — never reads from the cache at all.
  `--no-cache` covers the exception (re-running to see whether a site recovered).
  If anyone lengthens the TTL, that argument is what they are spending.

- **`stale_if_error` is off, and stays off** ([WP9](REFACTOR-PLAN.md#wp9--playwright-reuse-and-http-caching), the owner's call). Serving the
  previous copy when a site errors keeps a run going, but it reports a successful
  scrape of an old page into `source_health` — priority 2 wants the broken site
  to fail, and a WARNING is not a failure. The flaky-500s case it was proposed
  for belongs to `fetch_text`'s 5xx retry, which is still there and is pinned by
  the same test. It will look like free resilience to a future session; it is
  not, and this is the entry saying so.

- **An unreadable robots.txt allows the crawl** ([WP10](REFACTOR-PLAN.md#wp10--politeness-and-observability)). RFC 9309 says a 5xx
  should be read as a site-wide "do not crawl", and for a search engine that is
  right. Here it is not: impactpool.org intermittently 500s, and a transient
  error that skips a source silently produces exactly the "no vacancies" shape
  priority 2 forbids. So an unreachable or erroring robots.txt is logged as a
  WARNING and the source is scraped; a *readable* one that says no is obeyed,
  because that is the case actually carrying the site owner's intent. Do not
  "harden" this into a fail-closed check without re-reading that argument.

- **The contact details live in `rules.json`, not in `http.py`** ([WP10](REFACTOR-PLAN.md#wp10--politeness-and-observability), put to
  the owner and chosen by them). The repo is public, so a real address in
  tracked code publishes it; `rules.json` is gitignored. `build_user_agent`
  assembles the header from `contact_url` / `contact_email`, and the fallback
  says `no contact configured` rather than naming a domain nobody owns — an
  invented contact is worse than an absent one, since following it teaches an
  administrator nothing. Every run without them logs a WARNING.

- **A cache hit refunds its turn at the host** ([WP10](REFACTOR-PLAN.md#wp10--politeness-and-observability)). The throttle books the
  next slot before the request; a response `requests-cache` answered from disk
  put no load on the site, so it hands the booking back and the next real
  request does not queue behind it. Without the refund a warm-cache run would
  pay the full per-host delay for pages nobody was asked for — politeness
  theatre that costs the owner time and buys the site nothing.

- **`_DETAIL_WORKERS = 10` was never the politeness cap, and still is not**
  ([WP10](REFACTOR-PLAN.md#wp10--politeness-and-observability)). It bounds this tool's threads; the per-host semaphore
  (`DEFAULT_PER_HOST_REQUESTS = 2`, `DEFAULT_HOST_DELAY = 1.0` in `http.py`)
  bounds what any one site sees. Ten workers now means up to ten *different*
  employers in parallel. Lowering `_DETAIL_WORKERS` to be kinder to a site is
  the wrong lever and makes every other source slower.

- **Politeness is run-scoped, like the [WP9](REFACTOR-PLAN.md#wp9--playwright-reuse-and-http-caching) resources** ([WP10](REFACTOR-PLAN.md#wp10--politeness-and-observability)). `polite_fetching`
  installs the User-Agent, the throttle and the robots policy for the length of
  `run_pipeline` only. Outside it — tests, a one-off `fetch_text` — nothing
  applies, so no test pays a second per request and none of them reaches for
  robots.txt over the network. The pipeline is the only thing in this project
  that fetches at volume, which is what makes that scope the right one.
  **Amended in SP4 (2026-09-24): the fixture capture script is the one
  exception.** Every capture so far, SP3b's and SP3c's included, went out as
  `DEFAULT_USER_AGENT` ("no contact configured"), consulted no robots.txt and
  paid no per-host spacing — fine for a one-off fetch, not for a tool whose
  whole job is live requests to other people's sites, several a session.
  `scripts/capture_fixtures.py main()` now opens one `polite_fetching` block
  around its whole batch, built exactly as `run_pipeline` builds its own:
  `http.user_agent_from_rules(load_rules())` and `pipeline._robots_overrides
  (load_sources())`, reused rather than copied. A robots.txt refusal surfaces
  as `RobotsDisallowed` from inside the extractor and is reported as a failed
  capture by `capture_one`'s existing catch-all, same as any other exception —
  nothing new was needed there. `capture_one` itself stays as it was: its
  module-level `fetch_text` / `fetch_rendered` names are what the rest of this
  project's tests monkeypatch, and wrapping only the outer batch keeps that
  seam intact.

- **An empty page only ends a walk when something says how long the walk is**
  ([WP11](REFACTOR-PLAN.md#wp11--j-pal-pagination-and-silent-short-walks)). `extractors/pagination.py` holds the policy: an extractor that can
  read a total must raise `ShortWalkError` on an empty page before that point,
  because "the listing ended" and "this page did not parse" look identical
  otherwise and the second is silent data loss. The module deliberately holds
  no shared loop: every listing announces its length differently, and only the
  extractor knows how. **Every paginated source here publishes something** — a
  pager, `totalFound`, `totalJobs`, "1-6 of 74 results", "Vacant positions: 2",
  "Results 1 to 10 of 2010", or a next-page link — so all six are guarded. The
  first pass through [WP11](REFACTOR-PLAN.md#wp11--j-pal-pagination-and-silent-short-walks) concluded four of them had nothing to read; that was
  a failure to look, not a fact about the sites. Where the count and a
  deduplicated walk legitimately disagree (Impactpool, an aggregator with
  postings promoted onto every page) the guard is the next-page link instead.

- **A paginated fixture must hold every page of its walk** ([WP11](REFACTOR-PLAN.md#wp11--j-pal-pagination-and-silent-short-walks)). Replaying one
  saved page and an empty body afterwards fakes the end of the listing, which is
  how J-PAL's golden test passed on 9 of 37 postings. `capture_fixtures.py
  --pages all` records the whole walk and `recorded_pages_fetch` replays it in
  order. J-PAL is the only source captured this way today; re-capture it with
  the flag.

- **The `SEA` keyword stays. Measured, and it changes nothing** ([CU3](REFACTOR-PLAN.md#cu3--final-cleanup-session-3-of-3), from the
  audit's independent check). The eval report credits `SEA` with costing two
  wanted jobs, which reads as an obvious prune and has now attracted two
  separate readers. It is wrong both times, for the reason two entries up:
  that table reports **attribution**, not marginal cost. The audit did the
  measurement properly — removed the keyword, re-ran, diffed — and **no posting
  changes verdict either way**, because something further down the ladder
  catches both. Keeping it costs nothing and removing it buys nothing, so it
  stays where it is rather than being churned. **Do not re-propose removing
  `SEA` without a marginal measurement** — remove it, re-run
  `python -m job_scraper.eval`, diff, and quote the diff. A row in the printed
  table is not that measurement, and a paragraph of reasoning is not either.

- **The retired shell script, its companion tool and the old blocklist file all
  stay** ([CU3](REFACTOR-PLAN.md#cu3--final-cleanup-session-3-of-3), the owner's standing instruction). Three things look like dead
  weight to every fresh reader, and all three are staying until the owner says
  otherwise. Do not propose deleting them again:

  - `scripts/scrape_and_blocklist.sh` — the pre-[WP5b](REFACTOR-PLAN.md#wp5b--replace-the-blocklist-everything-routine) flow, clearly marked
    retired, prints its own warning, destroys nothing.
  - `job_scraper/tools/blocklist_all.py` — its companion, now a slower alias
    for `review --seen-all`.
  - `data/curated/blocklist.csv` — all 265 rows are in the store, so nothing
    needs the file to run. It is kept as the only surviving record of what had
    been reviewed before the migration, and it has already earned that once:
    the [WP8b](REFACTOR-PLAN.md#wp8b--readme-reconciliation) recovery used it as independent corroboration of which postings
    were unreviewed.

  Retiring any of these is a decision for the owner, not a maintenance finding.
  The audit reached the same conclusion independently (§7E) and left them.

- **Two sources are the same source when they are the same *board*, not the
  same host** (SP1). Half the supported ATS platforms are multi-tenant:
  `sources.yaml` today has six employers on `job-boards.greenhouse.io`, three
  on `jobs.ashbyhq.com` and two on `apply.workable.com`. A host match would
  report a brand-new Greenhouse employer as already present — and, in SP3 and
  SP7, as already tombstoned, which is the expensive direction to be wrong in.
  `urlutil.board_identity` is the normalised host (lowercased, `www.` and
  scheme removed via `normalize_http_url`) plus, on a known shared host, the
  first path segment that is not a locale. Single-tenant hosts are their own
  identity, so `careers.oatly.com/en-GB/jobs` and `careers.oatly.com/jobs/123`
  match. **Workday is treated as shared** even though each tenant has its own
  subdomain: a tenant can host another brand's board (`sources.yaml` reaches
  Busuu through Chegg's), so the path segment stays part of the identity. That
  errs towards "a different board", which is the safe error here. Adding a
  platform that puts every customer on one hostname means adding its host to
  `_SHARED_BOARD_HOSTS`; platforms that give each employer a subdomain
  (Teamtailor, Breezy, Personio, Recruitee) need no entry.

- **`data/curated/` is a git repository of its own** (owner's decision,
  2026-09-11, SP0 option 2; wired into the writer by SP1). `git init` inside
  that directory gives the curated files a real undo, and the outer repository
  cannot see it because `data/curated/*` is ignored deny-by-default — nothing
  there can reach the public remote. `tools/sources.py` commits each write to
  it automatically, staging **only** the YAML file it wrote, never the `.bak`
  copies. The commit is best-effort and reported: the file is already written
  by the time git runs, so a git failure warns rather than raises. Two things
  this does *not* replace: the timestamped `.bak` (it also covers an
  uncommitted hand-edit sitting in the working tree), and the mirror outside
  the working tree (`git clone --mirror data/curated ~/Documents/job_scraper_curated.git`),
  which is the only copy that survives the directory being deleted — plain
  `git clean -xfd` refuses to delete a directory holding a `.git`, but `-xff`
  overrides that.

- **A migration writes null, never a guess** (SP1). The old
  `excluded_sources.csv` had no `excluded_on` and the old
  `candidate_sources.xlsx` had no `last_checked`, `category`, `ats` or
  `source_of_record`. `scripts/migrate_curated_to_yaml.py` leaves every one of
  them null rather than stamping the migration date. `last_checked` exists
  precisely so nobody re-checks a source blind; a date invented during a
  migration says "checked" about work nobody did. The old `notes` column maps
  to `blocker` because it is the nearest field — in the owner's file it is
  empty in all twenty rows, so nothing was coerced in practice.

- **`sources check` exits 1 when it finds nothing** (SP1), the way `grep`
  does, so `sources check <url> || echo new` works in a shell. The refusals
  are exit 1 too, but they print to stderr and change no file, so a caller
  that cares can tell them apart by stream.

- **An E402 `noqa` goes only where ruff asks for one** (SP1, owner-approved
  scope extension). [WP2](REFACTOR-PLAN.md#wp2--test-net-and-tooling)'s record says every
  `sys.path`-amending import carries `# noqa: E402`. It no longer matches the
  tree, and it was never needed everywhere: ruff exempts an import that
  follows a `sys.path` call directly. `scripts/capture_fixtures.py` never had
  one, SP1's migration script and its test had four that suppressed nothing
  (removed), and `tests/fixture_cases.py` genuinely needs its three, because
  the `_PROJECT_ROOT` assignment before its `sys.path.insert` ends the
  exemption. Verify with `ruff check --extend-select RUF100 .` rather than by
  reading the code — that is how this was settled, after a first attempt
  removed the needed three on the strength of an argument.

- **A two-file write must be finishable by re-running it** (SP1). `promote`
  writes the tombstone first and removes the candidate second, so a crash in
  between leaves the board on both lists rather than on neither. That order
  was right but was not enough: the retry refused (already tombstoned),
  `exclude` refused (still a candidate) and pointed back at `promote`, and the
  only way out was a hand-edit of a curated file. A retried `promote` now
  completes the move when the tombstone holds that board under the *same*
  organisation, and refuses as a conflict under a different one. The general
  rule for any later command that touches more than one curated file: after a
  crash at any point, running the same command again must succeed or say
  exactly what conflicts. Choosing the safest write order is not enough.

- **A list in its old format is a refusal, not an empty list** (SP1, found in
  review). "Missing file reads as empty" is right for a fresh clone and wrong
  the moment the data exists in another shape: before migration, the real
  tombstone was a CSV the tool never looked at, so `check` cleared a banned
  employer and `candidate add` re-proposed it. `curated.require_migrated`
  refuses while `excluded_sources.csv` or `candidate_sources.xlsx` exists
  without its YAML file. Every CLI command runs it, and so do the two
  `load_*` functions any later package reads through. The same shape applies
  to any future format change: while the old file exists and the new one does
  not, refuse and name the migration.

- **A migration decides about every target before writing any, and re-running
  it must finish it** (SP1, found in review). Refusing file two after writing
  file one stranded a run whose retry then refused file one. Targets identical
  to what the migration would write count as done; any other existing content
  stops the run with nothing written. This is the migration-script case of the
  `promote` rule above. "Refuse to overwrite" is only safe when checked for all
  targets up front and when an identical target counts as finished.

- **A gitignored file deleted after a session read it is often recoverable
  from the transcript archive** (SP2, 2026-09-15). `skipped_sources.csv` was
  untracked, deleted in error in [CU1](REFACTOR-PLAN.md#cu1--final-cleanup-session-1-of-3), and recorded as permanently lost. It was
  not: `~/.claude/projects/` keeps every tool result verbatim, and
  `scripts/recover_skipped_sources.py` rebuilt thirteen rows. Their block is
  byte-for-byte the size an archived `ls` reported for the file, so they are
  the whole file as it stood from 2026-05-27 until its deletion — not proof
  that nothing was removed before then, when the archive barely begins. Check the archive before writing anything off.
  Three things the sweep has to get right, each of which a first attempt
  would miss: every project directory, because worktree sessions are archived
  apart from the main one; subagent transcripts one level down; and **tool
  results only**, because plans and prompts quote the header without holding
  a single row.
- **A transcript's date is when a row was read, not when the site was checked**
  (SP2). The prompt said to date recovered candidates by their session. The
  archive showed that session only read and pruned the file; its rows were
  last written on or before the file's modification time, two months
  earlier, and the dates of individual checks were never recorded. So the
  recovered candidates carry `last_checked: null` and the bound in
  `source_of_record`, via a new `candidate add --undated` — the default of
  today would have claimed a check nobody did, which is the "a migration
  writes null, never a guess" entry above applied to a recovery. Before
  dating anything from an archive, look at what the session actually did to
  the file.
- **`candidate record-check` is the one command that edits an existing entry,
  and it may only fill** (SP2, owner-approved exception). SP1's migration
  could carry no blocker, date, category or ATS for the candidates it moved,
  and `candidate add` refuses a listed candidate, so without it a migrated row
  could never say why it is not a source — the "checked blind" state the
  schema exists to prevent. The exception is kept as narrow as that need:
  a field is written only while empty, one already-set field refuses the whole
  command with the file unchanged, and `source_of_record` is appended to with
  `; `, never replaced, so the migration's provenance survives. There is still
  no general edit, delete or overwrite. The consequence to keep in mind:
  **a value written by `record-check` cannot be corrected by it**, which is
  why a half-remembered blocker should be left empty rather than recorded —
  empty can still be filled after a real check, and a wrong value cannot.
- **Candidates get a lifecycle, not a general edit** (owner's decision,
  2026-09-15; built in SP2b, see the next entry). SP2
  left two dead ends: `record-check` cannot record a re-check once a finding
  exists, and nothing removes a candidate that has become a source except
  `promote`, which tombstones it. Rejected alternatives: leaving SP5 to report
  these in chat (the blockers go stale, which is the "checked blind" problem
  again), and loosening `record-check` to replace dates (fixes half of one gap
  and blurs the one command that is guaranteed never to replace a value).
  Chosen: two more commands, each as narrow as its case — `recheck` replaces a
  finding but writes the old one into `source_of_record` first, and
  `activate` removes a candidate only when its board is in `sources.yaml`.
  Whichever command is used, a finding that changes is never simply lost.
- **`recheck` and `activate` are the second exception, and each needs its own
  evidence** (SP2b, owner-approved 2026-09-15). `recheck` replaces blocker,
  `last_checked` and, when given, ats, because a finding that cannot be updated
  goes stale. It pays for that with history: before replacing anything it
  appends `rechecked <date>: was blocker=..., last_checked=...` (ats too when it
  changes, `null` for an empty old value) to `source_of_record`, so the file
  holds the old finding as well as the `.bak` and the commit. Its date is
  required, never defaulted, and may not be earlier than the recorded one, and
  an identical finding is refused rather than written as a no-op with a
  history line. It refuses a tombstoned board, which is a conflict for the
  owner, and an active one, which is `activate`'s case. `activate` removes an
  entry only when the candidate's **board** is in `sources.yaml`; a matching
  name or host is not proof, and a missing `sources.yaml` is a refusal rather
  than "not active" — for `recheck` too, since both decide something from
  whether a board is scraped (`curated.load_active_sources`, added after
  review). These are the only two commands that do not read a missing
  `sources.yaml` as empty, because there emptiness would be the evidence for a
  removal or for replacing a finding. `activate` prints
  the whole entry before writing, and has no `--force`. `activate` reads
  `sources.yaml` itself (`curated.activate` takes its path) rather than being
  handed a list, so no caller can pass an empty list and get a removal;
  `recheck` does the same. `check`, `exclude` and `candidate add` still read a
  missing file as empty, which is right for a fresh clone and decides nothing
  irreversible.
- **The candidates file's header no longer says "append-only"** (SP2b
  follow-up, owner's request). It had been untrue since SP1's `promote`. The
  tombstone's header still says it, because that file genuinely is only ever
  appended to. The header is part of what `curated.render_list` writes, so the
  new wording reaches `candidate_sources.yaml` on its next write through the
  tool, with no entry changing. One side effect: the migration script counts
  a YAML file as "already migrated" only if it is byte-identical to what it
  would write now, so re-running `scripts/migrate_curated_to_yaml.py` after
  this would report the candidates file as conflicting. The migration is
  finished and needs no re-run, so this is accepted rather than worked around.

- **`sources probe` fetches through one seam, and the live side of it is a
  scrape's own fetcher** (SP3, 2026-09-17). `probe.ProbeFetcher` is four calls
  — robots, page, text, rendered — and `probe.live_fetcher` fills them from
  `http.py` inside `polite_fetching` and `http_cache`, so a probe carries the
  owner's User-Agent, honours robots.txt, waits its turn per host and reads the
  cache like any run. It passes **no** `ignore_robots` overrides, even for a
  board already in `sources.yaml`: a probe asks "may we?", and the override is
  the owner's answer for one existing source, not a default. Two additions to
  `http.py`/`robots.py` exist only to make the report honest, and neither
  changes what a run does: `fetch_page` is `fetch_text` with the redirect chain
  kept (`fetch_text` is now `fetch_page(...).text`, one code path, not two),
  and `RobotsPolicy.explain` quotes the line and group behind an answer.
  `explain` never decides anything — `allowed` is `allows()`'s answer — and if
  its own walk of the file disagrees, it reports the rule as unidentified
  rather than quoting the wrong line. **It follows whichever `urllib.robotparser` the
  running Python has** (found when CI failed): Python 3.13.15 moved that
  module to RFC 9309 in a *patch* release — groups looked up through
  `_find_entry` with `*` among them, the longest matching line deciding —
  while 3.13.12 kept `*` aside as `default_entry` and let the first matching
  line decide. `explain` supports both shapes; the tests assert only what
  holds on either. The same change means **a scrape obeys robots.txt with
  whatever semantics the local Python has**, so the owner's Mac and CI can
  disagree on an edge case until they run the same patch release. The tests hand in a stub that serves
  saved pages by URL; the one reader that does not use the fetcher it is given
  (`workable`, which POSTs through `http.post_json`) is stubbed at its module.
- **The probe's verdict never blames the wrong module** (SP3). `reuse` needs a
  reader that read rows *and* no sign of a short read: a listing that states a
  total larger than the rows, or a pager with a typical page size of rows from
  a reader that does not check a total itself. A short read is
  `needs a new extractor` — the existing reader does not walk that listing —
  and prints no paste blocks, because pasting them would add a source that
  silently drops everything after page one (WP11's failure, by another route).
  A *recognised* platform whose reader raised or read nothing is
  `not feasible — rung 5`, not `needs a new extractor`: the fix for a broken
  generic reader is that reader (SP4), not a second module beside it.
  **Except a robots.txt refusal**, which is `not feasible — rung 2`, naming
  the URL the reader asked for and blaming no module (added in review). Many
  readers fetch from a host other than the board's — `boards-api.greenhouse.io`,
  `api.lever.co`, `api.smartrecruiters.com` — so the first the probe learns of
  that host's robots.txt is the `RobotsDisallowed` the fetcher raises inside
  the reader. The probe records that refusal rather than pre-checking guessed
  API hosts, which would drift from what the readers actually request.
  `RobotsDisallowed` carries the refused URL as a field (`.url`, set by
  `http._check_robots` for GET and POST alike), and the probe reads that
  field, never the message: a first version parsed the wording, which a
  harmless rewording would have broken without failing any test.
  `needs a new extractor` is kept for postings on no supported platform.
  Rungs 3-4 (private API, third-party index) are named and pointed at
  `probably_good`, never attempted. The command exits 0 only on `reuse`.
- **A board the page points at is checked against the lists too** (SP3). The
  tombstone check on the URL typed is not enough: a careers page on the
  employer's own domain can embed a tombstoned hosted board. Every board the
  fingerprint names is looked up by board identity before its reader runs, and
  a tombstoned one is reported and not read.
- **The probe's own fixtures are handwritten, and say so** (SP3). The rungs no
  capture covers — a client-rendered shell, a page embedding a hosted board, a
  bespoke listing, a robots.txt that says no — are small invented pages under
  `tests/fixtures/probe/` (Contoso, Fabrikam, Litware), with a README saying
  nothing there was fetched. Every other probe test reads a real capture from
  `tests/fixtures/`. CLAUDE.md's "never invent fixtures from live sites"
  forbids scraping during a session; it does not forbid writing a ten-line
  shell by hand, which is the only way to test "no postings anywhere" without
  a live site.

- **Workday is read through its own JSON endpoint, not the rendered page**
  (SP3b, owner's choice 2026-09-23). The rendered listing shows 20 postings
  and pages by JavaScript: its pager is `<button type="button">` with no
  `href`, and a live render of `/en-US/External?page=2` came back as page 1
  ("1 - 20 of 64 jobs", page 1 current) with `?page=2` appended to every job
  link — so a URL parameter is not a route, and trying it would also have
  changed every stored key. The page's own
  `POST /wday/cxs/<tenant>/<board>/jobs` (`{"limit": 20, "offset": N,
  "searchText": "", "appliedFacets": {}}`) returns `total` and, per posting,
  `title`, `externalPath` and `locationsText`; on 2026-09-23 all 20 postings
  on path's first page matched the rendered page exactly in title, location
  (both empty ones, and the "N Locations" placeholders, included) and detail
  URL. Chosen over clicking the pager because a `fetch(url) -> str` fetcher
  cannot click, and over the rendered page because the rendered page calls
  this same endpoint and adds Workday's markup on top as a second thing to
  break. It is an undocumented API — rung 3 of the CU2 ladder — accepted
  because it is the one the board's own front end depends on. It is also the
  lighter guest: four small POSTs for 64 postings, against a browser render
  that loads the whole app and makes the same POST itself.
- **robots.txt allows both Workday routes, and each tenant is checked at run
  time** (SP3b). `path.wd1.myworkdayjobs.com/robots.txt` on 2026-09-23 was
  `User-agent: *` / `Allow: /External/` / `Disallow: /refreshFacet/`, which
  covers neither `/en-US/External` nor `/wday/cxs/…`, so `RobotsPolicy.explain`
  found no deciding line and allowed both. Each tenant is its own host with its
  own file; the other five were not fetched in the investigation, and do not
  need to be — `http.post_json` checks robots.txt before every POST inside a
  run, and a refusal fails that source rather than emptying it.
- **A Workday detail URL is `https://<host>/<locale>/<board>` + `externalPath`,
  with the locale taken from the listing URL, or `en-US` when it has none**
  (SP3b). This is the dedupe-key rule, not a formatting choice:
  `dedupe_key_for_job` keys a stored job on its full `detail_url`, so a URL
  built one character differently makes every stored Workday job look new and
  delists the old rows two runs later. Four of the six sources (busuu, slack,
  airbus, axis_comms) have no locale in `sources.yaml`, yet the rendered page
  linked every posting under `/en-US/` — Chromium's default — and all 72 stored
  rows for the six sources have exactly the form `<host>/en-US/<board>/job/…`,
  with no query and no fragment (checked read-only against the store). Any
  change to this construction needs the same check first.
- **`strategy: dynamic` stays on the Workday sources although the listing no
  longer renders** (SP3b, owner's decision). `pipeline.py` also uses `strategy`
  to choose the fetcher for detail pages at Layers 2 and 5, and a Workday
  detail page is client-rendered. The reader now ignores the rendering for the
  listing; the setting is still doing its other job.
- **A fetcher carries `post_json`, and a reader that POSTs uses the one it is
  handed** (SP3b). The WP8g rule — an extractor uses the callable it is given,
  or the capture script records nothing — extended to POST the way `renders`
  extended it to rendering: `http.fetch_text` and `http.fetch_rendered` carry
  `http.post_json` as `.post_json`, the capture script's recording fetcher and
  `recorded_pages_fetch` carry a recording and a replaying one, and the probe's
  wrappers carry its fetcher's. `workday.py` **refuses** a fetcher without one
  rather than falling back to `http.post_json`: a fallback would let a test or
  a capture reach the network by a route it did not choose. A POSTed page is
  saved as the JSON it decoded to, in the same positional sequence as GETs.
  **`workable.py` moved onto the fetcher in SP4**, ahead of its own capture:
  it called `http.post_json` itself, which meant the capture script recorded
  nothing for it ("extractor made no request") and the probe's
  `test_workable_reads_through_post_json` stubbed `http.post_json` at the
  module instead of going through its own fetcher — the one seam SP3's
  `_rendering`/`_static` wrappers already carried
  (`fetch.post_json = fetcher.post_json`) but that reader never used. It now
  refuses a fetcher with no `post_json`, exactly as `workday.py` does, and the
  probe test was rewritten to post through `StubFetcher.post_json`
  (`posted={api: [...]}`, the same shape the Workday tests already use)
  rather than monkeypatching the module. One knock-on: the refusal test that
  used to say a POST reader is "outside the fetcher" — `workable.py`'s old
  direct call was the only such case in the codebase — no longer has a real
  example, so `TestReaderRefusedByRobots` covers the same claim (the probe
  reads a refusal's URL from the exception's own field, not from tracking the
  fetcher) generically: `RefusingFetcher` now refuses a POST as well as a GET.
- **The Workday endpoint's tenant is the host's with `-` read as `_`** (SP3b).
  busuu's POST to `/wday/cxs/osv-chegg/Busuu/jobs` answered 422. One
  diagnostic render (owner-approved) logged the page's own call:
  `/wday/cxs/osv_chegg/Busuu/jobs`, same body, 200 — and the page's config says
  `tenant: "osv_chegg"`. A hostname cannot carry an underscore. No other
  source's host has a hyphen. If a tenant ever breaks the rule, the endpoint
  answers 4xx and the source fails loudly; reading the tenant off the page
  instead would cost a request per run to guard a case not yet seen.
- **Workday's `total` is capped at 2000, and a board at the cap is refused,
  not walked** (SP3b, 2026-09-23). Airbus answered `total: 2000`; in the same
  response its single-valued facets summed to about 2,940 (full/part time
  2,937, worker type 2,947). For axis_comms (98) and irc (350) the same kind of
  facet summed to the total exactly, so below the cap the number is honest. At
  the cap it is a floor, and a walk reconciled against it would report a short
  read as whole — the failure this whole package exists to stop. So a first
  response stating 2000 or more raises after one request. Consequence: airbus
  fails every run until its listing is narrowed below the cap or read another
  way; its stored jobs are kept. It is named only in the run's WARNING log
  line: the run summary counts a source whose extractor raised as "skipped",
  together with config skips, and does not name it (seen in the SP3b dry run,
  2026-09-23). Before SP3b it silently returned 20 of ~2,940.
- **Every Workday source was being read at one page, and the store said so**
  (SP3b). `source_health` held exactly 20 rows for airbus (once 19),
  axis_comms, irc and path in all 27 runs to 2026-09-22; busuu (5-7) and slack
  (7-16) moved with their boards. A constant row count equal to a platform's
  page size is the signature of this bug, and a query worth running before
  trusting any reader that has no total to check.
- **A replaced rendered page is kept for the probe, under a name the capture
  does not own** (SP3b). A JSON capture removes its HTML sibling as stale, but
  the probe's tests need a real rendered Workday listing (its shell,
  fingerprint and stated total). path's lives on as `path.rendered.html`,
  which `capture_fixtures._page_of` does not read as that source's fixture.
  It is a month older than the JSON walk, which is why the probe's "whole"
  test reads 64 against a stated 61 (more, never short) rather than an exact
  match; the exact case is novo_nordisk's, from one capture. busuu's rendered
  page was kept too, then removed in review once no test read it (6 then,
  5 now, so it could not be paired with its walk).
- **A short read from a guarded reader is that reader's bug, not a missing
  walk** (SP3b review). The probe's verdict for a read shorter than the
  page's stated total said "the existing reader does not walk this listing,
  so it needs a walking reader" — true when it was written, because every
  reader it could fire for read one page. Marking Workday guarded made it
  false: a reader that walks and checks a total itself, yet reads short, got
  past its own check. That is `not feasible — rung 5`, a bug in that reader,
  matching the SP3 rule that a broken generic reader is fixed, not joined by
  a second module. `needs a new extractor` stays for an unguarded reader.
- **A Workday facet proves itself applied: the chosen value's own count equals
  `total`** (SP3c, 2026-09-24, from one render and one POST). Workday's facets
  are disjunctive. The applied parameter's own list keeps the whole board's
  counts, so that another value can be added to it, while every other facet
  narrows to the filtered set. In airbus's response filtered to the owner's
  chosen country, `total` was 16 (the count SP3b's unfiltered response gave
  that country the day before); `locationCountry`, nested under
  `locationMainGroup`, still listed all 37 countries summing to 2,898 with
  the chosen one at 16; and every other facet (posting date, job category,
  job family, company, job type, full/part time) summed to exactly 16, where
  the unfiltered board's did to about 2,940. So an applied filter shows up as
  "the applied id is in its parameter's list and its count is `total`". An
  ignored one cannot pass that check: the board's `total` would come back
  instead, and it is not the country's count. The check needs no extra request,
  because it reads the first page's response. With several ids under one
  parameter, a posting listed under two of them counts in both, so the sum can
  only bound `total` from above. The rendered listing agreed ("16 JOBS
  FOUND", "1 - 16 of 16 jobs") and put the query on all 16 job hrefs, as
  `?page=2` did in SP3b. That is why a detail URL is never taken from a
  rendered href. robots.txt on `ag.wd3.myworkdayjobs.com` was `User-agent: *`
  / `Allow: /Airbus/` / `Disallow: /Airbus_Specific/` / `Disallow:
  /refreshFacet/`. `RobotsPolicy.explain` found no deciding line for
  `/Airbus?locationCountry=…` or `/wday/cxs/ag/Airbus/jobs`, so it allowed
  both.
- **A Workday board is narrowed by its listing's own filter query, in its
  `url`** (SP3c, owner's decision 2026-09-23). The query is the one Workday's
  listing shows once a filter is ticked (`?locationCountry=<country-id>`). The
  reader translates it into the POST's `appliedFacets`: each key is a facet
  parameter, and a repeated key is a list of ids. It was chosen over a registry
  argument or a new `sources.yaml` key because it needs no pipeline or
  `registry.py` change (the pipeline hands an extractor only the URL), because
  it is config and not code, and because a person can open the URL and see the
  list the reader reads. A query with no faithful translation is refused
  before any request, naming what it could not read: a key with no `=`, an
  empty name or id. A key Workday does not know is not refused up front,
  because the applied check below fails it on the first response. The query
  never reaches `detail_url`, since the rendered listing appends it to every
  job href and stored jobs are keyed on that field. `listing_url` is the
  configured URL as given. The cap refusal stays: a narrowed board that still
  states 2000 fails, and that check runs before the applied check, because at
  the cap `total` is a floor and comparing a facet count with it would wrongly
  blame the filter. Reading all of airbus by splitting the walk per country was
  rejected: about 150 POSTs per run to one employer, almost all of them for
  postings the location filter drops.
- **An unproven facet fails the source; it is not a warning** (SP3c). A filter
  Workday ignored reads a different board from the one configured. For a board
  over the cap that shows up as the cap refusal. For one under it, the walk
  would pass `reconcile` cleanly while holding the wrong postings. So the
  source fails when the first response lists no facet under the query's
  parameter, has no counted value under the id, states no total, or gives the
  id a count other than `total`. With several ids under one parameter, their
  summed counts must reach `total`. One consequence to know about: a chosen
  country with no postings on the day is absent from its own facet list, so
  it fails the source as unproven rather than reading as an empty board. That
  is deliberate, because a mistyped id looks exactly the same, and reading it
  as empty would be the "no vacancies" failure priority 2 forbids.
- **The capped refusal is `workday.CappedTotalError`, and the probe reads its
  fields** (SP3c). It subclasses `ShortWalkError`, so a run treats it exactly as
  before. It carries `.total` and `.endpoint`, and the probe's verdict is built
  from them, never from the message (the `RobotsDisallowed.url` rule). The
  verdict says the board is past Workday's cap and must be narrowed with a
  facet query. It no longer calls this "a bug in workday.py", which was wrong,
  since the reader is right to refuse. A Workday URL probed with a query keeps
  it in the board read and in the `sources.yaml` block printed
  (`Platform.keeps_query`). This applies only to the URL typed: a board merely
  linked from a page is read without one. A filter the response does not show
  applied is handled the same way (SP3c review): `workday.FacetNotAppliedError`,
  still a `ValueError`, carrying `.endpoint` and `.facets`. The probe tells the
  owner to check the url's query, not that the reader is broken.
- **The owner's chosen country stays out of tracked prose, but not out of the
  fixture** (SP3c). Which country the owner wants to work in belongs with
  `rules.json` and `sources.yaml`. So no plan, decisions entry, docstring,
  commit message or translation test names it or its id; they say "the
  owner's chosen country" and `<country-id>`, and the translation tests use
  invented ids. The owner then chose (2026-09-24) to capture airbus's walk
  anyway, knowing it publishes the country: `tests/fixtures/airbus.json`'s
  postings name it, and `FIXTURE_CASES`' listing URL and the golden test carry
  the id. That was a considered trade for a real capture of a filtered walk,
  and it does not loosen the prose rule. Do not add the name to prose because
  the fixture already shows it.
- **Impactpool cards are read by role, not by position (2026-09-25).** That
  morning's run (run 30) stored the employer as the title of every Impactpool
  posting. The card title had moved from a `<div>` to an `<h3>`, and
  `_parse_page` counted `div.ip-typography` elements, so every field slid one
  place left. Nothing failed: the parser's only check was a non-empty title,
  and an employer name is never empty. 3,488 postings were then excluded on
  a grade read as a location. 101 got through, because they were the cards
  with no location (empty location passes, WP8f): 97 were stored as new rows,
  and 4 existing rows had their title overwritten. `_card_fields` now finds
  the title by `type="cardTitle"` and the organisation, location and grade by
  where they sit in the card's two `ip-layout` blocks. A card missing its
  title element, or of any other shape, raises `CardMarkupError` and fails the
  source. A title element that is present but empty is a blank posting (8 that
  day), and is skipped and logged, since failing the source over it would drop
  the other 3,539. The same change fixes an older bug: a card with no location
  had its grade read as the location. The repair did not go as first planned.
  A run upserts only the postings that pass its filters, not every posting it
  sees. So run 31, the first correct run, rewrote 76 of the 101 bad rows and
  left 25 with shifted fields. Those 25 were 3 postings the corrected titles
  now filter out, 8 blank-title postings now skipped, and 14 already
  `rejected`. `retrofilter` could not have helped. It re-judges a stored
  row by its stored title, which for these rows was still the employer's
  name. The owner rejected the unreviewed ones by hand. Lesson for next time:
  after a field-shifting bug, look for rows whose `last_run_id` stayed at the
  bad run. A correct run does not overwrite a posting its filters reject. The fixture
  was refreshed from run 30's page 1 in the HTTP cache, passed through
  `capture_fixtures.sanitise_html`, with the owner's approval, rather than by
  a new capture. The run's own response is the markup that broke it.
- **Blank-title postings are skipped by the pipeline, and named only if not
  already rejected (2026-09-30).** Run 32 logged six Impactpool postings with
  a blank title, over four INFO lines, one per listing page. All six were the
  run-30 leftovers the owner had already rejected. The poster has not fixed
  them, so they would be named on every run until then. The extractor cannot
  see the store, so it no longer decides. `_parse_page` returns a blank-title
  posting with an empty title. The pipeline's `_split_untitled` removes such
  rows straight after extraction, before `source_health`, the zero-row check
  and delisting keys see them. That keeps them out of every count, as before.
  `_log_untitled` then runs once the store is open. It names the postings not
  stored as `rejected`, in one line per source, and counts the rest at DEBUG.
  The other extractors still drop blank titles themselves. The split in the
  pipeline is a no-op for them, not a new filter layer: nothing is recorded
  in `run_exclusions`, and nothing a title-bearing posting meets changes.
- **A filter can fail in two ways, and they need different fixes (SP4b,
  2026-10-01).** A filter is *starved* when its input cannot support the
  decision: the extractor or the fetch hands it empty, truncated or mis-mapped
  text, a JS shell for a description or a grade for a location. It is *wrong*
  when the input is fine and the rule mis-decides: a missed phrasing, a
  keyword that over-matches. A starved filter cannot be repaired in its own
  rule, because no regex reads a requirement out of a loading spinner. Its fix
  belongs in the reader or the fetch, and until then the layer must say it did
  not run. So measure the input first, per source, before touching a rule.
  SP4b's coverage matrix (field by field, share empty, short or constant, from
  the store) is the instrument, and the impactpool shift of 2026-09-25 is the
  same failure seen at Layer 0.
- **Which sources were starved of what, as of 2026-10-01 (SP4b).** Layer 5
  read no posting text for **jobsinlund, undp, kognity, monday_com and
  simprints**: the longest stored description in each is under 110
  characters. strava and nutrition_international share the Ashby and Workable
  readers, and are just as blind, but Layer 0 drops all they list. Layer 0
  admits unread the empty location fields of **impactpool, path, irc, oatly,
  jpal and gfi_europe** (WP8f). No source's location field is mis-mapped since
  2026-09-25. No layer reads `company`, and with `include_keywords` and
  `exclude_keywords` empty in `rules.json`, Layer 0 is a location filter only.
  Re-measure rather than trust this list after SP4c or SP4d.
- **A 200 response is not a reading (SP4b).** Layer 5 has "fetch failed" and
  "read", and a shell is "read". For years and PhD that keeps the job as "no
  requirement". For the two fail-closed deferred states it is worse: the shell
  is read as checked and found lacking, never as unverified, so the job is
  stored `rejected` for good. 24 rows were lost that way (undp 16,
  simprints 4, kognity 4). The stored texts separate cleanly: every unreadable
  one was 159 characters or fewer, every readable one 2,060 or more. Length is
  not the whole test, though. tetrapak's old URL shape returned one 3,612-character
  cookie-and-chrome page for four different postings, and the
  same-text-on-different-postings signature is what caught it.
- **Look in what was already fetched before rendering anything (SP4b).**
  jobsinlund's listing API returns the full description of every posting, and
  the extractor discards it. Its detail page is a Vue shell whose posting text
  sits only in `<meta>` attributes. `_strip_html` uses BeautifulSoup's
  `get_text`, which reads neither attributes nor script contents (checked on
  the installed bs4 4.15). So "this detail page is client-rendered" can mean the text is in
  the HTML and not read, or not in the HTML at all. Capture one and look
  before choosing between a reader-supplied description, the platform's JSON
  and `strategy: dynamic`.
- **The years phrasing and lowest-number-wins must be fixed together (SP4b,
  measured).** Broadening the patterns to read "N years of relevant
  experience" and its kin moves 34 stored rows from "no requirement" to
  excluded. On its own, though, it also flipped 20 rows from excluded to kept.
  It started reading UN-system equivalence clauses ("a first-level degree with
  an additional 2 years ... in lieu of") as the requirement, and `min()` then
  let them win. Today's patterns already misread that clause whenever nothing
  sits between "years of" and "experience". Separately, 12 rows were rejected
  on a number that was no requirement at all: an employer's own history
  phrased as "more than 40 years of experience", and a minimum age of 18. Any
  change to `_extract_min_years` is a redesign measured against the stored
  descriptions, not a pattern appended, and its tiered-route behaviour is the
  owner's call (SP4b Q1).
- **The replay's recall is a ceiling twice over (SP4b).** `eval.py` cannot see
  Layer 5, and it reports deferred-location jobs as kept (WP8d's ceiling). In
  the store, Layer 5 removed 18 of the 59 wanted jobs the replay keeps: 11 on
  years it read correctly (a threshold question, SP4b Q2), 6 through the
  deferred location state (5 read in full, 1 a shell), and 1 on a correctly
  read non-hybrid. To judge Layer 5, join the gold set to the store's
  `experience_level`. The replay alone will not show it.
- **The re-filter pass never re-runs Layer 5, and the retrofilter tool logs
  nothing (SP4b).** `refilter_stored_jobs` re-judges Layers 0–1 from stored
  fields, without `raw_snippet` or `department`. Under today's config that
  changed no verdict across 762 fixture postings, because only the
  remote-keyword check reads those fields. It never re-applies Layer 5,
  although the description is stored, so a fixed years rule reaches no stored
  row by itself. And `tools/retrofilter.py` discards the drop rows the pass
  returns, which makes its rejections the one exclusion missing from
  `run_exclusions`.
- **The owner's answers to SP4b's eight questions, 2026-10-01.** These are
  policy. Each prompt in `docs/SOURCES-PLAN.md` carries the answer it needs.
  - **Tiered routes: the lowest route decides** (Q1). A posting offering "an
    advanced degree and 2 years, or a first degree and 4" counts as 2 years,
    because the owner qualifies through that route. This does not bless
    `min()` in general: across *unrelated* figures (a narrow secondary skill,
    an additive "in lieu of" clause, an age, the employer's history) the
    lowest number is still wrong. SP4e has to tell the two apart.
    `test_tiered_routes_take_the_lowest_today` pins the answer.
  - **The years threshold stays at "more than 2 is excluded"** (Q2). The 11
    jobs labelled `review` that Layer 5 rejected on correctly read years stay
    rejected. They are not evidence against the years rule, so do not
    re-propose the threshold on their strength.
  - **A role that is not in one place counts as remote** (Q3). That covers
    home-based and worldwide roles (a), and home-based roles across a region
    that includes where the owner lives (b). A field that offers such a
    home-based option beside an office city is admitted through the
    home-based option (c). This revises WP8d's deferral for those shapes.
    "N Locations" placeholders and bare countries still defer. Which regions
    include the owner is private, like the chosen country (SP3c). It goes in
    `rules.json`, never in tracked prose.
  - **An empty location is no longer admitted unread** (Q4). It defers to the
    description and fails closed, as a placeholder does. This revises WP8f,
    whose premise (no page to read a place off) SP4b found false for sources
    whose detail pages are read anyway. It collides with Q6 on a job whose
    page is also unreadable: such a job would be dropped every run and never
    seen. SP4f must put that case to the owner, not settle it.
  - **Revive the rows lost to unread pages** (Q5). That is the 24 rejected
    against a JS shell, plus the 5 further `review`-labelled rows the
    deferred location state rejected, 29 in all. SP4c does it after its
    `unreadable` state exists, so they come back marked and re-checked rather
    than looking checked. It is a status write the owner authorised for those
    rows only, not a precedent for un-rejecting anything automatically.
  - **An unreadable job is kept, clearly marked** (Q6). That is fail-open for
    years and PhD, as today, but never presented as checked.
  - **`donor` leaves the title keywords; `AI`, `Student` and `Director`
    stay** (Q7). These were measured marginally in SP4b. SP4h makes the edit
    and confirms it with `eval --compare`.
  - **Label undp, simprints and monday_com after SP4d, not before** (Q8). Until
    their pages can be read, a label would measure the starvation, not the
    filters.
  - SP4c–SP4h were approved as a set and are in the Status table.
- **`unreadable` is an outcome of Layer 5, not a layer, and its failure
  direction is "unverified" (SP4c, 2026-10-01).** Layer 5 had two outcomes,
  fetch failed and read, and a shell counted as read. It now has a third: the
  page came back but its stripped text is under 500 characters, or under 2,000
  with a JS-shell notice in it (`experience_filter.is_unreadable`). It is decided
  on the text alone, inside `_fetch_and_analyze`, so it adds no request and no
  filter layer, and nothing is read off such a page. The consequences follow
  from what each state means. A kept job gets `unchecked (page unreadable)`,
  never `unspecified`, because `unspecified` says a posting was read and states
  no requirement. A job in one of the two fail-closed deferred states is
  **unverified**, not rejected. "Unverified" is the right direction because a
  rejection is permanent (nothing automatic ever un-rejects, and a rejected job
  is never shown or fetched again), whereas unverified costs one more fetch on
  the next run. Reading a shell is no more a verification than a timeout, and
  the permanent error was the expensive one: 24 rows were lost to it. Years and
  PhD fail open, as the owner decided (SP4b Q6), because with nothing read there
  is nothing to fail on. The two numbers: 500 sits in the measured gap of 160 to
  2,059 characters, and 2,000 is the highest a marker counts at, since a readable
  posting can carry the same noscript line in its footer.
- **A stored job whose page was never read is fetched again, every run, until it
  reads (SP4c).** A stored job used to be detail-fetched once and never again, so
  a fetch that failed or read a shell was final. A stored row whose description
  is under the threshold is now re-fetched. Layer 4 runs first, so a rejected row
  costs nothing. The price is one request per such job per run, which is the
  point of the new summary block: a source whose pages are all shells pays that
  every run until its reader is fixed (SP4d), and says so. A posting that is
  genuinely under 500 characters would be fetched every run; none exists in the
  store today.
- **A re-check that reads and rejects flips a stored `'new'` row to
  `'rejected'` (SP4c).** An upsert keeps a stored row's status, so without this a
  revived row judged too senior would sit in the review sheet beside a "senior"
  level. Only `'new'` flips, as in the re-filter pass: `'seen'` and
  `'shortlisted'` are the owner's decisions.
- **The tetrapak signature was left out of `unreadable` (SP4c).** One text on
  several different postings of a source is also what a real duplicate looks
  like (one role in several cities), and a page of cookie chrome cannot be told
  from a posting by comparing it with its neighbours. The store holds one such
  group at readable length, tetrapak's four postings sharing 3,612 characters,
  and its cause was a URL shape that has since been fixed. Do not add the
  signature without a rule for what makes a duplicate legitimate.
- **A reader may supply the posting text itself, and Layer 5 then reads that
  instead of fetching (SP4d, 2026-10-02).** An extractor puts plain text on the
  job as `description_text`. When it is non-empty after stripping, Layer 5
  reads it and fetches nothing (`experience_filter.supplied_description`). An
  empty one falls back to the detail page. It is one rule in Layer 5, not a
  per-source branch, and it is the cheapest route there is: no request per
  job, no browser. Knowing the platform's format is the reader's job, so a
  reader whose data is HTML strips it (jobsinlund does, the way Layer 5 strips
  a page). A supplied description is **exempt from the length half of
  `is_unreadable`** but not from the marker half. The 500-character threshold
  tests for a page that came back as chrome around nothing, and a description
  field has no chrome, so a short one is a short posting. jobsinlund's
  stripped descriptions run from 397 characters, and 186 of 790 are under 500.
  Without the exemption every one of those would be "unchecked" for ever. The
  pipeline agrees: a stored job carrying a supplied description has been
  judged when its stored description *is* that text (compared by length,
  which `job_index` already carries). Otherwise it is re-judged from the
  supplied text with no fetch. That catches the shells stored before SP4d and
  a posting edited since. A stored job that skips Layer 5 (already judged, or
  rejected) keeps the description it was judged on. A supplied text must not
  slip into the store beside a level it was never judged against.
- **Routes chosen for the starved readers (SP4d, the owner's choices,
  2026-10-02).** One detail page per reader was captured, static and rendered,
  with the platform's own posting JSON.
  - **Ashby: the public posting API**
    (`api.ashbyhq.com/posting-api/job-board/<board>`). Ashby publishes it for
    career sites, so it is not rung 3. It is one request per board, as the
    board page was, and returns every listed posting's `descriptionPlain`,
    which the reader supplies. The board page's `window.__appData` has no
    description. Its detail page is a shell to Layer 5, though the static
    HTML embeds the posting as schema.org JSON-LD. Reading JSON-LD in Layer 5
    was the other no-browser route, rejected because it would change what
    Layer 5 reads for every source whose pages carry it. The detail URL is
    still built from board and id: it equalled the API's `jobUrl` on every
    captured posting, and the API's location equalled the stored one on every
    stored posting.
  - **Workable: `strategy: dynamic`**, a `sources.yaml` change and no code.
    The listing still comes from the v3 POST, because `fetch_rendered` carries
    `post_json`. Only new or unread jobs are rendered. The static detail page is
    a 43-character shell whose meta description is cut at 255 characters. The
    front end's per-job v2 JSON has the full text, but it is undocumented
    (rung 3), and from the reader it would cost a request per listed posting
    per run, stored and Layer-0-dropped ones included.
  - **undp: no route, because there is no listing.** `jobs.undp.org/robots.txt`
    is `User-agent: *` / `Disallow: /`, checked 2026-10-02. Every run since
    run 16 (2026-08-31) has skipped undp before extraction. A robots skip writes
    no `source_health` row and no failure line, so nothing said so for a month.
    The captured requisition was closed: the API had no item for it, and the
    rendered page was 1,547 characters of site chrome with no JS marker. Over
    the threshold, such a page would read as a posting. Whether to retire undp
    or probe its Oracle careers site as a new listing is the owner's call.
- **A reader whose whole walk is too heavy to store is pinned through its page
  parser, and a reader that filters by age takes the day as an argument (SP4d).**
  jobsinlund's walk was 34 pages and 5.5 MB, most of it descriptions. Its fixture
  is page 1, replayed through `_parse_page` as dsv's is through its parser. The
  reader skips postings over 30 days old, so `_parse_page` takes `today`, and the
  fixture case passes the capture's date. A saved page must parse the same next
  month.
- **A probe test keeps the page a reader no longer reads (SP4d).** The Ashby
  reader's fixture is now the API's JSON, but the probe fingerprints the board
  page itself, so that page lives on as `kognity.listing.html`, a name
  `capture_fixtures._page_of` does not own (the `path.rendered.html` rule).
- **undp is retired, and its reader removed (owner's decision, 2026-10-02).**
  Its listing at `jobs.undp.org` is disallowed by robots.txt (SP4d), and every
  run had skipped it since 2026-08-31. The owner took it out of `sources.yaml`.
  `extractors/undp.py` and its registry line went with it, because a reader no
  source uses is code nobody tests: it never had a fixture. Its 18 stored rows
  stay as they are (16 rejected, 2 delisted), since a stored row is history, not
  config. If UNDP comes back, it comes back as a new source through `sources
  probe`, most likely its Oracle careers site, not through this reader. The
  old reader read link anchors off a page that is now closed to us, and it is in
  git history if it is ever wanted. It is also on the tombstone
  (`excluded_sources.yaml`, 2026-10-02), so `sources check` and the probe say
  so if its listing URL is proposed again. The tombstone matches by board, so
  UNDP's Oracle careers site, a different board, would not be flagged.
- **The platforms state the workplace that descriptions leave out, and the
  readers discard it (found after SP4d, run 34, 2026-10-02).** Ashby's posting
  API carries `workplaceType`, `isRemote` and `secondaryLocations`. Workable's
  JSON carries `remote`, `workplace` and a `locations` list. jobsinlund's
  carries `remote_type`. The hybrid gate and the deferred location state read
  only the description. So a kognity posting in a hybrid-gated city that Ashby
  marks `Hybrid` was rejected as non-hybrid, because its text never says the
  word. That is a starved input, not a wrong rule: the fix is in the reader,
  not in the hybrid pattern. It is written into SP4f's prompt.
- **The probe still suggests `strategy: static` for a Workable board (SP4d).**
  Pasting its block as printed gives a source whose detail pages Layer 5
  cannot read. SP5's prompt says to correct the pasted entry. Changing the
  probe is its own change, because the probe also runs the reader with that
  strategy.
- **Layer 5 reads the years requirement; `min()` went (SP4e, 2026-10-02).**
  `_extract_min_years` took the smallest number its five patterns matched
  anywhere in the text. SP4b measured that as wrong both ways: an age or the
  employer's own history excluded a job, and a narrow skill or an additive
  "in lieu of" clause let a senior one through. Broadening the patterns alone
  made it worse, because more numbers meant more chances for a small wrong one
  to win. `_read_years_requirement` replaces it, in three steps. (1) Every
  *figure*: a number with a unit of time, English, Swedish, Danish or German,
  a range read at its lower bound. (2) Which figures are requirements: tied to
  experience, stated as a minimum, or tied to a qualification or a level.
  Which are not: an age, a time ago or a window, a cap, a contract's length,
  years of study, an additive clause, a preference, the employer speaking
  about itself, and any figure over 25. (3) How they combine. Every
  requirement must be met, so the **largest** decides. Routes are
  alternatives (one per degree, or per level a roster hires at), so the
  **smallest** route decides, as the owner answered (SP4b Q1), and that route
  joins the requirements. A route offered in lieu of the main requirement can
  only lower the answer, and a degree that counts in place of some years takes
  them off. The rule string and the `experience_level` values did not change
  (WP8a's contract).
- **The reading is built so that its errors fall on the kept side (SP4e; not
  wholly so, see the review entry below).**
  A figure wrongly taken as a route can only lower the answer. A vetoed figure
  is simply not read. Only a figure wrongly taken as a requirement raises it,
  which is why step 2 asks for a tie to experience, a minimum or a
  qualification, and never reads a bare "N years". Two windows follow the same
  logic and are generous on purpose: a qualification may name its route from
  320 characters back (UN postings list a whole field of study between the
  degree and its years), and a preference reaches to the end of its sentence or
  list item. Under `max()`, a missed veto costs a wanted job, so when a new
  phrasing turns up, ask first which way its error falls.
- **A preference is not a requirement (SP4e).** "3 years preferred", "ideally
  5 years" and an item marked "(desirable)" are not read. Under `max()` they
  would raise the answer; under the old `min()` "ideally 5" could only lower
  it. So a posting that only *prefers* some years now reads `unspecified`,
  where it used to read `junior` or `senior`. One existing test changed with
  it (`1 year of experience preferred` read 1, now reads nothing; the verdict,
  kept, is the same). A preference belongs to the figure only when nothing
  between them is another figure or a second mention of experience, and a
  bracket that names something ("(fintech preferred)") prefers that thing, not
  the years. A stripped page has no line breaks, so a new list item shows only
  as a capital letter after a lower-case word; the reach stops there.
- **A doctoral position is not a doctorate requirement (SP4e).** The PhD rule
  judges each mention in its own clause, cut at 70 characters and the sentence.
  A mention naming the job itself (PhD students, PhD courses, doctoral
  studies) is skipped, one offered beside another qualification ("a Master's or
  PhD", "a doctorate or comparable merits", "(or equivalent)") does not
  decide, and a preference does not. "Equivalent to a PhD" is not an
  alternative. Over SP4e's corpus the old rule fired on 10 texts and the new
  one on 28: 24 from jobsinlund's aggregator, nearly all postdoc and research
  roles, 3 from impactpool and 1 from jpal. 3 of the old 10 no longer fire (a PhD offered
  beside a Master's, PhD students to supervise, a doctorate or equivalent
  merits).
- **The kept-side claim had holes, and a review found them (SP4e review,
  2026-10-02).** The entry above says the reading's errors fall on the kept
  side. That held for the corpus, where no wrongly excluded job was found by
  hand, but not by construction. A reviewer's invented ads found three ways
  the first version dropped a job the old code kept. In each, a route or a
  preference that the reading did not *recognise* fell through to `max()`.
  (1) A "Preferred qualifications" heading. A preference was only seen next to
  its figure, so a heading over a whole section was missed. Headings now open
  a section that runs to the next requirement heading, or to the end of the
  text. Only a capitalised heading word counts, since a lower-case
  "preferred" usually ends the item before it. A figure stated as a minimum in
  words still binds inside the section, because some boards put all their
  requirements under "Desired qualifications". (2) Levels labelled loosely
  ("Junior: 0–2 years ... Mid: 3–5 years"). A bare level word is now a route as
  a heading with a colon, in brackets, or in "for junior candidates", and
  nowhere else, so "working with senior stakeholders" is no route. (3) The
  PhD rule fired on any "must" or "need" near a mention. Now the doctorate must
  be what the clause requires (see the next entry). **The lesson for the next
  change:** an unrecognised alternative is the failure that costs a job, so a
  new phrasing of routes or preferences needs a test written against the old
  code as well as the new.
- **A doctorate is required only when the clause requires *it* (SP4e
  review).** A requiring verb or a requirement heading must sit just before
  the mention ("must hold a", "requires a", "Requirements: PhD"), or a
  requiring predicate just after it ("a Ph.D. in economics is required").
  "Ph.D." keeps its own full stops. A mention that names people or the job
  ("PhD economists", "PhD-holding researchers", "PhD students") is not a
  qualification. Re-measured, this moved one verdict on the corpus: a
  rejected jpal row whose qualifications open with "a PhD (or a submitted
  dissertation)" now reads PhD required.
- **How SP4e was measured, and how to repeat it.** Offline and read-only: a
  copy of the store and of the HTTP cache in the session scratchpad, never the
  live files. The corpus is every stored description that is not unreadable,
  plus every description a reader supplied in run 34's cached responses
  (jobsinlund's 34 API pages, Ashby's three boards), replayed through the
  readers' own parse functions, 1,991 texts in all. Each text was judged by
  the old functions (a copy of the module from `main`) and the new, and every
  changed verdict was read by hand. A rule was changed only for a misreading
  found that way, never to move a count. The reading costs the same as
  before, about 0.6 ms a posting.
- **The reading does not special-case supplied text, and jobsinlund's
  `unspecified` is the summary's silence, not a finding (SP4e).** 580 of the
  790 jobsinlund descriptions read as `unspecified` (601 under the old
  reading), and 162 of its 186 descriptions under 500 characters. Some of its
  aggregator texts are summaries that leave the requirement out. That is
  recorded, not tuned for: a rule fitted to a summary's silence would invent
  requirements elsewhere.
- **A better reading reaches no stored row by itself (SP4e, F13 still
  holds).** A row read in full is never judged again. So the 13 `new` rows in
  the export that the reading now excludes stay in the sheet until the owner
  rejects them with `review` or SP4g re-judges stored rows. And the 15 stored
  rows rejected on years that the reading would now keep stay rejected, since
  nothing automatic un-rejects (WP5): 10 of them are SP4b's F4 (an employer's
  history, a minimum age). Reviving any is the owner's call, as Q5 was.
- **A row revived after a better reading gets that reading, not a re-fetch
  (SP4e, the owner's request, 2026-10-02).** SP4c and SP4d revived rows by
  clearing the description, so that the next run fetched and judged them.
  That was right for those rows, whose pages had never been read. SP4e's 12
  revived rows were read in full and only misjudged. So they keep their
  description, and their `experience_level` is the new reading's answer. A
  re-fetch would cost requests to learn nothing new. On a store whose run
  still had the old code, it would also have rejected them again. Rows whose
  posting is closed, or whose fields a reader bug corrupted, are held back and
  put to the owner. They are not revived as a matter of course.
- **A role that is not in one place is remote, and Layer 0 decides it (SP4f,
  2026-10-02, the owner's SP4b Q3).** `filtering._remote_admission` reads each
  segment of the location field once the remote wording is struck out (the
  remote keywords, the home-base tokens and the everywhere words `worldwide` and
  `global`). Nothing left: a bare "Home Based" or "Remote", admitted only when
  every segment is like that, so Impactpool's "Remote | <duty station>" guard
  holds for "Home Based | <city>" too. An everywhere word: admitted, even beside
  an office city (Q3a, Q3c). Only `remote_regions` terms, with remote wording
  somewhere in the job: admitted, even beside an office city (Q3b, Q3c). A
  region with no remote wording anywhere in the job stays a bare region and
  defers, because it may hold an office. The everywhere words live in code,
  like the home-base tokens, because they are English and not a place list, so
  Q3a needs no configuration. "International" is not one of them ("US +
  International"). An everywhere word counts as remote wording only in the
  location field, never in the title, where "Global" usually names a team.
- **Which regions include the owner is `remote_regions` in rules.json, and
  nowhere else (SP4f).** Like the chosen country (SP3c), the value is private:
  no plan, decision, docstring, commit or test names it. The tests use invented
  regions, and `rules.example.json` carries an invented one. A rules.json without
  the key defers every regional field, as it did before SP4f, so the feature
  cannot switch itself on. The terms usually also belong in
  `non_place_locations`. A region is a place nobody can be sent to, so it defers
  on its own, and admits only beside remote wording.
- **`;` separates the options of a location field (SP4f).** SP4b found it changed
  no verdict on its own. With Q3c it must: "Home based - <region>; Office Based
  - <city>" offers two options, and the home-based one is judged on its own. The
  one shape that changes against the old reading is "Remote; <city>", which was
  one segment holding a remote keyword, and so admitted as anywhere. No source
  writes that today. Only canonical uses `;`, always between options.
- **The `remote_keywords` test stayed loose within a segment, as a question, not
  a decision (SP4f). Decided and superseded on 2026-10-06: see the tightening
  entry below.** `_location_names_specific_city` treats any
  segment holding a remote keyword as "not a city". So "USA - MA - Remote" and
  "United States (Remote)" are admitted wherever they are, and two such rows sit
  in the review sheet. Folding the home-base tokens into that test would have
  admitted "Home based - <any region>", which Q3b rules out, so Q3 got its own
  stricter reading beside it, and the old one was left unchanged. Tightening
  it would cost no wanted job the store shows, but it is a narrowing the owner
  did not ask for. It is put to them in SP4f's result.
- **An empty field on an unreadable page is held back, and the summary says so
  (SP4f, the owner's answer to the Q4/Q6 collision, 2026-10-02).** Q4 wins: the
  job is unverified, dropped for the run, never stored and fetched again next
  run, exactly as a placeholder is. The "Unreadable pages" line for its source
  then adds "N of them held back this run: the location could not be checked".
  The count covers every unverified deferred drop on an unreadable page (empty,
  placeholder or hybrid), since all three are missing from the sheet for the
  same reason. Population when decided: 0 live rows (the one stored row of that
  shape was a run-2 row the owner had rejected), and 0 unverified drops in
  run 34. **Widened in review (2026-10-06):** the first version counted only
  jobs held back by an *unreadable* page. A failed fetch, a robots.txt refusal
  and a missing URL hold a deferred job back just the same, and those three
  dropped it in silence. For an empty field that was a regression, since WP8f
  had kept such a job, marked unchecked. Placeholders and conditional cities
  had been silent that way since WP8d. Every held-back job is now counted, by
  cause, and a source with held-back jobs but no unreadable page is listed for
  that alone. A refusal is its own page state (`PAGE_REFUSED`), apart from a
  failed fetch, because it recurs on every run: such a job never reaches the
  sheet until the owner exempts the host. The robots.txt WARNING, which said
  every refused job "is kept", now gives kept and held back separately.
- **The readers carry the platform's own workplace field into what Layer 0
  already reads (SP4f).** Not a new layer and not a new pass: a reader sets
  fields. Ashby: `workplaceType` Remote or Hybrid goes into `raw_snippet`, where the
  remote keywords and the hybrid gate read it, and `secondaryLocations` joins the
  location field as segments. Workable: `workplace` remote or hybrid into
  `raw_snippet`. The location field lists the posting's shown `locations`, and a
  posting that shows none keeps the single `location`, as before. Not mapped:
  Ashby's `isRemote`, which was true on all 119 Hybrid postings in run 34's
  cache, so it means "remote allowed", and Workable's `remote`, which repeats
  `workplace`. jobsinlund's `remote_type` was `no` on all 829 cached postings,
  and its API query already pins the city, so mapping it could change no verdict.
  It was left unmapped. A Layer 0 hybrid confirmation is stored as
  `hybrid_confirmed`, so a stored row is not re-checked. `raw_snippet` is not
  stored, so the re-filter pass does not see these words (F13). It cannot reject
  on them either: a conditional-city row re-filters as pending, and pending passes.
- **simprints is remote within one country, not worldwide (SP4f, read from the
  platform's data).** Its four stored rows are `workplace: remote` with the
  United Kingdom shown (not hidden), and the posting text says "Location:
  Remote" beside a UK grade. Remote across a country outside `remote_regions`
  is Q3b's excluded case, so they stay deferred and rejected. Whether a country
  belongs in `remote_regions` is the owner's to say.
- **Workday states the workplace only on the detail page (SP4f).** path's and
  irc's rendered pages say "remote type Fully Remote" or "Location: Global,
  Remote", but the listing JSON SP3b reads has no such field: `title`,
  `externalPath`, `timeType`, `locationsText`, `postedOn`, `bulletFields`. path's
  `locationsText` is empty on many postings. So under Q4 a Workday posting
  with an empty field is settled by its page naming a listed place, and a
  worldwide remote roster whose page says so in its own label is dropped. One
  stored `new` path row has that shape. Reading the label off the page would be
  a per-source branch in Layer 5, and the per-job JSON is a request per posting.
  Neither was built. It is proposed in SP4f's result.
- **How SP4f was measured.** Offline and read-only, from scratch copies of the
  store and the HTTP cache (run 34). Every stored row was judged by `main`'s
  `filtering.py` and this branch's, from its stored title and location. The drop
  log keeps no snippet, so a rule string that moves in such a replay may be the
  replay's loss of the snippet, not a change: two run-34 rows did exactly that.
  Each admission was netted against SP4e's reading of the stored description and
  against today's title layers. Q3b was measured twice: with the live rules.json,
  which has no `remote_regions`, and with a scratch copy holding the region and
  country terms from `non_place_locations` that contain a listed location. The
  readers were replayed over run 34's cached Ashby responses (old reader and
  `filtering.py` against new) and Workable's fixtures, since no Workable POST is
  cached.
- **Remote counts only where it is open to the owner: one remote reading at
  Layer 0 (the owner's decision, 2026-10-06, SP4f's question 1).** The loose
  `remote_keywords` test (`_location_names_specific_city`) is gone.
  `_remote_admission` is the only remote reading, and its rules are as follows.
  A remote option naming a `remote_regions` term admits ("Remote - <region>",
  either way round). One naming worldwide, global, or international beside
  remote wording admits, even beside another country. That is the owner's
  "Remote - US and Remote - Global" case, and GiveWell writes it as "United
  States + International (Remote)". A remote option naming no region at all
  ("Remote", "Fully Remote", an empty field with "remote" in the title, and
  Impactpool's "Remote | Home Based - May require travel") still admits, as
  Q3a's bare home base does. The owner kept that, because no region is ruled
  out. Anything else is not remote for the owner. A country or region outside
  `remote_regions` defers like a bare one, and a place is dropped under the
  existing "remote keyword overridden by a named city". "Fully" and "May
  require travel" are noise, struck only inside an option that already says
  remote. "International" counts as everywhere only there, so "US +
  International" with no remote word is still a place. A country is matched as
  itself: "Europe" in `remote_regions` does not cover "Germany - Remote".
  Measured on 2026-10-06: 34 stored rows change, all already `rejected`. Most
  are wrike's remote roles in single European countries. No stored `new` row
  changes, so the re-filter pass rejects none of the rows revived that day.
- **An empty field may be settled by its page saying remote for the owner
  (2026-10-06, SP4f's question 2, the owner's choice).** Besides a listed
  place, two things count, and only for an empty field, never a placeholder or
  a conditional city. One is Workday's exact label "remote type Fully Remote".
  It names no region, so it counts as a bare remote field does. The other is an
  employer's own "Location: <value>" line, judged by `_remote_admission`, and
  only when the value names worldwide, global or international, or a
  `remote_regions` term. A bare "Location: Remote" does not count. A stripped
  page has no line breaks, so the value is the longest run of remote, everywhere
  and region words that ends at the text's end, a full stop, or the next
  "Label:". "Location: Remote, <country> Languages: ..." would otherwise read as
  remote anywhere. The cost of that rule: a value that opens with a place
  ("Location: United States + International (Remote)") is not read. Loose
  "remote" in prose is never read, because Impactpool's texts speak of
  travelling to "remote locations" constantly. path's pages carry no Workday
  label at all (0 of 35 stored). The label is irc's. The path worldwide roster is
  settled by its "Location: Global, Remote" line instead. On the store as of
  2026-10-06, it settles 5 empty-location rows, all `rejected` by then: path 1
  and irc 4, 2 of which SP4e excludes on years anyway.
- **What the re-filter pass judges, and what it will not (SP4g, 2026-10-06,
  the owner's choice).** `refilter_stored_jobs` is title, location, years and
  PhD. It does not store `raw_snippet` or `department`, and there is no schema
  change. Layer 5's years and PhD are re-read from the stored `description_text`
  for `new` rows only, with `_read_years_requirement` and `_has_phd_required`, so
  a fixed reading reaches stored rows without HTTP. The verdict is
  `experience_filter.judge_experience`, called by a run and by the pass, so the
  two cannot come to different answers on the same figures. The reason for not
  storing the fields: a row stored before a new column has it empty, so the
  pass would still need to refuse a verdict on those rows. Storing only helps
  rows from now on and adds a migration. The pass is the title, years and PhD
  judge, and the docstring and README say so.
- **The pass never settles a deferred location or hybrid state (SP4g).** A run
  settles a conditional city, a placeholder and an empty field from what it
  read: the description, and since SP4f the platform's own "Hybrid" or "Remote"
  in `raw_snippet`. The store holds neither the snippet nor a column for the
  deferred state, so the pass hands such a row back as pending and leaves it.
  Re-settling one from its description would reject a row a run kept
  (kognity's revived row is Hybrid by Ashby's field and never by its text).
  `hybrid_confirmed` is honoured only in the sense that nothing here reads or
  clears it. Consequence for the page-remote reader
  (`filtering.build_page_remote_reader`): the pass never needs it, because it
  never judges an empty field. If a later package makes the pass settle
  location, it must store `raw_snippet` first and pass the reader.
- **"Nothing to judge" comes from the level and the description, not the length
  (SP4g).** A stored row is skipped when `description_text` is empty or its
  `experience_level` is "unchecked (page unreadable)". A description is stored
  only after it passed `is_unreadable`, so a stored one is a posting. A short
  one is judged: jobsinlund's supplied text runs from 397 characters, and a
  length test would call it a shell (SP4d).
- **The pass rewrites a level when the status stays (SP4g, the owner's
  choice).** `JobStore.set_experience_levels` replaces a stored level, and
  refuses an empty one. Both a flip and a level-only change are reported by
  `retrofilter --dry-run`, which opens the store with `dry_run=True` so the
  whole transaction rolls back. The first dry run, on a copy of the store as of
  2026-10-06 (31 `new` rows, 30 with a description), showed no change of either
  kind, as expected. A stored description is capped at 20,000 characters and a
  run reads the whole page, so one at the cap may be a prefix, and a route
  figure past the cut could read higher here than in the run. The pass does not
  judge a description of that length: a rejection is never undone.
- **`retrofilter` logs its rejections in a run of its own, of a different kind
  (SP4g, closing SP4b's F13).** `runs` gained a `kind` column, `'scrape'` by
  default (added in place to an existing store, as the other columns were) and
  `'refilter'` for this tool's run. The drop log's "latest run" and its
  retention both count scrapes only. Without that, the run would have become the
  latest exclusion run and hidden the last scrape's log from a bare
  `python -m job_scraper.drops`, and each pass would have used one of the
  retained slots (found in review). A re-filter run is read with
  `drops --refilter`, and it is pruned once it is older than the oldest scrape
  kept. It is opened only when there are drops. It has no `source_health` rows,
  so anything that counts runs for a source's history must count `source_health`
  or filter on `kind`, not read `runs` whole. `refilter_stored_jobs` now returns
  a `RefilterResult`, not a tuple.
- **Title keywords have a third match type, `contains`, and it is not a word-end
  match (SP4h, 2026-10-06).** `prefix` anchors at a word's start, and German,
  Swedish and Danish put the family word at the end of a compound
  ("Prüftechniker", "Distributionschaufför", "Frontendutvecklare"), so it never
  matched. A match that had to end at the word's edge would not do either: those
  words inflect after the family word ("Mjukvaruingenjörer", "Technikerin",
  "Chaufförer"). `contains` has no boundary, which makes it safe only for a long,
  distinctive keyword; never for `IT`, `AI`, `SEA` or `Sr`. Applied to
  `techniker`, `Mechaniker`, `mekaniker`, `chaufför`, `utvecklare`, `ingenjör`
  and `therapist`. `eval --compare` moved no gold-set job for any of the seven,
  because the gold set holds none of these compounds where no other layer
  reaches them: that is a gap in the gold set, so a future `contains` entry
  should be backed by a scan of the stored titles too, as this one was. An
  unknown match type still falls back to `word`. `donor` was removed by the
  owner's Q7 answer (1 wanted job recovered for 1 unwanted, measured). The
  re-filter pass found no stored `new` row either change touches.
- **A `reuse` verdict is not a clean read, and the probe's "no postings" is not
  a finding about the site (SP5, 2026-10-06).** The probe's `reuse teamtailor`
  came with seven rows whose location was each row's own title: a layout the
  reader had never met, read as the nearest block. Nothing failed and the
  report printed the rows without comment, so the check that catches it is
  the one SP5's prompt already has, reading the rows before adding the source.
  The company was left out rather than added with a note, because a bad
  location is not neutral: Layer 0 judges it as a city nobody has heard of.
  The opposite error turned up on two old candidates. The probe called HiBob
  and Taleo boards "no postings" because their rendered cards are not links of
  the shape it looks for, yet the rendered text held the postings (a stated
  total of 4, and of 69). So its rung 1-2 failure says "no posting-shaped
  link", not "no postings", and an old blocker of "no job content" should be
  re-read from the rendered text before it is renewed. Neither correction is
  built here. Both are proposed in SP5's result.
- **A source can be captured, pinned and still held out of `sources.yaml`
  (SP5, 2026-10-06).** The SmartRecruiters reader discards the platform's
  `location.hybrid` and `location.remote`. On a first scratch run, 5 of 20 rows
  that Layer 5 rejected as "non-hybrid in a conditional location" were marked
  hybrid by the platform, with nothing about the workplace in their text.
  Because `rejected` is permanent and nothing automatic undoes it, the source
  stays out of the live config until the reader carries the flag (SP4f's
  route), while its registry line, fixture and golden are committed so the
  repair has a test case. Adding the source later is one paste. Un-rejecting
  rows is the owner's job by hand. **Resolved the same day:** the reader now
  carries `hybrid` (and `remote`) into the snippet, a repeat of the scratch run
  kept 4 of the 5 and the source went live. The same check belongs to any first
  run of a source on a platform with such a field: join the platform's flag to
  the rows Layer 5 rejects before the real run, not after. A run against a
  scratch store and a `--sources` file holding only the new entries does this
  without touching the live store.
- **A robots.txt refusal on a platform's API is the owner's call, per source
  (SP5).** The probe passes no `ignore_robots`, so it can only report
  "not feasible, rung 2" for a SmartRecruiters board. The capture script does
  honour `sources.yaml`'s `ignore_robots`, so once the owner agrees, the board
  is added with the exemption and captured, not re-probed. A board of more than
  100 postings needs `capture_fixtures.py --pages all` or the replay fakes the
  end of the walk and the capture reports "UNPARSEABLE".
- **A backup is never replaced by another backup (SP5 follow-up, 2026-10-06).**
  `curated.backup_path_for` named a backup to the second, and `shutil.copy2`
  overwrites, so two writes inside one second left only the later backup. Found
  by running two `candidate` commands back to back. It returns the first free
  name now, with `-2`, `-3` for a collision, and still ends in `.bak`. The
  curated repository held every state, so nothing was lost.
- **Finding where a rendered list comes from, and where to stop (SP5, 2026-10-07).**
  A client-rendered board's list comes from a request the page makes, and the
  Browser pane's `read_network_requests` did not list a cross-origin one that
  `performance.getEntriesByType('resource')`, run through `javascript_exec`,
  did. One request with `limit=3` is enough to see a response's shape and
  whether it needs a token. A 401 means the page supplies a credential, which
  makes the route rung 3-4 of the CU2 ladder: it is the owner's call, no key is
  looked for in the page's scripts, and none goes into a fixture. The same read
  showed that a Workday fingerprint on a page is not proof the board is there:
  the one Workday host it named was a separate unit's board (US-only; none of
  its 67 postings passed Layer 0), not the main list. And for a platform
  fingerprint with no board URL, one posting's own "Apply" link named the board
  slug that the probe could not guess. A source whose scratch run passes nothing
  at Layer 0 is not added.

- **A reader with a generic twin is retired, not patched (SP6, 2026-10-08).**
  Oatly's reader read nothing but titles from a Teamtailor board: its
  `mt-1` selector had gone stale, and its positional split was wrong for two
  card shapes as well. The generic Teamtailor reader read the same page
  correctly, so the registry points `oatly` at `teamtailor.extract` and
  `oatly.py` was deleted. A bespoke reader for a platform that has a generic
  one is a second copy of that reader, and it is maintained less carefully.
  Before such a move, check the store's identity: here the key is the posting id
  (`dedupe_key_from_url`) and the store adds the `/en-GB/` locale itself
  (`canonical_detail_url`), so the generic reader's bare `/jobs/<id>` URLs
  match the 10 stored postings. Where a move would change keys (asana onto the
  Greenhouse API, for instance), it needs a key migration and is its own
  package. The same day, the owner moved coefficient_giving the same way: its
  WordPress page only ever linked to an Ashby board, so the source reads that
  board through `ashby.extract` (a `sources.yaml` URL and a registry line), and
  `coefficient.py` went. Its detail URLs already had the Ashby shape, so its
  keys did not move. A generic reader lists everything its platform lists,
  even a standing "Expression of Interest" form, and the owner rejects such a
  row once in review rather than teach the reader one employer's wording.
- **A board captured empty in words is pinned at zero, by declaration (SP6).**
  coefficient_giving's capture held no roles, and its page said so. The
  harness requires every fixture to parse to at least one posting, and that
  rule stays. `EMPTY_FIXTURES` in `tests/fixture_cases.py` names the
  exceptions, and a test checks that a zero golden belongs to a declared name
  and no other. A name qualifies only when its reader tells a stated empty
  board from one it cannot read. Such a fixture covers the empty state only,
  and its row parsing waits for a capture with a posting in it. The set has
  no member since coefficient_giving moved to the Ashby API, which lists a
  posting. It was the first member, and its old reader returned `[]` only
  beside "no open roles". The rule stays for the next board captured empty
  in words. The Ashby reader already tells an empty `jobs` list from a body
  it cannot read.
- **A reader writes the place the page states, and checks a stated total
  (SP6).** sida's reader wrote "Stockholm, Sweden" on every row. The page
  labels each posting's place, and six of nine said Sundbyberg. A default that
  stands in for the page's own field is a starved input with a plausible face,
  and Layer 0 cannot tell it from data: it judged those postings by a city
  the rules list, when the true one was not listed (the owner then updated
  `rules.json`). Which places the rules hold stays out of tracked prose, as
  in SP3c's entry, because they point at the chosen country. Where a
  page states its count ("Totalt 9 lediga tjänster"), a read that disagrees
  raises (WP11's rule that only a stated length ends a walk), so an unread
  second page cannot pass for a short list.
- **A fixture keeps a third party's published contact details as captured
  (the owner's decision, 2026-10-08, SP6).** sida's `__NUXT_DATA__` holds each
  ad's body, naming contact people and union representatives with personal
  `@sida.se` addresses (about 18). The reader never reads it. The owner chose
  to commit the page byte for byte rather than strip that script by hand, as
  `jobsinlund.json` already does with named recruiters. What stays out of
  the repository is the owner's own data (CLAUDE.md), not an employer's
  published contact list. Ask again if a capture ever holds anything the
  site does not publish. SP9 (2026-10-09) decided
  the same for another careers page's published staff contacts.
- **A backup of a gitignored config file goes outside the repository (SP6,
  2026-10-08).** `.gitignore` names `rules.json` and `sources.yaml` file by
  file, so `rules.json.bak-<date>` beside them is untracked but not ignored:
  exactly the sidecar CLAUDE.md warns about. Editing either file at the
  owner's request means temp file then `os.replace()`, with the backup copy
  written to the session scratchpad. Making `job_scraper/config/` deny by
  default would be CLAUDE.md's own rule. It is not done here, because
  that directory also holds tracked files, and it belongs to its own change.

- **A failure is counted apart from a skip, and a robots refusal apart from
  both (SP7, 2026-10-08).** `sources_skipped` counted everything that did not
  yield rows: config problems the owner caused (no URL, unknown strategy, no
  extractor), a reader that raised, and a listing robots.txt refused. Two of
  those three are events about a site, and the summary named neither: SP3b's dry
  run printed "5 / 6 processed (1 skipped)" for a failed airbus, and undp was
  refused in every run from 2026-08-31 to its retirement with nothing in the
  summary. `RunSummary` now carries `failed_sources` and `refused_sources`,
  `sources_skipped` is config only, and the `Sources` line prints the two extra
  counts only when they are non-zero, so a healthy run reads as it always did.
  Each has a block of its own, first under the funnel's totals, built from the
  run's in-memory results and not from `source_health`, so `--dry-run` shows
  them: the dry run, where this was found, writes no store. A failure line gives
  the first non-empty line of the exception (class name if it has none, capped at
  200 characters, since a reader can raise with a page of HTML in its message).
  Both lines say stored jobs were kept and nothing was delisted, which holds
  because a failed or refused source never enters `source_scraped_keys`: a
  pipeline test runs it with `delist_after=1` to pin that.
  **A robots refusal gets no `source_health` row (the owner's call, 2026-10-08).**
  The table keeps its meaning, "a reader ran", and nothing in the store reads a
  refusal back; the summary names it on every run for as long as it lasts. A row
  would make it look like a failed scrape to anything that reads `ok`. The cost
  is that the store holds no history of a refusal, which the log and the
  recurring summary line stand in for.

- **The one-page rule: N is 5, and the store's verdict on it (SP7, 2026-10-08).**
  A source is named when its last 5 successful `source_health` rows, the current
  run's included, hold the same row count and that count is in
  `page_sizes.TYPICAL_PAGE_SIZES` (moved out of `probe.py` so the probe and the
  summary share one list). Rows come from `source_health`, never from `runs`, and
  only `ok = 1` rows count: a failed run is skipped, and a `retrofilter` run
  (`runs.kind = 'refilter'`, no health rows) neither breaks a streak nor pads
  one. A store made before SP4g reads every old run as `scrape`, which is right.
  The store is read inside the run's transaction, where this run's health rows
  already are, so a dry run is judged as the newest run and writes nothing.
  **Why 5.** Replayed over the real store (37 runs, 52 sources, read-only, on a
  copy), any N from 3 to 10 catches the four Workday sources at the first run
  that can fire, since they sat at 20 in all of 27 runs. N only moves the false
  positives, and the cost of a larger N is that many extra runs of delay. Source
  runs the rule would have fired on for any other source over the whole
  history: N=3 85, N=4 60,
  N=5 46, N=6 33, N=8 23, N=10 17. Five is the package's default, and nothing in
  the data argued for another number. **Today (run 37) no source trips it.**
  Replayed as of run 28, the last run before SP3b, it names airbus, axis_comms,
  irc and path at 20, and nutrition_international at 10.
  **The false positives it would have had.** givewell (17-20), mammut, oatly,
  planted, new_incentives and sida each tripped for a handful of runs at a round
  board size and moved on, a line each. nutrition_international was a
  true positive, not a false one: 10 in runs 4-29, then 6, then 3. Its own saved
  fixture (2026-09-24) states `total: 11` beside 10 results and a `nextPage`
  token, and the Workable reader sends one POST and reads neither. The golden
  test had pinned the short read of 10. Workable's page is 10; `total` is the
  board's count; and a full page carries a token even at the end of a board
  (simprints today: 10 results, `total: 10`, a token, an empty second page). SP13
  (SP18 before the renumbering of 2026-10-26) fixes the reader. The rule said what it should, five runs in.
  **No guarded exemption (the owner's decision, 2026-10-08).** The question was
  whether to skip readers that walk and check a stated total (Workday,
  SmartRecruiters, SuccessFactors), for which a constant count should mean a
  constant board. Declined: the rule is the independent check on the guard (SP3b's
  review found a guarded reader that read short past its own check), and the store
  gave no cost to point at. airbus, the known case (16 after SP3c), reads 11 now,
  and was 12 in four runs of the last five; no guarded source is at a typical size
  for five runs. A SmartRecruiters board of exactly 100, or a narrowed Workday
  board at 16, will cost a line. If it ever fires on a healthy guarded source,
  revisit with that source as the evidence. No config key silences it, as the
  package asked.

- **The tombstone guard warns, reads before the run, and says when it cannot
  read (SP7, the owner's choice to build it, 2026-10-08).** `curated.tombstoned_sources`
  matches each `sources.yaml` entry against `excluded_sources.yaml` with
  `find_board`, SP1's board-identity matcher, never by host (six of the owner's
  sources share one Greenhouse hostname; a host match names all six for one
  banned employer). It reports and nothing more: the source is still scraped,
  because the owner may have re-added it on purpose and a source dropped from a
  run is a worse failure than one that is named. `run_pipeline` takes a
  `curated_dir` with no default, so only `run.py` reads the owner's file and a
  test never does by accident. A list that cannot be read (`CuratedError`,
  including the not-migrated refusal) is returned as `tombstone_error` and shown
  in the same block, not raised and not swallowed: a scrape must not fail on its
  guard, and a silent guard reads as "nothing is banned". The answer is worked
  out before the first fetch and attached to the summary afterwards, so it does
  not depend on how the run ends; it is also logged once at WARNING. It is a
  block in the summary rather than a line printed before the run because the
  summary is the one thing read at the end of a four-minute run, and a dry run
  shows it too. The real tombstone against the real `sources.yaml` matched
  nothing on 2026-10-08.

- **A reader that returns plausible rows is not thereby reading the right
  element (SP8, 2026-10-09).** Teamtailor's image-grid cards put the title in a
  `<span title>` and the metadata `<div>` beside it inside a wrapper; the reader
  took the wrapper as the metadata block, whose first `<span>` is the title, and
  returned every posting with its title as its location and no department. Seven
  goldens and the probe's `reuse` verdict were green, because each checked that
  rows came back, not that a field held the right thing. Three consequences.
  `teamtailor.extract` now raises on a row whose location is its title or its
  title shortened with "...", and the probe refuses `reuse` on the same
  evidence (`extractors/rowcheck.py` serves both). The check flags a plain
  prefix only when the location is ellipsised: a city may begin a title. An
  empty location is never flagged, it is a real state. And the layout is one
  branch among the reader's others: the title span's parent is not the anchor,
  so the metadata is the span's sibling `<div>`; no older branch was touched.

- **Acronym keywords are case-sensitive, and only the title list says so (SP8
  follow-up, 2026-10-09).** `SEA` (search-engine advertising) excluded a "Baltic
  Sea programme" internship because every keyword matched case-insensitively. A
  title keyword written in capitals now matches as written, which protects `IT`
  and `AI` from "it" and "Ai" too. `_build_title_keyword_pattern` is shared with
  location and remote terms, which are written in capitals for other reasons
  (`EMEA`), so it takes `exact_acronyms=True` only from the title keyword paths
  (`filtering.apply_title_keyword_filter` and `experience_filter.apply_combined_title_filter`,
  the one the pipeline runs: the first version of the change missed it).
  The cost: a lower-case "sea manager" is no longer excluded; `eval` on the
  labelled set did not move.

- **Layer 5's page text leaves out the consent dialog, menu and footer (SP8
  follow-up).** `<dialog>`, `<nav>` and `<footer>` are removed before the text
  is read. Not `<header>` (titles, places and work types sit there) and not
  scripts (JSON-LD). Stored descriptions are not rewritten.

- **A bespoke reader can be finished and pinned, and the source added, though
  nothing passes Layer 0 (SP9, 2026-10-09).** The employer's careers page is a Bootstrap accordion of 17
  cards, all postings, with the full text of each in the page, no JSON-LD
  JobPosting, no total and no pager. `pure_earth.py` reads it and supplies each
  card's text as `description_text`: the apply pages are a third party's
  board (static, with the same text, checked with one fetch), so Layer 5 needs
  none of them and stays off that host. A scratch run passed
  nothing at Layer 0 (15 on "city not on the list", two on "remote keyword
  overridden by a named city"), so by SP5's rule the source should not have been added, and `candidate add`
  was proposed; the owner added it as a live source anyway.
  Two things a later session would otherwise re-derive. The location field is
  the card's own sentence, qualifier and all ("New York City and surrounding
  area preferred, remote considered"), and Layer 0 reads such a line as a named
  city beating a remote keyword; that is the SP4f policy working, not a reader
  fault. And a card keyed on nothing (no apply link, no PDF) raises rather than
  taking a position-based key, since the accordion's `collapseN` numbers move
  when a posting is removed.

- **A rendered board's list can be a platform's public feed named in the static
  page's own script (SP10, 2026-10-09).** The probe called a Swedish careers page
  "rendered, on no supported ATS", because it looks for postings in markup and
  links, and the page's postings arrive from `feed.jobylon.com`, a bare JSON
  array that the page's inline widget script names (`feedUrl: ...`). So the
  reader (`jobylon.py`, generic, `strategy: static`) takes the feed URL as a
  registry argument and never fetches the employer's page: one request, and no
  browser. The page's own column config, not the platform's field names, says
  which field is the location (`departments`, the site), department (`layers_2`)
  and business area (`layers_1`); another customer's page may map them
  differently. The detail URL is built from the numeric id, because the feed's
  link carries a title slug that follows an edit and the URL is the dedupe key.
  `skills`, in this feed, is the qualifications text, so `description_text` is
  `descr` plus `skills`. The route was judged public (no token, robots allows
  it), not rung 3; the feed id is a capability URL in kind, so the judgement is
  recorded for the owner to overrule. The fixture holds named staff addresses
  and two direct mobile numbers the reader never reads, committed as captured
  under SP6's rule. The owner was asked about the phone numbers and chose to
  keep them (2026-10-09).

- **`skatt` is a `contains` keyword, the Swedish twin of `tax` (SP10, 2026-10-09,
  the owner's request).** `tax` is whole-word and English; Swedish tax roles
  begin with the family word and inflect it ("skatterådgivare", "Skattekonsult",
  "Skattejurister", "skatteavdelningen"), so they passed Layer 2. Measured by
  SP4h's method: 8 of 12,305 distinct titles in the gold set, store and drop log
  hold "skatt", every one a Swedish tax role; `eval --compare` moved no job,
  because the gold set holds none (the corpus scan is the evidence, as for
  SP4h's seven). It is a policy decision, not a bug fix: it extends the owner's
  exclusion of tax roles to their Swedish spelling. `retrofilter --dry-run`
  showed one stored `new` row it will reject at the next scrape.

- **sida is read from the page's own data, because its cards are a slice
  (2026-10-10, after run 38).** The listing grew a pager ("Sida 1 av 2") when
  it reached eleven postings, and the reader, which read the cards, read ten
  and refused on its stated total: the guard working. The pager is buttons, and
  it pages nothing on the server: the static response's `__NUXT_DATA__` held
  all eleven ads, the hidden one included. So `sida.py` reads the ads there
  (title, `Area2` as the place, the job number from `rmjob=`) and keeps the
  "Totalt N" check against them. The data does not carry a posting's sida.se
  address, which is the dedupe key, so a posting the page links is keyed on
  its link, and only a posting the page hides gets a built address,
  `<listing>/<rmjob>-<slug>`. Lower-case, å and ä to a, ö to o, every other
  run of non-alphanumerics to one hyphen, matched 31 of 31 real addresses
  (21 stored, 10 linked). The rule is re-checked against every link on every
  run, and a hidden title with a letter outside ASCII and å, ä, ö is refused
  rather than keyed by a guess: a wrong key would make the posting look new
  once it moved onto page 1, and the old key would be delisted. On the
  earlier nine-posting fixture the new reader's output equals the old one's
  row for row. The descriptions in the same data were deliberately not
  supplied as `description_text` (the owner's choice). The fixture
  `sida.paged.html` is run 38's own response, taken from the HTTP cache with
  the owner's approval and committed as captured (SP6's rule for this page).
- **A CSOD career site's list needs a token the page issues, so no CSOD reader
  was built (SP11, 2026-10-09, the owner's choice).** The rendered listing is
  filled by `POST us.api.csod.com/rec-job-search/external/jobs`, which states
  `totalCount` and pages by `pageNumber` (25 a page). It answers 401 without
  an `Authorization: Bearer` token, which the page apparently embeds in its
  own server-rendered HTML (a JWT-shaped string is in the static detail page;
  the listing page's HTML was not checked). The pager is buttons that re-send the POST, so a
  `fetch(url) -> str` fetcher reads one page of three. The only complete walk
  is to lift the page's token, which is rung 3–4: a credential every capture would
  record. The owner declined it for a board an aggregator lists about as much
  of (Impactpool listed 67 of its postings in run 37 against the board's 70,
  compared as counts, not matched one by one; none of 161 passed Layer 0 in
  the 9 retained runs that list the employer).
  The candidate was re-checked with that blocker. Three facts any future CSOD
  attempt would otherwise re-derive, the first two seen on one posting only.
  (1) The listing's `externalDescription` stopped before the "Selection
  Criteria" section, so it may not be a posting's full text; check before
  supplying it as `description_text`. (2) The static detail page held the
  whole posting only as JSON-LD, which Layer 5 read as unreadable (0
  characters), so detail pages likely need `strategy: dynamic`. (3) The
  token was observed by its header's scheme and length only, never read. A
  session that re-opens this should do the same, without searching a page for
  the token's shape as this one did once, and should check the
  aggregator overlap first, as here: it decided the package before the route
  did.
- **A SuccessFactors walk whose stated total changes is refused, at the page
  where it changes (2026-10-10, after run 38).** dsv's walk is about 230
  pages of 10 and takes four minutes. In run 38 its pages stated 2,296 up to
  startrow 270 and 2,297 from 280, and one posting appeared on both pages 270
  and 280. A posting added ahead of the walk's position had moved the rest
  down a place, so one was read twice and the new one never: `reconcile`
  refused 2,296 of 2,297, correctly. The opposite case was silent. A posting
  removed after it was read moves the rest *up*, one posting slides onto a
  page already fetched, and the walk ends holding exactly the new total while
  missing a live posting. A test pins that the new reader refuses this case;
  that the old reader passed it, returning 25 rows with the posting missing,
  was shown once by running the test's pages through it, and no test runs the
  old reader. Two runs in a row like that would delist the posting. So
  `successfactors_html` now raises `BoardMovedError`, a `ShortWalkError`, as
  soon as a page states a total other than the one before it. The source fails,
  stored jobs are kept and nothing is delisted. A page whose label cannot be
  read is not a change. Stopping at the change also spares the site the rest
  of the walk: run 38's replay stops after 29 requests, not 230. Limits: an
  addition and a removal between the same two pages cancel out and go unseen,
  and nothing retries. A retry would double the load on a board whose rows all
  fail Layer 0 today, and narrowing dsv's board (fewer pages, a shorter
  window) is the owner's open question, with SP12. The probe still reports
  this error as "a bug in successfactors_html.py", which is wrong: a moved
  board is not the reader's fault. That is not changed here.
- **A source's yield is judged in four classes, and only one of them is a
  removal question (SP12, 2026-10-11).** `python -m job_scraper.tools.source_yield`
  is read-only: it opens the store with `mode=ro`, reads `sources.yaml`, and
  never reads `rules.json`. Over the drop log's window (the last ten scrape runs)
  each configured source is **A, working**: it passed Layer 0 in the window, or
  has ever stored a row (a stored row is history, so such a source is never B);
  **B, truthfully elsewhere**: no pass, nothing stored, and every value it was
  dropped on is place-shaped; **C, starved, not dead**: no pass, and the location
  field cannot carry the verdict (a quarter or more of its Layer 0 drops empty,
  a placeholder, a label, a grade or equal to the title; one value on five or
  more distinct postings; nothing listed in the window at all), or every drop is
  one rule other than "city not on the list", which is a configuration
  question; **D, too new to say**: fewer than five scrape runs in the window.
  The order is A, C, D, B: a starved field needs no history to be true, and B,
  the only class that invites removal, is what is left when nothing else fits.
  A D line names the class its evidence points at so far.
- **A row Layer 0 deferred passed Layer 0 (SP12).** A conditional city, a
  placeholder and an empty field are deferred to Layer 5, not dropped, so for
  yield they count as passes even when Layer 5 then drops them. Passes are
  `source_health.rows_found` less the Layer 0 drop-log rows, run by run, which
  is exactly the run summary's "L1 − N → M match your criteria"; `refilter/`
  rows are never counted, because they judge stored jobs, not the scrape.
- **Why five runs and a quarter (SP12, measured 2026-10-11).** In the store a
  board's second run lists almost exactly its first run's postings, and a small
  board's first new posting in the window typically came three or four runs in,
  so fewer than five runs has usually not seen a board change at all. The
  quarter: a one-country board may carry the odd placeholder, but once a quarter
  of its drops name no place, its Layer 0 verdict is not about geography. No
  live source sat near either line when they were chosen.
- **One constant on many postings is C, not B, though it may be a real city
  (SP12).** A one-office employer and a reader that writes a default (the
  jobsinlund reader writes its own city when the API gives none, SP4b) look the
  same from the store. Calling a starved board B costs a source the owner stops
  watching; calling a one-office board C costs a glance at the printed value. So
  the report errs towards C and prints the value. A single posting seen run
  after run is one posting, not a constant, which is why it takes five.
- **How SP12 reconciled, and why nothing else could be used (SP12).** The run
  summary is printed, never stored, so the report rebuilds each run's L1 line
  from the per-source rows and fails (exit 1) if a drop names a source with no
  clean scrape that run, or a source has more Layer 0 drops than rows. For the
  latest run it also accounts for every pass: dropped at Layers 2-3, held back
  unverified, or sighted in the store (`jobs.last_run_id`, which covers rows
  already stored and Layer 4's and Layer 5's rejections, all refreshed by the
  run). Blank-title postings are split off before `rows_found` is counted, so
  they sit on neither side. On a copy of the store, two runs matched summaries
  the runs had printed into earlier session transcripts, to the row, and the
  latest run's passes were accounted for with no leftover: no posting was
  listed twice in a run and none lacked a dedupe key.
- **Removing a B source saves little, and changes nothing the owner sees
  (SP12, measured 2026-10-11).** None of its rows reached the sheet, so the
  saving is the listing fetch and the drop-log rows: on the day, every B source
  was `static` (no render), and together they held 1.2% of the window's
  drop-log rows. A removed source's stored `new` rows are never sighted or missed
  again (delisting counts scraped sources only), so they stay in the review
  sheet; a B source has none, but any other source removed would. Parking a
  dormant board as a candidate (`sources candidate add` with the blocker, after
  the owner removes it) is the existing home; a per-source `enabled: false` key
  would be a config change and its own package. Neither was built.
- **The remaining sources-plan packages were reordered, split and renumbered
  (owner's decision, 2026-10-26).** Kept in `docs/SOURCES-PLAN.md`, in this
  order: SP13 the Workable walk (was SP18) and SP14 the years lead-ins (was
  SP13), which stop jobs being lost; SP15 sida's remote-work wording and SP17
  narrowing dsv, both new from SP12's follow-up; and SP16 the HiBob reader (was
  SP15), at the owner's request. Moved to `docs/OPTIONAL-PLAN.md`, because each
  has a workaround or serves one employer: OP1 the probe corrections (was
  SP14), OP2 `candidate activate --board` (was SP17), OP3 the Taleo reader (was
  SP16) and OP4 a per-source `enabled: false` (SP12's proposal). Branch names
  follow the new numbers; older commits, branches and transcripts use the old
  ones.
- **A preference lead-in opens a section, and only with its colon (SP14,
  2026-10-26).** "Ideally, you have:", "Preferably, you have:", "It would be an
  advantage if you have:", "Vi ser gärna att du har:", "Det är ett plus om du
  har:", "Vi ser gerne, at du har:", "Det er en fordel, hvis du har:",
  "Wünschenswert:", "Von Vorteil sind:", "Idealerweise bringst du mit:" now open a
  preference section exactly as SP4e's headings do (`_PREFERENCE_LEAD_IN`). The
  colon is the test. Inline, the same words mostly mean something else: the
  corpus holds 115 "gärna" and 52 "gerne" that are not preferences ("ser gärna att
  du skickar in din ansökan") and 143 "preferably in" a field of study. A lower-case
  "preferred" still opens nothing, so SP4e's hole stays shut. A requirement
  lead-in closes the section ("To be considered you must have:", "Das bringst du
  mit:", a capitalised "Du har:"), unless it sits inside the preference lead-in
  ("Wünschenswert sind folgende Qualifikationen:"). Inline preferences gained
  their Swedish, Danish and German words beside the figure, before ("du har
  gerne 4 års", "Gerne hast du bereits 4 Jahre", "Ideally, you have 4+") and
  after ("er en fordel", "är en fördel", "sind von Vorteil", "(en fordel, men
  ikke et krav)"); each was written as a test and run against main first, and
  every one failed there except the four SP4e already covered ("Meriterande:",
  "Det är meriterande om du har:", "Nice to have:" and "... är meriterande").
  A German noun is capitalised, so its articles and prepositions joined the
  words that cannot end a stripped list item, or "4 Jahre Berufserfahrung im
  Controlling sind von Vorteil" was cut at "Controlling".
  **What it costs on the kept side:** a lead-in's section runs to the next
  requirement heading or lead-in, or to the end of the text. A requirement listed
  after a preference lead-in under a heading the reading does not know is dropped,
  and a senior job is kept. On SP14's corpus that cost nothing: the lead-in moved
  exactly the two postings it was written for.
- **A figure the word for experience introduces is tied to it (SP14).** The
  cause of "(5-10 years)" going unread while "(3+ years)" was read: SP4e looked
  for a tie only *after* the figure. "(3+ years)" read through its plus sign
  alone, which counts as a minimum, and "experience of 5-10 years in X" read only
  because a range followed by "in" counts too. "Experience: 5 years", "experience
  of 5 years." and "Berufserfahrung von 5 Jahren" all went unread. Now
  `_TIE_BEFORE` ties a figure that the noun introduces directly, through "of",
  "von", "på", a colon or an opening bracket, with at most a hedge between
  ("approximately", "more than", "über"). **Which way its error falls:** this
  reads more figures, so a wrong one raises the answer and costs a job, which is
  why it is direct only. "Erfaring fra en lignende rolle, typisk 6-7 år" is not
  tied, and stripped lists that put one item's "experience" beside the next
  item's figure ("related experience 5 years of MEAL experience") never bind,
  because nothing joins them. Every veto still applies after the tie. One
  misreading of my own turned up by hand and is fixed: "a unique learning
  experience of six months" is an event the employer offers, so in English an
  article before the noun unties it (German keeps it: "eine Berufserfahrung von 3
  Jahren" is a requirement). **What it costs on the kept side:** nothing; it
  only reads more. It excludes 7 corpus texts that were kept, each read by hand
  and each stating its years in so many words.
- **A colleague's years are not the candidate's (SP14).** SP4e's speaker rule
  vetoed the employer talking about itself. It now vetoes a third person too, in
  four languages (`_third_persons`). **The line** is the subject of the verb that
  holds the figure. Not the candidate: a role named with "your" ("your new team
  leader, <name>, ... has 20 years", "din nya chef har", "Deine Teamleiterin
  hat"), a role in a relative clause ("the team lead, who has", "colleagues who
  have", "en mentor som har", "kolleger, der har", "Kollegen, die 10 Jahre ...
  haben"), or a third-person pronoun ("she has", "hun har", "er hat"). The
  candidate: "you", "the ideal candidate has", "candidates who have", "he/she",
  "s/he", "han/hon", and a role the posting is seeking ("we are looking for a team
  lead who has", "Vi söker en teamledare som har"). So "you will work with
  colleagues who have 5 years" is a colleague's, and not read. **What each side
  costs:** a posting that describes its own hire in the third person through a
  relative clause, with no seeking verb ("the role suits a manager who has 8
  years"), is vetoed and the job kept, which is the cheap side. A colleague named
  only by name ("Anna has 20 years of experience") is not recognised, and that
  error is the expensive one; a search of the corpus for a capitalised word
  before "has", "har" or "hat" and a figure found only "Du har". The Nordic and
  German seeking verbs ("söker", "søger", "suchen") were also added to what addresses
  the candidate, as "looking for" already was, because the first-person veto was
  dropping "Vi söker en teamledare som har 5 års erfarenhet" as the employer
  speaking about itself. On the corpus it reads one more figure and changes no
  answer.
- **A typicality word makes a bare figure nothing (SP14).** "Typically",
  "usually", "typisk", "vanligtvis" neither make a figure a requirement nor turn
  a tied one into a preference: "candidates will typically have around 3-5 years
  of professional experience" reads 3, as it did. A bare "typisk 6-7 år eller
  mere", with no word for experience beside the figure, stays unread. Its error
  falls on the kept side: the owner sees a senior job and rejects it with
  `review`. The other reading would fall on the excluded side, where nobody looks,
  and in the corpus the other typicality figures are a roster's validity, a
  deployment's length and a salary.
- **How SP14 was measured (SP4e's method).** Scratch copies of the store and of
  the HTTP cache as of run 39 (2026-10-20). The corpus is 2,804 texts: 1,841
  stored descriptions that are not unreadable and 963 that readers supply,
  replayed from the cached responses through the readers' own functions
  (jobsinlund 783, through its page parser dated to run 39 so its stale-posting
  cut matches; monday_com 108, strava 35, pure_earth 20, pwc_sweden 12, kognity 4,
  coefficient_giving 1). asana's rendered listing is not in the cache, so its
  100 descriptions were judged afterwards from its saved fixture: none changed.
  Each text was judged by a copy of main's module and by
  the branch's, each change was attributed by switching each of the branch's
  changes off in turn, and every changed verdict was read by hand. 12 texts
  changed: 7 kept → excluded (the backward tie: impactpool 2, company 11 1,
  jobsinlund 2 stored and 2 supplied copies of one posting), 4 excluded → kept
  (company 11 3: the two lead-in roles and one "gerne mere end 4 års"; pwc_sweden
  1 supplied, "gärna med minst tre års"), and 1 level only (company 10, 20+ to
  8+: a head of department's years). Every stored row among them is `rejected`.
  The reading costs about 2.0 ms a posting against main's 1.45 on the same
  machine.
- **A better reading reaches no rejected row, again (SP14).** `retrofilter
  --dry-run` on a scratch copy of the store changed nothing, because the store
  held no `new` row (222 delisted, 1,888 rejected, 3 seen, 6 shortlisted). Three
  `rejected` rows would be kept by the new reading, all company 11's and each
  rejected on years; they are put to the owner in the plan, as SP4e's were.
- **A preference word and the requirement noun after it are one heading (SP14
  review, 2026-10-26).** SP14's first version taught the reading that
  "Kvalifikationer:" opens a requirement section, so "Meriterande
  kvalifikationer: 5 års …" closed its own preference section at the second
  word and read 5, where main read nothing: a job dropped unseen. Now a
  preference word followed by a requirement noun ("Meriterande
  kvalifikationer", "Ønskede kompetencer", "Wünschenswerte Qualifikationen")
  matches as one preference heading, capitalised or with its colon, and a
  closer that starts inside an opener does not close. Lower case with no colon
  ("du har de önskade kvalifikationer och …") opens nothing. **The lesson,
  SP4e's again:** a closer is as dangerous as a missed opener, because it ends a
  preference section early, so a new requirement word needs a test with every
  preference word in front of it.
- **Both pronouns together, and "you'll", are the candidate (SP14 review).**
  "He or she", "(s)he", "han eller hon", "hun eller han" and "er oder sie" are
  how a posting addresses its candidate, as "he/she" is. "You'll", "you've" and
  "you'd" are "you", and up to two words may sit between the candidate and the
  verb ("you must already have"). Both were read on main; SP14's third-person
  veto had taken them for a colleague's, the cheap direction.
- **A figure tied before by the noun does not bind when "of" names something
  else (SP14 review).** "Customer experience: 5 years of growth" is not a
  career. When the only tie is the noun before the figure and "of" follows it,
  the noun after "of" must be experience, work, employment, service or practice
  within three words ("5 years of progressive work" binds). Re-measured, none of
  the four review fixes moved a verdict on SP14's corpus or asana's fixture.

- **The Workable reader walks its board by `nextPage` and reconciles with
  `total` (SP13, 2026-10-27).** Workable's page is 10. `total` is the board's
  count, not the page's (nutrition_international's saved first page: `total:
  11`, 10 results, a token). A *full* page carries a token even when it is the
  last (simprints on 2026-10-08: 10 results, `total: 10`, a token, an empty
  second page), so a token alone does not mean "more": the walk ends on an empty
  page or a response with no token, and `pagination.reconcile` then holds it to
  the *first* response's `total`. Fewer raises `ShortWalkError` (the run keeps
  the source's stored jobs and names it under Failed sources); more is fine. A
  token seen twice raises, as does a walk past 100 requests (990 postings, ninety
  times the larger of the two boards read), rather than stopping silently. A
  posting returned twice (by shortcode, else id) counts once, or a repeated page
  could make a short walk reach `total`. **A response with no `total`** falls
  back to reading until empty and `pagination.unverifiable_end` logs that the
  guard was blind, as `pagination.py` already says to; raising there would fail
  a source for a field the API may simply omit on an empty board. The POSTs go
  through the fetcher's `post_json`, never `http.post_json`.
  **The golden had pinned a short read:** nutrition_international's count was 10
  beside a fixture stating 11, green since SP4. It is 11 now; the eleventh
  posting is on a hand-written second page (`INVENTED_PAGES`, named so a
  re-capture neither owns nor deletes it; see `tests/fixtures/README.md`). No
  stored key moves: detail URLs are still built from slug and shortcode, and
  the golden's first job is unchanged. Workable is `guarded` in the probe, so a
  short read from it is "a bug in workable.py", not "needs a new extractor".
  Not repaired: no row was stored from the lost postings (Layer 0 dropped them).
  **Measured (2026-10-27):** one request each, nutrition_international 3 before
  and after, simprints 4 before and after (the board has shrunk since 10). The
  store copy (an approximation of SP7's replay over `source_health`; the new
  reader was not run across it): nutrition_international would have been named by the one-page rule
  from its 7th successful run (it sat at 10 for 26 runs, then 6, then 3), and
  `source_health` should show a different count for any Workable board that was
  capped. Stored jobs whose key changes: none expected (keys not compared
  with a live read).
- **What the hybrid gate counts as hybrid ([SP15](SOURCES-PLAN.md#sp15--sidas-remote-work-wording-reaches-the-hybrid-gate), 2026-10-27).**
  The owner decided that an offer of remote work "to some extent" is hybrid.
  `build_hybrid_pattern` therefore returns one compiled pattern: the
  `conditional_location_keywords` as before, plus a built-in family of
  phrases (`filtering._PARTIAL_REMOTE`) pairing a remote-work term with an
  extent word, in either order, in Swedish, English, Danish and German
  ("distansarbete ... i viss utsträckning", "remote work ... to some extent",
  "fjernarbejde ... i et vist omfang", "teilweise ... Homeoffice"). It is still
  the same gate: no new layer, no new rule string, and an empty keyword list
  still makes the whole thing inert, since the phrases ride on the list. The
  phrases are in code, not in `rules.json`, because a keyword there is a single
  word prefix and cannot say "this word near that one". A negation inside the
  span ("not", "ingen", "kein", "ikke") cancels the match, so a posting that
  rules remote work out stays on-site; a clause starts at a sentence mark or a
  capital, since stored descriptions are often run together without
  punctuation. **Error direction:** a false match keeps an on-site job in the
  sheet, where the owner reads it and says no; a miss drops a hybrid job for good
  (a Layer 5 rejection is permanent, SP4c). The phrases therefore lean towards
  matching. **The wider reading is deliberate (owner, 2026-10-27):** the
  extent words include `delvis`, `teilweise`, `partly`, `partial` and `in part`,
  and the remote-work terms include a bare `hemifrån` or `på distans`, so
  "partly from home" counts without the words "to some extent". The cost is
  the false match above; the store's 1,818 unchanged verdicts show none today.
  The opposite risk is the negation guard: an unrelated "no" or "not" in the
  same clause as the phrase reads as a rule-out and misses it. Not counted:
  "remote" or "flexible" on its own, a bare "partly remote" with no work term,
  and a platform's own workplace field (SP4e's readers already carry that).
  The re-filter pass still never settles a deferred hybrid state (SP4g), so
  stored `rejected` rows are untouched; reviving them is the owner's call.
- **HiBob career sites are read from the platform's job-ad API, with the company header ([SP16](SOURCES-PLAN.md#sp16--a-generic-reader-for-hibob-career-sites), 2026-10-27).**
  The board page is a client-rendered shell; its list is `GET /api/job-ad` on
  the board's host, which answers 401 without a `companyIdentifier` header and
  200 with it. The header is the subdomain, copied by the page's own script: a
  name, not a token, so the route is public and needs no render. The response
  carries every posting with full HTML text and states no total, so nothing is
  reconciled; the reader fails on a body of the wrong shape and reads an empty
  list as an empty board. **Location is the country, and the site label goes
  into `raw_snippet`**, because a site is the employer's own name for a shop or
  an office, not always a place, and a country alone is a non-place that sends
  Layer 5 to the text. **Known cost:** an employer whose every posting repeats a
  boilerplate paragraph naming its head office will pass Layer 5's location
  check for any posting, including one at a store elsewhere; seen on the first
  board (one false pass of three). Putting the site in the location would
  reject such a posting at Layer 0, but would also turn a head-office posting
  into an unlisted place and lose it, which is the worse error (priority 1), so
  it was not done. `http.fetch_text` gained `headers=` for this; the probe's
  platform count is now taken from `PLATFORMS`.
- **A posting with no title or id fails the source, in the HiBob, Ashby and Workable readers ([SP16](SOURCES-PLAN.md#sp16--a-generic-reader-for-hibob-career-sites), 2026-10-27).**
  They skipped it quietly, so an API that changed shape read as a shorter
  list, which priority 2 rules out and jobylon.py already refused. Ashby raises
  only for a listed posting; Workable only for a missing title (a posting with
  no id is still kept, under the listing URL, as before).
- **dsv's board is narrowed by the search form's country facet, and every row
  must prove it ([SP17](SOURCES-PLAN.md#sp17--narrow-dsv-to-its-one-country), 2026-10-27).**
  `?optionsFacetsDD_country=<CC>` on the source's URL is honoured by a plain
  static fetch (one live request: 19 postings, all in the one country, against
  about 2,250 unfiltered). The facet's options are filled in by script, so the
  code was learned from the rows' own locations ("City, region, CC, postcode"),
  not from the page. **The registry's `base_search_url` had ignored
  `sources.yaml`'s URL for this reader** (`listing_url` was never read), so the
  plan's premise that narrowing was a config edit was false; `successfactors_html`
  now takes `optionsFacetsDD_*` parameters, and only those, from the configured
  URL. **What proves the facet**: every row's country, the third field of its
  location. Not the stated total, which describes whatever page came back, and
  not the facet echoed in the page: the locale links echo the query string
  whether or not it was applied. A foreign row raises `FacetNotAppliedError`
  (a `ShortWalkError`, so stored jobs are kept); so does a board where rows
  exist and none names a country (a restyled column must not read as a correct
  board). A row with an empty location is let through, as at Layer 1. Facets no
  row can prove (`_city`, job area) are refused with a `ValueError`. Unchanged:
  detail URLs, so dedupe keys; unfiltered boards. The probe's handling of the
  two errors is in the entry below.
- **dsv is two sources, one per country ([SP17b](SOURCES-PLAN.md#sp17b--a-second-dsv-entry-for-denmark-planned-2026-10-27), 2026-10-27).**
  The owner's places are not all in one country, and the facet guard proves
  one country per source, so a wider or multi-valued facet was not an option. `dsv_denmark` is a second registry line on the same reader and the
  same board; the country facet on each source's `url` does the narrowing, and
  each entry fails if handed the other's rows. Live: the Danish facet is
  honoured (15 postings, all `DK`, 2 pages). Dedupe keys are detail URLs, so
  the two cannot collide. Its rows are mostly Hedehusene, Horsens, Esbjerg and
  Odense, which Layer 0 drops as before; the entry exists for any of the
  owner's places that DSV lists there.
- **The probe reports a refused facet or a moved board as the board's, not the
  reader's (SP17b follow-up, 2026-10-27).** `successfactors_html`'s
  `FacetNotAppliedError` and `BoardMovedError` carry their facts as fields
  (facet, wanted and found country, page; the two totals, page), and the probe
  reads those, never the wording. A refused facet says to open the url and check
  the facet value; a moved board says to probe again. This closes the "still
  reports it as a reader bug" note in two earlier entries. **dsv's fixture is
  now the whole Swedish walk** (`dsv.html` + `dsv.p1.html`, 19 postings,
  captured 2026-10-27 with `--pages all`), so the golden runs the real
  `extract` and the guard over real markup. The unfiltered first page is kept as
  `dsv.unfiltered.html`, for the ignored-facet test.
- **The sources plan is closed and archived; startup reads change (owner's
  decision, close-out, 2026-10-28).** `docs/SOURCES-PLAN.md` is an archive like
  `docs/REFACTOR-PLAN.md`, read on demand by grep. Its header, Status table and
  to-do boxes were brought up to date as [AUDIT-SP](AUDIT-SP.md) section 2
  sorted them, and are frozen; no Result section was rewritten.
  `docs/OPTIONAL-PLAN.md` is the one live plan, and a session reads it at the
  start with `CLAUDE.md` and this file. It now carries its own "Publishing this
  file" rule rather than borrowing the archive's.
- **Python 3.13 is the supported version (owner's decision, 2026-10-28).** It is
  what `CLAUDE.md` says and what CI tests; the README now says so too.
  `pyproject.toml` still says `>=3.10`: with `>=3.13`, ruff's UP017 asks for
  `datetime.UTC` in four places of code, and the close-out package changed no
  code. Raising the floor is OP16 in `docs/OPTIONAL-PLAN.md`.
- **`scripts/refresh_label_locations.py` is a sanctioned writer of
  `data/curated/labels.csv` (owner's decision, AUDIT-SP Q3, 2026-10-28).**
  Beside `tools/sources.py`, it is the only other writer in that directory: it
  writes the `location` column only, dry run by default, with a timestamped
  backup and a temp file plus `os.replace()`. `CLAUDE.md`'s curated-directory
  rule names it.
- **The two tombstoned boards named in tracked docs stay as written (owner's
  decision, AUDIT-SP Q4, 2026-10-28).** Both were named while they were
  sources. A name that reaches the tombstone or the candidates list from now on
  is still never written into a tracked file.
- **AUDIT-SP's findings are parked in `docs/OPTIONAL-PLAN.md`, each with a
  trigger (owner's decision, 2026-10-28).** None was fixed in the close-out
  package apart from the documentation ones (F6, F8 to F11). Each other finding
  and question is an OP entry with the event that makes it worth doing; its
  prompt is written when that event happens, not before. The owner's open
  decisions are listed there too.
- **Two report files are written without a temp file, and that is correct
  ([AUDIT.md](AUDIT.md#are-all-writes-still-safe--yes-where-it-matters);
  [WP5](REFACTOR-PLAN.md#wp5--sqlite-store-part-2-cut-over-and-delete-the-csv-store)).**
  `data/jobs_sources.csv` and the drop-log CSV export are regenerable reports,
  not stores; the atomic-write rule is about live data files.
- **The run summary prints to stderr, and stays there
  ([AUDIT.md](AUDIT.md#e-leave-these-alone)).** It matters only when output is
  redirected to a file, which nothing does.
- **The title-keyword pattern is built twice a run, and stays so
  ([WP8](REFACTOR-PLAN.md#wp8--trim-the-ladder-prune-the-keywords)).** Once for
  the run and once for the re-filter pass: 0.275 ms a run in all, measured.
  Hoisting it would thread a compiled pattern through three call sites to save
  nothing measurable.
- **Pinpoint is read through its public postings feed, by one generic reader
  (2026-11-20).** `extractors/pinpoint.py` asks `<board>.pinpointhq.com` for
  `/postings.json`, the feed the platform's own career pages are built on: one
  response, every published posting under `data`, no total or cursor. A source
  names the board, never an employer's page that embeds it (LEEP's Framer page
  is a shell to a static fetch and fills itself from this feed), and the reader
  refuses any other host rather than read an empty page as an empty board.
  The location is the location record's `name`, the board's own label, not its
  `city`: remote postings are filed under an office city they are not tied to.
  `workplace_type` joins `raw_snippet` as Ashby's does (SP4f). All four text
  sections (description, key responsibilities, skills and knowledge,
  benefits) are joined after their headings as `description_text`, because the
  skills section is where the years Layer 5 reads are stated. The probe does
  not recognise Pinpoint yet; that is OP19.
- **`leep` stays a source though its first run passed nothing (owner's
  decision, 2026-11-20).** Its scratch run read both postings and Layer 1
  dropped both on "remote keyword overridden by a named city" ("Indonesia -
  Remote", Indonesia preferred, not required). SP12's rule would park a source
  that passes nothing; the owner keeps this one, a small board whose postings
  change, at the cost of one request per run. The Layer 1 reading of such a
  location is not changed by this.
- **giving_what_we_can's reader raises when it cannot find its roles, and an
  empty board raises too (2026-11-20, after run 46).** The careers page moved
  from /get-involved/careers to /careers (the old URL redirects) and was
  redesigned; the old reader's anchor, `h2#current-openings`, went with it, and
  the reader returned `[]` from run 40 (2026-10-27) to run 46 while the page
  listed a role. The Empty sources block flagged it every run, but it could not
  be told from a quiet board. The reader now reads `section#open-roles`, one
  row per `li > a`, title from the first column, the Team column as
  `department`; the page states no place, so `location` stays empty for Layer 5.
  It raises `UnreadablePageError` (a `ValueError`) on a missing section, a
  section with no rows, or a row with no title. A genuinely empty board
  therefore fails the source until its wording is seen and taught to the
  reader, which is the `EMPTY_FIXTURES` rule: a reader may return `[]` only
  beside a stated empty. The fixture is run 46's own response from the HTTP
  cache, passed through `capture_fixtures.sanitise_html`, with no new request
  (owner's choice, 2026-11-20). The owner moved `sources.yaml`'s `url` to
  /careers the same day.
- **SuccessFactors boards page by `startrow` or by `pageNumber`, chosen per
  registry line (2026-11-20, after run 46).** tetrapak failed run 46 with a
  short walk: 10 of a stated 12. Its listing had never before held more than 9
  postings, so its second page had never been asked for. Its career-site-builder
  front end ignores `startrow` and renders page one again (measured: the same
  ten postings, "1 to 10 of 12"); it reads a zero-based `pageNumber`, which its
  config script echoes as `appParams.pageNumber`, and `pageNumber=1` renders
  the last two. The reader now takes `page_param` (`startrow`, the default, or
  `pageNumber`), and tetrapak's registry line sets `pageNumber`. The walk still
  counts in rows, so its other checks are unchanged. A URL parameter keeps this
  at rung 1-2: no button is pressed, no token is read, and the path stays on
  `/search/`, which robots.txt allows. A board given the wrong parameter serves
  page one again, and the walk already refuses that. Live, through the
  registry: 12 of 12 in two renders. Dedupe keys are detail URLs, so they do
  not move. Its fixture is the whole two-page walk (`tetrapak.html` +
  `tetrapak.p1.html`, 12 postings), captured by the owner the same day with
  `--pages all`.
- **Run 47's tetrapak failure was a stale checkout, not a second bug
  (2026-11-25).** The `pageNumber` fix above was merged on 2026-11-20, but the
  local `main` was never pulled, so run 47 ran the old reader and failed the
  same way (10 of a stated 11). A second branch re-derived the same fix before
  anyone fetched; it was merged into this one in favour of the first. Fetch
  before diagnosing a failed source. Two renders that day agreed with the
  entry above (`pageNumber=1`: "11 to 11 of 11 results"). The probe still pages
  every SuccessFactors board by `startrow`, so a career-site-builder board
  probed today would read short there.
- **Teamtailor's reader follows "Show more" and checks the stated count
  (2026-11-25, after run 47).** A board of more than 20 postings shows 20 and
  `<div id="show_more_button"><a href="/jobs/show_more?page=2">`. The link
  answers with a Turbo Stream (`text/vnd.turbo-stream.html`, to a plain GET with
  no special `Accept`): one `append` to `jobs_list_container` per posting, each
  card inside a `<template>`, then an `update` of `show_more_button` holding the
  next link, or nothing on the last page. The reader read the first page only,
  so oatly returned 20 of its stated "23 jobs" in every run, and the one-page
  block named it. BeautifulSoup files a template's text as `TemplateString`,
  which `get_text()` leaves out: read in place, every page-2 title was empty and
  every card was skipped, so each template's markup is parsed again as a
  fragment of its own. The walk is now checked with `pagination.reconcile`
  against the count the list states above its cards ("23 jobs", "1 job", in an
  `<h2>` or, on storytel's layout, a `<span>`), which matched the rows read on
  every saved Teamtailor fixture that has one. A board short of its count now
  fails the source instead of being read short. Two older layouts
  (seven_perigee's and futurelearn's) state no count, and a count not in English
  reads as none: one page is accepted as before, silently, and a multi-page walk
  without a count logs `unverifiable_end`. Checked against run 47's cached
  page 1 and one live GET of page 2: 23 of 23, department, location and work
  type read. The tests use invented markup, not the live answer. Cost: one more request per run for each
  board over 20 postings, oatly alone today.
- **fjallraven is dropped as a source (owner's decision, 2026-11-25).**
  `career.fjallraven.com/robots.txt` says `Disallow: /`, seen in run 47, after
  it returned 0 rows in runs 40 to 44 and 2 in runs 45 and 46 (OP6). Its
  registry line, its golden case and `tests/fixtures/fjallraven.html` are
  removed; the layouts it covered are pinned by planted, seven_perigee and oatly,
  which include cards with a location and no department. Its stored rows stay
  as history, as undp's did. The `sources.yaml` entry is the owner's to remove.
  Until it is, the run skips the source as having no extractor. It is not on the
  tombstone: the owner said drop, not tombstone, and tombstoning would bring the
  publishing rule that keeps a tombstoned board's name out of the plan files.
- **Tetra Pak's walk asks for `sortBy=date` (2026-11-29, after run 48).** Run 48
  read 13 of a stated 14. One render pair that day reproduced it: page
  `pageNumber=1` opened with a posting page 0 already held, so one posting was
  on neither page. The default order, "Most Relevant", ties every posting on an
  empty search, and the tie is broken differently between renders. "Most
  Recent" is the board's only other sort option; choosing it in the page sets
  `sortBy=date` in the URL, so it stays a URL parameter at rung 1-2 on the
  `/search/` path robots.txt allows. Two live walks under it read 14 of 14 in
  the same order. The page shows no dates, so whether two postings of one day
  can still swap is unknown: `reconcile` remains the backstop, and a repeat is
  refused as a short walk (pinned in `tests/test_pagination.py`). The fixture
  pages predate the parameter and its fixture case keeps the URL they came from;
  the replay serves pages in order, so this does not matter to the golden test.
- **A 429 is retried twice, slowly, on the host's own terms (2026-11-29, after
  run 48).** slack, path, irc and busuu failed with a 429 in runs 47 and 48, and
  axis_comms in run 48. airbus, the only Workday board narrowed to one page,
  passed both times. No code or User-Agent change lay between run 46 and run 47.
  The 429 comes from Cloudflare in front of `*.myworkdayjobs.com`, as an HTML
  page with no `Retry-After`. A lone POST a day after run 48, with nothing else
  running, drew one; the same request a minute later drew a 200. So
  spacing requests further apart would not have prevented it, and one 429 ended
  the source because only 5xx was retried. `fetch_page` and `post_json` now
  share `_retry_wait`: a 5xx as before; a 429 twice more (`_RATE_LIMIT_RETRIES`)
  after the stated `Retry-After` (seconds or an HTTP-date), or 20s then 40s when
  none is stated; and not at all when the stated wait exceeds two minutes
  (`_RATE_LIMIT_MAX_WAIT`), because stalling the run is worse than failing one
  source. Each wait is logged at WARNING. A 429 that outlasts the retries still
  raises, so the source fails, stored jobs are kept and nothing is delisted.
  What was deliberately not done: anything that makes the request look like a
  browser (headers, cookies, User-Agent) to get past Cloudflare. That would be
  evasion, not politeness. If 429s persist through the retries, the next
  question is Workday's, or the owner's, not the fetcher's. Not added either: a
  pause for other threads at a host after its 429. The throttle is per host, and
  the 429s were not caused by our request rate. Cost: at most a minute of
  waiting per request that draws one.
