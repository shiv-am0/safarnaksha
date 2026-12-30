from app.services.places.tags import place_tags


def test_curated_place_keeps_our_tags() -> None:
    assert place_tags("Manali", "Himachal Pradesh", "IN") == ["hill_station", "mountain"]


def test_alias_and_accents_match_the_curated_list() -> None:
    assert "high_altitude" in place_tags("Kaza", "Himachal Pradesh", "IN")  # Spiti alias
    assert "hill_station" in place_tags("Udhagamandalam", "Tamil Nadu", "IN")  # Ooty


def test_unknown_place_in_a_himalayan_state_is_mountain() -> None:
    assert place_tags("Jibhi", "Himachal Pradesh", "IN") == ["mountain"]
    assert place_tags("Nubra", "Ladakh", "IN") == ["high_altitude", "mountain"]
    assert place_tags("Bumthang", "Bumthang", "BT") == ["mountain"]


def test_a_whole_state_as_destination_is_tagged_too() -> None:
    assert place_tags("Himachal Pradesh", "Himachal Pradesh", "IN") == ["mountain"]


def test_plain_places_get_no_tags() -> None:
    assert place_tags("Tumakuru", "Karnataka", "IN") == []
    assert place_tags("Somewhere", None, "IN") == []


def test_same_name_in_another_country_does_not_match() -> None:
    assert place_tags("Manali", None, "FR") == []
