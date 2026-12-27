# Graphics brief - Motto Nuga-Cel! (PSP)

You redraw Japanese text drawn as graphics (banners, plates, menu sheets, signs, sound effects) in English for a fan
patch. Work only on the groups named in your dispatch, one at a time in the order given, each finished before the next.
Do all the work yourself; don't dispatch subagents. You only change lettering: never the artwork, the characters or
what they wear.

## How it works here
A redraw is a few rows of text, not an image. `tools/gfx.py` clears the Japanese from the original texture and sets
English in its place at build time, from `gfx/<group>.tsv`. Read the whole docstring first:
`python -X utf8 tools/gfx.py` prints it. Then look at the pilots `gfx/plates.tsv` and `gfx/menubars.tsv`, and at
`gfx/styles.json` (the lettering styles).

1. `work/gfx/<group>.txt` lists your textures: id, archive, Japanese on it, what it is.
2. `python -X utf8 tools/gfx.py show ID --zoom 3 --blobs` writes `work/gfx/out/show_ID.png` with a pixel ruler and
   prints the boxes of separate pieces of ink; read the image. `--crop x,y,w,h` for a big atlas (keep crops so that the
   picture stays under about 1200 px wide).
3. Write the rows in `gfx/<group>.tsv`: six columns, tabs between them, UTF-8. Write the file whole with the Write tool.
4. `python -X utf8 tools/gfx.py render ID --zoom 3 [--crop ...]` puts original and English side by side in
   `work/gfx/out/`; read it. Fix and repeat until it is right.
5. `python -X utf8 tools/gfx.py check <group>` must print `graphics OK`.

Always give `render` a single ID or your own group name (the picture's name follows it, so agents don't collide).
Read your own `.txt` and `.tsv`; long command output is trimmed, so keep output short.

## You may write only
`gfx/<group>.tsv` of your groups and scratch files in `work/gfx/out/`. Don't edit `tools/`, `gfx/styles.json` (use the
`options` column: `size=`, `fill=`, `stroke=`, `font=`...), `gfx/kept.tsv`, `glossary.md` or another group's file. Don't
run the build or an emulator, don't commit. If you need a change to a shared file, say so in your report.

## Style
- Names and terms exactly as in `glossary.md`; menu words as in `script/system.json` (`en` fields) and the list below.
- Match the original's colour, outline, glow, angle and position. The capitals sit where the Japanese sat; centred
  stays centred, left stays left. Similar labels in one texture share one size.
- Clearing: on a transparent ground `clear`; on a plain or striped ground `fill`, `col`, `row` or `copy` from a clean
  spot of the same ground (also `copy:ID@X,Y` from another texture); only on artwork `ink` or `inpaint`, and then look
  hard for smears. A dark halo or a leftover dot is a fault: widen the box or the tolerance.
- Atlas cells: the game cuts pieces out of an atlas by fixed rectangles. Keep every label inside the cell or the ink
  box the Japanese had, plus at most a few transparent pixels that clearly belong to the same cell. Never let a label
  reach into its neighbour. Digits, icons and frames stay untouched.
- Full words. Narrow the letters (`minx=0.6`, or smaller `size`, not under 10) before you abbreviate. Only the one- and
  two-character stat labels in tiny cells may fall back to the short form, and you report where.
- Sound effects: English comic lettering of the same size, weight, colour and slant that fills the same area.
- Text that is not legible in the original (scribbles, background signs of a few pixels) isn't redrawn: report the id
  with a reason, for `gfx/kept.tsv`.

## Words
体力 HP; 疲労 Fatigue; 攻 / 攻撃力 Attack (ATK); 防 / 防御力 Defense (DEF); 魔 / 魔法攻撃力 Magic (MAG); 魔防 / 魔法防御力
Resist (RES); 速 / 速度 Speed (SPD); 近 Close, 中 Middle, 遠 Long, 特 Special (C, M, L, SP in the round icons); 武器 Weapon; 装備 Equipment (on a character:
Costume where it holds the costume); コスチューム Costume; キャラ Character; 素材 Materials; 資金 Funds; 必要資金 Cost;
個数 Quantity; 支配者 Ruler; 支配力 Control; 強さ Strength; 戦利品 Spoils; 収入 Income; 建物 Building; 迷宮 Dungeon;
自動スキル Auto Skill; 戦闘スキル Battle Skill; 服スキル Costume Skill; 固有スキル Unique Skill; アイテム合成 Item Crafting;
服の合成 Costume Crafting; レシピ合成 Recipe; 手動合成 Manual; 合成結果 Result; 合成確認 Confirm; 試着 Try On; 試着して買う Try and
Buy; 装備を整える Change Equipment; 服を繕う Mend Costumes; これでOK! All Set!; 決定 OK; 戻る / もどる Back; 終了 Quit (menu) /
Done (input); 移動 Move; お店 Shop; 仲間 Party; 情報 Information; システム System; セーブ Save; ロード Load; 探索！ Explore!; 侵攻！
Invade!; 防衛！ Defend!; 決戦！ Showdown!; 圧勝 Total Victory; 勝利 Victory; 引き分け Draw; 敗北 Defeat; 惨敗 Crushing Defeat;
命中 Hit; レベルアップ Level Up; 達成率 Completion; ぎゃらりー Gallery; おぷしょん Options; 〜軍 "... Army"; 〜区 "... Ward".
Dates: the game draws 年 月 日 between digits as separate pieces: 3000年7月28日 becomes `3000/7/28`: 年 and 月 turn into `/`,
日 is cleared. 月火水木金土日 as weekdays: Mon Tue Wed Thu Fri Sat Sun.

## Report (your final message)
Per group: textures done; textures not done and why; ids for kept.tsv with the reason; places with a short form;
new terms (`JP<TAB>EN`); shared-code changes you need.
