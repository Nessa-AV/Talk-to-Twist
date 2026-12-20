from services.validation.text_validator import RapidFuzzTextValidator, normalize_text

validator = RapidFuzzTextValidator()


def test_normalize_text():
    assert normalize_text("She sells, seashells!") == "she sells seashells"


def test_exact_match():
    result = validator.validate("She sells seashells", "she sells seashells")
    assert result.similarity == 100
    assert result.missing_words == []
    assert result.substituted_words == []


def test_missing_and_substituted_words():
    result = validator.validate(
        "She sells sea shells by the seashore",
        "she sells see shells the seashore",
    )
    assert result.substituted_words == [{"expected": "sea", "recognized": "see"}]
    assert result.missing_words == ["by"]
    assert 0 < result.similarity < 100


def test_nothing_recognized():
    result = validator.validate("a b", "")
    assert result.similarity == 0
    assert result.missing_words == ["a", "b"]