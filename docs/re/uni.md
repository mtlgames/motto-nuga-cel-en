# Archives and containers

## `.uni` (verified: `python -X utf8 tools/uni.py probe work/disc/PSP_GAME/USRDIR/Data/*.uni`)

- Header is 0xA000 bytes (20 sectors) in all 11 files: `(u16 id, u16 sectors)` pairs, zero padded.
- Members follow in table order on 2048-byte sectors; `0xA000 + 2048 * sum(sectors)` = file size.
- Ids can start at 0 and are not consecutive. `tools/uni.py` `members()` reads them one at a time.
- `_gz` members are one gzip member each (some may hold several, zero padded: `scan_uni.gunzip_all`).
- **The EBOOT holds every member's position** (verified: rows match all 11 headers, `tests/test_identity.py`;
  with stale rows a boot of an ISO whose `01_Minku` members had grown gave a black screen). The game does not
  go by the header. ELF file offsets: archive directory at `0x373F50` (name[0x40], u32 members, u32 3, u32 first
  row; found by name, records are 0x50 bytes with one blank one), rows at `0x374400`, 16 bytes per member of all
  archives: `u32 start sector (from the file start), u32 sectors, u32, u32`. `eboot.set_layout` rewrites them and
  `build.py` calls it for every archive, so any resize means a re-signed EBOOT.
- **The EBOOT holds its own copy of 129 members** (verified: every stream equals the archive's; with only the archives
  changed the game kept showing the old textures). Gzip streams, 4-byte aligned, at ELF `0xCD0A0`-`0x21F420`; found
  through four lists at `0x21F420` of `u16 archive number (1 = 01_Minku), u16 member id, u32 address`, each ended by
  0xFFFF. They cover the menus, district plates and battle panels the game wants at once. `eboot.set_copies` packs
  them again after every change: the English ones are smaller in total, and it fails when they no longer fit.
- A recompressed (zlib) gzip stream loads (verified: every `01_Minku` member recompressed at its sector count
  boots to the title). The game's own compressor is not zlib, so unchanged members keep their original streams.
- Free space: none needed inside an archive; a rebuilt, larger file is moved to the end of the ISO by
  `iso9660.patch`. A member is limited to 65535 sectors.

## `CL3L` (verified: identity and a grown file)

`"CL3L", u32 0, u32 1, u32 sections (1), u32 section offset`; section `FILE_COLLECTION`: name[0x20], u32 files,
u32 data size, u32 data offset. At the data offset, 0x230-byte entries (name[0x200], u32 index, u32 offset from the
data offset, u32 size), then the files on 0x40 boundaries. `main.DAT` is an STCM2L script (some carry `ART2`
images in their data blocks); the `.ar2` files are `ART2`.

## `CLC2` (verified by walking every member)

`"CLC2", u32 count`, then `count` x `(u32 id, u32 offset, u32 size)`; offsets from the container start. Nests.
`05_Event`: 239 members, each a CLC2 holding one STCM2L script.

## `ART2` textures (verified: all 6,400+ references decode, `tools/art2.py`)

`"ART2", u32 bits (4/8/32), u32 width, u32 height, char name[16]`, pixels (not swizzled), then the RGBA palette.
Alpha 0x80 is opaque in most textures; in 15 redrawn ones (tutorial pictures, options board, the effects 斬 水 火 脱) it is 255, and 0x80 is half transparent there in the game (`gfx.opaque`, seen in event 205). A 256-colour palette is in the PS2's order: entries 8-15 and 16-23 of every 32 are swapped
(verified: the options board decodes as the game shows it only this way; of the 332 surveyed ones none reads better in
plain order). Until 2026-12-27 `art2.py` read it plain, so older sheets in `work/art/` have wrong colours at the edges.

## Inventory

`python -X utf8 tools/recon/scan_uni.py NAME.uni` writes `work/re/scan/NAME.tsv` (every leaf: magic, size,
Japanese strings). `10_dot` members (`CO2R` at 0x20) are battle sprite animations: their only strings are
animation labels (**guess**: never shown).
