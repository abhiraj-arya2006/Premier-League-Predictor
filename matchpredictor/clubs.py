"""Club badges, and two shirt colours per club for when there is no badge.

Badges are trademarks of the clubs. They are loaded from the Premier League's
server when the page opens and are not stored in this project.
"""

BADGE_URL = "https://resources.premierleague.com/premierleague25/badges/{}.svg"
BADGE_IDS = {  # the "code" of each team in the Fantasy Premier League feed
    "Arsenal": 3, "Aston Villa": 7, "Bournemouth": 91, "Brentford": 94, "Brighton": 36,
    "Burnley": 90, "Cardiff": 97, "Chelsea": 8, "Coventry": 9, "Crystal Palace": 31,
    "Everton": 11, "Fulham": 54, "Huddersfield": 38, "Hull": 88, "Ipswich": 40, "Leeds": 2,
    "Leicester": 13, "Liverpool": 14, "Luton": 102, "Man City": 43, "Man United": 1,
    "Middlesbrough": 25, "Newcastle": 4, "Norwich": 45, "Nott'm Forest": 17,
    "Sheffield United": 49, "Southampton": 20, "Stoke": 110, "Sunderland": 56, "Swansea": 80,
    "Tottenham": 6, "Watford": 57, "West Brom": 35, "West Ham": 21, "Wolves": 39,
}

COLOURS = {
    "Arsenal": ("#DB0007", "#FFFFFF"), "Aston Villa": ("#670E36", "#95BFE5"),
    "Bournemouth": ("#DA291C", "#000000"), "Brentford": ("#D20000", "#FFFFFF"),
    "Brighton": ("#0057B8", "#FFFFFF"), "Burnley": ("#6C1D45", "#99D6EA"),
    "Cardiff": ("#0070B5", "#FFFFFF"), "Chelsea": ("#034694", "#034694"),
    "Coventry": ("#6CABDD", "#FFFFFF"), "Crystal Palace": ("#1B458F", "#C4122E"),
    "Everton": ("#003399", "#FFFFFF"), "Fulham": ("#FFFFFF", "#000000"),
    "Huddersfield": ("#0E63AD", "#FFFFFF"), "Hull": ("#F5971D", "#000000"),
    "Ipswich": ("#0033A0", "#FFFFFF"), "Leeds": ("#FFFFFF", "#FFCD00"),
    "Leicester": ("#003090", "#FDBE11"), "Liverpool": ("#C8102E", "#C8102E"),
    "Luton": ("#F78F1E", "#002D62"), "Man City": ("#6CABDD", "#1C2C5B"),
    "Man United": ("#DA291C", "#FBE122"), "Middlesbrough": ("#E21A23", "#FFFFFF"),
    "Newcastle": ("#000000", "#FFFFFF"), "Norwich": ("#FFF200", "#00A650"),
    "Nott'm Forest": ("#DD0000", "#FFFFFF"), "Sheffield United": ("#EE2737", "#000000"),
    "Southampton": ("#D71920", "#FFFFFF"), "Stoke": ("#E03A3E", "#FFFFFF"),
    "Sunderland": ("#EB172B", "#FFFFFF"), "Swansea": ("#FFFFFF", "#000000"),
    "Tottenham": ("#FFFFFF", "#132257"), "Watford": ("#FBEE23", "#000000"),
    "West Brom": ("#122F67", "#FFFFFF"), "West Ham": ("#7A263A", "#1BB1E7"),
    "Wolves": ("#FDB913", "#231F20"),
}
UNKNOWN = ("#B9ABA0", "#B9ABA0")  # a newly promoted club that isn't listed yet


def badge_url(name: str) -> str | None:
    return BADGE_URL.format(BADGE_IDS[name]) if name in BADGE_IDS else None


def colours(name: str) -> tuple[str, str]:
    return COLOURS.get(name, UNKNOWN)
