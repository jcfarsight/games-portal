"""What Steam's store pages said about well-known games on 1 January 2027.

Each game: (Steam's labels, whether its cover may show, {board: (grade, reasons)}). Boards that
gave no reasons are mostly left out, and so are developers' notes. A * marks a rating Steam
worked out from the developer's own answers. Tags and texts aren't here.
"""

GAMES = {
    # One broad board on its own, and ESRB disagrees.
    "PAYDAY 3": ([2, 5], True, {
        "dejus": ("14", "Violência\r\nLinguagem imprópria\r\nDrogas ilícitas"),
        "esrb": ("m", "Intense Violence,\r\nBlood,\r\nStrong Language,\r\nDrug Reference,"),
        "pegi": ("18", "Violence,\r\nBad Language"),
        "usk": ("18", "Drastische Gewalt"),
        "oflc": ("ma15", "Strong violence,\r\nOnline interactivity and chat"),
        "csrr": ("R", "Drugs,\r\nInappropriate Language,\r\nSex,\r\nTobacco Alcohol,\r\nViolence"),
        "steam_germany*": ("16", "Drastische Gewalt\nDrogen\nDerbe Sprache"),
    }),
    "Another Crab's Treasure": ([], True, {
        "dejus": ("14", "Violência\r\nLinguagem imprópria\r\nConteúdo sexual"),
        "esrb": ("t", "Alcohol Reference\r\nTobacco Reference\r\nFantasy Violence\r\nLanguage\r\n"),
        "steam_germany*": ("16", "Gewalt\nAlkohol / Tabak\nDerbe Sprache"),
    }),
    # No sexual reasons anywhere.
    "HELLDIVERS 2": ([2, 5], True, {
        "esrb": ("m", "Blood and Gore\r\nIntense Violence"),
        "cero": ("z", "犯罪、暴力"),
        "csrr": ("R", "Violence"),
        "dejus": ("18", "Violência Extrema\r\nCompras online\r\nInteração de usuários"),
        "kgrb": ("18", "폭력"),
        "steam_australia*": ("R18", "High Impact Violence"),
    }),
    "DOOM Eternal": ([2, 5], True, {
        "esrb": ("m", "Blood and Gore\r\nIntense Violence"),
        "nzoflc": ("r16", "Graphic Violence &amp; Horror"),
        "dejus": ("18", "Extreme Violence"),
        "csrr": ("R", ""),
    }),
    "Overwatch": ([], True, {
        "esrb": ("t", "Blood\r\nMild Language\r\nUse of Tobacco\r\nViolence"),
        "csrr": ("C15", ""),
        "steam_germany*": ("12", "Fantasy-Gewalt"),
    }),
    "Diablo IV": ([2, 5], True, {
        "esrb": ("m", "Intense Violence\r\nBlood and Gore\r\nLanguage"),
        "dejus": ("18", "Violência Extrema\r\nDrogas lícitas"),
        "csrr": ("R", ""),
    }),
    "Warframe": ([2, 5], True, {
        "esrb": ("m", "Violence\r\nBlood and Gore\r\nLanguage"),
        "dejus": ("18", "Violence, Legal Drugs, Inappropriate Language"),
        "igrs": ("18", "Kekerasan\r\n"),
    }),
    "Dead by Daylight": ([2, 5], True, {
        "esrb": ("m", "Blood and Gore\r\nIntense Violence\r\nStrong Language"),
        "oflc": ("ma15", "Strong horror themes and violence, online interactivity"),
        "dejus": ("18", "Violência Extrema"),
    }),
    "Mortal Kombat 1": ([2, 5], True, {
        "esrb": ("m", "Intense Violence\r\nBlood and Gore\r\nStrong Language"),
        "dejus": ("18", "Violência Extrema\r\nDrogas lícitas\r\nLinguagem imprópria"),
        "csrr": ("R", "Violence\r\nHorror\r\nInappropriate Language"),
    }),
    "Monster Hunter: World": ([], True, {
        "esrb": ("t", "Blood\r\nMild Language\r\nUse of Alcohol\r\nViolence"),
        "cero": ("c", "暴力"),
        "csrr": ("C15", "暴力"),
        "dejus": ("12", "Drogas Lícitas\r\nViolência"),
    }),
    "Stardew Valley": ([], True, {
        "esrb": ("e10", "Fantasy Violence\r\nMild Blood\r\nMild Language\r\nUse of Alcohol and Tobacco\r\nSimulated Gambling"),
        "dejus": ("12", "Violência fantasiosa\r\nViolência\r\nDrogas lícitas"),
    }),
    "It Takes Two": ([], True, {
        "esrb": ("t", "Animated Blood\r\nComic Mischief \r\nFantasy Violence\r\nLanguage"),
        "csrr": ("C12", "Contains or justifies violence"),
        "dejus": ("12", "Inappropriate language \r\nViolence"),
    }),
    "Deep Rock Galactic": ([5], True, {
        "dejus": ("14", "Violência fantasiosa\r\nViolência\r\nLinguagem imprópria\r\nDrogas lícitas"),
        "steam_germany*": ("16", "Drastische Gewalt\nAlkohol / Tabak\nSchimpfwörte"),
    }),
    # One board on its own, but Steam has no ESRB rating for it.
    "Marvel Rivals": ([], False, {
        "kgrb": ("15", "폭력성, 공포"),
        "csrr": ("C12", "暴力,不當言語"),
        "dejus": ("18", "Violência\r\nConteúdo sexual\r\n"),
        "steam_germany*": ("12", "Gewalt"),
    }),
    "MONSTER HUNTER RISE": ([], False, {
        "pegi": ("12", "Violence, In-Game Purchases"),
        "cero": ("c", "暴力、セクシャル"),
        "csrr": ("C15", "暴力"),
    }),
    # ESRB says nothing sexual, but two others do.
    "Monster Hunter Wilds": ([], False, {
        "esrb": ("t", "Violence\r\nBlood\r\nCrude Humor"),
        "pegi": ("16", "Violence\r\nIn-Game Purchase"),
        "cero": ("c", "暴力\r\nセクシャル"),
        "csrr": ("C15", "暴力\r\n性"),
        "dejus": ("12", "Violência\r\nLinguagem imprópria\r\nCompras online\r\nInteração de Usuários"),
    }),
    "Guild Wars 2": ([], False, {
        "esrb": ("t", "Blood and Gore\r\nLanguage\r\nUse of Alcohol\r\nViolence"),
        "dejus": ("12", "Violência fantasiosa\r\nViolência\r\nMedo\r\nConteúdo sexual"),
        "steam_germany*": ("16", "Drastische Gewalt\nSexuelle Andeutungen"),
    }),
    # The developer said so.
    "Resident Evil 4": ([2, 5], False, {
        "pegi": ("18", "Violence, Bad Language, In-Game Purchase"),
        "dejus": ("18", "Linguagem imprópria\r\nViolência"),
        "csrr": ("R", "暴力、恐怖"),
        "steam_germany*": ("18", "Drastische Gewalt\nAlkohol / Tabak\nSexuelle Andeutungen"),
    }),
    # ESRB says so. PEGI and Australia often didn't.
    "The First Descendant": ([2, 5], False, {
        "oflc": ("m", "Science Fiction Violence\r\nIn-Game Purchases\r\nOnline Interactivity"),
        "csrr": ("C15", "Violence"),
        "esrb": ("m", "Violence\r\nBlood\r\nSuggestive Themes\r\nStrong Language"),
        "kgrb": ("19", "Violence\r\nSexuality\r\nGambling"),
        "dejus*": ("18", "Nudez\nViolência"),
    }),
    "Black Desert": ([1, 5], False, {
        "pegi": ("16", "Violence\r\nDrugs\r\nIn-Game Purchases(includes Random Items)"),
        "esrb": ("t", "Blood\r\nMild Language\r\nSuggestive Themes\r\nUse of Alcohol and Tobacco\r\nViolence"),
        "csrr": ("C15", "本遊戲內容涉及暴力(未令人產生殘虐印象)、 性(遊戲角色穿著凸顯性特徵但不涉及性暗示之服飾或裝扮)、菸酒"),
    }),
    "Lost Ark": ([1, 2, 5], False, {
        "esrb": ("m", "Violence\r\nBlood and Gore\r\nSuggestive Themes\r\nLanguage\r\nUse of Alcohol"),
        "dejus": ("16", "Violência\r\nInteracio de Usarios \r\nCompras on-line"),
        "oflc": ("m", "Supernatural Themes\r\nViolence and Sexualised Imagery"),
    }),
    "Stellar Blade": ([1, 2, 5], False, {
        "esrb": ("m", "Violence\r\nBlood and Gore\r\nSuggestive Themes\r\nLanguage\r\n"),
        "pegi": ("18", "Violence"),
        "oflc": ("ma15", "Strong fantasy violence"),
        "nzoflc": ("r16", "Bloody violence"),
        "dejus": ("16", "Violência Extrema\r\nConteúdo sexual\r\nDrogas lícitas\r\n"),
        "csrr": ("R", "性\r\n暴力"),
    }),
    "DEAD OR ALIVE 6": ([1, 2, 5], False, {
        "esrb": ("m", "Blood\r\nSexual Themes\r\nViolence"),
        "pegi": ("16", "Violence\r\nIn-Game Purchases"),
        "dejus": ("16", "Violência\r\nConteúdo sexual"),
        "csrr": ("R", "Sexuality\r\nViolence"),
    }),
    "Bayonetta": ([1, 2, 5], False, {
        "esrb": ("m", "Blood and Gore, Intense Violence, Partial Nudity, Strong Language, Suggestive Themes"),
        "pegi": ("18", "Extreme violence, Strong Language"),
        "oflc": ("ma15", "Strong Violence"),
        "dejus*": ("16", "Violência Extrema\nLinguagem imprópria\nConteúdo sexual"),
    }),
    "NieR:Automata": ([], False, {
        "esrb": ("m", "Blood\r\nPartial Nudity\r\nStrong Language\r\nViolence"),
        "pegi": ("18", "Bad language\r\nViolence"),
        "dejus": ("12", "conteúdo impacante\r\nViolência"),
    }),
    "PAYDAY 2": ([2, 5], False, {
        "esrb": ("m", "Blood\r\nDrug Reference\r\nIntense Violence\r\nStrong Language\r\nSuggestive Themes"),
        "dejus": ("18", "Violência\r\nMedo\r\nAtos criminosos\r\nLinguagem imprópria"),
    }),
    "THRONE AND LIBERTY": ([2, 5], False, {
        "esrb": ("t", "Violence\r\nBlood\r\nMild Suggestive Themes"),
        "dejus": ("14", "Violence\r\nSexual Content\r\nLegal Drugs"),
    }),
    "Psychonauts 2": ([], False, {
        "esrb": ("t", "Alcohol Reference\r\nCrude Humor\r\nFantasy Violence\r\nMild Language\r\nMild Suggestive Themes\r\nUse of Tobacco"),
        "csrr": ("C15", "Inappropriate Language\r\nSex\r\nTobacco Alcohol\r\nViolence"),
    }),
    "TEKKEN 8": ([], False, {
        "esrb": ("t", "Violence\r\nSuggestive Themes\r\nLanguage"),
        "dejus": ("12", "Violência\r\nConteúdo Sexual\r\nInteração de usuários\r\nCompras on-line"),
        "csrr": ("C15", "Sex"),
    }),
    "Borderlands 3": ([1, 2, 5], False, {
        "esrb": ("m", "Blood and Gore\r\nIntense Violence\r\nSexual Themes\r\nStrong Language"),
        "csrr": ("R", "Sex\r\nViolence\r\nImproper Language"),
    }),
    "The Witcher 3": ([1, 5], False, {
        "esrb": ("m", "Blood and Gore\r\nIntense Violence\r\nNudity\r\nStrong Language\r\nStrong Sexual Content"),
        "pegi": ("18", "Violence\r\nBad language\r\nIn-game Purchases"),
        "dejus": ("16", "Conteúdo Sexual\r\nDrogas Lícitas\r\nViolência"),
    }),
    "Cyberpunk 2077": ([1, 2, 5], False, {
        "esrb": ("m", "Blood and Gore\r\nIntense Violence\r\nNudity\r\nStrong Language\r\nStrong Sexual Content"),
        "dejus": ("18", "Conteúdo sexual\r\nDrogas\r\nViolência Extrema"),
        "csrr": ("R", "Sex\r\nViolence\r\nTabacco\r\nAlcohol"),
    }),
}  # fmt: skip


def ratings_of(boards):
    """In the shape Steam sends."""
    return {
        board.rstrip("*"): {
            "rating": grade,
            "descriptors": reasons,
            **({"rating_generated": "1"} if board.endswith("*") else {}),
        }
        for board, (grade, reasons) in boards.items()
    }
