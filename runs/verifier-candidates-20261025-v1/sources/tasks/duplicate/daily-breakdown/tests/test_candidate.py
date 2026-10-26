from candidate_helpers import dump, expected, successful


def test_duplicate_delivery():
    plain, _ = successful('unique-refunds', 'unique')
    duplicate, _ = successful('duplicate-refunds', 'duplicate')
    dump('duplicate-summary.json', {'unique': plain, 'duplicate': duplicate})
    assert plain == expected(), plain
    assert duplicate == expected(), duplicate
    assert plain == duplicate


def test_distinct_ids_with_identical_fields():
    actual, _ = successful('distinct-identical', 'distinct-identical')
    assert actual == expected(15000, 1000), actual
