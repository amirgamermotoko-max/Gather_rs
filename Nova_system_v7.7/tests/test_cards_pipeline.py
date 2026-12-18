from nova.core.cards import _positive_length_slice


def test_zero_length_prefix_and_suffix_are_guarded_before_slice():
    prefix = _positive_length_slice("$$arr", 0, "$$idx")
    suffix = _positive_length_slice("$$arr", "$$start", "$$remaining")

    for expression in (prefix, suffix):
        assert "$cond" in expression
        condition, guarded_slice, empty = expression["$cond"]
        assert condition["$gt"][1] == 0
        assert "$slice" in guarded_slice
        assert empty == []
