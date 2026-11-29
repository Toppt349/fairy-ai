# Minecraft: the rest of the abilities, in batches

> **For agentic workers:** execute inline (superpowers:executing-plans).

The user asked for every ability in the list. Each batch is built, tested and tried before the next.

| Batch | Abilities | State |
|---|---|---|
| 1 | Progress while gathering, handing items over, looking into and taking from chests | done: tried in game |
| 2 | AI brain: orders with several steps, help when stuck (autonomy design, section 2.3) | built; not yet tried in game |
| 3 | Fighting, animals and farming for food and materials | needs a short design |
| 4 | Caves, diamonds | needs batch 3 |
| 5 | Building, the nether | needs designs of their own |

## Batch 1

**Rules**
- Taking from a chest happens only when the owner's own words ask for it. The model may not choose it.
- Handing over and taking are judged by the inventory, not by the call succeeding.
- Stop closes an open chest.

**Commands** `give {item, count?}`, `chest_look`, `chest_take {item, count?}`; progress `{do: "got", item, count, wanted}`.

- [x] Bot: tests, then code.
- [x] Fairy: phrases and replies.
- [x] Live on the server.
