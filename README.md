# Task A: Indian Cultural Dataset Collection Pipeline

Production-grade Python data pipeline for collecting and curating a high-quality Indian cultural image dataset from approved API sources only.

## Supported Sources (Priority Order)

1. Pexels
2. Pixabay
3. Unsplash
4. Smithsonian
5. NYPL
6. Europeana
7. Wikimedia Commons

Sources are implemented as independent modules in `sources/` and loaded dynamically from `config/sources_config.json`.

## Key Features

- Strict source allowlist and source-priority collection order.
- Dynamic source contribution with priority-based fallback until per-bucket target is reached.
- Strict 12-bucket taxonomy.
- Indian relevance scoring with positive and negative signal weighting.
- Portrait-safe logic: portraits are not over-rejected unless strong negative signals exist.
- Strict watermark detection using `boomb0om/watermark-detection` with `convnext-tiny` and threshold `0.5`.
- Centralized request handling with global `User-Agent`, retries, and timeouts.
- URL and SHA256 duplicate handling with rejection logging.
- Resolution-tier sorting by shorter side without resizing.
- Per-image metadata text generation.
- Mandatory logs:
  - `download_log.json`
  - `collection_stats.csv`

## Folder Layout

The pipeline creates and uses:

- `raw_downloads/`
- `processed/`
- `indian_cultural_sorted/`
- `rejected/`

Under `indian_cultural_sorted/`, each bucket is created with exact names and tiers:

- `01_people_portraits/{256,512,1024,2048}`
- `02_clothing_textiles/{256,512,1024,2048}`
- `03_architecture/{256,512,1024,2048}`
- `04_landscape_nature/{256,512,1024,2048}`
- `05_urban_street/{256,512,1024,2048}`
- `06_rural_village/{256,512,1024,2048}`
- `07_food_drink/{256,512,1024,2048}`
- `08_festivals_rituals/{256,512,1024,2048}`
- `09_objects_artifacts/{256,512,1024,2048}`
- `10_animals_wildlife/{256,512,1024,2048}`
- `11_art_design/{256,512,1024,2048}`
- `12_abstract_texture/{256,512,1024,2048}`

## Setup

1. Install dependencies:

```bash
pip install -r requirements.txt
```

At first run, the pipeline auto-clones `boomb0om/watermark-detection` into `.vendor/watermark-detection`.

Model weights are then downloaded from Hugging Face (`boomb0om/watermark-detectors`) and cached locally.
Make sure Git is installed and internet access to GitHub and Hugging Face is available.

Configure source enablement and priority in `config/sources_config.json`:

```json
{
  "enabled_sources": ["pexels", "pixabay", "unsplash", "nypl", "europeana"],
  "priority_order": ["pexels", "pixabay", "unsplash", "nypl", "europeana", "smithsonian"]
}
```

2. Fill API keys in `.env`:

```env
PEXELS_API_KEY=
PIXABAY_API_KEY=
UNSPLASH_API_KEY=
SMITHSONIAN_API_KEY=
EUROPEANA_API_KEY=
NYPL_API_KEY=
```

3. Run:

```bash
python run_pipeline.py
```

If any key is missing, API calls are blocked and the script exits safely.

## Pipeline Flow

Search -> Fetch -> Download -> Validate -> Filter Indian -> Deduplicate -> Categorize -> Sort -> Save -> Write .txt -> Log
