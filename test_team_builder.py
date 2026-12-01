import team_builder
from team_builder import format_suggestion, summarize_team_counts, score_swap, find_contributors, load_cache, save_cache, team_balance_score


def test_format_suggestion_with_no_types():
    assert format_suggestion([]) == "no obvious defensive type"
    
def test_quarter_damage_counts_as_resistance():
    # Arrange: a team with one Pokémon that takes 0.25x damage from normal
    team_members = [{"name": "Steelix", "multipliers": {"normal": 0.25}}]

    # Act
    weakness_count, four_x_weakness_count, resistance_count = summarize_team_counts(team_members)

    # Assert
    assert resistance_count == {"normal": 1}

def test_format_suggestion_with_one_type():
    assert format_suggestion(["fire"]) == "a fire type"


def test_format_suggestion_with_two_types():
    assert format_suggestion(["fire", "water"]) == "a fire or water type"


def test_format_suggestion_with_three_types():
    assert format_suggestion(["fire", "water", "grass"]) == "a fire, water, or grass type"


def test_format_suggestion_with_more_than_five_types_shows_only_five():
    types = ["bug", "dark", "dragon", "electric", "fairy", "fighting", "fire"]
    assert format_suggestion(types) == "a bug, dark, dragon, electric, or fairy type"

def test_swap_that_makes_team_worse_is_not_recommended(monkeypatch):
    # Arrange: a team, and a candidate weak to five types
    team_members = [
        {"name": "A", "multipliers": {"fire": 2, "water": 2}},
        {"name": "B", "multipliers": {"fire": 2}},
    ]
    weakness_count, four_x_weakness_count, resistance_count = summarize_team_counts(team_members)
    worse_candidate = {t: 2 for t in ["fire", "water", "grass", "ice", "rock"]}
    monkeypatch.setattr(team_builder, "get_pokemon_multipliers", lambda name: worse_candidate)

    # Act
    result = score_swap("badmon", "B", team_members, weakness_count, four_x_weakness_count, resistance_count, 500)

    # Assert
    assert result is None, "A swap that makes the team worse should not be recommended"

def test_swap_that_makes_team_better_is_recommended(monkeypatch):
    # Arrange: a team, and a candidate resistant to five types
    team_members = [
        {"name": "A", "multipliers": {"fire": 2, "water": 2}},
        {"name": "B", "multipliers": {"fire": 2}},
    ]
    weakness_count, four_x_weakness_count, resistance_count = summarize_team_counts(team_members)
    better_candidate = {t: 0.5 for t in ["fire", "water", "grass", "ice", "rock"]}
    monkeypatch.setattr(team_builder, "get_pokemon_multipliers", lambda name: better_candidate)

    # Act
    result = score_swap("goodmon", "B", team_members, weakness_count, four_x_weakness_count, resistance_count, 500)

    # Assert
    assert result is not None, "A swap that makes the team better should be recommended"
    
def test_find_contributors_lists_pokemon_weak_to_each_type():
    # Arrange: two Pokémon that are both weak to fire
    team_members = [
        {"name": "Bulbasaur", "multipliers": {"fire": 2}},
        {"name": "Scyther", "multipliers": {"fire": 2}},
    ]

    # Act
    weakness_contributors, resistance_contributors = find_contributors(team_members)

    # Assert
    assert weakness_contributors["fire"] == ["Bulbasaur", "Scyther"]
    assert resistance_contributors == {}

def test_find_contributors_lists_pokemon_resistant_to_each_type():
    # Arrange: one Pokémon that is resistant to water
    team_members = [
        {"name": "Squirtle", "multipliers": {"water": 0.5}},
    ]

    # Act
    weakness_contributors, resistance_contributors = find_contributors(team_members)

    # Assert
    assert weakness_contributors == {}
    assert resistance_contributors["water"] == ["Squirtle"]


def test_cache_round_trip(tmp_path):
    path = tmp_path / "cache.json"
    cache = {"stats": {"bulbasaur": 318}, "multipliers": {"bulbasaur": {"fire": 2, "water": 0.5}}}

    save_cache(path, cache)

    assert load_cache(path) == cache


def test_load_cache_returns_empty_dict_when_file_is_missing(tmp_path):
    assert load_cache(tmp_path / "does_not_exist.json") == {}

def test_two_2x_weaknesses_score_worse_than_one_4x_weakness():
    # lower score = better balanced
    two_small_holes = [{"name": "A", "multipliers": {"fire": 2, "water": 2}}]
    one_big_hole    = [{"name": "B", "multipliers": {"fire": 4}}]

    assert team_balance_score(two_small_holes) > team_balance_score(one_big_hole)


def test_4x_weakness_scores_worse_than_2x_weakness():
    # lower score = better balanced
    one_small_hole = [{"name": "A", "multipliers": {"fire": 2}}]
    one_big_hole = [{"name": "B", "multipliers": {"fire": 4}}]

    assert team_balance_score(one_big_hole) > team_balance_score(one_small_hole)
    
def test_resistant_member_lowers_score_for_a_shared_weakness():
    # lower score = better balanced
    without_resistant = [{"name": "A", "multipliers": {"water": 2}},{"name": "B", "multipliers": {"water": 2}}]
    with_resistant = [{"name": "A", "multipliers": {"water": 2}},{"name": "B", "multipliers": {"water": 2}},{"name": "C", "multipliers": {"water": 0.5}}]

    assert team_balance_score(with_resistant) < team_balance_score(without_resistant)

def test_resistances_cannot_erase_a_weakness():
    # lower score = better balanced
    one_fire_weakness = [{"name": "A", "multipliers": {"fire": 2}},{"name": "B", "multipliers": {"fire": 0.5}},{"name": "C", "multipliers": {"fire": 0.5}}]

    assert team_balance_score(one_fire_weakness) > 0
    
def test_resistance_to_a_type_nobody_is_weak_to_does_not_change_score():
    # lower score = better balanced
    with_one_useless_resistance = [{"name": "A", "multipliers": {"fire": 2}},{"name": "B", "multipliers": {"water": 0.5}},{"name": "C", "multipliers": {"fire": 4}}]
    without_one_useless_resistance = [{"name": "A", "multipliers": {"fire": 2}},{"name": "C", "multipliers": {"fire": 4}}]

    assert team_balance_score(with_one_useless_resistance) == team_balance_score(without_one_useless_resistance)
