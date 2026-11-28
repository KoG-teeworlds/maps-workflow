"""Generate Teeworlds vote menus from the KoG map catalogue."""

from pathlib import Path

import polars as pl

FILLED_STAR = "★"
EMPTY_STAR = "☆"
BLANK_VOTE_CHARACTER = " "
DIFFICULTIES = ("SOL", "ESY", "MN", "HRD", "INS", "EXT", "MOD")
LENGTH_ORDER = ("XXS", "XS", "S", "M", "L", "XL", "XXL", "XXXL", "WTF", "N/A")
LENGTH_GROUPS = {
    "Short Maps": frozenset(("XXS", "XS")),
    "Medium Maps": frozenset(("S", "M")),
    "Long Maps": frozenset(("L", "XL")),
    "Very Long Maps": frozenset(("XXL", "XXXL", "WTF")),
    "Other Maps": frozenset(("N/A",)),
}


def get_stars(value: str, max_stars: int) -> str:
    """Return a bounded filled/empty star representation."""
    try:
        filled_count = int(value.strip("+"))
    except (ValueError, AttributeError):
        filled_count = 0

    filled_count = min(max(filled_count, 0), max_stars)
    return FILLED_STAR * filled_count + EMPTY_STAR * (max_stars - filled_count)


def get_group_name(length: str) -> str:
    """Return the display group for a map length."""
    return next((group for group, lengths in LENGTH_GROUPS.items() if length in lengths), "Other Maps")


def truncate_display_name(map_name: str, mapper: str, limit: int = 31) -> str:
    """Fit ``map_name by mapper`` into the configured display-name limit."""
    available = max(0, limit - len(f"{map_name} by "))
    return mapper[:available]


def _validated_cfg_text(value: object, field_name: str) -> str:
    """Reject characters that can terminate or chain a console command."""
    text = str(value)
    if any(ord(character) < 32 or ord(character) == 127 or character == ";" for character in text):
        raise ValueError(f"{field_name} contains a forbidden control or command-separator character")
    return text


def quote_cfg(value: object, field_name: str = "value") -> str:
    """Quote one Teeworlds config argument without allowing command injection."""
    text = _validated_cfg_text(value, field_name)
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def format_vote_line(display: str, map_name: str) -> str:
    """Build a safely nested ``add_vote``/``change_map`` command."""
    safe_map_name = _validated_cfg_text(map_name, "map_name")
    command = f"change_map {quote_cfg(safe_map_name, 'map_name')}"
    return f"add_vote {quote_cfg(display, 'display')} {quote_cfg(command, 'command')}"


def _length_rank_expression() -> pl.Expr:
    expression = pl.when(pl.col("length") == LENGTH_ORDER[0]).then(pl.lit(0))
    for rank, length in enumerate(LENGTH_ORDER[1:], start=1):
        expression = expression.when(pl.col("length") == length).then(pl.lit(rank))
    return expression.otherwise(pl.lit(99)).alias("length_rank")


def _map_vote_line(row: dict[str, object], difficulty: str) -> str:
    map_name = _validated_cfg_text(row["map_name"], "map_name")
    mapper = _validated_cfg_text(row["mappers"], "mappers")
    mapper = truncate_display_name(map_name, mapper)
    max_stars = 5 if difficulty in {"MOD", "SOL"} else 4 if difficulty == "EXT" else 3
    stars = get_stars(str(row["stars"]), max_stars)

    suffix = f"{stars} | {row['points']} pts"
    if difficulty not in {"MOD", "SOL"}:
        suffix = f"{stars} | {row['length']} | {row['points']} pts"
    return format_vote_line(f"{map_name} by {mapper} | {suffix}", map_name)


def generate_vote_file(df: pl.DataFrame, difficulty: str, output_dir: Path) -> Path | None:
    """Generate one difficulty vote file and return its path."""
    difficulty_maps = df.filter(pl.col("difficulty") == difficulty)
    if difficulty_maps.is_empty():
        return None

    blank_vote_counter = 1
    output_lines = [f'add_vote {quote_cfg(BLANK_VOTE_CHARACTER * blank_vote_counter)} "info"']
    blank_vote_counter += 1

    if difficulty in {"MOD", "SOL"}:
        maps_sorted = difficulty_maps.sort("map_name")
        output_lines.append(f'add_vote {quote_cfg(f"__________ {difficulty} Maps __________")} "info"')
        output_lines.extend(_map_vote_line(row, difficulty) for row in maps_sorted.to_dicts())
    else:
        maps_sorted = (
            difficulty_maps.with_columns(pl.col("length").fill_null("N/A"))
            .with_columns(_length_rank_expression())
            .sort(("length_rank", "map_name"))
            .drop("length_rank")
        )
        current_group = ""
        for row in maps_sorted.to_dicts():
            group_name = get_group_name(str(row["length"]))
            if group_name != current_group:
                if current_group:
                    output_lines.append(f'add_vote {quote_cfg(BLANK_VOTE_CHARACTER * blank_vote_counter)} "info"')
                    blank_vote_counter += 1
                current_group = group_name
                output_lines.append(f'add_vote {quote_cfg(f"__________ {current_group} __________")} "info"')
            output_lines.append(_map_vote_line(row, difficulty))

    output_lines.append(f'add_vote {quote_cfg(BLANK_VOTE_CHARACTER * 7)} "info"')
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"votes_{difficulty.lower()}.cfg"
    output_path.write_text("\n".join(output_lines) + "\n", encoding="utf-8")
    return output_path


def generate_votes(csv_path: str | Path = "kog_maps.csv", output_dir: str | Path = "votes") -> list[Path]:
    """Generate every configured vote menu from ``csv_path``."""
    data = pl.read_csv(csv_path, schema_overrides={"stars": pl.String}, quote_char=None)
    destination = Path(output_dir)
    return [path for difficulty in DIFFICULTIES if (path := generate_vote_file(data, difficulty, destination))]


if __name__ == "__main__":
    generate_votes()
