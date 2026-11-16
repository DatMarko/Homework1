import team_builder
from team_builder import format_suggestion, summarize_team_counts, score_swap


def test_format_suggestion_with_no_types():
    assert format_suggestion([]) == "no obvious defensive type"
    
def test_quarter_damage_counts_as_resistance():
    # Arrange: a team with one Pokémon that takes 0.25x damage from normal
    team = [{"name": "Steelix", "multipliers": {"normal": 0.25}}]

    # Act
    weakness_count, four_x_weakness_count, resistance_count = summarize_team_counts(team)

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
    team = [
        {"name": "A", "multipliers": {"fire": 2, "water": 2}},
        {"name": "B", "multipliers": {"fire": 2}},
    ]
    weakness_count, four_x_count, resistance_count = summarize_team_counts(team)
    worse_candidate = {t: 2 for t in ["fire", "water", "grass", "ice", "rock"]}
    monkeypatch.setattr(team_builder, "get_pokemon_multipliers", lambda name: worse_candidate)

    # Act
    result = score_swap("badmon", "B", team, weakness_count, four_x_count, resistance_count, 500)

    # Assert
    assert result is None, "A swap that makes the team worse should not be recommended"

def test_swap_that_makes_team_better_is_recommended(monkeypatch):
    # Arrange: a team, and a candidate resistant to five types
    team = [
        {"name": "A", "multipliers": {"fire": 2, "water": 2}},
        {"name": "B", "multipliers": {"fire": 2}},
    ]
    weakness_count, four_x_count, resistance_count = summarize_team_counts(team)
    better_candidate = {t: 0.5 for t in ["fire", "water", "grass", "ice", "rock"]}
    monkeypatch.setattr(team_builder, "get_pokemon_multipliers", lambda name: better_candidate)

    # Act
    result = score_swap("goodmon", "B", team, weakness_count, four_x_count, resistance_count, 500)

    # Assert
    assert result is not None, "A swap that makes the team better should be recommended"