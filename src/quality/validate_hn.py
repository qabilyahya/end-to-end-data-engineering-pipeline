"""
SciPulse - Validation qualite Hacker News avec Great Expectations
Usage :
    python -m src.quality.validate_hn
"""

import sys
import great_expectations as gx
from elasticsearch import Elasticsearch
from src.quality.extract_for_validation import extract_hn
from src.quality.validate_arxiv import print_results

ES_HOST = "http://localhost:9200"


def validate_hn_data(df):

    context = gx.get_context()

    datasource = context.data_sources.add_or_update_pandas(name="hn_pandas")
    data_asset = datasource.add_dataframe_asset(name="hn_data")
    batch_definition = data_asset.add_batch_definition_whole_dataframe("hn_batch")

    suite = context.suites.add_or_update(
        gx.ExpectationSuite(name="hn_quality_suite")
    )

    # E1 : hn_id jamais null
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="hn_id"))

    # E2 : type jamais null
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="type"))

    # E3 : type dans ensemble connu
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeInSet(
        column="type", value_set=["story", "comment", "job", "poll", "pollopt"]
    ))

    # E4 : score >= 0
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(
        column="score", min_value=0, mostly=0.95
    ))

    # E5 : hn_id unique
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeUnique(column="hn_id"))

    # E6 : au moins quelques documents
    suite.add_expectation(gx.expectations.ExpectTableRowCountToBeBetween(min_value=1, max_value=1000000))

    validation_definition = context.validation_definitions.add_or_update(
        gx.ValidationDefinition(
            name="hn_validation",
            data=batch_definition,
            suite=suite,
        )
    )

    result = validation_definition.run(batch_parameters={"dataframe": df})
    return context, result


if __name__ == "__main__":
    print()
    print("SciPulse - Validation qualite Hacker News")
    print()

    es = Elasticsearch(ES_HOST)

    print("Extraction des items HN depuis Elasticsearch...\n")
    df = extract_hn(es)

    print("\nExecution de la suite de validation...\n")
    context, result = validate_hn_data(df)

    print_results(result)

    if not result.success:
        print("Certaines validations ont echoue.")
        sys.exit(1)
    else:
        print("Toutes les validations ont reussi !")
