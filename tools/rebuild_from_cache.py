# -*- coding: utf-8 -*-
"""Пересобирает XML перевода из кэша без повторного обращения к переводчику."""

from generate_ru import (
    OUT_CAM,
    OUT_FLAGS,
    OUT_HELP,
    apply_glossary_exact,
    apply_phrases,
    collect_stringtable_sources,
    find_fusion_root,
    generate_cam,
    generate_help,
    load_cache,
    parse_labels,
    save_cache,
    source_text,
    write_stringtable,
)


def normalize_cache(cache: dict) -> dict:
    updated = {}
    for src, dst in cache.items():
        exact = apply_glossary_exact(src)
        if exact is not None:
            updated[src] = exact
        else:
            updated[src] = apply_phrases(src, dst)
    return updated


def main() -> None:
    fusion = find_fusion_root()
    cache = normalize_cache(load_cache())
    save_cache(cache)
    for name, path in collect_stringtable_sources(fusion):
        write_stringtable(name, parse_labels(path), cache)
    print(f"StringTable пересобран, кэш: {len(cache)}")
    if OUT_CAM.exists() or True:
        generate_cam(fusion, cache)
    generate_help(fusion, cache)
    print("Готово.")


if __name__ == "__main__":
    main()
