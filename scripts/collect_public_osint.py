#!/usr/bin/env python3
"""Collect and index public, attributable court and law-enforcement records.

This script intentionally excludes personal contact discovery, account enumeration,
credential attacks, private data, and live-location tracking.
"""
import hashlib
import json
import re
import subprocess
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

OUT = Path("research-output")
OUT.mkdir(exist_ok=True)

SOURCES = {
    "fbi_wanted_profile.html": {
        "url": "https://www.fbi.gov/wanted/topten/satinderjeet-singh",
        "kind": "official_agency_profile",
    },
    "fbi_announcement.html": {
        "url": "https://www.fbi.gov/contact-us/field-offices/losangeles/news/fugitive-satinderjeet-singh-also-known-as-goldy-brar-wanted-for-rico-conspiracy-targeted-kililings-extortion-and-narcotics-offenses-added-to-the-fbis-list-of-ten-most-wanted-fugitives",
        "kind": "official_agency_announcement",
    },
    "doj_operation_hard_ball.html": {
        "url": "https://www.justice.gov/usao-cdca/pr/international-crackdown-india-based-organized-crime-gangs-results-24-arrests-us-canada",
        "kind": "official_prosecutor_announcement",
    },
    "winnipeg_police_notice.html": {
        "url": "https://winnipegfiles.upanupstudios.com/police/community/news-releases/2026-11-19-public-assistance-requested-locating-canadas-most-wanted-fugitive-major-reward-offered",
        "kind": "official_police_notice",
    },
    "bishnoi_indictment.pdf": {
        "url": "https://courthousenews.com/wp-content/uploads/2026/07/united-states-vs-bishnoi-indictment.pdf",
        "kind": "public_copy_of_federal_indictment",
    },
}

PDF_TERMS = [
    "SATINDERJEET SINGH", "SATINDERJIT SINGH BRAR", "GOLDY BRAR",
    "COUNT ONE", "COUNT SIX", "COUNT SEVEN", "COUNT NINE",
    "H.S.N.", "UC-1", "RICO", "controlled substances",
    "extortion", "conspiracy",
]
HTML_TERMS = [
    "Satinderjeet Singh", "Goldy Brar", "aliases", "reward",
    "indictment", "arrest warrant", "RICO", "extortion",
    "Winnipeg Police Service", "First-Degree Murder",
    "Conspiracy to Commit Murder", "Operation Hard Ball",
]

class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth:
            cleaned = " ".join(data.split())
            if cleaned:
                self.parts.append(cleaned)

def fetch(url, path):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "PublicRecordsResearch/1.1 (+public-records indexing)"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read()
        content_type = response.headers.get("Content-Type", "")
        final_url = response.geturl()
    path.write_bytes(data)
    return {
        "url": url,
        "final_url": final_url,
        "file": str(path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "content_type": content_type,
    }

def html_text(path):
    parser = TextExtractor()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()

def excerpts(text, terms, radius=220, limit=3):
    found = []
    lowered = text.casefold()
    for term in terms:
        start = 0
        while len(found) < limit:
            index = lowered.find(term.casefold(), start)
            if index < 0:
                break
            left = max(0, index - radius)
            right = min(len(text), index + len(term) + radius)
            snippet = text[left:right].strip()
            if snippet and snippet not in found:
                found.append(snippet)
            start = index + len(term)
            break
        if len(found) >= limit:
            break
    return found

def main():
    records = []
    html_observations = []
    for filename, source in SOURCES.items():
        record = fetch(source["url"], OUT / filename)
        record["kind"] = source["kind"]
        records.append(record)
        if filename.endswith(".html"):
            text = html_text(OUT / filename)
            (OUT / (filename[:-5] + ".txt")).write_text(text + "\n", encoding="utf-8")
            html_observations.append({
                "file": filename,
                "kind": source["kind"],
                "url": source["url"],
                "excerpts": excerpts(text, HTML_TERMS),
            })

    pdf = OUT / "bishnoi_indictment.pdf"
    txt = OUT / "bishnoi_indictment.txt"
    subprocess.run(["pdftotext", "-layout", str(pdf), str(txt)], check=True)
    pages = txt.read_text(encoding="utf-8", errors="replace").split("\f")

    report = [
        "# Public-records research bundle: Satinderjeet Singh (Goldy Brar)", "",
        "- Retrieved UTC: " + datetime.now(timezone.utc).isoformat(),
        "- Scope: publicly accessible FBI, U.S. Department of Justice, Winnipeg Police, and court-document sources.",
        "- Method: direct retrieval, HTML text extraction, PDF page indexing, and SHA-256 provenance hashes.",
        "- This is a source-indexing report, not an investigative finding or determination of guilt.",
        "- Exclusions: no personal email/phone discovery, account enumeration, private data, credential attacks, or live-location tracking.",
        "", "## Source integrity", "",
        "| File | Type | Bytes | SHA-256 | Source |",
        "|---|---|---:|---|---|",
    ]
    for item in records:
        report.append(
            "| {file} | {kind} | {bytes} | {sha256} | {url} |".format(**item)
        )

    report += ["", "## Public-source excerpts", ""]
    for item in html_observations:
        report += [
            "### " + item["file"], "",
            "Source: " + item["url"], "",
        ]
        if item["excerpts"]:
            for snippet in item["excerpts"]:
                report += ["> " + snippet, ""]
        else:
            report += ["No configured search terms were found in extracted text.", ""]

    report += [
        "## Indictment page index", "",
        "- Extracted non-empty pages: " + str(len([p for p in pages if p.strip()])),
        "- Page references are navigation aids; allegations are not findings of guilt.", "",
    ]
    for term in PDF_TERMS:
        hits = [str(i) for i, page in enumerate(pages, 1)
                if term.casefold() in page.casefold()]
        report.append(
            "- **{}** — pages: {}".format(term, ", ".join(hits) if hits else "not found")
        )

    report += [
        "", "## Reading and verification cautions", "",
        "- An indictment records allegations; it is not a conviction.",
        "- Verify each allegation against the exact count, paragraph, docket entry, and later court action.",
        "- Keep anonymized initials and coded identifiers anonymized unless an authoritative public filing identifies them.",
        "- Distinguish an arrest warrant or wanted notice from proof of guilt.",
        "- Do not infer a person's present whereabouts from historical affiliations, agency jurisdictions, or wanted-list inclusion.",
        "", "## Primary source URLs", "",
    ]
    report += ["- " + item["url"] for item in records]
    (OUT / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (OUT / "source_manifest.json").write_text(
        json.dumps({
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "subject": "Satinderjeet Singh (Goldy Brar)",
            "sources": records,
            "scope_exclusions": [
                "personal contact discovery", "account enumeration",
                "private data", "credential attacks", "live-location tracking",
            ],
        }, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print((OUT / "REPORT.md").read_text(encoding="utf-8"))

if __name__ == "__main__":
    main()
