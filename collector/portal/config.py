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

# What's left in each unfinished game: about four requests a game.
LEFT_PER_RUN = 800
LEFT_REFRESH_DAYS = 30
LEFT_SECONDS = 600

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

# Whether violent games may show their covers. False hides those, and every game marked
# mature or rated 17 and over.
SHOW_VIOLENT = True
VIOLENT_TAGS = frozenset({4345, 5228, 4667})  # Gore, Blood, Violent
MATURE_TAG = 5611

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
# From this age, a rating needs a stated reason. The reason can come from another board, if
# that board's own rating is at least REASON_AGE.
ADULT_AGE = 17
REASON_AGE = 15

# Taiwan's and Brazil's boards sum up anything sexual, however slight, in a word or two. When
# one of them is the only sign of it, and North America's board (ESRB) gives its reasons
# without mentioning it, ESRB is believed. The conditions are in safety._overruled. An empty
# set makes every board count again.
BROAD_BOARDS = frozenset({"csrr", "dejus"})

SINGLE_PLAYER = 2
ACHIEVEMENTS = 22

# Kinds of game the old app left out as a matter of taste. The website offers
# them as switches, so they are passed along by name.
TASTE_TAGS = {1684: "Fantasy", 1676: "RTS", 1718: "MOBA", 1754: "MMORPG", 615955: "Idler"}
