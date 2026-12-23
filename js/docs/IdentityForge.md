# Identity Forge

Builds one coherent person and describes them as a prompt. No model, no API key, no internet.

## Quick start

1. Connect `prompt_text` to the `text` input of your CLIP Text Encode node.
2. Queue. Every run makes a new person.
3. See someone you like? Set the control under `seed` to **fixed**. The same seed and settings give the same person.

## Locking a field

- **Random**: a new value every run.
- **Any other value**: locked. The rest of the person is built to suit it.
- **None**: left out of the prompt.

**Roll + lock all fields** fills every Random field once so you can edit from there. **Unlock all** sets everything back to Random.

## Seeing the back

Set `shot_type` to a view from behind. Well-known costumes then describe their back (the cape, the emblem) instead of the chest.

## Adding a theme

Connect one of these nodes' `character_json` to `archetype_json`. To use several, chain them through their `upstream` inputs.

| Node | Gives you |
| --- | --- |
| Identity Forge Cosplayer | A known character's costume, or the full character |
| Identity Forge Archetype | A role or era: knight, sorceress, 1990s Goth |
| Identity Forge Creature | An animal, monster or alien, or a mix |
| Identity Forge Modifier | A twist on one element, or something to hold |
| Identity Forge Vault Load | A character you saved |

## Outputs

| Output | Use it for |
| --- | --- |
| `prompt_text` | The full prompt: person, outfit and scene |
| `subject_text` | The person and outfit only, for a scene you write yourself |
| `prompt_json` | The sheet nodes and Vault Save |

## One person, several images

Connect `prompt_json` to a sheet node, and the sheet's `prompt` to CLIP Text Encode. One queue renders the whole set.

| Node | Changes only |
| --- | --- |
| Identity Forge Turnaround | The camera angle |
| Identity Forge Expression Sheet | The expression |
| Identity Forge Outfit Sheet | The clothes |
| Identity Forge Scene Sheet | The place, and clothes to suit it |
| Identity Forge Age Progression | The age |

Ready-made workflows for each are under **Templates**, in this pack's section. Hover any control for its own help.

[Full usage guide](https://github.com/EnragedAntelope/comfyui-identity-forge/blob/main/docs/usage.md)
