from tests.eval.run_eval import run


def test_parser_extraction_accuracy():
    res = run("parser")
    assert res["overall"] == 1.0, res["errors"]
