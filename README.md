# Bulk Content Migration & Metadata Update Tool

A Python CLI that migrates legacy HTML pages into a consistent page shell, applies metadata from CSV/XLSX, optionally drafts missing descriptions and image alt text with Gemini, and produces QA reports.

## Features
- Batch processing of nested HTML files.
- CSV and Excel manifests (`source_file`, `title`, `description`, `tags`, optional `alt_texts` JSON).
- Standardized HTML wrapper and metadata.
- Optional Gemini generation for missing descriptions and alt text; review generated content before publishing.
- QA checks for missing metadata, missing image alt text, and broken local links/images.
- CSV migration summary and CSV/JSON QA reports.

## Setup
Python 3.10+ recommended.
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Run
```bash
python migrate.py --input sample/legacy --manifest sample/metadata.csv --output dist
```
For AI-assisted drafts, set `GEMINI_API_KEY` and add `--ai`:
```powershell
$env:GEMINI_API_KEY="your-api-key"
python migrate.py --input sample/legacy --manifest sample/metadata.csv --output dist --ai
```
AI is optional. Without a key, migration still runs and QA flags missing metadata.

## Manifest columns
| Column | Required | Purpose |
|---|---|---|
| `source_file` | Yes | Relative path under input, or filename |
| `title` | No | Page title and H1 |
| `description` | No | Meta description |
| `tags` | No | Tags separated by `;`, `,` or `|` |
| `alt_texts` | No | JSON object mapping image filename to alt text |

## Output
`dist/` contains migrated HTML pages, `migration_summary.csv`, `qa_report.csv` and `qa_report.json`.

## Limitations
This is a starter migration workflow, not a CMS integration. Complex layouts, forms, scripts and styles may need manual work. Run against copies of source files and review output before publishing.

## Stack
Python, pandas, BeautifulSoup4, Gemini API (optional), HTML5, CSS3.

## License
MIT. See [LICENSE](LICENSE).
