# OSO experiment: style kit

**Owner:** Designer (reports to the PM). The project's overall look, for every role to reuse: palette in light and dark, type, spacing, the style of diagrams and charts, reusable elements. Directions go to the client as decision cards before anyone builds on one.

## Night circuit: the look of the race front end

Chosen by the client on cards `race-look-1` (2026-12-25), from three mockups (`docs/cards/race-look-1.mockups.py`, `night()`). One dark theme by choice; there is no light version. So far it is used only by the race front end (`viewer/`); the report page keeps its own plain look.

**Idea:** a dark screen with a faint dot grid; thin lines like a circuit board; things that are lit or moving glow; agents are moving lights; money burns down like a fuse.

**Colours** (CSS custom properties in `viewer/style.css`)

| Token | Value | Use |
|---|---|---|
| `--bg` | `#070b16` | ground |
| `--line` | `#243049` | unlit lines, rules |
| `--ink` | `#e8eefc` | text |
| `--dim` | `#7d8aa8` | secondary text, unlit steps |
| `--bad` | `#ff5c5c` | wrong or stopped, always with a cross, or on the line that says not to trust the tasks a warning triangle, never colour alone |
| `--t1` | `#5ad1ff` | Single agent |
| `--t2` | `#ffb347` | Manager + workers |
| `--t3` | `#ff6fae` | Three separate tries |
| `--t4` | `#a78bfa` | The fourth setup of a set: Manager + cheap workers in `Practice run`; Single agent, clears its memory in the world Long conversations tire |

A team keeps its colour everywhere within a set, and the three main setups keep theirs in every set. `--t4` is the one shared colour: it stands for whichever fourth setup a set has (stage 2, 2026-12-25). No set has both, so no view needs five colours; a set that did would need a fifth colour, checked as below, before it is shown. Text never wears a team colour except the team's own name.

**Check of the team colours** (the `dataviz` skill's validator, dark mode, ground `#070b16`, every pair compared, 2026-12-25):
- Colour-blind separation: passes (worst pair `--t4` and `--t1`, 11.5; the target is 8).
- Full-colour separation: passes (worst pair `--t3` and `--t4`, 18.0; the floor is 15).
- Contrast against the ground: passes for all four.
- Lightness band: fails. The validator wants dark-mode colours between 0.48 and 0.70 lightness; ours are 0.71 to 0.82. Kept on purpose: the three colours are the ones on the mockup the client chose, they glow by design, and they sit within a narrow band of each other, so no team outweighs another. PM's call, open to the client.
- The fourth colour was first a green, `#9be37a`. It failed colour-blind separation from the amber (4.9), so it was replaced by the violet above before the page was sent.

**Type:** labels and numbers in `Chakra Petch`; captions and anything longer than a label in `IBM Plex Sans` at 15 px or more (the card noted small text is harder to read in this look); numbers with `font-variant-numeric: tabular-nums`. One exception to the 15 px (stage 3, 2026-12-25): code, proofs and the first prompt, in the panel `What it wrote`, are set in `IBM Plex Mono` (400) at 14 px, in `--ink`, never wrapped, in a block that scrolls inside itself. No syntax colours. The words around the block keep to 15 px or more.

**Marks:** a step is a small disc, dim ring when unsolved, lit in the team's colour when right; a thin red ring means it passed the checks an agent can see but is wrong; a cross means it broke at the final check; a wider white ring means the panel beside the map shows this step. An agent is a bright light, hollow while its answer is being checked. Glow is additive and only on lit or moving things.

**Motion:** nothing moves that cannot be paused; with reduced motion the page opens paused and draws settled states.
