# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [disc.md](disc.md) | Disc files, prior work | verified unless marked |
| [uni.md](uni.md) | `.uni` archives, `CLC2`, `ART2`, inventory | verified unless marked |
| [text.md](text.md) | Encoding, tags, every text source, pointer formats | verified unless marked |
| [engine.md](engine.md) | Font, `TextSet`, tags, and what `tools/engine.py` patches | verified unless marked |
| [graphics.md](graphics.md) | Every Japanese element drawn as graphics | survey |
| [debug.md](debug.md) | Script loading, flow state, warps, the string viewer | verified |
