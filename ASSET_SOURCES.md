# S.C.O.U.T. visual asset sources

S.C.O.U.T. is an independent, non-commercial student hackathon project and is not affiliated with, endorsed by, or sponsored by Supercell.

## Clash of Clans game icons

The hero, spell, troop and hero-equipment PNGs installed by `scripts/download_assets.py` are distributed in the public repository [The-Clashers/The-Clashers-Hub](https://github.com/The-Clashers/The-Clashers-Hub), whose game-icon asset README states that those icons originate from the [Supercell Fan Kit](https://fankit.supercell.com/d/vkEdmkUCngKw/game-assets).

The source README also points to the [Supercell Fan Content Policy](https://supercell.com/en/fan-content-policy/). Please review the current policy before publishing or distributing the project beyond a non-commercial student demo. Supercell and Clash of Clans are trademarks of Supercell.

## Hero campaign artwork

The wide hero-upgrade banner is a promotional Clash of Clans hero artwork hosted by DatoCMS for the Mooncolony project portfolio: [Supercell Hero Upgrade Key Art](https://mooncolony.co/project/supercell-hero-upgrade).

## Asset handling

- The script copies supported image assets into `assets/` on the developer's machine.
- The dashboard does not depend on image hotlinks after local installation.
- Missing files fall back to text/gradient placeholders; a wrong character or item image is never substituted.
- Do not describe reference-library assets as the player's owned or equipped items unless those fields exist in the player's village data.
