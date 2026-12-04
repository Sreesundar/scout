# S.C.O.U.T. visual assets, fonts and attribution

S.C.O.U.T. is an independent, non-commercial student fan project. It is not affiliated with, endorsed by, or sponsored by Supercell.

## Game data and image library

The optional local codex installer downloads structured reference data and image artwork from [ClashKingAssets](https://github.com/ClashKingInc/ClashKingAssets), whose README describes its hosted asset paths and asks downstream users to credit the project. The library is community-maintained and is not an official Supercell API. The installer copies image files into `assets/game/` and creates `assets/game_codex.json`; it does not hotlink images at runtime.

The static catalog is kept as a reference index. It does not claim that a player has unlocked, equipped, or upgraded any item. Player-owned state must come from the player's own data.

## Supercell fan-content rules

Any use of Supercell artwork or trademarks must follow the [Supercell Fan Content Policy](https://supercell.com/en/fan-content-policy/). In particular, S.C.O.U.T. must remain fan content, not imply Supercell endorsement, and display a clear unofficial-content notice. This is a student demo and must not be sold or monetized as a product.

Required visible notice:

> This material is unofficial and is not endorsed by Supercell. For more information see Supercell's Fan Content Policy: www.supercell.com/fan-content-policy.

Supercell and Clash of Clans are trademarks of Supercell.

## Fonts

The visual system is configured to use the following font files **when the developer has a licensed/authorized copy locally**:

- `assets/fonts/SupercellMagic.ttf` — display / title font
- `assets/fonts/CCBackBeat.ttf` — body / compact UI font

The project does not redistribute font binaries. Obtain fonts only from an authorized source and make sure your intended use is licensed. The application falls back to similar system/web fonts when those files are absent. Font identification as You Blockhead / Back Beat is community typography research, not an official Supercell font specification.

## Local asset handling

- Run `python scripts/sync_game_codex.py` to download the local reference codex.
- Images and downloaded static-data JSON are ignored by Git so the repository stays small.
- Missing image files use a text fallback. A different character or item is never substituted.
- The spell/equipment gallery is reference artwork, not a claim about the player's owned loadout.
