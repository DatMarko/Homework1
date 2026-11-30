"""Throwaway timing script: where does the swap search spend its time?"""
import time

import team_builder as tb

NAMES = ["bulbasaur", "charizard", "steelix", "garchomp", "tyranitar", "metagross"]
SAMPLE = 20

team_members = []
for name in NAMES:
    multipliers = tb.get_pokemon_multipliers(name)
    team_members.append({"name": tb.format_name(name), "multipliers": multipliers, "weaknesses": {}})

# 1. How long does the list of 1000 candidates take?
start = time.perf_counter()
candidates = tb.get_candidate_pokemon(limit=1000)
print(f"Fetch candidate list: {time.perf_counter() - start:.2f}s ({len(candidates)} candidates)")

# 2. How long do SAMPLE candidates take (multipliers + stats)?
start = time.perf_counter()
for candidate in candidates[:SAMPLE]:
    tb.get_pokemon_multipliers(candidate)
    tb.get_pokemon_stats(candidate)
elapsed = time.perf_counter() - start
print(f"{SAMPLE} candidates: {elapsed:.2f}s -> {elapsed / SAMPLE:.2f}s each")
print(f"Estimate for 1000: {elapsed / SAMPLE * 1000 / 60:.1f} minutes")
