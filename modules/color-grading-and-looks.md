# Craft Module — Color Grading & Visual Looks

Consistent color makes phone footage + stock B-roll + graphics feel shot on one camera.

## Grading Order (Never Do This Backwards!)
1. **Normalize Exposure & White Balance First:** Fix crushed shadows or blown highlights before styling (`eq`, `colorbalance`).
2. **Match B-Roll to A-Roll:** If the speaker is warm tungsten indoor (`#D97706` warmth), slightly warm cool stock B-roll so cuts don't feel pasted from different worlds.
3. **Apply Style Grade Last:** Subtle contrast S-curve + hue split + optional 2–3% film grain.

## Built-In FFmpeg Cross-Platform Look Recipes

| Look ID | Visual Mood | FFmpeg Filter Chain (`vf`) |
| :--- | :--- | :--- |
| `clean_natural` | Crisp, true-to-life studio clarity | `eq=contrast=1.05:brightness=0.01:saturation=1.06` |
| `warm_tungsten` | Cozy golden podcast / warm paper editorial | `colorbalance=rs=0.04:gs=0.01:bs=-0.05:rm=0.03:bm=-0.04,eq=contrast=1.08:saturation=1.08` |
| `teal_orange_cinema` | Moody Iman-style luxury contrast | `colorbalance=rs=-0.06:gs=-0.01:bs=0.07:rh=0.05:gh=0.01:bh=-0.05,eq=contrast=1.14:brightness=-0.02:saturation=0.92` |
| `high_key_bright` | Ali Abdaal airy sunlit studio | `eq=contrast=1.04:brightness=0.04:saturation=1.10:gamma=1.05` |
| `vox_archival` | Slightly desaturated warm print tone | `colorbalance=rs=0.03:gs=0.02:bs=-0.04,eq=contrast=1.06:saturation=0.84` |
| `noir_dramatic` | High-contrast monochrome flash / realization beat | `hue=s=0,eq=contrast=1.28:brightness=-0.03` |
| `hormozi_punch` | Punchy warm skin + deep blacks | `eq=contrast=1.16:brightness=-0.02:saturation=1.14` |

## Color Science Rules
- **Rec.709 / sRGB Consistency:** Always tag exports `-colorspace bt709 -color_primaries bt709 -color_trc bt709` and pixel format `yuv420p` so Chrome, Instagram, QuickTime, and Windows Media Player show identical colors without washed-out gamma shifts.
- **60-30-10 Palette Discipline:** 60% calm canvas/background, 30% structural cards/typography, 10% high-contrast accent (`#FACC15`, `#C4943A`, `#E06D53`, `#00D4FF`).
