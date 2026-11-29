# Python-Job-Website-Scraper

Scrapes jobs from company career pages you specify — not commercial job boards —
filters the postings against your own keyword and location rules, and maintains a
spreadsheet of the ones worth looking at.

The workflow it's built for: you tell it which employers to watch and what you're
after, it checks them all on every run, and it only ever shows you postings you
haven't already seen and rejected. New postings are highlighted in green.

It is a personal tool, run by hand or on a schedule by one person on one Mac.
It has no server, no accounts and no users. The sources it watches, the rules it
filters against and everything it has ever stored are gitignored; what is
published is the machinery.

## What it is built to get right

Four priorities, in this order, and they decide the arguments:

1. **Never lose data.** A stored posting that silently disappears is worse than
   a scrape that fails. Nothing is ever deleted — a rejected posting keeps its
   row, and one that has come off its career page is marked `delisted` rather
   than removed. Writes go to a temp file and are swapped in atomically, and a
   run is one database transaction that rolls back whole.
2. **Fail loudly.** A broken extractor must produce an error, not an empty list
   that reads as "no vacancies". A source that returns zero rows is named in the
   run summary and its stored postings are left alone, because an empty result
   and a broken selector look identical. Postings are only marked gone after two
   consecutive *successful* runs missed them.
3. **Be a good citizen.** These are other people's career sites. Two requests at
   a time per host, a second apart, an honest User-Agent with a contact address,
   `robots.txt` honoured per host, and a response cache so a re-run does not
   re-fetch what it already has.
4. **Then** speed and elegance.

Two things follow from those that are worth pointing at, because they are the
parts that make rule changes safe: every exclusion is logged with the exact rule
that caused it ([Why was something dropped?](#why-was-something-dropped)), and
there is an offline harness that replays the whole filter ladder over a
hand-labelled set so a rule change can be *measured* rather than argued about
([Would loosening that rule help?](#would-loosening-that-rule-help)).

How the project got here, and why each of those decisions was made, is in
[docs/DECISIONS.md](docs/DECISIONS.md) — see
[How this is built and maintained](#how-this-is-built-and-maintained) at the
bottom.

## How it works

Each run fetches every source in `sources.yaml`, hands the HTML or JSON to that
source's extractor, and pushes the resulting postings through a series of
filters:

| Layer | Filter | Drops |
| --- | --- | --- |
| 1 | Location and rules | Postings outside your locations, or missing your keywords |
| 2 | Title keywords | Role types you never want (`design`, `sales`, …) |
| 3 | Seniority | Titles containing `Senior`, `Lead`, `Director`, … |
| 4 | Review status | Postings you have already rejected |
| 5 | Detail page | Roles requiring 3+ years of experience, or a PhD |

The numbers are each layer's position in execution order, and they are what the
run summary and the drop log print. The log *stores* an older set of layer ids
recording the order the filters were added, which is why `--layer` takes a name
rather than one of these numbers — see
[Why was something dropped?](#why-was-something-dropped).

Layers 1 to 4 are pure text matching on data already fetched, so they are
effectively free. **Layer 5 is the only one that costs an extra HTTP request per
job** — it opens each posting's detail page to look for an experience
requirement. Postings already in the store skip layer 5 entirely, since they
passed it on an earlier run. Layer 4 runs before layer 5 for the same reason: a
posting you have already rejected should never cost a request.

Layer 5 fails open — if a detail page can't be fetched or parsed, the job is kept
rather than silently dropped.

Layer 5 reads the requirement rather than grabbing the smallest number on the
page. A posting must meet every requirement it states, so the largest one
decides, and a narrow extra ("at least 2 years with a survey tool") cannot lower
a role that asks for 5. Where a posting offers alternative routes in (a Master's
and 2 years, or a Bachelor's and 4; or one figure per level it hires at), the
lowest route decides. Figures that are not requirements are not read: an age, a
cap ("up to 7 years"), a contract's length, a time window, a preference
("ideally 5 years", "3 years preferred", "4 års erfaring er en fordel", or
anything under a "Preferred qualifications" or "Nice to have" heading or a
lead-in such as "Ideally, you have:" or "Vi ser gärna att du har:"), the
employer's own history, or a colleague's ("your new team leader has 20 years").
A figure counts when the word for experience introduces it, as in "proven
experience (5-10 years)", as well as when it follows. A posting that only
*prefers* some years reads as `unspecified`. A PhD excludes a
job only when it is what the posting requires ("must hold a PhD", "a PhD is
required"), not when it is offered beside a Master's, when the job is itself a
doctoral position, or when the ad merely mentions PhD colleagues.

A page that could not be fetched, or *was* fetched but holds no posting (a client-rendered shell: a title
and a "please enable JavaScript" notice) is a third case, and is never mistaken
for a posting that states no requirement. The job is kept, and the review sheet's
`experience_level` column says `unchecked (page unreadable)` instead of
`unspecified`. A job whose location is still to be settled from the page is
dropped for that run only, never stored as rejected, because nothing was read to
judge it by. A stored job with no description is fetched again on the next run,
so a page that starts to read is checked then.

## Requirements

- Python 3.13
- macOS or Linux
- ~400 MB of disk for the headless Chromium that Playwright downloads

Playwright is only needed for sources marked `strategy: dynamic` (two of the nine
in the example config). Drop those and you can skip the browser download.

## Setup

From the project root:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
playwright install chromium
```

Then create your own config from the shipped examples — the scraper will not run
until you do, and will tell you so:

```bash
cp job_scraper/config/sources.example.yaml job_scraper/config/sources.yaml
```

```bash
cp job_scraper/config/rules.example.json job_scraper/config/rules.json
```

Both are gitignored, so your personal search never ends up in a commit. Edit them
freely — see [Input files](#input-files).

`requirements.txt` includes `pytest` and `ruff`, so this also sets you up to run
the tests and the linter.

## Running

With the virtualenv activated:

```bash
python -m job_scraper.run
```

Or without activating it:

```bash
.venv/bin/python -m job_scraper.run
```

Add `-v` for per-source debug logging, including how many jobs each filter layer
dropped.

The nine example sources take well under a minute. A larger config spends most of
its time in the Playwright-rendered sources and the layer 5 detail fetches. A
second run inside the cache TTL is much faster, because the plain-HTTP pages come
off disk rather than the network — on a 50-source config, 365s cold against 132s
warm. Rendered pages are never cached, so they cost the same every time.

A run holds up to four headless Chromiums in memory from the first `dynamic`
source until it finishes, rather than starting one per page — about 600 MB. That
is what makes the rendered sources faster; if it is too much for your machine,
`_RENDER_WORKERS` in `job_scraper/http.py` is the number to lower.

### Options

| Flag | Default |
| --- | --- |
| `--sources` | `job_scraper/config/sources.yaml` |
| `--rules` | `job_scraper/config/rules.json` |
| `--title-keywords` | `job_scraper/config/title_exclude_keywords.csv` |
| `--output-db` | `data/jobs.sqlite3` |
| `--output-xlsx` | `data/jobs.xlsx` |
| `--delist-after` | `2` |
| `--allow-empty-delist` | off |
| `--keep-drop-runs` | `10` |
| `--no-cache` | off |
| `--cache-ttl` | `1800` (30 minutes) |
| `--score` | off |
| `--dry-run` | off |
| `--show-all` | off |
| `-v`, `--verbose` | off |

Every default resolves relative to the package, not your shell's working
directory, so the command works from anywhere. `--help` prints the resolved
absolute paths.

The seven that are not paths:

- `--delist-after` — how many consecutive successful runs a stored posting must
  go unseen before it is marked delisted. See below.
- `--allow-empty-delist` — a source that returns zero rows is treated as a
  broken selector by default, so its stored postings are left alone. This flag
  delists them instead. Off for a reason: a bad selector would otherwise erase
  real history.
- `--no-cache` — refetch every page instead of reading any of it from the
  response cache. Every plain-HTTP page is cached for half an hour by default —
  listing pages and the job detail pages layer 5 reads — so two runs in quick
  succession mostly read from disk; pass this when a run has to see the sites as
  they are this second. Pages rendered through Playwright are never cached.
- `--cache-ttl` — how many seconds a cached page counts as fresh. After that the
  page is not thrown away: the next run asks the site "has this changed since?"
  and only downloads it again if the answer is yes. `--cache-ttl 0` is not the
  same as `--no-cache` — it means nothing is ever fresh, so every page is
  checked with the site on every run, but an unchanged one still costs a reply
  rather than a download. Use `--no-cache` to switch the cache off.
- `--score` — force the optional LLM scoring stage on for this run, overriding
  `scoring_enabled` in `rules.json`. It scores stored descriptions against your
  own rubric in `job_scraper/config/profile.md` (copy `profile.example.md`),
  reads the API key from `ANTHROPIC_API_KEY`, and costs API credits — the run
  summary prints the estimate.
- `--dry-run` — fetch and filter exactly as usual, then write nothing: the store
  transaction is rolled back, and no spreadsheet, sources csv or drop-log row is
  produced. The run summary it prints is the one a real run would have printed,
  which is what makes it useful for seeing what a `rules.json` change would do
  before it touches the table. Scoring is skipped too, since its verdicts would
  be discarded and its tokens would not.
- `--show-all` — put every posting on the xlsx review sheet, not just the
  unreviewed ones.

### Reading the run summary

Each run ends with a funnel printed to stderr. The layout below is the real
thing — it was rendered by the summary code itself — but the counts are
illustrative rather than from any one run, since a real store's numbers are
personal. Yours will differ; the shape will not:

```
Run summary
────────────────────────────────────────────────────
Sources           30 / 30 processed  (0 skipped)

Jobs seen (all pages, dupes incl.)             8,000
  L1  − off-criteria (location/keywords)      −2,057   → 5,943 match your criteria
  L2  − title keyword                         −1,450
  L3  − senior-level title                      −520   → 3,973 passed title filters
  L4  − blocklisted (rejected)                −3,800   →   173 after blocklist
        already in table (skipped)               140
        stored, rechecked                          3
        new, detail-checked                       30
  L5  − needs 3+ yrs / PhD (1 PhD)                −6
  L5  − non-hybrid (distant city)                 −2
  L5  − location unresolvable in the text         −5   →    20 new jobs kept
────────────────────────────────────────────────────
New rows written                                  20
Marked delisted                                    4
Still listed this run                            620
Unreviewed jobs in table                          20
Exclusions logged                              7,840
```

The `L1`–`L5` gutter is the filter ladder from [How it works](#how-it-works);
the three `L5` lines are the detail-page layer's three ways of dropping a job.
Each `→` carries the running total forward, so you can read down the right-hand
side to see what survived each stage. The three indented lines are not drops —
they split the postings that reached layer 5 into the ones it could skip and the
ones that cost a fetch.

**"Still listed this run" and "Unreviewed jobs in table" are different questions,
and they diverge.** The first counts every stored job this run found still on its
source's career page, whatever you have already decided about it; the second counts
only the ones you have not looked at yet. A run that reports 102 still listed and 2
unreviewed is a completely normal run — 100 of those are postings you reviewed
weeks ago that simply have not been filled yet.

**"Marked delisted"** counts jobs whose posting no longer appears on its source's
career page — filled or withdrawn — after it has been missing for
`--delist-after` consecutive successful scrapes. Nothing is deleted: the row
keeps its history and moves to the archive sheet. This only happens for sources
that were scraped successfully; if a source errors out, or returns zero rows, its
stored jobs are left alone rather than being wrongly treated as delisted — a
zero-row source is usually a broken selector, and `--allow-empty-delist` is what
overrides that judgement.

**"Exclusions logged"** is how many postings the filters dropped this run, each
recorded with the specific rule that dropped it. See below.

**Sources that failed or were refused** come first, directly under the funnel's
closing totals, because they are the loudest case. The `Sources` line splits them
out of the skip count, so a failure never reads as routine:

```
Sources           27 / 30 processed  (2 failed, 1 refused by robots.txt, 1 skipped)
```

and each gets a line of its own:

```
────────────────────────────────────────────────────
!  Failed sources: 2 sources raised an error
!  acme_jobs: board states 2000 postings, Workday's cap — stored jobs kept, nothing delisted
!  contoso: HTTP 500 for https://contoso.example/jobs — stored jobs kept, nothing delisted
────────────────────────────────────────────────────
!  Refused by robots.txt: 1 source not read this run
!  fabrikam: https://fabrikam.example/robots.txt says `Disallow: /` — stored jobs kept, nothing delisted
```

"Skipped" is now config only: an entry with no URL, an unknown strategy, or no
registered extractor. A **failed** source is one whose reader raised; the line
gives the first line of its error (the full text is in the log and in
`source_health`). A **refused** source is one whose listing `robots.txt` forbids:
no reader ran and the site was not touched, but it is unread all the same, and
`undp` stayed that way for a month with only a log line to say so. The line quotes
the `robots.txt` line that decided it; if the rule is not meant for us,
`ignore_robots: true` on the source exempts it. Neither is delisted or dropped: a
failed or refused scrape is not a successful one, so the source's stored jobs
accrue no misses. Both blocks are built from the run's own results, not the
store, so `--dry-run` shows them too. A refused source gets no `source_health`
row, because it never reached the site.

**Tombstoned sources** come next, only when a source in `sources.yaml` is on the
excluded list (`data/curated/excluded_sources.yaml`):

```
────────────────────────────────────────────────────
!  Tombstoned sources: 1 source in sources.yaml is on the excluded list
!  acme_jobs: Acme Corp — Permanently excluded by user decision. Do not re-propose. (scraped anyway; remove it from sources.yaml if that was not meant)
```

It names the organisation and the reason recorded for it, and it only warns: you
may have re-added a board on purpose, so the source is scraped as configured. The
match is by board, the way `sources check` matches, never by host, so one banned
employer on a shared Greenhouse or Ashby hostname does not name its neighbours.
The list is read before anything is fetched, and a long reason is cut in the
summary (the file keeps it whole). If the list cannot be read, for instance because
it has not been migrated to YAML, the block says so rather than staying silent:
"nothing is banned" and "I could not check" must not look alike. `run.py` is the
only caller that reads it, so a test run never touches your files.

**Source health warnings** appear under the funnel, in a block of their own, and
only when there is something to say:

```
────────────────────────────────────────────────────
!  Source health: 1 source returned far fewer rows than last time
!  impactpool: 4 rows this run, was 120 (-97%)
```

A source that breaks loudly already has its own block above. This is the
quieter failure: a selector that still matches *something* returns a short list,
nothing errors, and the missing postings are simply never seen. Each source's
row count is compared against its own last **successful** scrape — not against
the last run, so recovering from an outage is not reported as a collapse — and
anything that lost more than half is named here. The `!` marker is deliberately
not an `L` gutter: a shrinking source is not a filter that fired, and it should
never be read as one.

**Empty sources** get a second block in the same place, and answer the question
the one above structurally cannot:

```
────────────────────────────────────────────────────
!  Empty sources: 1 source returned zero rows this run
!  lifesum: 0 rows — nothing delisted; check its extractor
```

Health warnings compare a source against *its own* last successful scrape, so a
source that has never worked has nothing to collapse from and can never appear
there. That blind spot is not hypothetical: three sources returned zero rows in
nineteen consecutive runs without ever tripping a warning. This block asks the
current run instead — "did this return anything at all?" — so a source that is
dead on arrival is named on its first run and every run after.

A source whose extractor *raised* is not listed here; it is named under "Failed
sources" above. This is the clean scrape that found nothing, which is
either a broken reader or a genuinely empty careers page, and only looking will
tell you which. Nothing is delisted either way, unless you passed
`--allow-empty-delist` — in which case the line says so instead.

**One-page sources** get a block between the empty sources and the unreadable
pages, for a question none of the others can ask — "has this source looked exactly
like this for a while?":

```
────────────────────────────────────────────────────
!  One page, every run: 1 source returned the same typical page size
!  acme_jobs: 20 rows on each of its last 5 runs — may be reading only its first page
```

A reader that stops after the first page returns the same count every time, so the
count never shrinks and the health warning above stays silent. Four Workday sources
sat at exactly 20 rows in all of 27 runs while their boards held between 64 and
about 2,940 postings, and nothing said so. This block names a source when its last
five **successful** runs, this one included, all returned the same number of rows
and that number is one of the page sizes listings tend to come in (10, 12, 15, 16,
18, 20, 24, 25, 30, 36, 40, 48, 50, 60 or 100). The runs are counted from the
source's own health history, so a failed run does not count and a maintenance pass
(`retrofilter`) neither breaks a streak nor pads one.

It is a prompt to look, not a finding. A board that really holds 20 postings for
five runs will trip it, and the cost is one line. It checks every reader alike,
including the ones that walk to a stated total, so it also tests that guard. There
is no setting to silence it for one source; if a board is genuinely that size, one
different run ends the warning.

Where the blocks land, top to bottom, all under the funnel's closing totals and
all absent when they have nothing to say: failed sources, refused sources,
tombstoned sources, source health, empty sources, one-page sources, unreadable
pages, then the dry-run notice. None of them is a filter layer, none skips or
delists a source, and a source that drops everything at Layer 1 is not one of
them: that is a question across runs, and
[`source_yield`](#which-sources-never-pass-the-location-filter) answers it.

**Unreadable pages** get a third block, for a different question again — "could
the pages behind the listing be read?":

```
────────────────────────────────────────────────────
!  Unreadable pages: 3 sources had detail pages that could not be read
!  acme_jobs: 4 of 9 detail pages unreadable — those jobs are not experience-checked
!  contoso: 1 of 12 detail pages unreadable — those jobs are not experience-checked
!    2 jobs held back this run, location unchecked: page unreadable 1, fetch failed 1
!  fabrikam: 3 jobs held back this run, location unchecked: robots.txt refused 3
```

Nothing in the funnel looks wrong when a source's detail pages are shells: the
listing was fine and the jobs were kept. That is exactly why they need a line of
their own. The count is of pages that came back, so a request that failed is not
in either number. Those jobs were not checked for years or a PhD; they sit in
the review sheet marked `unchecked (page unreadable)` and are fetched again each
run until the page reads. The "held back" lines are the exception: a job whose
location only its page could settle (an empty field, a placeholder, or a
conditional city's hybrid check) is held back for the run when its page cannot
be read, whatever the reason: a shell, a failed fetch, a robots.txt refusal or
no URL at all. It is not in the sheet, it is not stored as rejected, and it is
tried again next run. A source can appear here for held-back jobs alone, as
`fabrikam` does. A failed fetch usually clears by itself. A robots.txt refusal
does not: it holds the same jobs back on every run until you exempt the host in
that source's `ignore_robots` list or decide the site means it.

### Why was something dropped?

Filtering 8,000 postings down to a handful is only trustworthy if you can check
what went in the bin. Every exclusion is recorded — the job, the layer, and the
exact rule that fired, down to which keyword, which seniority term, or which of
the location cases:

```bash
python -m job_scraper.drops
```

That prints the last run's exclusions grouped by rule, most frequent first — the
quickest way to see whether one over-eager keyword is costing you more than it
saves, and to tell whether a rule change helped. To see the individual postings:

```bash
python -m job_scraper.drops --show-drops
```

`--layer`, `--rule` and `--source` narrow either view; they match on a
case-insensitive substring, so `--rule locations` and `--layer seniority` both
work. `--drops-csv PATH` writes the matching rows out for a spreadsheet.

`--layer` matches the layer ids the log *stores*, never the display numbers the
reports print, so a bare number is refused rather than answered:

```
$ python -m job_scraper.drops --layer 3
--layer 3 is a display number, not a stored layer name. Did you mean --layer seniority? (layer 3 is stored as '1-seniority')
```

`python -m job_scraper.drops --help` lists all five pairs. The location cases
are named by their rule rather than their layer, so narrowing to those is
`--rule locations`, not `--layer locations`.

Reading the log costs nothing and neither does writing it: it is built entirely
from titles and metadata already fetched during the run, and never opens a
detail page. The log keeps the last `--keep-drop-runs` runs (default 10) so it
cannot grow forever.

### Would loosening that rule help?

The drop log says what a rule *did*. Whether changing it would be an improvement
is a different question, and guessing at it is how a filter ladder quietly stops
matching what you want. Label a set of postings by hand and replay the ladder
over them:

```bash
python -m job_scraper.eval
```

Read-only and entirely offline — it opens no detail page and makes no HTTP
request of any kind. It reads a gold set from `data/curated/labels.csv` (columns
`dedupe_key, title, company, source_name, location, label`, where `label` is
`review` or `discard`; the file is yours to build and is gitignored), replays the
same filter functions the pipeline uses, and
reports precision, recall and F-beta (weighted towards recall by default), a
confusion matrix, a per-layer table, and **every posting you wanted that a rule
dropped**, named, with the rule that killed it.

```bash
python -m job_scraper.eval --compare job_scraper/config /path/to/edited/config
```

Scores two config directories and diffs them: which postings change side, which
rule used to fire, and the precision/recall delta. The workflow is to copy
`job_scraper/config/`, edit the copy, and compare — never to edit the live rules
and hope you remember the old numbers.

**The "rules that cost wanted jobs" table reports attribution, not marginal
cost.** A rule is credited with a drop when it is the *first* one to match, so
removing it changes nothing at all if something further down the ladder catches
the same posting anyway. Measured properly — remove one keyword, re-run, diff —
only 38 of the 112 keywords on the pre-prune list changed any verdict, and three
of the ones the table named as expensive changed none. Two rules can also mask
each other exactly, so that removing either one alone measures zero and removing
both measures the real cost. **Never prune straight from the printed table.**
Remove the rule, re-run, and diff.

Layers 4 and 5 are not replayed — one is review history rather than a rule, the
other needs a detail page the harness will not fetch — so the recall it reports
is an upper bound.

## Input files

### `job_scraper/config/sources.yaml`

The list of career pages to scrape. Gitignored — copy
`sources.example.yaml` to create it.

```yaml
sources:
  - name: canonical
    url: https://job-boards.greenhouse.io/canonical
    strategy: static
  - name: slack
    url: https://salesforce.wd12.myworkdayjobs.com/Slack
    strategy: dynamic
```

| Field | Meaning |
| --- | --- |
| `name` | Identifier for the source. **Must match a key in `job_scraper/extractors/registry.py`** — a source with no registered extractor is skipped with a log line. |
| `url` | The career page or job board to fetch. A Workday `url` may carry the listing's own filter query, as the listing shows it once a filter is ticked (`?locationCountry=<id>`). The reader sends it to Workday as that filter and fails the source if the response does not show it applied. airbus has one because its unfiltered board is past the 2,000 postings Workday will count, which the reader refuses; its filter narrows it to one country, well below that. A SuccessFactors `url` (dsv) may carry the search form's country facet (`?optionsFacetsDD_country=<CC>`); the reader sends it on every page and fails the source if any row's country differs or none names one. dsv has two, `dsv` (Sweden) and `dsv_denmark`, because its unfiltered board is about 230 pages of postings from every country and the guard checks one country per source. |
| `strategy` | `static` for plain HTTP, `dynamic` to render the page in headless Chromium first. Use `dynamic` when the jobs only appear after JavaScript runs. It also chooses how each posting's detail page is fetched, which is why the Workday sources stay `dynamic` although their reader takes the listing from Workday's JSON rather than the rendered page, and why a Workable source is `dynamic` too: its detail page is a JavaScript shell to a plain fetch. |

The example ships nine entries chosen to exercise a different extractor each.
SuccessFactors, HiBob, Jobylon and Pinpoint have no example entry. A Pinpoint
source's `url` is the board (`https://<board>.pinpointhq.com`), not an
employer's page that embeds it: the reader refuses any other host.

### `job_scraper/config/rules.json`

What counts as a job you want. Gitignored — copy `rules.example.json` to create
it.

```json
{
  "include_keywords": [],
  "exclude_keywords": [],
  "locations": ["Berlin", "Amsterdam", "London"],
  "conditional_locations": ["Munich", "Paris"],
  "conditional_location_keywords": ["hybrid"],
  "remote_keywords": ["remote", "anywhere"],
  "non_place_locations": ["EMEA", "Worldwide", "home base", "Sweden"],
  "remote_regions": ["<a region that includes you>"],
  "match_in": "title_and_description",
  "seniority_filter_enabled": true,
  "seniority_exclude_titles": ["Senior", "Lead", "Director"]
}
```

| Key | Meaning |
| --- | --- |
| `include_keywords` | A job must contain at least one of these. Empty list = no keyword requirement. Leave it empty for now: the store does not keep the department and snippet a run matches on, so the end-of-run re-filter would permanently reject jobs the run admitted (OP5 in [docs/OPTIONAL-PLAN.md](docs/OPTIONAL-PLAN.md) fixes that). |
| `exclude_keywords` | A job containing any of these is rejected outright. |
| `locations` | A job's `location` field must contain one of these. Empty list = no location requirement. |
| `conditional_locations` | Cities admitted **only** for hybrid roles — see below. Empty list = feature off. |
| `conditional_location_keywords` | What makes a `conditional_locations` job qualify. Matched as word prefixes, so `hybrid` also covers `hybridarbete`. An offer of remote work "to some extent" (Swedish, English, Danish or German) also counts, built in. Empty list makes `conditional_locations` inert. |
| `remote_keywords` | Words that mark a job as location-independent — see the caveat below. |
| `non_place_locations` | Regions and bare country names that name no specific place — see below. Empty or absent = only the shapes recognised in code. |
| `remote_regions` | Regions that include where you live. A remote or home-based role across one of them is admitted — see below. Empty or absent = every regional field is settled by layer 5 instead. |
| `match_in` | `title_and_description` (title, snippet, department and location) or `title_only`. |
| `seniority_filter_enabled` | Turns layer 3 on or off. |
| `seniority_exclude_titles` | Whole-word matches against the title. `"Lead"` will not match `"Leadership"`. |

**Conditional locations.** For a city that is too far to commute to daily but
workable a couple of days a week, put it in `conditional_locations` instead of
`locations`. Such a job is admitted only if a `conditional_location_keywords`
term appears in its title *or its description*. Since extractors never see the
description, the check runs in two stages: the location filter admits the job
provisionally, and layer 5 — which already fetches the detail page — confirms it
against the body text, so no extra HTTP requests are made. Unlike the rest of
layer 5 this **fails closed**: if the description can't be fetched, the job is
dropped, because a conditional location is out of range by default. A
confirmation earned from a detail page is stored on the posting's own row, so a
confirmed posting is skipped on later runs like any other stored one; only a
conditional-city posting that has never been confirmed is re-checked.

**Unresolvable and empty locations.** Plenty of listing pages never name the
duty station: the field says `2 Locations`, `Multiple locations`, `Home base -
EMEA`, just a country, or nothing at all. That is not a city that failed to match your list — there is nothing on
the page to match — so judging it against `locations` throws the job away
unread. Such a field is instead admitted provisionally and settled by layer 5
against the fetched description, exactly as a conditional location is, and it
**fails closed** in the same way: if the description names none of your
`locations`, the job is dropped. The `"N locations"` and `"Multiple locations"`
shapes and the home-base wording (`Home base`, `Home based`, `home-based`) are
recognised without configuration; `non_place_locations` is where you add the
regions and countries no code list could guess. A value that combines the two,
like `Home base - EMEA`, needs `EMEA` in the list — the wording alone is not
enough, because what is left over is still a name this filter has to judge.
Terms are matched whole-word and case-insensitively against each segment of the
field, and a segment still counts as a place if anything is left once they are
struck out — `Barcelona, Spain` is Barcelona, not a placeholder. An empty field
is settled the same way, and dropped if the description names none of your
`locations`. It costs no extra fetch, because every new job's page is read for
its years anyway.

The price is a detail fetch for placeholder jobs that used to cost nothing,
mostly on the first run after switching it on: a job dropped this way is stored
as rejected and skipped thereafter, so the load falls back to newly posted jobs.

**Home-based, worldwide and regional roles.** A role that is not in one place
counts as remote, but only where it is open to you. `Remote`, `Fully Remote`,
`Home based`, `Worldwide` and `Home based - Worldwide` are admitted outright,
with no configuration, and so is a remote option that names worldwide, global
or international beside another place (`US - Remote; Global - Remote`,
`United States + International (Remote)`). A home-based or remote role across a
region in `remote_regions` is admitted too: `Home based - <region>`,
`<region> - Remote` or `Remote | <region>`, once that region is in the list.
Remote anywhere else is not: `Germany - Remote` is admitted only if `Germany`
is in `remote_regions`. A country named in a field is matched as itself, so a
broader region such as a continent does not cover it. List the countries too. So is a field that offers
such an option beside an office city, like `Home based - <region>; Office Based -
London`, since the home-based option is open to you whichever office is named. A region
on its own, with no remote or home-based wording anywhere in the job, is still
settled by layer 5 like a bare country, because it may just hold an office. So
is a home-based region that is not in your list. Fields are split into options
on `|`, `/`, `;` and line breaks, and each option is read on its own.

**The remote caveat.** A bare remote tag beside a named place is that place.
Some job boards tag every single posting `Remote | <duty station>`, so treating
"remote" as "location doesn't matter" would let the entire board through.
`Remote` and `Remote | Home Based - May require travel` pass; `Remote | Nairobi`
is rejected, because Nairobi is a real duty station and it isn't in your
`locations`. A bare `Home Based | Nairobi` is read the same way.

**An empty field whose page says remote.** An empty location is settled by its
detail page naming one of your `locations`, or by the page saying the job is
remote where you can work. Only two things count as saying so: Workday's own
label `remote type Fully Remote`, and an employer's `Location:` line that names
worldwide, global or international, or one of your `remote_regions`
(`Location: Global, Remote`). A bare `Location: Remote` does not count there,
and neither does prose about remote places.

### `job_scraper/config/title_exclude_keywords.csv`

Role types to drop on sight, matched against the title only.

```csv
keyword,match
design,prefix
tax,word
```

| `match` | Behaviour |
| --- | --- |
| `word` | Whole word. `sales` drops "Sales Manager" but not "Salesforce Admin". |
| `prefix` | Word start. `design` drops "Designer" and "Design Lead". |
| `contains` | Anywhere inside a word. `techniker` drops "Prüftechniker" and "Technikerin". For a family word German, Swedish and Danish put at the end of a compound. Use it only for a long, distinctive keyword. |

Anything other than `prefix` or `contains` is treated as `word`.

### `data/curated/blocklist.csv` — legacy, not read

**Nothing reads this file any more.** A posting you have rejected is recorded on
its own row in the store, and layer 4 keeps it out of every future run from
there — see [Reviewing what it found](#reviewing-what-it-found). This CSV is how
that was recorded before the store existed, and it is kept only so an existing
one can be carried across, once:

```bash
python -m job_scraper.tools.import_blocklist
```

The routine that wrote it blocklisted *every* posting it surfaced, so a row here
means "already seen" rather than "rejected", and that is the status each row is
imported as. The file is only ever read, never modified, and re-running the
import changes nothing once the rows are in. With no such file, skip this
entirely — a fresh setup has nothing to import.

## Output files

Everything under `data/` is generated and gitignored, apart from `data/curated/`,
which is hand-maintained. A run does not need `data/curated/`, but nothing can
regenerate it either: the two source lists and the gold set exist only there, so
back it up and never delete it. Deleting the rest costs you the run history, the
dedupe state and every review decision you have recorded.

### `data/jobs.sqlite3`

The store, and the one file here that nothing can regenerate. It holds one row
per posting, keyed on a canonical form of its URL, plus the run history, each
source's health per run, the drop log, and the row numbers of the last export.

Nothing is ever deleted from it. A posting you reject keeps its row and its
history, and a posting that has disappeared from its career page is marked
`delisted` rather than removed — that is what lets the archive sheet below show
you everything the scraper has ever seen.

### `data/jobs.xlsx`

The one you actually read. Two sheets:

- **Jobs** — the postings you have not reviewed yet, and nothing else:
  `#`, `source_name`, `title`, `location`, `score`, `score_reasoning`,
  `score_flags`, `experience_level`, `detail_url` and `apply_url`, with a frozen header row, real
  clickable links, and rows from the **two most recent runs filled light green**
  so new postings stand out. The three `score` columns stay empty unless you
  run the optional scoring stage; when they are filled, the sheet is sorted
  best score first. The `#` column is the row number the review commands take
  (see below); it is the same number Excel shows down the left-hand side, and
  unlike Excel's it stays with its posting if you sort the table.
- **Archive** — every posting ever stored, whatever its status, with
  `first_seen` and `last_seen`. Nothing is hidden from you: a posting that has
  left the Jobs sheet is here.

`python -m job_scraper.run --show-all` puts every posting on the Jobs sheet too,
with a `status` column, when you want to review something you have already dealt
with.

Regenerated from scratch on every run.

### `data/jobs_sources.csv`

```csv
source_name,listing_url
```

Which sources were scraped successfully this run. Nothing reads it. To spot a
source that has started failing, read the run summary's Failed sources block,
which names each one and its error.

## Reviewing what it found

Open `data/jobs.xlsx`, read the Jobs sheet, then record what you decided. Every
command below takes the row numbers from the sheet's `#` column, and none of
them deletes anything — a reviewed posting keeps its row and its history in the
store, it just stops being offered to you.

```bash
python -m job_scraper.review --seen-all
```

"I have read all of these." The next run's Jobs sheet then shows only postings
stored after this point. This is the command that replaced
`scripts/scrape_and_blocklist.sh`.

```bash
python -m job_scraper.review --shortlist 4 7 --reject 5 9-12
```

Record a decision on individual rows. Ranges like `9-12` are inclusive and mix
freely with single numbers. Each row acted on is echoed back with its title, so
a mistyped number is visible immediately; if any number is not on the current
sheet, nothing at all is applied.

```bash
python -m job_scraper.review --shortlist 4 --reject-all
```

The two-decision workflow: shortlist what you want, reject everything else on
the sheet in one go. `--reject-all` only ever touches unreviewed postings, so
decisions recorded earlier are safe. Note that rejection is permanent by design
— nothing automatic brings a rejected posting back — so if a posting might
interest you later, `--seen-all` is the gentler sweep.

All of these regenerate `jobs.xlsx` afterwards, which **renumbers the rows** — reopen the
file before using row numbers again, or pass `--no-export` to keep the numbers
you are reading valid across several commands. `--show-all` regenerates it with
every posting on the Jobs sheet.

## Maintenance commands

**All of these read their arguments before they do anything.** `--help` prints
what the command does and exits; anything else it does not recognise exits
non-zero having changed nothing. That matters more than it sounds: a command
with no argument parser runs immediately, whatever you typed after it, and
`blocklist_all --help` once did exactly that and cost a record of which
postings were unreviewed. None of them ever deletes a row, but the first two
change review state, so read before running.

```bash
python -m job_scraper.tools.retrofilter --dry-run
python -m job_scraper.tools.retrofilter
```

Re-applies the current filters to the unreviewed postings already in the store,
without scraping and without any request. Run it after editing `rules.json` or
`title_exclude_keywords.csv`, or after a change to how experience is read, to
clear out rows that no longer qualify. Failing rows are marked `rejected`, never
deleted, and postings you have already reviewed are left alone — a rule change
must not silently rewrite a decision you made. `jobs.xlsx` is regenerated
afterwards.

**What it judges.** Title keywords, seniority, location, and the two things
Layer 5 reads from a description: years of experience and a required PhD. These
are re-read from the description the store already holds, with the same reading a
run uses. A row whose page could not be read, or that holds no description, is
left as it is, as is one at the 20,000-character storage cap, which may be a prefix. It does *not* re-judge a location or hybrid state that only a
run could read: a run also sees each posting's `raw_snippet` and `department`,
which the store does not keep, so such a row is passed through rather than
rejected on a guess. If the reading moves a row's level while the posting stays
(`unspecified` to `junior (<=2yr)`), the level is rewritten.

**`--dry-run`** prints every row that would be rejected and every level that
would change, and writes nothing: the store is rolled back and `jobs.xlsx` is not
touched. Read it before the real run.

Every rejection is logged to the drop log under a `refilter/` layer, in a run of
its own. `python -m job_scraper.drops --refilter` shows it; a bare `drops` still
shows the last scrape.

```bash
python -m job_scraper.tools.blocklist_all
```

**Deprecated** — this is `python -m job_scraper.review --seen-all` under an
older name: it marks every unreviewed posting as seen and regenerates
`jobs.xlsx`, which clears the review sheet. Still works, kept until the new
review flow is confirmed. Prefer `review --seen-all`.

```bash
bash scripts/scrape_and_blocklist.sh
```

**Deprecated.** Scrapes, then immediately marks everything the scrape found as
seen — before you have looked at it, so a run you never opened is
indistinguishable from one you reviewed. Use `python -m job_scraper.run`
followed by `python -m job_scraper.review --seen-all` once you have actually
read the sheet.

### Which sources never pass the location filter?

```bash
python -m job_scraper.tools.source_yield
python -m job_scraper.tools.source_yield --places 0 --db /path/to/a/copy.sqlite3
```

**Read-only.** It opens the store in SQLite's read-only mode, reads
`sources.yaml`, and writes nothing, edits no config and removes no source. It
never reads `rules.json`. For each configured source, over the drop log's last
ten scrape runs, it prints the source's `strategy` (a `dynamic` one costs a
browser render per fetch), its runs in `source_health` and in the window, rows
seen, rows that passed Layer 1, Layer 1 drops by rule, the rows ever stored and
the date of the last, its share of the drop log, and the distinct locations it
was dropped on, most frequent first (`--places N`, 0 for all). A row that
Layer 1 *deferred* (a conditional city, a placeholder, an empty field) counts as
a pass, even when Layer 5 later dropped it. Each source gets a class, with the
evidence beside it:

| class | meaning |
| --- | --- |
| **A** working | passed Layer 1 in the window, or has ever stored a row. A stored row is history, so such a source is never B. |
| **B** truthfully elsewhere | no pass, nothing ever stored, and every value it was dropped on is shaped like a place. Read the places to see it is a board of somewhere else. |
| **C** starved, not dead | no pass, but the location field cannot carry the verdict: a quarter or more of its drops are empty, a placeholder, a label, a grade or the title; one value on five or more postings; nothing listed at all; or every drop is one rule other than "city not on the list", which is a configuration question. Treat it as a bug report, never as B. |
| **D** too new to say | fewer than five scrape runs in the window (`--min-runs`). The line says which class its evidence points at so far. |

Before the classes it reconciles: every run's `L1 − N → M match your
criteria`, rebuilt from the per-source rows, so you can compare it with that
run's summary; for the latest run it also accounts for every pass (dropped on
the title, held back unverified, or sighted in the store). If the per-source
rows do not add up it says so and exits non-zero.

Removing a source is your edit to `sources.yaml`. Removing a B source changes
nothing in the spreadsheet, since none of its rows ever reached it.

### The curated source lists

```bash
python -m job_scraper.tools.sources list
python -m job_scraper.tools.sources check <url-or-name>
python -m job_scraper.tools.sources exclude <org> <url> <reason>
python -m job_scraper.tools.sources candidate add <org> <url> --blocker "..."
python -m job_scraper.tools.sources candidate promote <org>
python -m job_scraper.tools.sources candidate record-check <org> --blocker "..."
python -m job_scraper.tools.sources candidate recheck <org> --blocker "..." --last-checked YYYY-MM-DD --source-of-record "..."
python -m job_scraper.tools.sources candidate activate <org>
python -m job_scraper.tools.sources probe <url>
```

`probe` is the odd one out: it reads the lists and fetches the page, and writes
nothing. It is step 2 of [Adding a source](#adding-a-source), which describes
its report.

The two hand-maintained lists in `data/curated/` — `excluded_sources.yaml`,
the boards ruled out permanently, and `candidate_sources.yaml`, the ones still
to check — without opening either file. That is the point of the command: both
files were spreadsheet-shaped until SP1, and a spreadsheet application has
already eaten one of them.

`check` searches both lists **and** `sources.yaml`, and exits 1 when it finds
nothing, so `sources check <url> || echo "new"` works. Ask it before proposing
any source.

**Matching is by board, not by host.** `job-boards.greenhouse.io` carries six
different employers in `sources.yaml` today, `jobs.ashbyhq.com` three and
`apply.workable.com` two, so a host match would call a seventh Greenhouse
employer already tombstoned. The identity is the normalised host plus the path
segment that names the board; on a single-tenant host it is the host alone.

Every writing command is append-only. It refuses a board that is already on a
list rather than editing the entry, leaves a timestamped `.bak` beside the file
before touching it, and replaces the file through a temp file in the same
directory, so an interrupted write leaves the previous list readable.
`promote` and `activate` (below) are the only commands that remove anything —
moving a candidate to the tombstone means removing it from the candidates — and
`promote` backs up both files first. It writes
the tombstone before it removes the candidate, so if it is interrupted in
between, run the same `promote` again: it sees the board already tombstoned
under that name and finishes the move.

**`candidate record-check` only fills empty fields.** It is the one way to
record a blocker, category, `last_checked` date or ATS on a candidate that is
already listed — the migrated candidates arrived with all of them empty. If
any field you pass already holds a value it refuses the whole command and
changes nothing; it never replaces a value. `--source-of-record` is appended to
what is there with `; `, never substituted. It has no default date: give
`--last-checked` only when you know when the check happened. For the same
reason `candidate add --undated` records a candidate with no date, for a
finding recovered from a record rather than checked today.

**`candidate recheck` replaces a finding, and keeps the old one in
`source_of_record`.** Use it when a candidate has been checked again and is
still not a source. `--blocker`, `--last-checked` and `--source-of-record` are
all required, and there is no default date. It replaces `blocker` and
`last_checked`, and `ats` if you pass it. Before it does, it appends
`rechecked <date>: was blocker=..., last_checked=...` (plus `ats=...` when that
changes, and `null` for a value that was empty) and then your
`--source-of-record` text, so the entry keeps its own history. It never touches
the organisation, URL or category. It refuses, changing nothing, when the date
is earlier than the one recorded, when nothing would change, when the board is
tombstoned, when the board is already in `sources.yaml`, or when `sources.yaml`
is missing (it cannot tell whether the board is scraped).

**`candidate activate` refuses unless the board is in `sources.yaml`.** It
removes a candidate that is now scraped, and it needs proof: the candidate's
board, matched by board and not by name or host, must be an entry in
`sources.yaml`. Otherwise it refuses and names the board it looked for. A
missing `sources.yaml` is a refusal too. It prints the whole entry before
removing it, so the terminal holds a copy beside the `.bak` and the commit.
There is no `--force`.

If `data/curated/` is a git repository of its own (`git init` there; the outer
repository cannot see it, because everything under `data/curated/` is ignored
deny-by-default), each write is also committed to it, which is the only real
undo these files have. Only the YAML file is ever staged, never the `.bak`
copies. `--no-commit` skips it.

To convert the old CSV and XLSX lists once:

```bash
python scripts/migrate_curated_to_yaml.py --dry-run
```

Drop `--dry-run` to write. It leaves the old files exactly where they are and
never overwrites a YAML file: it checks both targets before writing either, and
if one already exists with different content it stops having written nothing.
Running it again after it has succeeded, or after it was interrupted halfway,
is safe: a YAML file already identical to what it would write is left alone.

**Until you migrate, the sources command refuses to run.** While
`excluded_sources.csv` or `candidate_sources.xlsx` exists without its YAML
replacement, every command except `--help` exits 1 and names the migration.
Otherwise it would read the tombstone as empty: `check` would call a
permanently excluded employer unknown, and `candidate add` would record it as a
new lead. Once the YAML files exist you may keep the old files or delete them;
either way the command works. Fields the old formats
never held — `excluded_on`, and every candidate field but the organisation and
the URL — are written as null rather than guessed: an invented `last_checked`
would defeat the point of recording one.

## Adding a source

Adding an employer is a routine: **check, probe, then act on the verdict** —
reuse a reader and capture its page, exclude the board, or record why it is not
a source yet. The commands are in [The curated source lists](#the-curated-source-lists).

**1. Check it is not already known.**

```bash
python -m job_scraper.tools.sources check <url>
```

`check` looks in the tombstone, the candidates list and `sources.yaml`, by board
rather than by host. If it prints `EXCLUDED`, stop: that board was ruled out for
good, and re-investigating it is exactly what the tombstone exists to prevent.
If it prints `CANDIDATE`, read the recorded `blocker`, `last_checked` and
`source_of_record` first — it may have been checked recently for the same
answer. `check` leaves out empty fields, so no `last_checked` line means the
date is **unknown**, not that nobody ever looked. `ACTIVE SOURCE` means there is
nothing to add.

**2. Probe it.**

```bash
python -m job_scraper.tools.sources probe <url>
```

`probe` answers "can this career page be scraped within this design?" It works
the first two rungs of the feasibility ladder and prints what it found, in
order:

1. the same three lists, by board — a tombstoned board stops the probe before
   anything is fetched, and a candidate's finding is printed before the first
   request;
2. `robots.txt` for the host, quoting the rule that decided and the User-Agent
   it was evaluated for;
3. the page, fetched plainly, and rendered in headless Chromium only if the
   plain page shows no postings: its size, and how many links and elements look
   like postings;
4. which of the eleven supported platforms it shows signs of — in the page, in
   what it loads, and in the redirect chain — and the board URL where one can
   be named;
5. each matching generic reader, run against that board through the normal
   fetcher, with its row count and three sample postings (title, location,
   `detail_url`), so a reader that parses the wrong thing is visible rather
   than merely counted;
6. whether the listing states a total or has a pager, and whether the rows
   read fall short of it — a walk that stops after page one looks like success
   otherwise;
7. a verdict: `reuse <extractor>`, `needs a new extractor`, or
   `not feasible — <which rung failed>`.

It fetches the way a scrape does: your User-Agent from `rules.json`, robots.txt
honoured, two requests at a time per host a second apart, and the response
cache. It **writes nothing** — not `sources.yaml`, not `registry.py`, not
`tests/fixtures/`. It exits 0 only on `reuse`. `--name` and `--company` set what
goes into the printed entry; a candidate's organisation is the default for
both, and a board already in `sources.yaml` keeps the `name` and `company`
it has there.

What it does not do: when neither the plain nor the rendered page shows any
postings and no platform is recognised, the remaining routes — a private API
behind the page, a third-party search index behind that — are judgement calls
about fragility, not something a command can decide. The probe says so and
points at the `probably_good` investigation in
[docs/REFACTOR-PLAN.md](docs/REFACTOR-PLAN.md), which is what looking at those
properly involves.

**3a. `reuse <extractor>`: add it, and capture its page.** The probe prints two
blocks. Paste the first under `sources:` in `sources.yaml` and the second into
`REGISTRY` in `job_scraper/extractors/registry.py`:

```python
"my_employer": partial(greenhouse.extract, source_name="my_employer"),
```

Then capture the page it reads, in the same sitting — a source with no saved
page has no golden test, and a reader bug stays invisible until a run comes
back short:

```bash
python scripts/capture_fixtures.py my_employer
```

(`--pages all` for a listing that paginates.) Add the fixture to
`FIXTURE_CASES` in `tests/fixture_cases.py` and pin its output in
`tests/test_extractors_golden.py`; `test_every_fixture_has_a_golden` fails
until you do. Try the source on its own with `--sources` pointing at a file
holding just that entry and `--dry-run`, and check the postings look like
postings. If the board was a candidate, remove it from the list:
`sources candidate activate <org>`.

**3b. `needs a new extractor`: write one.** The page carries job data that no
generic reader can read — or a generic reader reads only its first page. A
bespoke module has to earn its place, so it is a piece of work of its own.
The contract is:

```python
def extract(
    listing_url: str,
    fetch_text: Callable[[str], str],
    source_name: str,
) -> list[dict[str, Any]]:
```

Return one dict per posting with these keys: `source_name`, `title`, `location`,
`department`, `listing_url`, `detail_url`, `apply_url`, `raw_snippet`. Use the
`fetch_text` you were handed rather than calling `requests` yourself — it is what
routes `dynamic` sources through Playwright, and what puts plain-HTTP fetches
through the response cache. A listing that states a total must fail a short walk
rather than return it (`job_scraper/extractors/pagination.py`).
`greenhouse.py` is the shortest example (it reads the public Greenhouse API
instead of parsing HTML); `teamtailor.py` is a representative HTML-parsing one.
Then register it, add it to `sources.yaml` with `strategy` as the probe
reported, and capture and pin its page as in 3a.

**3c. `not feasible`: record the finding.** Decide whether it is not feasible
*for now* — a candidate with a blocker — or *by design* — a tombstone. Date the
finding with the day the probe ran. Which command depends on where the board
already is:

| The board is | For now | By design |
| --- | --- | --- |
| on neither list | `sources candidate add <org> <url> --blocker "..."` | `sources exclude <org> <url> "<reason>"` |
| a candidate with no finding yet | `sources candidate record-check <org> --blocker "..." --last-checked YYYY-MM-DD` | `sources candidate promote <org>` |
| a candidate with a finding | `sources candidate recheck <org> --blocker "..." --last-checked YYYY-MM-DD --source-of-record "..."` | `sources candidate promote <org>` |

`record-check` only fills empty fields; `recheck` replaces the finding and keeps
the old one in `source_of_record`. Never try `candidate add` or `exclude` on a
board that is already a candidate: both refuse, and neither refusal is a reason
to edit the file by hand.

## Tests

```bash
python -m pytest -q
```

1656 tests, about twenty seconds, no network access required.
`tests/test_filter_audit.py` holds the filter decisions the SP4b audit found
wrong. Each was pinned as a strict `xfail` and turned green when its fix
landed; none is left. Extractors are
tested against saved copies of the real pages they read, in `tests/fixtures/`:
each one must still parse to more than zero postings, and each is pinned to the
number of postings it produced when it was captured and to its first posting in
full, so a site redesign fails the build instead of quietly returning less.
Later postings are checked only for a title. `ruff check .` and
`ruff format --check .` are the other two gates, and CI runs all three.

To refresh a saved page after a site redesign:

```bash
python scripts/capture_fixtures.py <source_name>
```

A paginated source needs its whole walk, not its first page. That includes a
walk made by POST, like Workday's; each response is saved as JSON:

```bash
python scripts/capture_fixtures.py --pages all <source_name>
```

A capture runs inside the same politeness a real run does (SP4): it
identifies itself with the `contact_url` / `contact_email` from `rules.json`,
honours robots.txt with the same `ignore_robots` exemptions `sources.yaml`
declares, and waits its turn per host. A robots.txt refusal is reported as a
failed capture rather than a crash.

Captured pages go through a sanitiser first, which strips the inline
third-party config that a whole-page save would otherwise commit — except a
response recognised as XML, which is saved as-is: an HTML parser corrupts it
(SP4, found capturing Personio's feed). Every one of the twenty-six
extractors now has a saved page, down from thirteen uncovered before SP4:
SP4 covered the five generic ATS readers (Breezy, Lever, Personio,
SmartRecruiters, Workable), SP4d covered jobsinlund, SP6 covered the last
single-source readers, undp's reader went with its source, and SP6 retired
the Oatly and Coefficient Giving readers for the generic Teamtailor and Ashby
ones, and SP8 did the same for Norrsken's. SP9 added a reader for one
employer's own careers page, with its page, and SP10 a generic reader for the
Jobylon feed that a Swedish careers page fills its list from, covered by one
employer's capture (the next Jobylon customer's feed would test the layer
mappings, since which `layers_N` is the department is the customer's choice).
SP16 added a generic reader for HiBob career sites, which fill themselves from
the platform's public job-ad API; it is covered by one employer's capture.
A generic reader for Pinpoint boards followed, reading each board's public
`postings.json`, covered by one employer's capture as well. The probe does
not recognise Pinpoint yet, so a Pinpoint board probes as `needs a new
extractor`: look for a `<board>.pinpointhq.com` link on the rendered page.
Keeping fixtures current is SP6 of
[docs/SOURCES-PLAN.md](docs/SOURCES-PLAN.md), which superseded the refactor
plan's old Future work section.

## Scraping responsibly

This tool sends requests to other people's servers. Before pointing it at a new
site:

- **Fill in `contact_url` and `contact_email` in `rules.json`.** They become the
  User-Agent every request carries, which is what lets an administrator reach
  you instead of just blocking you. They live in `rules.json` rather than in the
  code because `rules.json` is gitignored, so your address stays out of a public
  repo. Left empty, every run warns and identifies itself as
  `job-scraper/0.1 (no contact configured)`.
- Check the site's terms of service. `robots.txt` is checked for you: each run
  reads it once per host and skips a source the site disallows, saying so. Where
  that answer is wrong for us — a blanket rule aimed at search engines, on a
  careers page the employer publishes and links to — set `ignore_robots` on that
  source in `sources.yaml`: `true` for the source's own host, or a list of hosts
  where the extractor reads from more than one (SmartRecruiters fetches its
  postings from `api.smartrecruiters.com`, not from the careers host in your
  config). Either way it exempts whole hosts, so it is a judgement about a site,
  not about one page. The refusal message names the host you need to list.
- Requests are capped at **two at a time per host, a second apart**
  (`DEFAULT_PER_HOST_REQUESTS` and `DEFAULT_HOST_DELAY` in
  `job_scraper/http.py`), and a site that states its own longer `Crawl-delay`
  gets it. Layer 5's ten detail workers (`_DETAIL_WORKERS` in
  `job_scraper/experience_filter.py`) are a cap on this tool, not on any one
  site: they mean ten different employers in parallel, not ten requests landing
  on one.
- A `429 Too Many Requests` is asked twice more: after the host's own
  `Retry-After` if it states one, otherwise twenty and then forty seconds later,
  each wait logged as a warning. A stated wait over two minutes, or a third 429,
  fails the source as before. Stored jobs are kept, and nothing is delisted.
  A run that meets them can therefore take a minute or more longer per page that
  drew one.
- Run it on a schedule measured in hours, not minutes. Job postings do not change
  that fast.

## Layout

| Path | What's in it |
| --- | --- |
| `job_scraper/` | `run.py` (CLI), `pipeline.py` (the run), the filter modules, `http.py`, `robots.py`, `urlutil.py`, `page_sizes.py`, `blocklist.py` (review statuses), `curated.py` and `probe.py` (the curated source lists, and the feasibility probe behind `sources probe`), plus the commands you run between scrapes: `review.py`, `drops.py`, `eval.py`, and `scoring.py` for the optional LLM stage |
| `job_scraper/config/` | your `sources.yaml`, `rules.json` and (for scoring) `profile.md` — all gitignored, created from the `.example` files — plus `title_exclude_keywords.csv` |
| `job_scraper/extractors/` | one module per site or ATS platform, wired up in `registry.py` |
| `job_scraper/storage/` | the SQLite job store (`db.py`) and the xlsx writer |
| `job_scraper/tools/` | maintenance commands |
| `data/` | generated output: `jobs.sqlite3` (the store), `jobs.xlsx`, `jobs_sources.csv`. All regenerable from a scrape except the store's own review history |
| `data/curated/` | hand-maintained, not regenerable and all gitignored: `excluded_sources.yaml` (boards ruled out for good) and `candidate_sources.yaml` (boards still to check), both written by `tools/sources.py` rather than by hand; the `labels.csv` gold set the eval harness reads; and the legacy `blocklist.csv`. Every one but `labels.csv` has a tracked `.example` twin |
| `scripts/` | the deprecated scrape-and-blocklist wrapper, the fixture-capture helper the tests are built from, `refresh_label_locations.py` (copies fixed locations into the gold set), and two one-offs: `migrate_curated_to_yaml.py` and `recover_skipped_sources.py` |
| `tests/` | pytest suite, plus `tests/fixtures/` — saved copies of the real career pages each extractor is tested against |
| `docs/` | `DECISIONS.md` (the living decisions log), `OPTIONAL-PLAN.md` (the one live plan), `SOURCES-PLAN.md` and `REFACTOR-PLAN.md` (the archives of the finished source-list work and refactor), and `AUDIT.md` and `AUDIT-SP.md` (independent reads of the code at the close of each) |

## How this is built and maintained

The interesting part of this repository is not the scraper — it is the paper
trail beside it. Seven documents, all public:

| File | What it is |
| --- | --- |
| [CLAUDE.md](CLAUDE.md) | The standing instructions any Claude Code session reads before touching this repo: the four priorities above, the design principles the code has drifted against before, what must never be touched, and the definition of done. |
| [docs/DECISIONS.md](docs/DECISIONS.md) | The living decisions log every session reads at the start: what was tried and rejected, with the measurement attached. Every package that lands a decision appends to it — it is the part of this paper trail that never closes. |
| [docs/OPTIONAL-PLAN.md](docs/OPTIONAL-PLAN.md) | The one live plan: the packages left when the source-list work closed, each parked with the trigger that makes it worth doing. |
| [docs/SOURCES-PLAN.md](docs/SOURCES-PLAN.md) | The archive of the source-list work that followed the refactor, closed on 2026-10-28 and shaped the same way: one package per session, a prompt written before the work, a result written after it. Read on demand, not at session start. |
| [docs/REFACTOR-PLAN.md](docs/REFACTOR-PLAN.md) | The archive of the finished twenty-six-package refactor: every package's prompt and result, kept for the full incident narratives behind a decision. No longer read at session start — its decisions log now lives in `docs/DECISIONS.md`. |
| [docs/AUDIT.md](docs/AUDIT.md) | An independent read of the finished code, checking every claim the plan makes against what is actually there rather than trusting the plan's own status table. Left as written, including the findings that were later fixed, apart from one line at its top pointing to its successor. |
| [docs/AUDIT-SP.md](docs/AUDIT-SP.md) | The same kind of read at the close of the source-list work. Its findings are triaged into `docs/OPTIONAL-PLAN.md`. |

Read `docs/DECISIONS.md` for the reasoning behind a specific rule — it is
distilled to what a later session would otherwise have to re-derive. Read
`docs/REFACTOR-PLAN.md` for the full story behind one: it records the mistakes
in full — a live store modified by accident, a private file staged into a
public repo, a golden test that passed on 9 of 37 postings — because a fix
without the reasoning behind it gets undone by the next person who finds it
odd. Its own Future work section is superseded by `docs/SOURCES-PLAN.md`, which
is closed in turn; what is left is in `docs/OPTIONAL-PLAN.md`.

## License

MIT — see [LICENSE](LICENSE).
