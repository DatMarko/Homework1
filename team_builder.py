import json

import requests


TYPE_CACHE = {}
POKEMON_MULTIPLIER_CACHE = {}
POKEMON_STATS_CACHE = {}
PENALTY = {2: 1, 4: 1.5}
RESISTANCE_CREDIT = 0.5  # points removed from an attack type's penalty per resistant team member
MAX_CREDIT_FRACTION = 0.5  # resistances can cancel at most this share of a type's penalty
CACHE_FILE = "pokemon_cache.json"


def load_cache(path):
    """Return the cache saved at path, or an empty dict if there is no usable file."""
    try:
        with open(path, encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_cache(path, cache):
    """Write the cache dict to path as JSON."""
    with open(path, "w", encoding="utf-8") as file:
        json.dump(cache, file)


def get_pokemon_multipliers(pokemon_name):
    """Return damage multipliers for each attacking type against a Pokémon."""
    normalized_name = pokemon_name.strip().lower()
    if normalized_name in POKEMON_MULTIPLIER_CACHE:
        return POKEMON_MULTIPLIER_CACHE[normalized_name]

    response = requests.get(
        f"https://pokeapi.co/api/v2/pokemon/{normalized_name}",
        timeout=10,
    )
    response.raise_for_status()

    data = response.json()
    multipliers = {}

    for type_entry in data["types"]:
        type_name = type_entry["type"]["name"]

        if type_name not in TYPE_CACHE:
            type_response = requests.get(f"https://pokeapi.co/api/v2/type/{type_name}", timeout=10)
            type_response.raise_for_status()
            TYPE_CACHE[type_name] = type_response.json()

        type_data = TYPE_CACHE[type_name]

        for weakness in type_data["damage_relations"]["double_damage_from"]:
            multipliers[weakness["name"]] = multipliers.get(weakness["name"], 1) * 2

        for resistance in type_data["damage_relations"]["half_damage_from"]:
            multipliers[resistance["name"]] = multipliers.get(resistance["name"], 1) * 0.5

        for immunity in type_data["damage_relations"]["no_damage_from"]:
            multipliers[immunity["name"]] = 0

    POKEMON_MULTIPLIER_CACHE[normalized_name] = multipliers
    return multipliers


def format_name(name):
    """Return a cleaner display name for a Pokémon."""
    return name.strip().title()



def get_defensive_type_suggestions(weakness_type):
    """Return types that resist or are immune to a given weakness type."""
    suggestions = []
    for type_id in range(1, 19):
        if type_id not in TYPE_CACHE:
            response = requests.get(f"https://pokeapi.co/api/v2/type/{type_id}", timeout=10)
            response.raise_for_status()
            TYPE_CACHE[type_id] = response.json()

        data = TYPE_CACHE[type_id]

        for resisted_type in data["damage_relations"]["half_damage_from"]:
            if resisted_type["name"] == weakness_type:
                suggestions.append(data["name"])
                break

        for immune_type in data["damage_relations"]["no_damage_from"]:
            if immune_type["name"] == weakness_type:
                suggestions.append(data["name"])
                break

    return sorted(set(suggestions))


def format_suggestion(types, max_items=5):
    if not types:
        return "no obvious defensive type"
    if len(types) == 1:
        return f"a {types[0]} type"
    if len(types) == 2:
        return f"a {types[0]} or {types[1]} type"
    preview = types[:max_items]
    if len(types) > max_items:
        return f"a {', '.join(preview[:-1])}, or {preview[-1]} type"
    return f"a {', '.join(preview[:-1])}, or {preview[-1]} type"


def get_relevant_weaknesses(weakness_count, four_x_weakness_count):
    """Return only the most important weaknesses for team-wide suggestions."""
    relevant = []
    for weakness, count in weakness_count.items():
        is_4x = four_x_weakness_count.get(weakness, 0) > 0
        if count >= 2 or is_4x:
            relevant.append((weakness, count, is_4x))

    if not relevant:
        relevant = [
            (weakness, count, False)
            for weakness, count in sorted(weakness_count.items(), key=lambda item: (-item[1], item[0]))[:3]
        ]

    return sorted(relevant, key=lambda item: (-(item[1]), 0 if item[2] else 1, item[0]))[:4]


def get_candidate_pokemon(limit=1000):
    """Fetch a list of Pokémon names dynamically from the PokeAPI."""
    response = requests.get(f"https://pokeapi.co/api/v2/pokemon?limit={limit}", timeout=10)
    response.raise_for_status()
    data = response.json()
    return [entry["name"] for entry in data["results"]]


def get_pokemon_stats(pokemon_name):
    """Fetch base stats for a Pokémon from the PokeAPI."""
    normalized_name = pokemon_name.strip().lower()
    if normalized_name in POKEMON_STATS_CACHE:
        return POKEMON_STATS_CACHE[normalized_name]

    response = requests.get(f"https://pokeapi.co/api/v2/pokemon/{normalized_name}", timeout=10)
    response.raise_for_status()
    data = response.json()
    total_stats = sum(stat["base_stat"] for stat in data["stats"])
    POKEMON_STATS_CACHE[normalized_name] = total_stats
    return total_stats

def find_contributors(team_members):
    """Return two dicts mapping each attack type to the names of team members weak to it and resistant to it."""
    weakness_contributors = {}
    resistance_contributors = {}
    for member in team_members:
        for attack_type, multiplier in member["multipliers"].items():
            if multiplier > 1:
                weakness_contributors.setdefault(attack_type, []).append(member["name"])
            elif multiplier < 1:
                resistance_contributors.setdefault(attack_type, []).append(member["name"])
    return weakness_contributors, resistance_contributors

def summarize_team_counts(team_members):
    """Return weakness, 4x weakness, and resistance counts for a team."""
    weakness_count = {}
    four_x_weakness_count = {}
    resistance_count = {}

    for member in team_members:
        for attack_type, multiplier in member["multipliers"].items():
            if multiplier > 1:
                weakness_count[attack_type] = weakness_count.get(attack_type, 0) + 1
            if multiplier == 4:
                four_x_weakness_count[attack_type] = four_x_weakness_count.get(attack_type, 0) + 1
            elif multiplier < 1:
                resistance_count[attack_type] = resistance_count.get(attack_type, 0) + 1

    return weakness_count, four_x_weakness_count, resistance_count


def score_swap(
    candidate_name,
    swap_out_name,
    team_members,
    weakness_count,
    four_x_weakness_count,
    resistance_count,
    candidate_bst,
):
    """Score a candidate swap by comparing the team’s balance before and after the swap."""
    try:
        candidate_multipliers = get_pokemon_multipliers(candidate_name)
    except requests.RequestException:
        return None

    replaced_team = [member for member in team_members if member["name"].lower() != swap_out_name.lower()]
    replaced_team.append(
        {
            "name": format_name(candidate_name),
            "multipliers": candidate_multipliers,
        }
    )

    hypothetical_weakness_count, hypothetical_four_x_weakness_count, hypothetical_resistance_count = summarize_team_counts(
        replaced_team
    )

    score = 0
    improved_against = []

    all_types = set(weakness_count) | set(resistance_count) | set(hypothetical_weakness_count) | set(
        hypothetical_resistance_count
    )
    for attack_type in sorted(all_types):
        current_weak = weakness_count.get(attack_type, 0)
        current_resistance = resistance_count.get(attack_type, 0)
        new_weak = hypothetical_weakness_count.get(attack_type, 0)
        new_resistance = hypothetical_resistance_count.get(attack_type, 0)
        weak_weight = 2 if four_x_weakness_count.get(attack_type, 0) > 0 else 1
        score += (current_weak - new_weak) * weak_weight
        score += (new_resistance - current_resistance)

        if new_weak < current_weak or new_resistance > current_resistance:
            improved_against.append(attack_type)

    if score <= 0:
        return None

    score += candidate_bst / 80

    return score, improved_against[:5]


def recommend_replacements(team_members, weakness_count, four_x_weakness_count, resistance_count, limit=5):
    """Recommend swaps that improve the team’s weakness/resistance balance."""
    existing = {member["name"].lower() for member in team_members}
    scored = []

    candidates = get_candidate_pokemon(limit=1000)
    scored_candidates = []
    for candidate in candidates:
        if candidate.lower() in existing:
            continue
        try:
            total_stats = get_pokemon_stats(candidate)
        except requests.RequestException:
            continue
        if total_stats < 440 or total_stats > 560:
            continue
        scored_candidates.append((total_stats, candidate))

    scored_candidates.sort(key=lambda item: (-item[0], item[1]))

    for _, candidate in scored_candidates:
        for member in team_members:
            result = score_swap(
                candidate,
                member["name"],
                team_members,
                weakness_count,
                four_x_weakness_count,
                resistance_count,
                get_pokemon_stats(candidate),
            )
            if result is None:
                continue
            score, improved_against = result
            if score > 0:
                scored.append((score, candidate, member["name"], improved_against))

    scored.sort(key=lambda item: (-item[0], item[1], item[2]))
    return scored[:limit]

def team_balance_score(team_members):
    """Return a number for how unbalanced a team's defence is. Lower is better.

    Per attack type: add PENALTY points for each weak member, then subtract
    RESISTANCE_CREDIT for each resistant member, but never cancel more than
    MAX_CREDIT_FRACTION of that type's penalty. Types nobody is weak to score 0.
    """
    weakness_points = {}
    resistance_count = {}

    for member in team_members:
        for attack_type, multiplier in member["multipliers"].items():
            if multiplier in PENALTY:
                weakness_points[attack_type] = weakness_points.get(attack_type, 0) + PENALTY[multiplier]
            elif multiplier < 1:
                resistance_count[attack_type] = resistance_count.get(attack_type, 0) + 1

    total_score = 0
    for attack_type, points in weakness_points.items():
        credit = RESISTANCE_CREDIT * resistance_count.get(attack_type, 0)
        credit = min(credit, points * MAX_CREDIT_FRACTION)
        total_score += points - credit

    return total_score


def main():
    saved_cache = load_cache(CACHE_FILE)
    POKEMON_MULTIPLIER_CACHE.update(saved_cache.get("multipliers", {}))
    POKEMON_STATS_CACHE.update(saved_cache.get("stats", {}))

    team_names = []
    team_members = []

    while len(team_names) < 6:
        name = input("Enter a Pokémon name (or press Enter to finish): ").strip()
        if not name:
            break

        normalized_name = name.strip().lower()
        if any(member.lower() == normalized_name for member in team_names):
            print("That Pokémon is already in your team. Please choose a different one.")
            continue

        try:
            multipliers = get_pokemon_multipliers(name)
        except requests.RequestException as exc:
            print(f"Could not fetch Pokémon '{name}': {exc}")
            print("Please enter a valid Pokémon name.")
            continue

        team_names.append(format_name(name))
        team_members.append(
            {
                "name": format_name(name),
                "multipliers": multipliers,
                "weaknesses": {
                    attack_type: multiplier
                    for attack_type, multiplier in multipliers.items()
                    if multiplier in (2, 4)
                },
            }
        )

    print("Team:", team_names)
    weakness_count, four_x_weakness_count, resistance_count = summarize_team_counts(team_members)

    weakness_contributors, resistance_contributors = find_contributors(team_members)

    print("Weakness count:")
    for weakness, count in sorted(weakness_count.items(), key=lambda item: (-item[1], item[0])):
        print(f"  {weakness}: {count}")

    print("\n4x weakness count:")
    for weakness, count in sorted(four_x_weakness_count.items(), key=lambda item: (-item[1], item[0])):
        print(f"  {weakness}: {count}")

    print("\nSuggested defensive types:")
    for weakness, count, _ in get_relevant_weaknesses(weakness_count, four_x_weakness_count):
        suggestions = get_defensive_type_suggestions(weakness)
        print(f"  {weakness} ({count} Pokémon): consider adding {format_suggestion(suggestions)}")

    print("\nSuggested swaps:")
    try:
        replacements = recommend_replacements(
            team_members,
            weakness_count,
            four_x_weakness_count,
            resistance_count,
        )
    finally:
        # Save even if the search is interrupted, so the fetching done so far is kept.
        save_cache(CACHE_FILE, {"multipliers": POKEMON_MULTIPLIER_CACHE, "stats": POKEMON_STATS_CACHE})
    if not replacements:
        print("  None found")
    else:
        best_score, best_candidate, best_member, best_improvements = replacements[0]
        print(
            f"  Best swap: replace {best_member} with {format_name(best_candidate)} (score {best_score})"
        )
        print(f"    Improves: {', '.join(best_improvements)}")

        for score, candidate, member, improved_against in replacements[1:]:
            print(
                f"  Replace {member} with {format_name(candidate)} (score {score}): {', '.join(improved_against)}"
            )

    print("\nWeakness contributors:")
    for weakness, contributors in sorted(weakness_contributors.items(), key=lambda item: item[0]):
        print(f"  {weakness}: {', '.join(contributors)}")


    print("\nResistance count:")
    for resistance, count in sorted(resistance_count.items(), key=lambda item: (-item[1], item[0])):
        print(f"  {resistance}: {count}")

    print("\nResistance contributors:")
    for resistance, contributors in sorted(resistance_contributors.items(), key=lambda item: item[0]):
        print(f"  {resistance}: {', '.join(contributors)}")


if __name__ == "__main__":
    main()