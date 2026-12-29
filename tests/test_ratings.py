from portal import ratings


def test_ratings_are_put_in_plain_words():
    lines = ratings.summarise(
        {
            "esrb": {"rating": "e10", "descriptors": "Fantasy Violence;Mild Language"},
            "nzoflc": {"rating": "r13", "descriptors": "Violence\r\n\r\nHorror"},
            "pegi": {"rating": ""},
            "usk": {"rating": "12"},
            "oflc": "odd",
        }
    )
    assert lines == [
        {"board": "New Zealand", "rating": "R13", "reasons": ["Violence", "Horror"]},
        {
            "board": "North America (ESRB)",
            "rating": "Everyone 10+",
            "reasons": ["Fantasy Violence", "Mild Language"],
        },
    ]
