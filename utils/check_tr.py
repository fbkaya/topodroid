#!/usr/bin/env python3
"""
TopoDroid Türkçe (tr) çeviri doğrulama ve ilerleme takip betiği.
Kullanım: python utils/check_tr.py
"""

import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EN_DIR = ROOT / "res" / "values"
TR_DIR = ROOT / "int18" / "values-tr"
SYMBOLS_DIR = ROOT / "symbols-git"

FORMAT_RE = re.compile(r"%(?:\d+\$)?[-#+ 0,(]*(?:\d+)?(?:\.\d+)?[a-zA-Z]")
UNESCAPED_APOS_RE = re.compile(r"(?<!\\)'")


def get_formats(text: str) -> list[str]:
    if not text:
        return []
    # Ignore literal %%
    cleaned = text.replace("%%", "")
    return sorted(FORMAT_RE.findall(cleaned))


def check_strings() -> int:
    errors = 0
    en_root = ET.parse(EN_DIR / "strings.xml").getroot()
    tr_root = ET.parse(TR_DIR / "strings.xml").getroot()

    en_map = {
        el.attrib["name"]: (el.text or "")
        for el in en_root.findall("string")
        if el.attrib.get("translatable") != "false"
    }
    tr_map = {el.attrib["name"]: (el.text or "") for el in tr_root.findall("string")}

    extra = set(tr_map) - set(en_map)
    missing = set(en_map) - set(tr_map)

    if extra:
        print(f"[HATA] strings.xml içinde İngilizcede olmayan {len(extra)} anahtar var: {sorted(extra)[:10]}")
        errors += len(extra)
    if missing:
        print(f"[UYARI] strings.xml içinde eksik {len(missing)} anahtar var: {sorted(missing)[:10]}")

    translated = 0
    for name, tr_val in tr_map.items():
        if name not in en_map:
            continue
        en_val = en_map[name]
        if tr_val.strip() != en_val.strip():
            translated += 1
        if get_formats(en_val) != get_formats(tr_val):
            print(f"[HATA] Format uyuşmazlığı ({name}): EN={get_formats(en_val)} | TR={get_formats(tr_val)}")
            errors += 1
        if UNESCAPED_APOS_RE.search(tr_val):
            # Allow quoted strings wrapped in double quotes "..."
            if not (tr_val.startswith('"') and tr_val.endswith('"')):
                print(f"[UYARI] Kaçırılmamış tek tırnak ({name}): {tr_val[:80]}")

    total = len(en_map)
    pct = (translated / total * 100) if total else 0
    print(f"strings.xml : {translated}/{total} çevrildi ({pct:.1f}%)")
    return errors


def check_arrays() -> int:
    errors = 0
    en_root = ET.parse(EN_DIR / "array.xml").getroot()
    tr_root = ET.parse(TR_DIR / "array.xml").getroot()

    en_map = {
        el.attrib["name"]: [i.text or "" for i in el.findall("item")]
        for el in en_root.findall("string-array")
        if el.attrib.get("translatable") != "false" and not el.attrib["name"].endswith("Value")
    }
    tr_map = {
        el.attrib["name"]: [i.text or "" for i in el.findall("item")]
        for el in tr_root.findall("string-array")
    }

    extra = set(tr_map) - set(en_map)
    if extra:
        print(f"[HATA] array.xml içinde çevrilmemesi gereken/fazla diziler var: {sorted(extra)}")
        errors += len(extra)

    translated_items = 0
    total_items = 0
    for name, en_items in en_map.items():
        total_items += len(en_items)
        if name not in tr_map:
            print(f"[UYARI] array.xml içinde eksik dizi: {name}")
            continue
        tr_items = tr_map[name]
        if len(tr_items) != len(en_items):
            print(f"[HATA] array.xml öğe sayısı uyuşmuyor ({name}): EN={len(en_items)} | TR={len(tr_items)}")
            errors += 1
            continue
        for e, t in zip(en_items, tr_items):
            if t.strip() != e.strip():
                translated_items += 1
            if UNESCAPED_APOS_RE.search(t) and not (t.startswith('"') and t.endswith('"')):
                print(f"[UYARI] array.xml kaçırılmamış tek tırnak ({name}): {t}")

    pct = (translated_items / total_items * 100) if total_items else 0
    print(f"array.xml   : {translated_items}/{total_items} öğe çevrildi ({pct:.1f}%)")
    return errors


def check_plurals() -> int:
    errors = 0
    en_root = ET.parse(EN_DIR / "plurals.xml").getroot()
    tr_root = ET.parse(TR_DIR / "plurals.xml").getroot()

    en_map = {
        el.attrib["name"]: {i.attrib["quantity"]: (i.text or "") for i in el.findall("item")}
        for el in en_root.findall("plurals")
    }
    tr_map = {
        el.attrib["name"]: {i.attrib["quantity"]: (i.text or "") for i in el.findall("item")}
        for el in tr_root.findall("plurals")
    }

    translated = 0
    for name, en_q in en_map.items():
        if name not in tr_map:
            print(f"[UYARI] plurals.xml içinde eksik blok: {name}")
            continue
        tr_q = tr_map[name]
        if tr_q != en_q:
            translated += 1
        for q, tr_val in tr_q.items():
            if q in en_q and get_formats(en_q[q]) != get_formats(tr_val):
                print(f"[HATA] plurals.xml format uyuşmazlığı ({name}/{q})")
                errors += 1

    print(f"plurals.xml : {translated}/{len(en_map)} blok çevrildi")
    return errors


def check_symbols() -> int:
    total = 0
    translated = 0
    bad_space = 0
    for root_dir, _, files in os.walk(SYMBOLS_DIR):
        if Path(root_dir).name not in ("point", "line", "area"):
            continue
        for fname in files:
            total += 1
            p = Path(root_dir) / fname
            text = p.read_text(encoding="utf-8", errors="replace")
            for line in text.splitlines():
                if line.startswith("name-tr "):
                    translated += 1
                    val = line[len("name-tr ") :].strip()
                    if " " in val:
                        print(f"[HATA] Sembol isminde boşluk var (alt çizgi '_' kullanılmalı): {p.relative_to(ROOT)} -> '{val}'")
                        bad_space += 1
                    break
    pct = (translated / total * 100) if total else 0
    print(f"symbols-git : {translated}/{total} sembolde name-tr var ({pct:.1f}%)")
    return bad_space


def main() -> int:
    print("=== TopoDroid Türkçe Yerelleştirme Kontrolü ===")
    errors = 0
    errors += check_strings()
    errors += check_arrays()
    errors += check_plurals()
    errors += check_symbols()
    print("-----------------------------------------------")
    if errors:
        print(f"Toplam {errors} hata bulundu.")
        return 1
    print("XML yapısı ve formatlar geçerli (0 hata).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
