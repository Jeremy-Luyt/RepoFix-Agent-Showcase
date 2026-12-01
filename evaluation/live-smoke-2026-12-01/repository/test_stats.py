from stats import average


def test_empty():
    assert average([]) == 0


def test_single_value():
    assert average([7]) == 7


def test_multiple_values():
    assert average([2, 4]) == 3
