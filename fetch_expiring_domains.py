#!/usr/bin/env python3
"""
Fetch all domains expiring today from free public sources.

Sources:
  1. WhoisFreaks GitHub — daily expired + dropped domain feeds (10K/day each)
     https://github.com/WhoisFreaks/daily-expired-and-dropped-domains

Usage:
  python fetch_expiring_domains.py              # fetch today's, save to data/
  python fetch_expiring_domains.py --date 2026-07-05   # fetch specific date
  python fetch_expiring_domains.py --latest     # use the latest available feed
  python fetch_expiring_domains.py --all        # fetch expired + dropped separately
"""

import argparse
import csv
import io
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import requests

# ─── Config ──────────────────────────────────────────────────────────────────

GITHUB_RAW = "https://raw.githubusercontent.com/WhoisFreaks/daily-expired-and-dropped-domains/main"

OUTPUT_DIR = Path(__file__).parent / "data"

# ─── Fetchers ────────────────────────────────────────────────────────────────


def fetch_raw(url: str) -> str:
    """Download a file and return its text content."""
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    return resp.text


def parse_domains(text: str) -> list[str]:
    """Extract valid domain names from raw text (one per line or CSV)."""
    domains = []
    for line in text.splitlines():
        line = line.strip().strip(",\"'")
        if not line or line.startswith("#"):
            continue
        # Normalize to lowercase
        domain = line.lower()
        # Basic domain validation (supports IDN TLDs like xn--xxxx and multi-part TLDs like .us.com)
        if re.match(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9][a-z0-9-]*[a-z0-9])+$", domain):
            domains.append(domain)
    return domains


def fetch_whoisfreaks(date_str: str | None = None, use_latest: bool = False):
    """
    Fetch expired and dropped domains from WhoisFreaks GitHub.

    Args:
        date_str:   YYYY-MM-DD date string. If None, uses today.
        use_latest: If True, use the 0-latest-* files instead of date-stamped.

    Returns:
        dict with keys 'expired' and 'dropped', each a list of domain strings.
    """
    if use_latest:
        expired_url = f"{GITHUB_RAW}/0-latest-free-expired-domains.csv"
        dropped_url = f"{GITHUB_RAW}/0-latest-free-dropped-domains.csv"
    else:
        date = date_str or datetime.now().strftime("%Y-%m-%d")
        expired_url = f"{GITHUB_RAW}/{date}-free-expired-domains.csv"
        dropped_url = f"{GITHUB_RAW}/{date}-free-dropped-domains.csv"

    results = {"expired": [], "dropped": []}

    for label, url in [("expired", expired_url), ("dropped", dropped_url)]:
        try:
            text = fetch_raw(url)
            domains = parse_domains(text)
            results[label] = domains
            print(f"  ✓ {label}: {len(domains):>6,} domains from {url.split('/')[-1]}")
        except requests.HTTPError as e:
            if e.response.status_code == 404:
                print(f"  ⏭ {label}: no file yet for this date ({url.split('/')[-1]})")
            else:
                print(f"  ✗ {label}: HTTP {e.response.status_code}")
        except requests.RequestException as e:
            print(f"  ✗ {label}: {e}")

    return results


# ─── Output ──────────────────────────────────────────────────────────────────


def save_csv(domains: list[str], filepath: Path, source: str = "", date_str: str = ""):
    """Save domains to a CSV with metadata columns."""
    filepath.parent.mkdir(parents=True, exist_ok=True)

    with open(filepath, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["domain", "tld", "source", "date", "length"])
        for domain in sorted(set(domains)):
            tld = domain.rsplit(".", 1)[-1] if "." in domain else ""
            writer.writerow([domain, tld, source, date_str, len(domain)])

    print(f"\n  Saved {len(domains):>6,} unique domains → {filepath}")


def save_combined(
    expired: list[str],
    dropped: list[str],
    filepath: Path,
    date_str: str = "",
):
    """Save a combined CSV with status column, globally sorted by domain."""
    filepath.parent.mkdir(parents=True, exist_ok=True)

    seen = set()
    rows = []

    for domain in set(expired):
        seen.add(domain)
        tld = domain.rsplit(".", 1)[-1] if "." in domain else ""
        rows.append({
            "domain": domain,
            "tld": tld,
            "status": "expired",
            "date": date_str,
            "length": len(domain),
        })

    for domain in set(dropped):
        if domain not in seen:
            tld = domain.rsplit(".", 1)[-1] if "." in domain else ""
            rows.append({
                "domain": domain,
                "tld": tld,
                "status": "dropped",
                "date": date_str,
                "length": len(domain),
            })

    # Sort globally by domain name
    rows.sort(key=lambda r: r["domain"])

    fieldnames = ["domain", "tld", "status", "date", "length"]
    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n  Saved {len(rows):>6,} domains → {filepath}")


def print_summary(expired: list[str], dropped: list[str], date_str: str):
    """Print a readable summary."""
    print(f"\n{'=' * 60}")
    print(f"  Expiring Domains Report — {date_str}")
    print(f"{'=' * 60}")

    expired_unique = set(expired)
    dropped_unique = set(dropped)
    all_unique = expired_unique | dropped_unique
    overlap = expired_unique & dropped_unique

    print(f"  Expired domains:  {len(expired_unique):>6,}")
    print(f"  Dropped domains:  {len(dropped_unique):>6,}")
    print(f"  Overlap:          {len(overlap):>6,}")
    print(f"  Total unique:     {len(all_unique):>6,}")

    # TLD breakdown
    tld_counts = {}
    for d in all_unique:
        if "." in d:
            tld = d.rsplit(".", 1)[-1]
            tld_counts[tld] = tld_counts.get(tld, 0) + 1

    if tld_counts:
        print(f"\n  Top TLDs:")
        for tld, count in sorted(tld_counts.items(), key=lambda x: -x[1])[:10]:
            bar = "█" * max(1, count // max(1, max(tld_counts.values()) // 20))
            print(f"    .{tld:<6} {count:>5,} {bar}")

    # Length distribution
    short = [d for d in all_unique if len(d) <= 10]
    medium = [d for d in all_unique if 11 <= len(d) <= 15]
    long_d = [d for d in all_unique if len(d) > 15]
    print(f"\n  Short (≤10 chars):   {len(short):>6,}")
    print(f"  Medium (11-15 chars): {len(medium):>6,}")
    print(f"  Long (>15 chars):     {len(long_d):>6,}")


# ─── CLI ─────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(
        description="Fetch domains expiring today from free public sources.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="Fetch a specific date (YYYY-MM-DD). Default: today.",
    )
    parser.add_argument(
        "--latest",
        action="store_true",
        help="Use the latest available feed instead of date-stamped files.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Save expired and dropped as separate files in addition to combined.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output directory. Default: ./data/",
    )
    args = parser.parse_args()

    date_str = args.date or datetime.now().strftime("%Y-%m-%d")
    output_dir = Path(args.output) if args.output else OUTPUT_DIR

    print(f"\n  Fetching expiring domains for {date_str}...")
    print(f"  Source: WhoisFreaks GitHub (free feed)")
    print()

    # Fetch
    results = fetch_whoisfreaks(date_str=date_str, use_latest=args.latest)
    expired = results["expired"]
    dropped = results["dropped"]

    if not expired and not dropped:
        print("\n  No domains found. Try --latest to use the most recent feed.")
        sys.exit(1)

    # Save combined
    combined_path = output_dir / f"{date_str}-all-domains.csv"
    save_combined(expired, dropped, combined_path, date_str=date_str)

    # Optionally save separate files
    if args.all:
        if expired:
            save_csv(
                expired,
                output_dir / f"{date_str}-expired.csv",
                source="whoisfreaks",
                date_str=date_str,
            )
        if dropped:
            save_csv(
                dropped,
                output_dir / f"{date_str}-dropped.csv",
                source="whoisfreaks",
                date_str=date_str,
            )

    # Summary
    print_summary(expired, dropped, date_str)


if __name__ == "__main__":
    main()
