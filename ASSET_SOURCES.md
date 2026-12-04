# S.C.O.U.T. visual assets, fonts and attribution

S.C.O.U.T. is an independent, non-commercial student fan project. It is not affiliated with, endorsed by, or sponsored by Supercell.

## Game data and image library

The optional local codex installer downloads structured reference data and image artwork from [ClashKingAssets](https://github.com/ClashKingInc/ClashKingAssets), whose README describes its hosted asset paths and asks downstream users to credit the project. The library is community-maintained and is not an official Supercell API. The installer copies image files into `assets/game/` and creates `assets/game_codex.json`; it does not hotlink images at runtime.

The static catalog is kept as a reference index. It does not claim that a player has unlocked, equipped, or upgraded any item. Player-owned state must come from the player's own data.

## Page environment artwork

The local room backgrounds are scenery thumbnails from the community-maintained [ClashKingAssets](https://github.com/ClashKingInc/ClashKingAssets) library. The installer downloads a small selected set (Classic, War Arena, Dark Ages, Toy Workshop, Crystal Caverns, Space and Champion) to `assets/game/sceneries/`. They are used as backgrounds for the Command Centre, Attack theatre, Hero Hall, Base Intelligence, Strategy Lab and related rooms. S.C.O.U.T. does not hotlink these images at runtime.

## Dashboard icons and hero key art

The small dashboard icon set in `assets/heroes/`, `assets/spells/`, `assets/equipment/`, and `assets/troops/` is copied from the game-icon collection maintained in [The-Clashers/The-Clashers-Hub](https://github.com/The-Clashers/The-Clashers-Hub/tree/main/src/assets/game-icons). Its asset README states that the icons originate from the [official Supercell Fankit](https://fankit.supercell.com/d/vkEdmkUCngKw/game-assets). The upstream repository is MIT-licensed as a software project; that license does not replace or grant ownership of Supercell's underlying game artwork, names, or trademarks.

The optional image at `assets/art/hero_upgrade_keyart.webp` is the Supercell Hero Upgrade key art shown in [Mooncolony's project credits](https://mooncolony.co/project/supercell-hero-upgrade). Credit for the artwork belongs to the artists Mingzhi Liang, Joel Chin, Mattia Rangoni, Gabriel Rubio, and Yulia Zhokova; art direction by Joris Dewolf; production by Lewis Cranfield. This project uses it only as unofficial, non-commercial fan-project artwork.

## Supercell fan-content rules

Any use of Supercell artwork or trademarks must follow the [Supercell Fan Content Policy](https://supercell.com/en/fan-content-policy/). In particular, S.C.O.U.T. must remain fan content, not imply Supercell endorsement, and display a clear unofficial-content notice. This is a student demo and must not be sold or monetized as a product.

Required visible notice:

> This material is unofficial and is not endorsed by Supercell. For more information see Supercell's Fan Content Policy: www.supercell.com/fan-content-policy.

Supercell and Clash of Clans are trademarks of Supercell.

## Typography

The dashboard loads the following open-source typefaces from Google Fonts:

- **Lilita One** — display headings and item names, designed by Juan Montoreano.
- **Nunito Sans** — interface text and controls.
- **Barlow Condensed** — resource values, levels and timers.

These families are distributed under the SIL Open Font License 1.1 in the Google Fonts library. The project uses the hosted CSS and does not redistribute font binaries. A connection to Google Fonts is needed for the custom faces; system-font fallbacks are included.

## Local asset handling

- Run `python scripts/sync_game_codex.py` to download the local reference codex.
- Images and downloaded static-data JSON are ignored by Git so the repository stays small.
- Missing image files use a text fallback. A different character or item is never substituted.
- The spell/equipment gallery is reference artwork, not a claim about the player's owned loadout.
