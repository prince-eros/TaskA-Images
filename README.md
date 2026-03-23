# Task A: Indian Cultural Dataset Collection Pipeline

Production-grade Python data pipeline for collecting and curating a high-quality Indian cultural image dataset from approved API sources only.

## Supported Sources (Priority Order)

1. Pexels
2. Pixabay
3. Unsplash
4. NYPL
5. Europeana

## Key Features

- Strict source allowlist and source-priority collection order.
- Fixed per-bucket source distribution:
  - Pexels: 140
  - Pixabay: 110
  - Unsplash: 80
  - NYPL: 30
  - Europeana: 20
- Strict 12-bucket taxonomy.
- Indian relevance scoring with positive and negative signal weighting.
- Portrait-safe logic: portraits are not over-rejected unless strong negative signals exist.
- Watermark heuristic gate and blur-quality rejection.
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

2. Fill API keys in `.env`:

```env
PEXELS_API_KEY=
PIXABAY_API_KEY=
UNSPLASH_API_KEY=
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
