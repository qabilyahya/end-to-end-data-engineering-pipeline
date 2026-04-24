"""
SciPulse — Deploiement des mappings Elasticsearch
Usage :
    python -m src.utils.mappings
"""

from elasticsearch import Elasticsearch

ES_HOST = "http://localhost:9200"

ARXIV_SETTINGS = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
        "analysis": {
            "filter": {
                "english_stemmer": {
                    "type": "stemmer",
                    "language": "english"
                },
                "english_stop": {
                    "type": "stop",
                    "stopwords": "_english_"
                },
                "scientific_synonyms": {
                    "type": "synonym",
                    "synonyms": [
                        "cnn, convolutional neural network",
                        "rnn, recurrent neural network",
                        "llm, large language model",
                        "rl, reinforcement learning",
                        "nlp, natural language processing",
                        "cv, computer vision",
                        "gnn, graph neural network",
                        "bert, bidirectional encoder representations",
                        "gpt, generative pretrained transformer",
                        "gan, generative adversarial network"
                    ]
                }
            },
            "analyzer": {
                "scientific_english": {
                    "type": "custom",
                    "tokenizer": "standard",
                    "filter": [
                        "lowercase",
                        "english_stop",
                        "scientific_synonyms",
                        "english_stemmer"
                    ]
                }
            }
        }
    },
    "mappings": {
        "properties": {
            "arxiv_id": { "type": "keyword" },
            "title": {
                "type": "text",
                "analyzer": "scientific_english",
                "fields": {
                    "keyword": { "type": "keyword" },
                    "suggest": { "type": "completion", "analyzer": "simple" }
                }
            },
            "abstract": {
                "type": "text",
                "analyzer": "scientific_english",
                "term_vector": "with_positions_offsets"
            },
            "authors": {
                "type": "nested",
                "properties": {
                    "name": { "type": "text", "fields": { "keyword": { "type": "keyword" } } },
                    "affiliation": { "type": "text", "fields": { "keyword": { "type": "keyword" } } }
                }
            },
            "authors_flat":     { "type": "text", "fields": { "keyword": { "type": "keyword" } } },
            "categories":       { "type": "keyword" },
            "primary_category": { "type": "keyword" },
            "date_published":   { "type": "date", "format": "yyyy-MM-dd||epoch_millis" },
            "date_updated":     { "type": "date", "format": "yyyy-MM-dd||epoch_millis" },
            "doi":              { "type": "keyword" },
            "keywords":         { "type": "keyword" },
            "hn_score":         { "type": "integer" },
            "hn_comments_count":{ "type": "integer" },
            "hn_item_ids":      { "type": "keyword" }
        }
    }
}

HN_SETTINGS = {
    "settings": { "number_of_shards": 1, "number_of_replicas": 0 },
    "mappings": {
        "properties": {
            "hn_id":           { "type": "keyword" },
            "type":            { "type": "keyword" },
            "title":           { "type": "text" },
            "url":             { "type": "keyword" },
            "text":            { "type": "text" },
            "score":           { "type": "integer" },
            "by":              { "type": "keyword" },
            "time":            { "type": "date", "format": "epoch_second" },
            "descendants":     { "type": "integer" },
            "arxiv_id_linked": { "type": "keyword" },
            "relation": {
                "type": "join",
                "relations": { "story": "comment" }
            }
        }
    }
}

ARXIV_HN_LINKS_SETTINGS = {
    "settings": { "number_of_shards": 1, "number_of_replicas": 0 },
    "mappings": {
        "properties": {
            "arxiv_id": { "type": "keyword" },
            "hn_id":    { "type": "keyword" },
            "score":    { "type": "integer" },
            "time":     { "type": "date", "format": "epoch_second" }
        }
    }
}


def create_index(es, name, settings):
    if es.indices.exists(index=name):
        es.indices.delete(index=name)
    es.indices.create(index=name, body=settings)
    print(f"  ✅ Index '{name}' cree.")


if __name__ == "__main__":
    es = Elasticsearch(ES_HOST)
    create_index(es, "arxiv-papers", ARXIV_SETTINGS)
    create_index(es, "hn-items", HN_SETTINGS)
    create_index(es, "arxiv-hn-links", ARXIV_HN_LINKS_SETTINGS)
    print("\nMappings deployes avec succes.")