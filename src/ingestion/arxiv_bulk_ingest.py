"""
SciPulse — Ingestion batch ArXiv via Python + elasticsearch-py
Usage :
    python -m src.ingestion.arxiv_bulk_ingest data/arxiv-raw/arxiv-cs-subset-100k.json
"""

import json
import os
import sys
import time

from elasticsearch import Elasticsearch, helpers

ES_HOST    = os.getenv("ES_HOST", "http://localhost:9200")
INDEX_NAME = "arxiv-papers-raw-py"
BATCH_SIZE = 1000


def transform_article(raw: dict) -> dict:
    categories_str = raw.get("categories", "") or ""
    categories = categories_str.split()
    abstract = raw.get("abstract", "") or ""
    abstract = abstract.replace("\n", " ").strip()
    title = raw.get("title", "") or ""
    title = title.strip()
    return {
        "arxiv_id":         raw.get("id"),
        "title":            title,
        "abstract":         abstract,
        "authors":          raw.get("authors"),
        "categories":       categories,
        "primary_category": categories[0] if categories else None,
        "date_updated":     raw.get("update_date"),
    }


def generate_actions(filepath: str):
    with open(filepath, "r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as e:
                print(f"  ⚠️  Ligne {line_number} ignorée : {e}")
                continue
            doc = transform_article(raw)
            if not doc.get("arxiv_id"):
                continue
            yield {
                "_index": INDEX_NAME,
                "_id":    doc["arxiv_id"],
                "_source": doc,
            }


def ingest(filepath: str):
    es = Elasticsearch(ES_HOST)
    try:
        info = es.info()
        print(f"✅ Connecté à Elasticsearch ({info['cluster_name']})")
    except Exception as e:
        print(f"❌ Connexion impossible : {e}")
        sys.exit(1)

    if es.indices.exists(index=INDEX_NAME):
        es.indices.delete(index=INDEX_NAME)
        print(f"🗑  Index '{INDEX_NAME}' supprimé")

    print(f"\n📥 Ingestion de {filepath} → index '{INDEX_NAME}'")
    print(f"   Taille des lots : {BATCH_SIZE} documents\n")

    start_time = time.time()
    success_count = 0
    error_count = 0

    for ok, result in helpers.streaming_bulk(
        es,
        generate_actions(filepath),
        chunk_size=BATCH_SIZE,
        raise_on_error=False,
    ):
        if ok:
            success_count += 1
        else:
            error_count += 1

        if success_count % 10_000 == 0 and success_count > 0:
            elapsed = time.time() - start_time
            rate = success_count / elapsed if elapsed > 0 else 0
            print(f"  📊 {success_count:>7,} documents traités ({rate:,.0f} docs/sec)")

    elapsed = time.time() - start_time
    rate = success_count / elapsed if elapsed > 0 else 0
    print(f"\n{'═' * 50}")
    print(f"  ✅ Succès  : {success_count:>7,}")
    print(f"  ❌ Erreurs : {error_count:>7,}")
    print(f"  ⏱  Durée   : {elapsed:.1f} secondes")
    print(f"  🚀 Débit   : {rate:,.0f} documents/seconde")
    print(f"{'═' * 50}")

    es.indices.refresh(index=INDEX_NAME)
    count = es.count(index=INDEX_NAME)["count"]
    print(f"\n🔍 Vérification : {count:,} documents dans '{INDEX_NAME}'")


if __name__ == "__main__":
    filepath = sys.argv[1] if len(sys.argv) > 1 else "data/arxiv-raw/arxiv-cs-subset-100k.json"
    if not os.path.exists(filepath):
        print(f"❌ Fichier non trouvé : {filepath}")
        sys.exit(1)
    ingest(filepath)