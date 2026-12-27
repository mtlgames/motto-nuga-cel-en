# Synopsis

Comedy strategy game. Tokyo's 23 wards are at war, each ruled by a Master and fought for by girls whose power comes
from their costumes. The player is the Master of Minato Ward (male, silent except for choices) and leads Red Lance.
Whoever solves the riddle of the Lost Apocrypha is said to rule the world.

Per-event notes with jokes, puns, near-copies and terms: `docs/notes/A.md` (events 1-24), `B.md` (25-75), `C.md`
(75-205), `D.md` (205-239). `7:103` means event 7, line 103 (`ev7:103`). `glossary.md` wins over any spelling there.

## Who is who

- Red Lance, Minato: **Crett** (talking cat, manager), **Maya** (earnest lead girl), **Leia** (hot-headed, once commander
  of Blue Sail), **Piyo** (childlike), **Serena** (strategist), **Murasaki** (frail strategist's aide).
- **Ruu** (Cats Ruu), Master of Shibuya, White Tail; ally from event 6. From event 14 also "**Ruru**" (Mutel Ruru), a
  transparent disguise. Everyone knows; she insists.
- **Riel**, Master of Ota, Blue Sail; magical medicine; ally after event 11. **Lamyu**, Master of Toshima, Green Seeds;
  Serena's elder sister, not by blood. **Chiyo**, secretly Master of Chiyoda, Orange Nail; Murasaki's friend.
  **Wel**, Master of Shinjuku, Purple Mace; a machine loyal to Zanbi. **Ann**, mage, ex-Red Lance, hunts the truth.
- Zanbi Army: **Palette** (staff officer), **Zanbi** (Demon King).
- Yellow Frau: four sisters, eldest first: **Luka, Rena, Rio, Roa**. Black Rock: **Maria** and her long-suffering soldier.

## Late reveals (do not give away early)

1. Serena's defection in event 14 is staged; the hint is in 6 and 12.
2. The speaker マスター in 19-20 is Orange Nail's monster, Chiyo's double, not the player.
3. Crett is a demon, the stand-in for Zanbi and the Demon King's betrothed (shown in 36-61, explained in 62, 64). Until
   then she only drops hints (13:110, 15:180, 18:85).
4. The real Zanbi is sealed in the player's bloodline (62). "Zanbi" speaking in the routes is Crett's stand-in.
5. Murasaki is not ill, only clumsy (91). Events 88-90 play the illness straight.

## Opening: Shibuya
scripts: event/000[1-6].json

The comic opening, the first practice battle and tutorial, war on Shibuya. Ruu turns out to be fighting for a starving
ward; Minato shares food and gains an ally.

## Ota
scripts: event/000[7-9].json event/001[0-1].json

Leia's past with Blue Sail. Riel uses evil arts supplied by Palette, loses, makes peace and hands over the first
Apocrypha. Ann watches from the side.

## Toshima
scripts: event/001[2-5].json

Serena leads the party into Lamyu's trap, joins the enemy and turns on Lamyu at the last moment. The second Apocrypha
is a gem. Ruru "the magical girl" joins.

## Chiyoda
scripts: event/001[6-9].json event/0020.json

Beach episode; Murasaki befriends Chiyo. Chiyoda's Master is a monster bound to Chiyo and used by Lamyu. A serious chapter.

## Shinjuku
scripts: event/002[1-9].json event/003[0-1].json

Wel and Palette steal the Apocrypha. Minato Tower is shelled until it falls (27 is that game over). Shinjuku is beaten,
Wel is questioned twice, then blows herself up with the tower. Ann learns the secret; Lamyu attacks her.

## Routes: Maya and Leia
scripts: event/003[2-9].json event/004[0-1].json

One story told six times, once per heroine: the heroine shields the Master and is stranded with him; the Zanbi Army
attacks the others; flight to the Lost Village; Ann arrives wounded; Crett shows her true side.

## Routes: Piyo and Serena
scripts: event/004[2-9].json event/005[0-1].json

As above. Event 49 is Serena's own: Lamyu, ruined by the evil arts, dies holding off the soldiers for her.

## Routes: Murasaki and Ruru
scripts: event/005[2-9].json event/006[0-1].json

As above. Ruru "confesses" that she is Ruu.

## Climax and endings
scripts: event/006[2-9].json event/007[0-1].json

Crett's quiz, the truth about the Master, the choice to break the seal. 63 the Master rules as Demon King, 64 the Master
and Crett die, 65 the seal holds and everyone goes home. 66-71 are the six heroine endings.

## Side stories: Maya and Leia
scripts: event/007[2-9].json

Maya's confession is always interrupted; the last time her "settle it in the woods" is taken for a suicide note. Leia
tries to invite the Master out and at last confesses under fireworks.

## Side stories: Piyo and Serena
scripts: event/008[0-7].json

Piyo on trial for eaten buns, a nightmare of being eaten, training to become beautiful. Serena's awful knitting, her
collapse, her borrowed love line.

## Side stories: Murasaki and Ruru
scripts: event/008[8-9].json event/009[0-5].json

Murasaki's "illness" and its diagnosis. Ruru's life between Minato and Shibuya, and how she finds she loves the Master.

## Weekend visits, dungeon messages, system events
scripts: event/009[6-9].json event/01[0-8]*.json event/019[0-5].json event/020[4-9].json event/021[0-3].json flow.json

Short visits (96-113), one-line dungeon messages by heroine (114-193), the idle game over (194-195), tutorials
(204, 205), special weapons (206-211), Crett's bonus fight (212), a debug viewer (213).

## Endings from the gallery
scripts: event/019[6-9].json event/020[0-3].json

Word-for-word copies of 66-71, 63 and 64 without the save prompt.

## Yellow Frau
scripts: event/021[4-9].json event/022*.json event/0230.json

Rio attacks against orders and loses; Roa quietly steers her sisters; Rena sneaks in to kill the Master and leaves
smitten; gloomy Luka turns into a real commander for one battle, then breaks.

## Black Rock and extras
scripts: event/023[1-9].json

Maria's petty sabotage and tickling sentences. 238 and 239 are "ratings boost" bath episodes.

## Gallery stories
scripts: story/*.json

Two prose stories: "Wel and Her Convictions" (101) and "A Day in the Life of Crett" (102).

## Menus and tables
scripts: tll.json system.json title.json names.json sdl/*.json

Menu help spoken by whichever girl keeps the room, system messages, names, items, skills, costumes.
