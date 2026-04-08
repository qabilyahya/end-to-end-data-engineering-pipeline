import json

INPUT  = "data/arxiv-raw/arxiv-metadata-oai-snapshot.json"
OUTPUT = "data/arxiv-raw/arxiv-cs-subset-100k.json"
MAX    = 100_000

count = 0
with open(INPUT, "r", encoding="utf-8") as fin, \
     open(OUTPUT, "w", encoding="utf-8") as fout:
    for line in fin:
        article = json.loads(line)
        categories = article.get("categories", "")
        if categories.startswith("cs.") or "stat.ML" in categories:
            fout.write(line)
            count += 1
        if count >= MAX:
            break

print(f"✅ {count} articles extraits dans {OUTPUT}")