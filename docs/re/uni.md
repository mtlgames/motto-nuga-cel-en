# Archives and containers

## `.uni` (verified: `python -X utf8 tools/uni.py probe work/disc/PSP_GAME/USRDIR/Data/*.uni`)

- Header is 0xA000 bytes (20 sectors) in all 11 files: `(u16 id, u16 sectors)` pairs, zero padded.
- Members follow in table order on 2048-byte sectors; `0xA000 + 2048 * sum(sectors)` = file size.
- Ids can start at 0 and are not consecutive. `tools/uni.py` `members()` reads them one at a time.
- `_gz` members are one gzip member each (some may hold several, zero padded: `scan_uni.gunzip_all`).
- **Guess:** the game reads the header at run time, so a member can grow if the table is rewritten.
  Why: offsets are implicit. Prove it in phase 3/5 with a resized member before relying on it.
- Free space: none needed inside an archive; a rebuilt, larger file is moved to the end of the ISO by
  `iso9660.patch`. A member is limited to 65535 sectors.

## `CLC2` (verified by walking every member)

`"CLC2", u32 count`, then `count` x `(u32 id, u32 offset, u32 size)`; offsets from the container start. Nests.
`05_Event`: 239 members, each a CLC2 holding one STCM2L script.

## `ART2` textures (verified: all 6,400+ references decode, `tools/art2.py`)

`"ART2", u32 bits (4/8/32), u32 width, u32 height, char name[16]`, pixels (not swizzled), then the RGBA palette.

## Inventory

`python -X utf8 tools/recon/scan_uni.py NAME.uni` writes `work/re/scan/NAME.tsv` (every leaf: magic, size,
Japanese strings). `10_dot` members (`CO2R` at 0x20) are battle sprite animations: their only strings are
animation labels (**guess**: never shown).
