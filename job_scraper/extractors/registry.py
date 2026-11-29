"""Map `source.name` from YAML to extractor callables."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

from job_scraper import JobRecord
from job_scraper.extractors import (
    against_malaria,
    asana,
    ashby,
    bearingpoint,
    breezy,
    gfi_europe,
    giving_what_we_can,
    greenhouse,
    hibob,
    impactpool,
    jobsinlund,
    jobylon,
    jpal,
    lever,
    mammut,
    niras,
    personio,
    pinpoint,
    pure_earth,
    sida,
    smartrecruiters,
    successfactors_html,
    teamtailor,
    unops,
    workable,
    workday,
)

ExtractorFn = Callable[[str, Callable[[str], str]], list[JobRecord]]

REGISTRY: dict[str, ExtractorFn] = {
    # --- Greenhouse ---
    "wrike": partial(greenhouse.extract, source_name="wrike"),
    "canonical": partial(greenhouse.extract, source_name="canonical"),
    "givewell": partial(greenhouse.extract, source_name="givewell"),
    "give_directly": partial(greenhouse.extract, source_name="give_directly"),
    "urban_sports_club": partial(greenhouse.extract, source_name="urban_sports_club"),
    "dimagi": partial(greenhouse.extract, source_name="dimagi"),
    # --- Ashby ---
    "kognity": partial(ashby.extract, source_name="kognity"),
    "strava": partial(ashby.extract, source_name="strava"),
    "monday_com": partial(ashby.extract, source_name="monday_com"),
    # Coefficient Giving had a reader of its own for its WordPress careers page
    # until SP6 (2026-10-08); its roles were always Ashby links, so the board's
    # posting API is read directly, descriptions and workplace included.
    "coefficient_giving": partial(ashby.extract, source_name="coefficient_giving"),
    # --- Teamtailor ---
    "seven_perigee": partial(teamtailor.extract, source_name="seven_perigee"),
    "founders_pledge": partial(teamtailor.extract, source_name="founders_pledge"),
    "futurelearn": partial(teamtailor.extract, source_name="futurelearn"),
    "storytel": partial(teamtailor.extract, source_name="storytel"),
    "planted": partial(teamtailor.extract, source_name="planted"),
    "lifesum": partial(teamtailor.extract, source_name="lifesum"),
    # Oatly had a reader of its own until SP6 (2026-10-08), whose capture found
    # it blank on location and department for every posting. The generic reader
    # read the same page correctly; the store adds the /en-GB/ locale itself.
    "oatly": partial(teamtailor.extract, source_name="oatly"),
    "wwf_sweden": partial(teamtailor.extract, source_name="wwf_sweden"),
    # Norrsken read its own page's Teamtailor widget until SP8 follow-up; the
    # board behind the widget is plain Teamtailor and reads the same one card.
    "norrsken": partial(teamtailor.extract, source_name="norrsken"),
    # --- Lever API ---
    "wave": partial(lever.extract, source_name="wave", org_slug="waveapps"),
    # --- Workday (Playwright) ---
    "slack": partial(workday.extract, source_name="slack"),
    "busuu": partial(workday.extract, source_name="busuu"),
    "airbus": partial(workday.extract, source_name="airbus"),
    "path": partial(workday.extract, source_name="path"),
    "irc": partial(workday.extract, source_name="irc"),
    # --- Workable ---
    "nutrition_international": partial(workable.extract, source_name="nutrition_international"),
    "simprints": partial(workable.extract, source_name="simprints"),
    # --- Breezy HR ---
    "new_incentives": partial(breezy.extract, source_name="new_incentives"),
    # --- HiBob ---
    "pas_normal_studios": partial(hibob.extract, source_name="pas_normal_studios"),
    # --- Playwright (site-specific) ---
    "asana": partial(asana.extract, source_name="asana"),
    # --- Personio ---
    "outdooractive": partial(personio.extract, source_name="outdooractive"),
    # --- Custom HTML ---
    "against_malaria_foundation": partial(
        against_malaria.extract, source_name="against_malaria_foundation"
    ),
    "mammut": partial(mammut.extract, source_name="mammut"),
    "unops": partial(unops.extract, source_name="unops"),
    "jpal": partial(jpal.extract, source_name="jpal"),
    "giving_what_we_can": partial(giving_what_we_can.extract, source_name="giving_what_we_can"),
    "gfi_europe": partial(gfi_europe.extract, source_name="gfi_europe"),
    # --- SAP SuccessFactors (HTML / static) ---
    "dsv": partial(
        successfactors_html.extract,
        source_name="dsv",
        page_step=10,
        base_search_url="https://jobs.dsv.com/search/",
    ),
    # The same board, one country at a time (SP17b): the country facet on each
    # source's `url` is what narrows it, and the reader checks every row against it.
    "dsv_denmark": partial(
        successfactors_html.extract,
        source_name="dsv_denmark",
        page_step=10,
        base_search_url="https://jobs.dsv.com/search/",
    ),
    "novo_nordisk": partial(
        successfactors_html.extract,
        source_name="novo_nordisk",
        page_step=100,
        base_search_url="https://careers.novonordisk.com/search",
    ),
    "coloplast": partial(
        successfactors_html.extract,
        source_name="coloplast",
        page_step=25,
        base_search_url="https://careers.coloplast.com/search/",
    ),
    # --- SAP SuccessFactors (Playwright; the rendering fetcher comes from
    # sources.yaml's `strategy: dynamic`, not from here) ---
    #
    # ISS: AJAX infinite scroll. Tetra Pak: a career-site-builder front end that
    # fills itself from /services/recruiting — which their robots.txt disallows,
    # and WP10's check duly refused, leaving the source failing every run. The
    # postings are all on /search/, which robots.txt allows, so this reads the
    # page a visitor sees instead of the endpoint they asked crawlers to leave
    # alone. The location filter lives in the URL, as it did in the old module's
    # request body. Its front end ignores `startrow` and pages by a zero-based
    # `pageNumber` (2026-11-20, the first run whose listing needed a second page).
    # `sortBy=date` is its "Most Recent" option: the default "Most Relevant"
    # ties every posting on an empty search, and run 48 got a page two that
    # repeated a row of page one, so one posting was on neither (2026-11-28).
    "tetrapak": partial(
        successfactors_html.extract,
        source_name="tetrapak",
        page_step=10,
        base_search_url="https://jobs.tetrapak.com/search/?q=&locationsearch=Sweden&sortBy=date",
        page_param="pageNumber",
    ),
    "iss": partial(
        successfactors_html.extract,
        source_name="iss",
        page_step=20,
        base_search_url="https://jobs.issworld.com/search/",
    ),
    # --- Jobsinnetwork ---
    "jobsinlund": partial(jobsinlund.extract, source_name="jobsinlund"),
    # --- Impactpool (NGO/UN aggregator) ---
    "impactpool": partial(impactpool.extract, source_name="impactpool"),
    # --- OECD (SmartRecruiters) ---
    "oecd": partial(smartrecruiters.extract, source_name="oecd", org_slug="OECD"),
    "wwf_us": partial(
        smartrecruiters.extract, source_name="wwf_us", org_slug="WorldWildlifeFundInc1"
    ),
    "deloitte_nordic": partial(
        smartrecruiters.extract, source_name="deloitte_nordic", org_slug="DeloitteNordic"
    ),
    "ramboll": partial(smartrecruiters.extract, source_name="ramboll", org_slug="Ramboll3"),
    # --- Sida ---
    "sida": partial(sida.extract, source_name="sida"),
    # --- NIRAS (dynamic) ---
    "niras": partial(niras.extract, source_name="niras"),
    # --- BearingPoint Sweden ---
    "bearingpoint_sweden": partial(bearingpoint.extract, source_name="bearingpoint_sweden"),
    # --- Axis Communications (Workday, dynamic) ---
    "axis_comms": partial(workday.extract, source_name="axis_comms"),
    # --- Pure Earth (own careers page, static) ---
    "pure_earth": partial(pure_earth.extract, source_name="pure_earth"),
    # --- PwC Sweden (Jobylon feed, static) ---
    # --- Pinpoint (public postings.json, static) ---
    # LEEP's own opportunities page is a Framer site that fills itself from
    # this feed in the browser; the feed carries the full posting text.
    "leep": partial(pinpoint.extract, source_name="leep"),
    "pwc_sweden": partial(
        jobylon.extract,
        source_name="pwc_sweden",
        feed_url="https://feed.jobylon.com/feeds/f2bec1d5-600b-4990-80f7-6e0c3ffcfa4b/?format=json",
    ),
}


def get_extractor(name: str) -> ExtractorFn | None:
    return REGISTRY.get(name)
