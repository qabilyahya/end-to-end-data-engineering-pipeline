"""
SciPulse - Nettoyage des donnees ArXiv
Usage :
    python -m src.quality.clean_arxiv
    python -m src.quality.clean_arxiv --dry-run
"""

import argparse
import re
import sys
import time

import pandas as pd
from elasticsearch import Elasticsearch, helpers

ES_HOST    = "http://localhost:9200"
INDEX      = "arxiv-papers"
BATCH_SIZE = 500


def load_all_articles(es):
    docs = []
    for hit in helpers.scan(es, index=INDEX, size=BATCH_SIZE):
        source = hit["_source"]
        source["_id"] = hit["_id"]
        docs.append(source)
    df = pd.DataFrame(docs)
    print("Charge " + str(len(df)) + " articles depuis Elasticsearch")
    return df


def diagnose(df):
    report = {}

    report["null_abstracts"] = int(df["abstract"].isna().sum())
    report["short_abstracts"] = int((df["abstract"].str.len() < 50).sum()) if "abstract" in df.columns else 0
    report["null_titles"] = int(df["title"].isna().sum())
    report["empty_titles"] = int((df["title"].str.strip() == "").sum()) if "title" in df.columns else 0
    report["duplicates"] = int(df.duplicated(subset=["arxiv_id"]).sum()) if "arxiv_id" in df.columns else 0

    known_categories = [
        "cs.AI", "cs.CL", "cs.CV", "cs.CR", "cs.DB", "cs.DC",
        "cs.DS", "cs.GT", "cs.GR", "cs.IR", "cs.IT", "cs.LG",
        "cs.LO", "cs.MA", "cs.MM", "cs.MS", "cs.NA", "cs.NE",
        "cs.NI", "cs.OH", "cs.OS", "cs.PF", "cs.PL", "cs.RO",
        "cs.SC", "cs.SD", "cs.SE", "cs.SI", "cs.SY",
        "stat.ML", "stat.AP", "stat.CO", "stat.ME", "stat.TH",
        "math.OC", "math.ST", "eess.SP", "eess.IV", "eess.AS"
    ]
    if "primary_category" in df.columns:
        report["unknown_categories"] = int(
            (~df["primary_category"].isin(known_categories) & df["primary_category"].notna()).sum()
        )
    else:
        report["unknown_categories"] = 0

    if "title" in df.columns:
        report["multi_space_titles"] = int(
            df["title"].str.contains(r"  +", na=False).sum()
        )
    else:
        report["multi_space_titles"] = 0

    return report


def print_diagnosis(report, label):
    print("\n  " + "-" * 50)
    print("  " + label)
    print("  " + "-" * 50)
    print("  Abstracts nulls          : " + str(report["null_abstracts"]).rjust(6))
    print("  Abstracts < 50 car.      : " + str(report["short_abstracts"]).rjust(6))
    print("  Titres nulls/vides       : " + str(report["null_titles"] + report["empty_titles"]).rjust(6))
    print("  Doublons (arxiv_id)      : " + str(report["duplicates"]).rjust(6))
    print("  Categories inconnues     : " + str(report["unknown_categories"]).rjust(6))
    print("  Titres avec multi-espaces: " + str(report["multi_space_titles"]).rjust(6))


def clean(df):
    df = df.copy()

    # Correction 1 : Supprimer les doublons
    df = df.drop_duplicates(subset=["arxiv_id"], keep="first")

    # Correction 2 : Nettoyer les abstracts
    df["abstract"] = df["abstract"].fillna("")
    df["abstract"] = df["abstract"].str.replace("\n", " ", regex=False)
    df["abstract"] = df["abstract"].str.strip()

    # Correction 3 : Nettoyer les titres
    df["title"] = df["title"].fillna("")
    df["title"] = df["title"].str.strip()
    df["title"] = df["title"].str.replace(r"  +", " ", regex=True)

    # Correction 4 : Normaliser les auteurs
    if "authors_flat" in df.columns:
        df["authors_flat"] = df["authors_flat"].str.strip()

    # Correction 5 : Coherence categories
    if "categories" in df.columns and "primary_category" in df.columns:
        mask = df["primary_category"].isna() & df["categories"].notna()
        df.loc[mask, "primary_category"] = df.loc[mask, "categories"].apply(
            lambda x: x[0] if isinstance(x, list) and len(x) > 0 else None
        )

    print("  Nettoyage termine - " + str(len(df)) + " articles restants")
    return df


def reindex_cleaned(es, df):
    print("\nReindexation de " + str(len(df)) + " articles nettoyes...")

    def generate_actions():
        for _, row in df.iterrows():
            doc = row.to_dict()
            doc_id = doc.pop("_id", doc.get("arxiv_id"))
            doc.pop("_id", None)
            yield {
                "_index": INDEX,
                "_id": doc_id,
                "_source": doc,
            }

    start = time.time()
    success, errors = helpers.bulk(es, generate_actions(), chunk_size=BATCH_SIZE, raise_on_error=False)
    elapsed = time.time() - start

    es.indices.refresh(index=INDEX)
    print("  Reindexes : " + str(success))
    print("  Erreurs   : " + str(errors))
    print("  Duree     : " + f"{elapsed:.1f}" + " sec")


def main():
    parser = argparse.ArgumentParser(description="SciPulse - Nettoyage ArXiv")
    parser.add_argument("--dry-run", action="store_true", help="Simuler sans reindexer")
    args = parser.parse_args()

    print()
    print("SciPulse - Nettoyage des donnees ArXiv")
    print()

    es = Elasticsearch(ES_HOST)
    try:
        es.info()
        print("Connecte a Elasticsearch")
    except Exception as e:
        print("Connexion impossible : " + str(e))
        sys.exit(1)

    print("\nChargement des donnees...")
    df = load_all_articles(es)

    report_before = diagnose(df)
    print_diagnosis(report_before, "AVANT NETTOYAGE")

    print("\nNettoyage en cours...")
    df_clean = clean(df)

    report_after = diagnose(df_clean)
    print_diagnosis(report_after, "APRES NETTOYAGE")

    print("\n  " + "-" * 50)
    print("  AMELIORATION")
    print("  " + "-" * 50)
    for key in report_before:
        before = report_before[key]
        after = report_after[key]
        delta = before - after
        if delta > 0:
            print("  " + key.ljust(28) + str(before).rjust(6) + " -> " + str(after).rjust(6) + " (" + str(delta) + " corriges)")
        elif delta == 0 and before > 0:
            print("  " + key.ljust(28) + str(before).rjust(6) + " -> " + str(after).rjust(6) + " (inchange)")

    if args.dry_run:
        print("\nMode dry-run - pas de reindexation.")
    else:
        reindex_cleaned(es, df_clean)
        print("\nNettoyage termine !")


if __name__ == "__main__":
    main()
