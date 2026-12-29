"""Settings that are safe to read in public. Keys live in AWS, never here."""

COUNTRY = "NZ"
LANGUAGE = "english"

# How far back "New on Steam" looks, and the most games it lists.
NEW_DAYS = 30
NEW_LIMIT = 600

# Steam's store address allows roughly 200 lookups every 5 minutes, so each run
# makes fewer than that and leaves the rest for the next run.
DETAILS_PER_RUN = 150
DETAILS_PAUSE_SECONDS = 1.6
# The nightly job has no other run to share Steam's limit with, so it does more.
LIBRARY_DETAILS_PER_RUN = 250
DETAILS_REFRESH_HOURS = 24
# Labels older than this no longer count. The picture becomes a plain tile.
DETAILS_MAX_AGE_HOURS = 7 * 24

# If a store's list can't be read, the last good one is used for this long.
SOURCE_MAX_AGE_HOURS = 72

# A post about a GOG giveaway has no end date in it. They usually last about
# three days, so older posts are dropped.
POST_MAX_AGE_HOURS = 72

ACHIEVEMENTS_PER_RUN = 800
ACHIEVEMENTS_REFRESH_DAYS = 30

# AWS stops a run after 15 minutes. These keep each stage well inside that.
ACHIEVEMENTS_SECONDS = 180
DETAILS_SECONDS = 420
COVERS_SECONDS = 120

MAX_COVER_BYTES = 3 * 1024 * 1024

# Steam's own numbers for its mature content labels.
SOME_NUDITY = 1
VIOLENCE = 2
ADULT_ONLY = 3
FREQUENT_NUDITY = 4
GENERAL_MATURE = 5

# Games with these are never listed at all.
DROP_LABELS = frozenset({ADULT_ONLY, FREQUENT_NUDITY})
DROP_TAGS = frozenset({9130})  # Hentai

# Mature labels that are fine on their own. Violent games may show their covers.
# To hide those too, empty this and add 4345 (Gore), 5228 (Blood) and 4667 (Violent)
# to TILE_TAGS.
PICTURE_LABELS = frozenset({VIOLENCE})

# "General mature content" doesn't say what is mature about a game, so it needs a stated
# reason, such as violence. The Mature tag is the same. See safety.py.
UNCLEAR_LABELS = frozenset({GENERAL_MATURE})
UNCLEAR_TAGS = frozenset({5611})  # Mature

# People's own tags count as a stated reason too.
VIOLENT_TAGS = frozenset({4345, 5228, 4667})  # Gore, Blood, Violent

# Games with these tags are listed by name, with a plain tile and no picture.
TILE_TAGS = frozenset(
    {
        6650,  # Nudity
        12095,  # Sexual Content
        40500,  # Sexual Themes
        4085,  # Anime
        24904,  # NSFW
        65443,  # Adult Content
        9551,  # Dating Sim
        31579,  # Otome
    }
)
# From this age, a rating needs a stated reason.
ADULT_AGE = 17

SINGLE_PLAYER = 2
ACHIEVEMENTS = 22

# Kinds of game the old app left out as a matter of taste. The website offers
# them as switches, so they are passed along by name.
TASTE_TAGS = {1684: "Fantasy", 1676: "RTS", 1718: "MOBA", 1754: "MMORPG", 615955: "Idler"}
