"""
SciPulse - Validation qualite ArXiv avec Great Expectations
Usage :
    python -m src.quality.validate_arxiv
"""

import sys
import great_expectations as gx
from elasticsearch import Elasticsearch
from src.quality.extract_for_validation import extract_arxiv

ES_HOST = "http://localhost:9200"


def validate_arxiv_data(df):

    context = gx.get_context()

    datasource = context.data_sources.add_or_update_pandas(name="arxiv_pandas")
    data_asset = datasource.add_dataframe_asset(name="arxiv_data")
    batch_definition = data_asset.add_batch_definition_whole_dataframe("arxiv_batch")

    suite = context.suites.add_or_update(
        gx.ExpectationSuite(name="arxiv_quality_suite")
    )

    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="arxiv_id"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="title"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="abstract", mostly=0.99))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="primary_category"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeUnique(column="arxiv_id"))
    suite.add_expectation(gx.expectations.ExpectColumnValueLengthsToBeBetween(column="abstract", min_value=50, mostly=0.95))
    suite.add_expectation(gx.expectations.ExpectColumnValueLengthsToBeBetween(column="title", min_value=10, mostly=0.99))

    known_cs_categories = [
        "cs.AI", "cs.CL", "cs.CV", "cs.CR", "cs.DB", "cs.DC",
        "cs.DS", "cs.GT", "cs.GR", "cs.IR", "cs.IT", "cs.LG",
        "cs.LO", "cs.MA", "cs.MM", "cs.MS", "cs.NA", "cs.NE",
        "cs.NI", "cs.OH", "cs.OS", "cs.PF", "cs.PL", "cs.RO",
        "cs.SC", "cs.SD", "cs.SE", "cs.SI", "cs.SY",
        "stat.ML", "stat.AP", "stat.CO", "stat.ME", "stat.TH",
        "math.OC", "math.ST", "eess.SP", "eess.IV", "eess.AS"
    ]
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeInSet(
        column="primary_category", value_set=known_cs_categories, mostly=0.95
    ))
    suite.add_expectation(gx.expectations.ExpectTableRowCountToBeBetween(min_value=1000, max_value=200000))
    suite.add_expectation(gx.expectations.ExpectTableColumnsToMatchSet(
        column_set=["arxiv_id", "title", "abstract", "primary_category",
                    "categories", "date_updated", "authors_flat"],
        exact_match=False
    ))

    validation_definition = context.validation_definitions.add_or_update(
        gx.ValidationDefinition(
            name="arxiv_validation",
            data=batch_definition,
            suite=suite,
        )
    )

    result = validation_definition.run(batch_parameters={"dataframe": df})
    return context, result


def print_results(result):
    print("\n" + "=" * 60)
    print("  RESULTATS DE LA VALIDATION")
    print("=" * 60)

    success_count = 0
    failure_count = 0

    for expectation_result in result.results:
        success = expectation_result.success
        expectation_type = expectation_result.expectation_config.type
        kwargs = expectation_result.expectation_config.kwargs
        column = kwargs.get("column", "--table--")

        if success:
            success_count += 1
            icon = "OK  "
        else:
            failure_count += 1
            icon = "FAIL"

        short_name = (
            expectation_type
            .replace("expect_column_values_to_", "")
            .replace("expect_column_", "")
            .replace("expect_table_", "table:")
        )

        result_detail = expectation_result.result
        unexpected_count = result_detail.get("unexpected_count", "")
        unexpected_pct = result_detail.get("unexpected_percent", "")

        stats = ""
        if unexpected_count != "" and unexpected_count is not None:
            stats = "(" + str(unexpected_count) + " non-conformes"
            if unexpected_pct is not None:
                stats += ", " + f"{unexpected_pct:.2f}" + "%)"
            else:
                stats += ")"

        print("  [" + icon + "] " + column.ljust(22) + " " + short_name.ljust(35) + " " + stats)

    print("\n  " + "-" * 56)
    print("  Succes  : " + str(success_count))
    print("  Echecs  : " + str(failure_count))
    total = success_count + failure_count
    pct = success_count / total * 100 if total > 0 else 0
    print("  Score   : " + f"{pct:.0f}%" + " (" + str(success_count) + "/" + str(total) + ")")
    print()


if __name__ == "__main__":
    print()
    print("SciPulse - Validation qualite ArXiv")
    print()

    es = Elasticsearch(ES_HOST)

    print("Extraction d'un echantillon depuis Elasticsearch...\n")
    df = extract_arxiv(es)

    print("\nExecution de la suite de validation...\n")
    context, result = validate_arxiv_data(df)

    print_results(result)

    if not result.success:
        print("Certaines validations ont echoue.")
        sys.exit(1)
    else:
        print("Toutes les validations ont reussi !")
