# OTBM Map ID Converter

A standalone Python version of the item-ID converter used for legacy Frostcrown 8.60 maps. It rewrites source server item IDs to destination server item IDs by matching their client IDs through the two servers’ `items.otb` catalogs. The output keeps the source map dimensions and takes the item-catalog version fields from a known-good destination map.

## Run

Clone this repository and use Python 3.10 or newer. The converter uses the standard library. Supply your own source map, the correct `items.otb` for each server, and a working map for the destination server.

```bash
python convert_map_ids.py --map source.otbm --src-otb source-items.otb --dst-otb target-items.otb --dst-map target-reference.otbm --out converted.otbm
```

The output path must be new. Review the counts for remapped and dropped items, then open a copy of the result in your editor and validate it on a test server before deployment.

## Limitations

- Designed for legacy 16-bit item catalogs and TFS-style OTBM output used by the original 8.60 workflow. Other formats, newer protocol versions, and other server forks may be incompatible.
- Missing matches are dropped. If a removed item is a container, its contents are removed with it. For duplicate destination matches, the smallest server ID wins.
- `--fallback-same-id` keeps an otherwise unmapped numeric ID if it exists in the destination catalog. Equal numeric IDs can represent different items. Use it only after checking both catalogs.
- Matching client IDs does not verify sprite identity, item behavior, or every map attribute. Unknown tile attribute tails are copied as-is and may still contain unmapped data.
- The conversion covers map item references. Spawn and NPC XML, item definitions, scripts, quests, and server configuration need separate migration.
- The converter builds the full map tree in memory. Large maps can require several gigabytes of RAM.

## Contribute

This project is open for community maintenance under the [MIT License](LICENSE). Run `python -m unittest` before submitting a change. For format fixes, include a small synthetic fixture and the source and destination format versions so the case can be reproduced. The repository contains converter code and synthetic tests.
