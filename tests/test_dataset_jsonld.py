"""The hurricane page's Dataset JSON-LD meets Google's Dataset structured-data guidelines (read 2026-11-25:
developers.google.com/search/docs/appearance/structured-data/dataset).

Required: name, description (50 to 5000 characters). Recommended and checked here: url, identifier (the DOIs),
sameAs, license (a URL to a specific licence version), creator (Person with an ORCID sameAs), temporalCoverage (ISO
8601 interval), spatialCoverage, distribution (DataDownload with contentUrl, required, and encodingFormat),
isAccessibleForFree, version, includedInDataCatalog, keywords, variableMeasured. The site's own CSV download must exist.
"""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BUILD_PYTHON = sys.executable if importlib.util.find_spec("jinja2") else (shutil.which("python") or sys.executable)
NEEDED = ["build.py", "figures.py", "page_guard.py", "report.py", "report_charts.py", "site_extras.py", "logo.py", "site.yaml", "templates", "static", "content", "demos/results/osha_audit.json"]
CONCEPT_DOI = "10.5281/zenodo.24477809"


TEST_VERSION_DOI = "10.5281/zenodo.99999999"  # a stand-in, only in the temporary copy's site.yaml


def build_site(tmp_path_factory, version_doi=None):
    work = tmp_path_factory.mktemp("site")
    for name in NEEDED:
        src, dst = ROOT / name, work / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
    if version_doi:
        y = (work / "site.yaml").read_text(encoding="utf-8")
        # whatever site.yaml holds (empty, or the real DOI once set), the copy gets the stand-in (2026-12-01)
        y2 = re.sub(r'^hurricane_version_doi: "[^"]*"', f'hurricane_version_doi: "{version_doi}"', y, count=1, flags=re.M)
        assert y2 != y or version_doi in y, "site.yaml has no hurricane_version_doi line"
        (work / "site.yaml").write_text(y2, encoding="utf-8")
    subprocess.run([BUILD_PYTHON, "build.py"], cwd=work, check=True, capture_output=True)
    html = (work / "dist" / "analysis" / "when-the-network-goes-dark" / "index.html").read_text(encoding="utf-8")
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        data = json.loads(block)
        for item in data.get("@graph", [data]):
            if item.get("@type") == "Dataset":
                return work, item, html
    pytest.fail("no Dataset in the page's JSON-LD")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    work, item, _ = build_site(tmp_path_factory)
    return work, item


def test_version_doi_from_site_yaml(tmp_path_factory):
    """Round 2 (2026-11-28): the version DOI is set only in site.yaml after Zenodo mints it. Unset, the page cites the
    concept DOI with the version; set, the page, the How to cite box and the JSON-LD show it."""
    work_dir, d, html = build_site(tmp_path_factory, TEST_VERSION_DOI)
    assert TEST_VERSION_DOI in {i["value"] for i in d["identifier"]}
    assert f"https://doi.org/{TEST_VERSION_DOI}" in d["sameAs"]
    # 4.0.1: the sentence is in the Methods page's Reproduce paragraph; when the DOI belongs to an earlier version than
    # the page's data version (site.yaml: hurricane_version_doi_version), it names that version
    methods = (work_dir / "dist" / "analysis" / "when-the-network-goes-dark" / "methods" / "index.html").read_text(
        encoding="utf-8")
    assert re.search(r"(Its|Version [\d.]+'s) own DOI is <a href=\"https://doi.org/" + re.escape(TEST_VERSION_DOI),
                     methods)
    assert "@@VERSIONDOI@@" not in html


def version_doi_set() -> bool:
    return bool(re.search(r'^hurricane_version_doi: "[^"]+"', (ROOT / "site.yaml").read_text(encoding="utf-8"), re.M))


def test_required(built):
    _, d = built
    assert d["name"].strip()
    assert 50 <= len(d["description"]) <= 5000


def test_identity_and_licence(built):
    _, d = built
    dois = {i["value"] for i in d["identifier"] if i.get("propertyID") == "DOI"}
    assert CONCEPT_DOI in dois and len(dois) == (2 if version_doi_set() else 1)  # concept, and the version's once set
    assert d["url"] == f"https://doi.org/{CONCEPT_DOI}"
    assert re.fullmatch(r"https://creativecommons\.org/licenses/by/4\.0/?", d["license"])  # a specific version
    assert d["isAccessibleForFree"] is True and re.fullmatch(r"\d+\.\d+\.\d+", d["version"])
    assert d["includedInDataCatalog"]["name"] == "Zenodo"


def test_creator_has_orcid(built):
    _, d = built
    c = d["creator"]
    assert c["@type"] == "Person" and re.fullmatch(r"https://orcid\.org/\d{4}-\d{4}-\d{4}-\d{3}[\dX]", c["sameAs"])


def test_coverage(built):
    _, d = built
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}/\d{4}-\d{2}-\d{2}", d["temporalCoverage"])
    assert len(d["spatialCoverage"]) == 10 and all(p["@type"] == "Place" for p in d["spatialCoverage"])
    assert d["keywords"] and d["variableMeasured"]


def test_distribution(built):
    work, d = built
    assert all(x["@type"] == "DataDownload" and x["contentUrl"] and x["encodingFormat"] for x in d["distribution"])
    formats = {x["encodingFormat"] for x in d["distribution"]}
    assert "text/csv" in formats  # the archive's zip has a URL only once its Zenodo record exists (round 2)
    csv = next(x for x in d["distribution"] if x["encodingFormat"] == "text/csv")
    path = csv["contentUrl"].replace("https://thresholddatasciences.com", "")
    assert (work / "dist" / path.lstrip("/")).is_file()


def test_keywords_one_by_one_and_lcsh_subjects(built):
    """5.0.0 (the FAIR gaps): each keyword is its own entry (F-UJI read one comma-joined string from Zenodo's record),
    and the archive's Library of Congress Subject Headings (manifest/subjects.csv in the hurricane project, each
    checked on id.loc.gov) are DefinedTerms in about and in keywords."""
    _, d = built
    words = [k for k in d["keywords"] if isinstance(k, str)]
    assert len(words) >= 2 and all("," not in k for k in words), words
    about = d["about"]
    assert about and all(t["@type"] == "DefinedTerm" and t["inDefinedTermSet"]["name"] ==
                         "Library of Congress Subject Headings" for t in about)
    assert all(re.fullmatch(r"http://id\.loc\.gov/authorities/subjects/sh\d+", t["url"]) and t["@id"] == t["url"]
               and t["url"].endswith(t["termCode"]) for t in about)
    assert [t for t in d["keywords"] if isinstance(t, dict)] == about
    subjects = ROOT / "hurricane-resilience" / "manifest" / "subjects.csv"
    if subjects.exists():  # the private project beside the site
        import csv
        rows = list(csv.DictReader(subjects.open(encoding="utf-8")))
        assert [(t["name"], t["url"]) for t in about] == [(r["term"], r["identifier"]) for r in rows]
