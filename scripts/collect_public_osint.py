#!/usr/bin/env python3
"""Collect auditable public US court and agency records only."""
import hashlib, json, subprocess, urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path("research-output")
OUT.mkdir(exist_ok=True)
SOURCES = {
    "doj_operation_hard_ball.html": "https://www.justice.gov/usao-cdca/pr/international-crackdown-india-based-organized-crime-gangs-results-24-arrests-us-canada",
    "fbi_wanted_notice.html": "https://www.fbi.gov/contact-us/field-offices/losangeles/news/fugitive-satinderjeet-singh-also-known-as-goldy-brar-wanted-for-rico-conspiracy-targeted-kililings-extortion-and-narcotics-offenses-added-to-the-fbis-list-of-ten-most-wanted-fugitives",
    "bishnoi_indictment.pdf": "https://courthousenews.com/wp-content/uploads/2026/07/united-states-vs-bishnoi-indictment.pdf",
}
TERMS = ["SATINDERJEET SINGH", "SATINDERJIT SINGH BRAR", "GOLDY BRAR",
         "COUNT ONE", "COUNT SIX", "COUNT SEVEN", "COUNT NINE",
         "H.S.N.", "UC-1", "RICO", "controlled substances"]

def fetch(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": "PublicRecordsResearch/1.0"})
    with urllib.request.urlopen(req, timeout=45) as response:
        data = response.read()
        content_type = response.headers.get("Content-Type", "")
    path.write_bytes(data)
    return {"url": url, "file": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), "content_type": content_type}

def main():
    records = [fetch(url, OUT / name) for name, url in SOURCES.items()]
    pdf, txt = OUT / "bishnoi_indictment.pdf", OUT / "bishnoi_indictment.txt"
    subprocess.run(["pdftotext", "-layout", str(pdf), str(txt)], check=True)
    pages = txt.read_text(encoding="utf-8", errors="replace").split("\f")
    lines = [
        "# Public-records research bundle: Goldy Brar", "",
        "- Retrieved UTC: " + datetime.now(timezone.utc).isoformat(),
        "- Scope: official FBI/DOJ notices and a publicly available federal indictment.",
        "- Method: direct retrieval; SHA-256 hashes recorded for provenance.",
        "- Exclusions: no private-account access, credential attacks, personal contact details, or live-location tracking.",
        "", "## Source integrity", "",
        "| File | Bytes | SHA-256 | Source |", "|---|---:|---|---|"
    ]
    for item in records:
        lines.append("| {file} | {bytes} | {sha256} | {url} |".format(**item))
    lines += ["", "## Indictment index", "",
              "- Extracted pages: " + str(len([p for p in pages if p.strip()])),
              "- Page references are navigation aids, not findings of guilt.", ""]
    for term in TERMS:
        hits = [str(i) for i, page in enumerate(pages, 1) if term.casefold() in page.casefold()]
        lines.append("- **{}** — pages: {}".format(term, ", ".join(hits) if hits else "not found"))
    lines += ["", "## Reading cautions", "",
              "- An indictment records allegations; it is not a conviction.",
              "- Verify each allegation against the count, paragraph, and later docket entries.",
              "- Preserve anonymized initials and coded identifiers unless an authoritative filing identifies them.",
              "- News reports are leads, not substitutes for court records.",
              "", "## Primary sources", ""]
    lines += ["- DOJ: " + SOURCES["doj_operation_hard_ball.html"],
              "- FBI: " + SOURCES["fbi_wanted_notice.html"],
              "- Indictment: " + SOURCES["bishnoi_indictment.pdf"]]
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "source_manifest.json").write_text(
        json.dumps({"retrieved_utc": datetime.now(timezone.utc).isoformat(),
                    "sources": records}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print((OUT / "REPORT.md").read_text(encoding="utf-8"))

if __name__ == "__main__":
    main()
