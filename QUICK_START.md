# Quick Command Reference - Task A

## Basic Usage

### Collect Images for Specific Bucket (with 2048px Focus)
```bash
python scrape.py --bucket landscape_nature --count 100 --tier 2048
```
- Collects 100 images for landscape_nature bucket
- Focuses on 2048 tier
- Auto-expands if needed

### Collect All 12 Buckets (Parallel)
```bash
python scrape.py --all --count-per-bucket 420 --tier 2048
```
- Processes all buckets in parallel (4-8 workers)
- 420 images per bucket
- Dynamic expansion for 2048 tier

### Collect from Specific Source Only
```bash
python scrape.py --bucket people_portraits --count 50 --source opengovernindia --tier 2048
```
- Uses only OpenGovIndiaSource
- Collects 50 images
- Focuses on 2048 tier

---

## Available Sources

| Source | No API Key? | Best For | Collection Speed |
|--------|-----------|----------|-----------------|
| **opengovernindia** | ✅ | Indian cultural content | Slow (30-60s/img) |
| **internetarchive** | ✅ | Historical/archival | Slow (20-40s/img) |
| **wikimedia** | ✅ | Diverse heritage | Medium (50-90s/img) |
| **bing** | ✅ | General purpose | Medium (icrawler) |
| pexels | ❌ | High quality | Fast (1-2/sec) |
| pixabay | ❌ | High quality | Fast (1-2/sec) |
| unsplash | ❌ | Professional | Fast (1-2/sec) |
| smithsonian | ❌ | Museum/history | Medium |
| nypl | ❌ | Library collection | Medium |
| europeana | ❌ | European heritage | Medium |

---

## Monitoring Progress

### Watch Live Checkpoint Updates
```bash
tail -f checkpoint.json
```

### Count Images in 2048 Tier
```bash
ls -la "processed/indian_cultural_sorted/04_landscape_nature/2048/" | wc -l
```

### Check All Tier Counts
```bash
for tier in 256 512 1024 2048; do
  echo "=== Tier $tier ==="
  find "processed/indian_cultural_sorted" -path "*/$tier/*.jpg" | wc -l
done
```

---

## Resuming After Interruption

### Simple Resume (Same Parameters)
```bash
# If interrupted, just run same command again
python scrape.py --bucket landscape_nature --count 100 --tier 2048
# Will pick up from checkpoint automatically
```

### Change Parameters on Resume
```bash
# Original: 100 images
# Continue with: add 50 more (total 150)
python scrape.py --bucket landscape_nature --count 150 --tier 2048
```

---

## Troubleshooting

### Check if New Sources Load
```bash
python -c "from pipeline.source_manager import SourceManager; \
           sm = SourceManager({}, '.'); \
           print('Sources loaded:', sm.active_source_names())"
```

### Verify 2048 Tier Expansion Logic
```bash
# Run with single source for testing
python scrape.py --bucket landscape_nature --count 30 --source opengovernindia --tier 2048
# Should auto-expand beyond 30 if tier count < 20
```

### Clear Corrupted Checkpoint
```bash
rm checkpoint.json
# System will start fresh on next run
```

### View Collection Log
```bash
# Pipes last 100 lines with INFO level messages
tail -100 /path/to/logfile | grep INFO
```

---

## API Key Setup

### For Sources Requiring API Keys
Update `.env` file with your keys:
```env
PEXELS_API_KEY=your_key_here
PIXABAY_API_KEY=your_key_here
UNSPLASH_API_KEY=your_key_here
SMITHSONIAN_API_KEY=your_key_here
NYPL_API_KEY=your_key_here
EUROPEANA_API_KEY=your_key_here
```

### New Sources (No Keys Needed)
- OpenGovIndiaSource: Automatic (public APIs)
- InternetArchiveSource: Automatic (public API)
- BingSource: Automatic (works without icrawler)

---

## Performance Tuning

### Increase Download Workers (for parallel buckets)
Edit `scrape.py`:
```python
max_workers = max(4, min(8, DOWNLOAD_WORKERS))  # Change max(8) to max(16)
```

### Reduce Per-Source Collection Time
Focus on faster sources (all buckets):
```bash
# Use only fast sources
python scrape.py --all --count-per-bucket 420 --source pexels --tier 2048
python scrape.py --all --count-per-bucket 420 --source pixabay --tier 2048
```

### Slow? Use OpenGov as Fallback Only
Modify `config/sources_config.json` priority_order:
```json
{
  "priority_order": [
    "pexels",
    "pixabay",
    "unsplash",
    "wikimedia",
    "bing",
    "opengovernindia"
  ]
}
```

---

## Output Structure

After running collection, images are organized as:
```
processed/indian_cultural_sorted/
├── 01_people_portraits/
│   ├── 256/        (< 640px)
│   ├── 512/        (640-1279px)
│   ├── 1024/       (1280-1791px)
│   └── 2048/       (>= 1792px) ← New content here
├── 02_clothing_textiles/
│   └── [same structure]
├── ... [10 more buckets]
└── 12_abstract_texture/
    └── [same structure]
```

Each image has a `.jpg` file and matching `.txt` metadata file

---

## Common Patterns

### Pattern 1: Fill 2048 Tier Across All Buckets
```bash
# Round 1: Quick sources (fast)
python scrape.py --all --count-per-bucket 100 --source pexels --tier 2048

# Round 2: Indian-focused sources
python scrape.py --all --count-per-bucket 200 --source opengovernindia --tier 2048

# Round 3: Heritage sources  
python scrape.py --all --count-per-bucket 300 --source internetarchive --tier 2048

# Auto-expansion handles bringing all to >= 20 per 2048 tier
```

### Pattern 2: Deep Collection for Single Bucket
```bash
# Build up 2048 tier aggressively for one bucket
python scrape.py --bucket people_portraits --count 500 --tier 2048
# Use all sources, auto-expands as needed
```

### Pattern 3: Balanced Approach (All Tiers)
```bash
# Skip tier filter to balance across all tiers
python scrape.py --all --count-per-bucket 420
# Automatically distributes across 256/512/1024/2048
```

---

## Status Check Commands

### Total Images Per Bucket (All Tiers)
```bash
for bucket in 01_people_portraits 02_clothing_textiles 03_architecture \
              04_landscape_nature 05_urban_street 06_rural_village \
              07_food_drink 08_festivals_rituals 09_objects_artifacts \
              10_animals_wildlife 11_art_design 12_abstract_texture; do
  count=$(find "processed/indian_cultural_sorted/$bucket" -name "*.jpg" | wc -l)
  echo "$bucket: $count images"
done
```

### Images Per Tier
```bash
for tier in 256 512 1024 2048; do
  count=$(find "processed/indian_cultural_sorted" -path "*/$tier/*.jpg" | wc -l)
  echo "Tier $tier: $count total images"
done
```

### Storage Usage
```bash
du -sh processed/indian_cultural_sorted
du -sh processed/indian_cultural_sorted/*/
du -sh processed/indian_cultural_sorted/*/*/
```

---

## Memory-Efficient Collection (for low-RAM systems)

### Reduce Batch Size
Edit `scrape.py`:
```python
BATCH_SIZE = 50  # Reduced from 100
DOWNLOAD_WORKERS = 2  # Reduced from 4
```

### Collect One Bucket at a Time
```bash
for bucket in people_portraits clothing_textiles architecture landscape_nature \
              urban_street rural_village food_drink festivals_rituals \
              objects_artifacts animals_wildlife art_design abstract_texture; do
  python scrape.py --bucket "$bucket" --count 50 --tier 2048
done
```

---

## Next Steps After Collection

1. **Verify Metadata**: Check every image has .txt file
2. **Check Duplicates**: Pipeline auto-deduplicates by URL+hash
3. **Validate Quality**: Review samples in 2048 tier
4. **Analyze Results**: Run collection_stats.csv analysis
5. **Backup**: Copy processed folder to safe location

---

Last Updated: 2026-03-24
System: Task A - Indian Cultural Dataset Collection Pipeline v2
