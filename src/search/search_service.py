"""
SciPulse - Module de recherche Elasticsearch
Usage :
    from src.search.search_service import SciPulseSearch
"""

from elasticsearch import Elasticsearch

ES_HOST = "http://localhost:9200"
INDEX   = "arxiv-papers"


class SciPulseSearch:

    def __init__(self, host=ES_HOST):
        self.es = Elasticsearch(host)
        self.index = INDEX

    def full_text(self, query, size=10, only_with_hn=False):
        body = {
            "query": {
                "bool": {
                    "must": [
                        {
                            "multi_match": {
                                "query": query,
                                "fields": ["title^3", "abstract"],
                                "type": "cross_fields",
                            }
                        }
                    ],
                    "filter": [],
                }
            },
            "highlight": {
                "fields": {
                    "abstract": {"fragment_size": 150, "number_of_fragments": 2},
                    "title": {},
                }
            },
            "size": size,
        }

        if only_with_hn:
            body["query"]["bool"]["filter"].append(
                {"exists": {"field": "hn_score"}}
            )

        return self.es.search(index=self.index, body=body)

    def more_like_this(self, arxiv_id, size=5):
        body = {
            "query": {
                "more_like_this": {
                    "fields": ["title", "abstract"],
                    "like": [{"_index": self.index, "_id": arxiv_id}],
                    "min_term_freq": 1,
                    "max_query_terms": 12,
                }
            },
            "size": size,
            "_source": ["arxiv_id", "title", "primary_category"],
        }
        return self.es.search(index=self.index, body=body)

    def significant_terms(self, category, size=10):
        body = {
            "query": {"term": {"primary_category": category}},
            "size": 0,
            "aggs": {
                "termes_emergents": {
                    "significant_terms": {
                        "field": "keywords",
                        "size": size,
                    }
                }
            },
        }
        return self.es.search(index=self.index, body=body)

    def suggest(self, text):
        body = {
            "suggest": {
                "title_suggest": {
                    "text": text,
                    "term": {
                        "field": "abstract",
                        "suggest_mode": "always",
                    },
                },
                "correction": {
                    "text": text,
                    "term": {
                        "field": "abstract",
                        "suggest_mode": "always",
                    },
                },
            }
        }
        return self.es.search(index=self.index, body=body)

    def phrase_search(self, phrase, slop=2, size=10):
        body = {
            "query": {
                "match_phrase": {
                    "abstract": {
                        "query": phrase,
                        "slop": slop,
                    }
                }
            },
            "size": size,
            "_source": ["arxiv_id", "title", "primary_category"],
        }
        return self.es.search(index=self.index, body=body)

    def combined_search(self, query, categories=None, date_from=None, size=10):
        filters = []

        if categories:
            filters.append({"terms": {"primary_category": categories}})

        if date_from:
            filters.append({"range": {"date_updated": {"gte": date_from}}})

        body = {
            "query": {
                "bool": {
                    "must": [
                        {
                            "multi_match": {
                                "query": query,
                                "fields": ["title^3", "abstract"],
                                "type": "cross_fields",
                            }
                        }
                    ],
                    "filter": filters,
                }
            },
            "highlight": {
                "fields": {
                    "abstract": {"fragment_size": 150, "number_of_fragments": 2},
                    "title": {},
                }
            },
            "aggs": {
                "termes_emergents": {
                    "significant_terms": {
                        "field": "keywords",
                        "size": 5,
                    }
                },
                "par_categorie": {
                    "terms": {
                        "field": "primary_category",
                        "size": 10,
                    }
                },
            },
            "suggest": {
                "correction": {
                    "text": query,
                    "term": {
                        "field": "abstract",
                        "suggest_mode": "always",
                    },
                }
            },
            "size": size,
        }

        return self.es.search(index=self.index, body=body)

    def format_results(self, result):
        lines = []
        total = result["hits"]["total"]["value"]
        lines.append("Total : " + str(total) + " resultats\n")

        for hit in result["hits"]["hits"]:
            src = hit["_source"]
            score = hit.get("_score", 0)
            title = src.get("title", "")[:70]
            cat = src.get("primary_category", "")
            lines.append("  [" + f"{score:.2f}" + "] " + title)
            lines.append("       Categorie : " + str(cat))

            highlights = hit.get("highlight", {})
            if highlights.get("abstract"):
                lines.append("       Extrait   : " + highlights["abstract"][0][:120])
            lines.append("")

        aggs = result.get("aggregations", {})
        if aggs.get("par_categorie"):
            lines.append("Top categories :")
            for bucket in aggs["par_categorie"]["buckets"][:5]:
                lines.append("  " + bucket["key"] + " : " + str(bucket["doc_count"]))
            lines.append("")

        suggest = result.get("suggest", {})
        if suggest.get("correction"):
            options = suggest["correction"]
            for s in options:
                if s.get("options"):
                    lines.append("  Suggestion : " + s["options"][0]["text"])

        return "\n".join(lines)
