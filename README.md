# Expiring Domains Hunter

Fetch domains expiring / dropping today from free public sources.

## Quick Start

```bash
pip install -r requirements.txt

# Fetch today's domains
python fetch_expiring_domains.py

# Fetch a specific date
python fetch_expiring_domains.py --date 2026-07-05

# Use the latest available feed (when today's file isn't published yet)
python fetch_expiring_domains.py --latest

# Save expired and dropped as separate files too
python fetch_expiring_domains.py --all
```

## Output

CSV files saved to `data/` with columns:
| Column | Description |
|---|---|
| `domain` | Full domain name |
| `tld` | Top-level domain |
| `status` | `expired` (entering redemption) or `dropped` (fully released) |
| `date` | Date of the feed |
| `length` | Character count of domain |

## Data Sources

| Source | Type | Cost | Daily Volume |
|---|---|---|---|
| [WhoisFreaks GitHub](https://github.com/WhoisFreaks/daily-expired-and-dropped-domains) | Expired + Dropped | Free | 10K each |

## Next Steps

- [ ] Score domains by value (length, dictionary words, backlinks)
- [ ] Add more data sources (DomScan, CatchDoms, ExpiredDomains.net)
- [ ] Telegram bot for daily alerts
- [ ] Historical tracking / trend analysis
