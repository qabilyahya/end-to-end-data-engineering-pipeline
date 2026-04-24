"""
SciPulse - Reindexation ArXiv
Usage :
    python -m src.ingestion.reindex_arxiv
"""

import re
import sys
import time

from elasticsearch import Elasticsearch, helpers

ES_HOST      = "http://localhost:9200"
SOURCE_INDEX = "arxiv-papers-raw"
DEST_INDEX   = "arxiv-papers"
BATCH_SIZE   = 500


def parse_authors(authors_str):
    if not authors_str:
        return [], ""
    parts = re.split(r"\s+and\s+|,\s+(?=[A-Z])", authors_str)
    authors = [{"name": p.strip()} for p in parts if p.strip()]
    return authors, authors_str


def transform_for_reindex(hit):
    src = hit["_source"]
    authors, authors_flat = parse_authors(src.get("authors", ""))

    # Nettoyer la date : garder seulement "yyyy-MM-dd"
    date_raw = src.get("date_updated", "")
    date_clean = date_raw[:10] if date_raw else None

    return {
        "arxiv_id":         src.get("arxiv_id"),
        "title":            src.get("title"),
        "abstract":         src.get("abstract"),
        "authors":          authors,
        "authors_flat":     authors_flat,
        "categories":       src.get("categories", []),
        "primary_category": src.get("primary_category"),
        "date_updated":     date_clean,
    }


def generate_actions(es):
    for hit in helpers.scan(es, index=SOURCE_INDEX, size=BATCH_SIZE):
        doc = transform_for_reindex(hit)
        if not doc.get("arxiv_id"):
            continue
        yield {
            "_index":  DEST_INDEX,
            "_id":     doc["arxiv_id"],
            "_source": doc,
        }


def main():
    print()
    print("SciPulse - Reindexation ArXiv")
    print()

    es = Elasticsearch(ES_HOST)

    try:
        es.info()
        print("Connecte a Elasticsearch")
    except Exception as e:
        print(f"Connexion impossible : {e}")
        sys.exit(1)

    if not es.indices.exists(index=SOURCE_INDEX):
        print(f"Index source '{SOURCE_INDEX}' introuvable.")
        sys.exit(1)

    if not es.indices.exists(index=DEST_INDEX):
        print(f"Index destination '{DEST_INDEX}' introuvable.")
        sys.exit(1)

    source_count = es.count(index=SOURCE_INDEX)["count"]
    print(f"Source : '{SOURCE_INDEX}' - {source_count:,} documents")
    print(f"Dest.  : '{DEST_INDEX}'")

    dest_count = es.count(index=DEST_INDEX)["count"]
    if dest_count > 0:
        print(f"Vidage de l'index destination ({dest_count:,} docs)...")
        es.delete_by_query(index=DEST_INDEX, body={"query": {"match_all": {}}})

    print(f"\nReindexation en cours...\n")

    start_time = time.time()
    success = 0
    errors = 0

    for ok, result in helpers.streaming_bulk(
        es,
        generate_actions(es),
        chunk_size=BATCH_SIZE,
        raise_on_error=False,
    ):
        if ok:
            success += 1
        else:
            errors += 1
            if errors <= 3:
                print(f"ERREUR : {result}")

        total = success + errors
        if total % 10_000 == 0:
            elapsed = time.time() - start_time
            rate = total / elapsed if elapsed > 0 else 0
            pct = total / source_count * 100 if source_count > 0 else 0
            print(f"   {pct:5.1f}%  {total:>7,} / {source_count:,}  ({rate:,.0f} docs/sec)")

    elapsed = time.time() - start_time
    es.indices.refresh(index=DEST_INDEX)
    final_count = es.count(index=DEST_INDEX)["count"]

    print(f"\n{'=' * 50}")
    print(f"  Reindexes  : {success:>10,}")
    print(f"  Erreurs    : {errors:>10,}")
    print(f"  Duree      : {elapsed:>10.1f} sec")
    print(f"  Verification : {final_count:,} documents dans '{DEST_INDEX}'")
    print(f"{'=' * 50}")


if __name__ == "__main__":
    main()