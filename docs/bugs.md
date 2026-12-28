# Bug reports

## Release candidate playtest (phase 9, 2026-12-28)

Seven agent playtesters on the build of sha1 5585876c3c98961f13585d826cf443f688751d2a: chapter 1 from a cold boot,
the other chapters from the warp states, menus last. A warp state carries the pictures and text of the build it was made
on, so an old picture seen in one is not a report.

- [x] e07/0004 - wording - ev7:182 - the purpose read as a result - fixed
- [x] e07, e12, e19 - the office blackboard still read マスター. Redrawn as “Master” and checked in the game at 8x on `label/small_01`.
- [x] boot/0012 - wording - ev1:99 "The end!" sounds as if the game is over - fixed
- [x] e075/0001 - wording - ev75:110 "Am I not?" reads oddly - fixed
- [x] e084/0001 - wording - ev84:94 reads as cut off - fixed
- [x] e084/0002 - wording - ev84:118 "Drape it over you" - fixed
- [x] e214/0003 - wording - ev214:166 "I'm the ending" does not make sense - fixed
- [x] e047/0003 - wording - ev47:175 the choice "I have" reads as cut off - fixed
- [x] e037/0003, e047/0003 - wording - a page starting with a bare "!" or "!?" reads as a typo (ev37:159, ev42:160,
  ev47:164, ev47:180) - fixed
- [x] e057/0005 - wording - ev57:224 wide gap around the note mark - fixed
- [x] shop_buy/0000 - wording - the shop tabs read "Costume"/"Item" on one screen and "Costumes"/"Items" on the next -
  plural on every tab now
- [x] recruit_result/0000 - wording - elf:397278 "It's you!" does not say it hires - now "You're in!"
- [x] gal/0003-0010 - side story reader - letter spacing is uneven, wide gaps after "m" and "w" - waived: the reader is
  the game's own window at a small size; the same glyphs draw whole in the dialogue boxes, and the pages read
  correctly at native size. Changing its size would mean breaking both stories into pages again
- [x] boot/0010 - opening movie, the kanji on a delinquent's armband - waived: one kanji drawn into a moving character
  in a cartoon shot, the caption carries the scene
- [x] boot/0013 - "(" looks like a brace - waived: it is the font's "(" at the game's size; checked on a full frame
  (work/qa/tour/ev/001/0107.png) and in the font sheet
- [x] e084/0002 - the number on the stat banner is a full-width digit - waived: the engine formats the number itself,
  as in the original; the line is complete and readable
- [x] e239/0001 - the soldier's apology has Maria's name tag - waived: the Japanese game does the same, replayed on the
  original dump (work/playtest/orig239, step 0001)
- [x] e066/0002 - two long names in the staff roll are narrow or touch the picture - waived: both read in full
- [x] e230/0002 - small lettering on a tilted road sign - waived: a few pixels, unreadable in the original too
