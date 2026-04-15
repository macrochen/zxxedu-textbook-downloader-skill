#!/usr/bin/env python3
import argparse
import csv
import json
from pathlib import Path

import requests

VERSION_URL = "https://s-file-1.ykt.cbern.com.cn/zxx/ndrs/resources/tch_material/version/data_version.json"
HEADERS = {
    "Referer": "https://basic.smartedu.cn/",
    "Origin": "https://basic.smartedu.cn",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def get_catalog_urls() -> list[str]:
    response = requests.get(VERSION_URL, headers=HEADERS, timeout=30)
    response.raise_for_status()
    data = response.json()
    urls = data.get("urls", "")
    return [url for url in urls.split(",") if url]


def build_book_name(book: dict) -> str:
    publisher = next(
        (tag.get("tag_name", "") for tag in book.get("tag_list", []) if "版" in tag.get("tag_name", "")),
        "",
    )
    return f"{publisher}{book.get('title', '')}".strip()


def save_textbook_info() -> Path:
    downloads_dir = Path.home() / "Downloads"
    downloads_dir.mkdir(parents=True, exist_ok=True)
    csv_path = downloads_dir / "textbook_info.csv"

    urls = get_catalog_urls()
    counter = 1

    with csv_path.open("w", newline="", encoding="utf-8-sig") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(["sequence_number", "catalog_index", "catalog_position", "book_id", "title", "publisher"])

        for catalog_index, ref in enumerate(urls):
            print(f"Processing catalog {catalog_index + 1}/{len(urls)}")
            response = requests.get(ref, headers=HEADERS, timeout=30)
            response.raise_for_status()
            info = json.loads(response.text)

            for catalog_position, book in enumerate(info):
                title = book.get("title", "")
                publisher = next(
                    (
                        tag.get("tag_name", "")
                        for tag in book.get("tag_list", [])
                        if "版" in tag.get("tag_name", "")
                    ),
                    "",
                )
                writer.writerow(
                    [
                        counter,
                        catalog_index,
                        catalog_position,
                        book.get("id", ""),
                        title,
                        publisher,
                    ]
                )
                counter += 1

    print(f"Saved textbook info to: {csv_path}")
    return csv_path


def build_parser() -> argparse.ArgumentParser:
    return argparse.ArgumentParser(
        description="Export textbook metadata from the National Smart Education Platform to CSV."
    )


if __name__ == "__main__":
    build_parser().parse_args()
    save_textbook_info()
