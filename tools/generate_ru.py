# -*- coding: utf-8 -*-
"""Генерация русской локализации Fusion 360 из установленных английских ресурсов."""

from __future__ import annotations

import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from pathlib import Path

from glossary import EXACT, KEEP_AS_IS, PHRASES, POST_FIXES

ROOT = Path(__file__).resolve().parents[1]
CACHE_PATH = ROOT / "cache" / "translations.json"
OUT_RU = ROOT / "files" / "ru-RU"
OUT_CAM = ROOT / "files" / "russian_ru.xml"
OUT_FLAGS = ROOT / "files" / "featureflags.ru.xml"
OUT_HELP = ROOT / "files" / "ru-html"
OUT_HELP_FRAME = ROOT / "files" / "ru-html.html"

PLACEHOLDER_RE = re.compile(
    r"%\d+%|\$\{[^}]+\}|\{[^{}]+\}|https?://[^\s<>\"']+|<[^>]+>|&(?:[a-zA-Z]+|#\d+|#x[0-9A-Fa-f]+);"
)
CYRILLIC_RE = re.compile(r"[А-Яа-яЁё]")
LATIN_RE = re.compile(r"[A-Za-z]")
ONLY_SYMBOLS_RE = re.compile(r"^[\d\s\W_]+$", re.UNICODE)

COMMAND_OVERRIDES = {
    ("BooleanSubtract", "Cut"): "Вырез",
    ("Cut", "Cut"): "Вырезать",
    ("Trim", "Trim"): "Обрезка",
    ("Face", "Face"): "Грань",
}


def find_fusion_root() -> Path:
    prod = Path(os.environ["LOCALAPPDATA"]) / "Autodesk" / "webdeploy" / "production"
    ini_files = list(prod.glob("*/FusionLauncher.exe.ini"))
    if ini_files:
        text = ini_files[0].read_text(encoding="utf-8", errors="ignore")
        match = re.search(r"([0-9a-fA-F]{40})", text)
        if match:
            candidate = prod / match.group(1)
            if (candidate / "Fusion360.exe").exists():
                return candidate
    best = None
    best_ver = ""
    for folder in prod.iterdir():
        exe = folder / "Fusion360.exe"
        if exe.exists():
            ver = exe.stat().st_mtime
            if best is None or ver > best:
                best = folder
                best_ver = ver
    if not best:
        raise SystemExit("Не найдена установка Fusion 360.")
    return best


def load_cache() -> dict:
    if CACHE_PATH.exists():
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    return {}


def save_cache(cache: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")


def xml_escape(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def protect(text: str) -> tuple[str, list[str]]:
    tokens: list[str] = []

    def repl(match: re.Match) -> str:
        tokens.append(match.group(0))
        return f" XPH{len(tokens) - 1}X "

    return PLACEHOLDER_RE.sub(repl, text), tokens


def restore(text: str, tokens: list[str]) -> str:
    result = text
    for i, token in enumerate(tokens):
        for variant in (f"XPH{i}X", f"XPH{i}Х", f"ХPH{i}X", f"хph{i}х", f"Xph{i}X"):
            result = result.replace(variant, token)
        result = re.sub(rf"\s*XPH{i}X\s*", token, result, flags=re.IGNORECASE)
    return result


def placeholders_of(text: str) -> list[str]:
    return re.findall(r"%\d+%", text) + re.findall(r"\$\{[^}]+\}", text)


def looks_untranslatable(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    if stripped in KEEP_AS_IS:
        return True
    if ONLY_SYMBOLS_RE.match(stripped) and not LATIN_RE.search(stripped):
        return True
    if not LATIN_RE.search(stripped):
        return True
    return False


def apply_glossary_exact(text: str) -> str | None:
    stripped = text.strip()
    if stripped in EXACT:
        translated = EXACT[stripped]
        return text.replace(stripped, translated, 1) if text != stripped else translated
    lower_map = {k.lower(): v for k, v in EXACT.items()}
    if stripped.lower() in lower_map and stripped.lower() == stripped:
        return lower_map[stripped.lower()]
    return None


def apply_phrases(source: str, translated: str) -> str:
    result = translated
    src_l = source.lower()
    cad_swaps = [
        ("edge", [("края", "рёбра"), ("край", "ребро"), ("краев", "рёбер"), ("краям", "рёбрам"), ("краями", "рёбрами")]),
        ("edges", [("края", "рёбра"), ("краев", "рёбер"), ("краям", "рёбрам")]),
        ("face", [("лицо", "грань"), ("лица", "грани")]),
        ("body", [("тело", "тело")]),
        ("sketch", [("набросок", "эскиз"), ("эскиза эскиза", "эскиза")]),
        ("fillet", [("филе", "скругление"), ("Филе", "Скругление"), ("сопряжение", "скругление"), ("Сопряжение", "Скругление")]),
        ("chamfer", [("фаска", "фаска")]),
        ("extrude", [("экструдировать", "выдавить"), ("экструзия", "выдавливание")]),
        ("extend", [("расширить", "удлинить"), ("расширения", "удлинения")]),
        ("joint", [("сустав", "соединение"), ("стык", "соединение")]),
        ("browser", [("браузер", "браузер")]),
        ("timeline", [("шкала времени", "временная шкала"), ("график", "временная шкала")]),
    ]
    for key, pairs in cad_swaps:
        if key in src_l:
            for bad, good in pairs:
                result = result.replace(bad, good)
                result = result.replace(bad.capitalize(), good.capitalize())
    for bad, good in POST_FIXES:
        if bad in result:
            if bad.lower() == "филе" and "fillet" not in src_l:
                continue
            if bad.lower().startswith("короб") and "box" not in src_l:
                continue
            result = result.replace(bad, good)
    if source[:1].isupper() and result:
        result = result[:1].upper() + result[1:]
    return result


def google_translate(text: str, retries: int = 5) -> str:
    query = urllib.parse.quote(text)
    url = (
        "https://translate.googleapis.com/translate_a/single"
        f"?client=gtx&sl=en&tl=ru&dt=t&q={query}"
    )
    last_error = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
            parts = []
            for item in payload[0]:
                if item and item[0]:
                    parts.append(item[0])
            return "".join(parts).strip()
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, IndexError) as exc:
            last_error = exc
            time.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"Не удалось перевести строку: {last_error}")


def translate_one(text: str, cache: dict) -> str:
    if text in cache:
        return cache[text]
    exact = apply_glossary_exact(text)
    if exact is not None:
        cache[text] = exact
        return exact
    if looks_untranslatable(text):
        cache[text] = text
        return text

    protected, tokens = protect(text)
    if not LATIN_RE.search(protected):
        cache[text] = text
        return text

    translated = google_translate(protected)
    translated = restore(translated, tokens)
    translated = apply_phrases(text, translated)
    if placeholders_of(text) != placeholders_of(translated):
        translated = text
    cache[text] = translated
    return translated


BATCH_SEP = "\n<|>\n"


def translate_batch(items: list[str]) -> list[tuple[str, str]]:
    prepared: list[tuple[str, str, list[str]]] = []
    ready: list[tuple[str, str]] = []
    for item in items:
        exact = apply_glossary_exact(item)
        if exact is not None:
            ready.append((item, exact))
            continue
        if looks_untranslatable(item):
            ready.append((item, item))
            continue
        protected, tokens = protect(item)
        if not LATIN_RE.search(protected):
            ready.append((item, item))
            continue
        prepared.append((item, protected, tokens))

    if not prepared:
        return ready

    joined = BATCH_SEP.join(p[1] for p in prepared)
    try:
        translated_joined = google_translate(joined)
        parts = translated_joined.split("<|>")
        if len(parts) != len(prepared):
            raise RuntimeError("batch split mismatch")
    except Exception:
        parts = None

    if parts is None:
        for item, protected, tokens in prepared:
            translated = google_translate(protected)
            translated = restore(translated, tokens)
            translated = apply_phrases(item, translated)
            if placeholders_of(item) != placeholders_of(translated):
                translated = item
            ready.append((item, translated))
        return ready

    for (item, _protected, tokens), raw in zip(prepared, parts):
        translated = restore(raw.strip(), tokens)
        translated = apply_phrases(item, translated)
        if placeholders_of(item) != placeholders_of(translated):
            translated = item
        ready.append((item, translated))
    return ready


def make_batches(strings: list[str], max_chars: int = 1400, max_items: int = 20) -> list[list[str]]:
    batches: list[list[str]] = []
    current: list[str] = []
    size = 0
    for item in strings:
        extra = len(item) + len(BATCH_SEP)
        if current and (len(current) >= max_items or size + extra > max_chars):
            batches.append(current)
            current = []
            size = 0
        current.append(item)
        size += extra
    if current:
        batches.append(current)
    return batches


def translate_many(strings: list[str], cache: dict, workers: int = 6) -> None:
    pending = [s for s in strings if s not in cache]
    total = len(pending)
    print(f"К переводу: {total} строк (в кэше уже {len(strings) - total})", flush=True)
    done = 0
    batches = make_batches(pending)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(translate_batch, batch) for batch in batches]
        for future in as_completed(futures):
            for src, dst in future.result():
                cache[src] = dst
                done += 1
            if done % 100 == 0 or done >= total:
                print(f"  {done}/{total}", flush=True)
            if done % 200 == 0:
                save_cache(cache)
    save_cache(cache)


def parse_labels(path: Path) -> list[dict]:
    tree = ET.parse(path)
    labels = []
    for node in tree.getroot().findall("label"):
        labels.append(
            {
                "commandName": node.get("commandName") or "",
                "devLabel": node.get("devLabel") or "",
                "translation": node.get("translation") or "",
            }
        )
    return labels


def source_text(label: dict) -> str:
    translation = html.unescape(label["translation"]).strip()
    dev = html.unescape(label["devLabel"])
    if translation and translation != dev and CYRILLIC_RE.search(translation) is None:
        # В части файлов de-DE английский лежит в translation.
        if LATIN_RE.search(translation):
            return html.unescape(label["translation"])
    return html.unescape(label["devLabel"])


def collect_stringtable_sources(fusion: Path) -> list[tuple[str, Path]]:
    en_dir = fusion / "StringTable" / "en-US"
    de_dir = fusion / "StringTable" / "de-DE"
    files = []
    for path in sorted(en_dir.glob("*.xml")):
        files.append((path.name, path))
    if de_dir.exists():
        existing = {name for name, _ in files}
        for path in sorted(de_dir.glob("*.xml")):
            if path.name not in existing:
                files.append((path.name, path))
    return files


def write_stringtable(name: str, labels: list[dict], cache: dict) -> None:
    OUT_RU.mkdir(parents=True, exist_ok=True)
    lines = ["<?xml version='1.0' encoding='utf-8'?>", "<Resource>"]
    for label in labels:
        src = source_text(label)
        command = label["commandName"]
        override = COMMAND_OVERRIDES.get((command, src.strip()))
        translated = override if override else cache.get(src, src)
        if not src.strip():
            translated = ""
        lines.append(
            '\t<label commandName="{cmd}" devLabel="{dev}" translation="{tr}" />'.format(
                cmd=xml_escape(command),
                dev=xml_escape(html.unescape(label["devLabel"])),
                tr=xml_escape(translated),
            )
        )
    lines.append("</Resource>")
    (OUT_RU / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def generate_stringtable(fusion: Path, cache: dict) -> None:
    sources = collect_stringtable_sources(fusion)
    all_strings: set[str] = set()
    parsed: list[tuple[str, list[dict]]] = []
    for name, path in sources:
        labels = parse_labels(path)
        parsed.append((name, labels))
        for label in labels:
            text = source_text(label)
            if text.strip():
                all_strings.add(text)
    print(f"StringTable: {len(parsed)} файлов, {len(all_strings)} уникальных строк")
    translate_many(sorted(all_strings, key=len), cache)
    for name, labels in parsed:
        write_stringtable(name, labels, cache)
    print(f"Записано: {OUT_RU}")


def generate_cam(fusion: Path, cache: dict) -> None:
    src = fusion / "Applications" / "CAM360" / "Data" / "Translations" / "german_de.xml"
    flags = fusion / "Applications" / "CAM360" / "Data" / "Translations" / "featureflags.en.xml"
    ns = "http://www.hsmworks.com/xml/2008/locale"
    tree = ET.parse(src)
    messages = []
    strings = set()
    for node in tree.getroot().findall(f"{{{ns}}}message"):
        name = node.get("name") or ""
        messages.append(name)
        if name.strip():
            strings.add(name)
    print(f"CAM: {len(messages)} сообщений, {len(strings)} уникальных")
    translate_many(sorted(strings, key=len), cache)

    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>',
        f'<locale xmlns="{ns}">',
        "  <description>Russian</description>",
        "  <country>ru</country>",
    ]
    for name in messages:
        translated = cache.get(name, name) if name.strip() else name
        lines.append(
            f'  <message name="{xml_escape(name)}">{xml_escape(translated)}</message>'
        )
    lines.append("</locale>")
    OUT_CAM.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if flags.exists():
        flag_tree = ET.parse(flags)
        flag_strings = set()
        flag_messages = []
        for node in flag_tree.getroot().findall("message"):
            name = node.get("name") or ""
            value = (node.text or "").strip() or name
            flag_messages.append((name, value))
            if value:
                flag_strings.add(value)
        translate_many(sorted(flag_strings, key=len), cache)
        flag_lines = [
            '<?xml version="1.0" encoding="UTF-8" standalone="no"?>',
            "<locale>",
            "  <description>Russian</description>",
            "  <country>ru</country>",
        ]
        for name, value in flag_messages:
            flag_lines.append(
                f'  <message name="{xml_escape(name)}">{xml_escape(cache.get(value, value))}</message>'
            )
        flag_lines.append("</locale>")
        OUT_FLAGS.write_text("\n".join(flag_lines) + "\n", encoding="utf-8")
    print(f"Записано: {OUT_CAM}")


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[tuple[str, str]] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self._skip += 1
        stored_attrs = []
        for key, value in attrs:
            if (
                key in {"title", "alt", "placeholder"}
                and value
                and LATIN_RE.search(value)
            ):
                stored_attrs.append((key, value, True))
                self.parts.append(("attr-src", value))
            else:
                stored_attrs.append((key, value, False))
        self.parts.append(("start", tag, stored_attrs))

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self._skip:
            self._skip -= 1
        self.parts.append(("html", f"</{tag}>"))

    def handle_startendtag(self, tag, attrs):
        stored_attrs = []
        for key, value in attrs:
            if (
                key in {"title", "alt", "placeholder"}
                and value
                and LATIN_RE.search(value)
            ):
                stored_attrs.append((key, value, True))
                self.parts.append(("attr-src", value))
            else:
                stored_attrs.append((key, value, False))
        self.parts.append(("startend", tag, stored_attrs))

    def handle_data(self, data):
        if self._skip:
            self.parts.append(("html", data))
        elif data.strip() and LATIN_RE.search(data):
            self.parts.append(("text", data))
        else:
            self.parts.append(("html", data))

    def handle_comment(self, data):
        self.parts.append(("html", f"<!--{data}-->"))

    def handle_decl(self, decl):
        self.parts.append(("html", f"<!{decl}>"))


def generate_help(fusion: Path, cache: dict) -> None:
    src_dir = fusion / "NeuCAM" / "UI" / "NeuCAMUI" / "Resources" / "Help" / "en-html"
    if not src_dir.exists():
        print("CAM-справка не найдена, пропускаю.")
        return
    files = list(src_dir.rglob("*"))
    html_files = [p for p in files if p.is_file() and p.suffix.lower() in {".html", ".htm"}]
    print(f"CAM-справка: {len(html_files)} HTML")
    extracted: dict[Path, TextExtractor] = {}
    strings = set()
    for path in html_files:
        parser = TextExtractor()
        try:
            parser.feed(path.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            continue
        extracted[path] = parser
        for part in parser.parts:
            kind = part[0]
            if kind in {"text", "attr-src"}:
                core = part[1].strip()
                if core:
                    strings.add(core)
    translate_many(sorted(strings, key=len), cache)

    OUT_HELP.mkdir(parents=True, exist_ok=True)
    for path, parser in extracted.items():
        rel = path.relative_to(src_dir)
        out_path = OUT_HELP / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        chunks = []
        for part in parser.parts:
            kind = part[0]
            if kind == "text":
                value = part[1]
                core = value.strip()
                translated = cache.get(core, core)
                chunks.append(value.replace(core, translated, 1) if core else value)
            elif kind in {"start", "startend"}:
                tag, stored_attrs = part[1], part[2]
                attr_txt = ""
                for key, value, translatable in stored_attrs:
                    if value is None:
                        attr_txt += f" {key}"
                    else:
                        shown = cache.get(value.strip(), value) if translatable else value
                        attr_txt += f' {key}="{html.escape(shown, quote=True)}"'
                closer = " />" if kind == "startend" else ">"
                chunks.append(f"<{tag}{attr_txt}{closer}")
            elif kind == "attr-src":
                continue
            else:
                chunks.append(part[1])
        out_path.write_text("".join(chunks), encoding="utf-8")

    # Копируем не-HTML ресурсы как есть.
    for path in files:
        if path.is_file() and path.suffix.lower() not in {".html", ".htm"}:
            rel = path.relative_to(src_dir)
            dest = OUT_HELP / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(path.read_bytes())

    frame_src = fusion / "NeuCAM" / "UI" / "NeuCAMUI" / "Resources" / "Help" / "en-html.html"
    if frame_src.exists():
        text = frame_src.read_text(encoding="utf-8", errors="ignore").replace("en-html", "ru-html")
        OUT_HELP_FRAME.write_text(text, encoding="utf-8")
    print(f"Записано: {OUT_HELP}")


def main() -> None:
    fusion = find_fusion_root()
    print(f"Fusion: {fusion}")
    cache = load_cache()
    generate_stringtable(fusion, cache)
    generate_cam(fusion, cache)
    generate_help(fusion, cache)
    save_cache(cache)
    print("Готово.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
