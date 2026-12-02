import random

from backend.game.balance import (
    DEFAULT_TIME_CONTROL,
    LETTERS,
    NO_PERKS_LETTERS,
    REROLLS_PER_MATCH,
    SECOND_PLAYER_SHIELD,
    STARTING_HP,
)
from backend.game.models import Glyph, Match, Player
from backend.game.perks import play as perk_rules


def build_deck(perks: bool = True) -> list[Glyph]:
    """The 40-glyph deck; without perks, the early version's damage-only one."""
    deck = []
    if not perks:
        for letter, (damage, copies) in NO_PERKS_LETTERS.items():
            deck += [Glyph(letter, damage) for _ in range(copies)]
        return deck
    for letter, (kind, effect, value, copies) in LETTERS.items():
        deck += [Glyph(letter, value, kind, effect) for _ in range(copies)]
    return deck


def new_match(
    seed: int | None,
    time_control_seconds: int = DEFAULT_TIME_CONTROL,
    loadouts: tuple[list[str], list[str]] = ([], []),
    perks: bool = True,
) -> Match:
    """Each player's clock starts with the whole time control, and their
    equipped loadout perks start in hand. perks=False is casual without perks:
    a damage-only deck, and no loadout, drafts or rerolls."""
    rng = random.Random(seed)
    players = []
    for _ in range(2):
        deck = build_deck(perks)
        rng.shuffle(deck)
        players.append(
            Player(hp=STARTING_HP, draw_pile=deck, time_left=time_control_seconds)
        )
    first = rng.randrange(2)
    players[1 - first].defense = SECOND_PLAYER_SHIELD
    match = Match(players=players, rng=rng, active_player_index=first, perks=perks)
    if not perks:
        return match
    for seat, perk_ids in enumerate(loadouts):
        match.players[seat].rerolls_left = REROLLS_PER_MATCH
        for perk_id in perk_ids:
            perk_rules.grant(match, seat, perk_id)
    return match


def load_words(path: str) -> set[str]:
    with open(path) as file:
        return {line.strip().upper() for line in file if line.strip().isalpha()}
