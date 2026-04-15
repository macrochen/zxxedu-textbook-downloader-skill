#!/usr/bin/env python3
import argparse
import difflib
import io
import json
import re
import time
from pathlib import Path
from typing import Optional

import requests
from PIL import Image

VERSION_URL = "https://s-file-1.ykt.cbern.com.cn/zxx/ndrs/resources/tch_material/version/data_version.json"
DETAILS_URL = "https://s-file-1.ykt.cbern.com.cn/zxx/ndrv2/resources/tch_material/details/{book_id}.json"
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

GRADE_PATTERNS = [
    "一年级", "二年级", "三年级", "四年级", "五年级", "六年级",
    "七年级", "八年级", "九年级",
    "高一", "高二", "高三",
]
TERM_PATTERNS = ["上册", "下册", "全一册", "上学期", "下学期"]
SUBJECT_PATTERNS = [
    "语文", "数学", "英语", "历史", "地理", "生物", "物理", "化学",
    "道德与法治", "政治", "科学", "信息科技", "信息技术", "音乐", "美术",
]


def downloads_dir() -> Path:
    path = Path.home() / "Downloads" / "textbook_download"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_catalog_urls() -> list[str]:
    response = requests.get(VERSION_URL, headers=HEADERS, timeout=30)
    response.raise_for_status()
    data = response.json()
    urls = data.get("urls", "")
    return [url for url in urls.split(",") if url]


def get_catalog(catalog_url: str) -> list[dict]:
    response = requests.get(catalog_url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return json.loads(response.text)


def iter_all_books() -> list[dict]:
    books: list[dict] = []
    sequence_number = 1
    for catalog_index, catalog_url in enumerate(get_catalog_urls()):
        for catalog_position, book in enumerate(get_catalog(catalog_url)):
            record = dict(book)
            record["_sequence_number"] = sequence_number
            record["_catalog_index"] = catalog_index
            record["_catalog_position"] = catalog_position
            books.append(record)
            sequence_number += 1
    return books


def get_book_details(book_id: str) -> dict:
    response = requests.get(DETAILS_URL.format(book_id=book_id), headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.json()


def get_pdf_urls_from_details(details: dict) -> list[str]:
    urls: list[str] = []
    for item in details.get("ti_items", []):
        if item.get("ti_file_flag") != "source":
            continue
        storage_urls = item.get("ti_storages", []) or []
        # The current platform serves the exact source filename from the private
        # endpoints; replacing it with "-oversea" now yields 403 for many books.
        for storage_url in storage_urls:
            urls.append(storage_url)
        for storage_url in storage_urls:
            if "-private" in storage_url:
                urls.append(storage_url.replace("-private", "-oversea"))
    deduped_urls: list[str] = []
    for url in urls:
        if url not in deduped_urls:
            deduped_urls.append(url)
    return deduped_urls


def get_pdf_urls(book_id: str) -> list[str]:
    return get_pdf_urls_from_details(get_book_details(book_id))


def _extract_requirement_value(item: dict, name: str) -> Optional[str]:
    requirements = item.get("custom_properties", {}).get("requirements", [])
    for requirement in requirements:
        if requirement.get("name") == name:
            return requirement.get("value")
    return None


def get_page_image_urls_from_details(details: dict) -> list[str]:
    preview_map = details.get("custom_properties", {}).get("preview", {}) or {}
    numbered_preview_urls: list[tuple[int, str]] = []
    for key, url in preview_map.items():
        match = re.search(r"(\d+)$", key)
        if not match:
            continue
        numbered_preview_urls.append((int(match.group(1)), url))
    if numbered_preview_urls:
        numbered_preview_urls.sort(key=lambda item: item[0])
        preview_urls = [url for _, url in numbered_preview_urls]
    else:
        preview_urls = []

    for item in details.get("ti_items", []):
        if item.get("ti_file_flag") != "image":
            continue
        page_count = _extract_requirement_value(item, "pagesize")
        if not page_count:
            continue
        for storage_url in item.get("ti_storages", []) or []:
            public_base = storage_url.replace("-private", "")
            image_urls = [f"{public_base}/{page}.jpg" for page in range(1, int(page_count) + 1)]
            if image_urls:
                if len(image_urls) >= len(preview_urls):
                    return image_urls
    return preview_urls


def book_name_from_book(book: dict) -> str:
    publisher = next(
        (tag.get("tag_name", "") for tag in book.get("tag_list", []) if "版" in tag.get("tag_name", "")),
        "",
    )
    return sanitize_filename(f"{publisher}{book.get('title', '')}".strip() or book.get("id", "textbook"))


def publisher_from_book(book: dict) -> str:
    return next(
        (tag.get("tag_name", "") for tag in book.get("tag_list", []) if "版" in tag.get("tag_name", "")),
        "",
    )


def sanitize_filename(value: str) -> str:
    invalid = '<>:"/\\|?*'
    for ch in invalid:
        value = value.replace(ch, "_")
    return value.strip().rstrip(".")


def normalize_text(value: str) -> str:
    return re.sub(r"[\W_]+", "", value).lower()


def searchable_text(book: dict) -> str:
    publisher = publisher_from_book(book)
    parts = [publisher, book.get("title", ""), book.get("subject", ""), book.get("grade", "")]
    return " ".join(part for part in parts if part)


def detect_dimension(query: str, patterns: list[str]) -> Optional[str]:
    for pattern in patterns:
        if pattern in query:
            return pattern
    return None


def analyze_query(query: str) -> dict:
    return {
        "grade": detect_dimension(query, GRADE_PATTERNS),
        "term": detect_dimension(query, TERM_PATTERNS),
        "subject": detect_dimension(query, SUBJECT_PATTERNS),
        "publisher": detect_dimension(query, [query]) if "版" in query else None,
    }


def analyze_book(book: dict) -> dict:
    title = book.get("title", "")
    publisher = publisher_from_book(book)
    combined = f"{publisher} {title}"
    return {
        "grade": detect_dimension(combined, GRADE_PATTERNS),
        "term": detect_dimension(combined, TERM_PATTERNS),
        "subject": detect_dimension(combined, SUBJECT_PATTERNS),
        "publisher": publisher or None,
    }


def score_book_match(query: str, book: dict) -> float:
    normalized_query = normalize_text(query)
    haystack = searchable_text(book)
    normalized_haystack = normalize_text(haystack)
    if not normalized_query or not normalized_haystack:
        return 0.0

    score = difflib.SequenceMatcher(None, normalized_query, normalized_haystack).ratio()
    if normalized_query in normalized_haystack:
        score += 0.8
    if normalized_haystack in normalized_query:
        score += 0.4

    terms = [term for term in re.split(r"\s+", query.strip()) if term]
    if not terms and query.strip():
        terms = [query.strip()]
    for term in terms:
        if normalize_text(term) and normalize_text(term) in normalized_haystack:
            score += 0.15
    return score


def search_books(query: str, limit: int = 10) -> list[dict]:
    query_info = analyze_query(query)
    ranked = []
    for book in iter_all_books():
        book_info = analyze_book(book)
        if query_info["grade"] and query_info["grade"] != book_info["grade"]:
            continue
        if query_info["term"] and query_info["term"] != book_info["term"]:
            continue
        if query_info["subject"] and query_info["subject"] != book_info["subject"]:
            continue
        if query_info["publisher"] and query_info["publisher"] not in (book_info["publisher"] or ""):
            continue
        score = score_book_match(query, book)
        if score <= 0:
            continue
        ranked.append((score, book))
    ranked.sort(key=lambda item: item[0], reverse=True)

    results: list[dict] = []
    for score, book in ranked[:limit]:
        book_copy = dict(book)
        book_copy["_score"] = score
        results.append(book_copy)
    return results


def print_book_candidates(results: list[dict]) -> None:
    if not results:
        print("❌ No matching textbooks found")
        return
    print("📚 Candidate matches:")
    for index, book in enumerate(results, start=1):
        meta = analyze_book(book)
        print(
            f"{index}. seq={book['_sequence_number']} "
            f"title={book_name_from_book(book)} "
            f"grade={meta['grade'] or '?'} "
            f"term={meta['term'] or '?'} "
            f"publisher={meta['publisher'] or '?'} "
            f"book_id={book.get('id', '')} "
            f"score={book['_score']:.2f}"
        )


def get_missing_dimensions(query: str) -> list[str]:
    info = analyze_query(query)
    missing = []
    if not info["subject"]:
        missing.append("学科")
    if not info["grade"]:
        missing.append("年级")
    if not info["term"]:
        missing.append("学期/册别")
    if not info["publisher"]:
        missing.append("出版社")
    return missing


def can_auto_select(query: str, results: list[dict]) -> bool:
    if len(results) != 1:
        return False
    return len(get_missing_dimensions(query)) == 0


def resolve_selection(query: str, select: Optional[int]) -> dict:
    results = search_books(query, limit=20)
    if not results:
        print("❌ No matching textbooks found")
        raise SystemExit(1)

    if select is not None:
        if select < 1 or select > len(results):
            print(f"❌ Invalid selection {select}, available range is 1-{len(results)}")
            print_book_candidates(results)
            raise SystemExit(2)
        return results[select - 1]

    if can_auto_select(query, results):
        return results[0]

    missing = get_missing_dimensions(query)
    if missing:
        print(f"⚠️ Your query is still ambiguous, missing: {', '.join(missing)}")
    else:
        print("⚠️ Multiple textbook versions match your query.")
    print_book_candidates(results)
    print('Use "--select N" with the same "--title" query to choose one candidate explicitly.')
    raise SystemExit(2)


def download_pdf_with_fallback(pdf_urls: list[str], book_name: str, output_dir: Path) -> bool:
    if not pdf_urls:
        print(f"❌ No PDF URLs found for {book_name}")
        return False

    for index, pdf_url in enumerate(pdf_urls, start=1):
        cdn_name = f"r{index}-ndr-oversea"
        try:
            response = requests.get(pdf_url, headers=HEADERS, timeout=30)
            if response.status_code != 200:
                print(f"    ❌ {cdn_name} failed with status {response.status_code}")
                continue

            content_type = response.headers.get("content-type", "").lower()
            content_length = len(response.content)
            if "pdf" not in content_type or content_length <= 1_000_000:
                print(f"    ⚠️ {cdn_name} returned non-pdf or too-small content")
                continue

            file_path = output_dir / f"{book_name}.pdf"
            file_path.write_bytes(response.content)
            print(f"    ✅ Saved {file_path} ({content_length / (1024 * 1024):.1f} MB)")
            return True
        except requests.Timeout:
            print(f"    ⏰ {cdn_name} timed out")
        except requests.RequestException as exc:
            print(f"    ❌ {cdn_name} network error: {exc}")
    print(f"❌ All CDN endpoints failed for {book_name}")
    return False


def rebuild_pdf_from_images(details: dict, book_name: str, output_dir: Path) -> bool:
    image_urls = get_page_image_urls_from_details(details)
    if not image_urls:
        print(f"❌ No public page images found for {book_name}")
        return False

    print(f"📷 Falling back to rebuilding PDF from {len(image_urls)} page images")
    pdf_path = output_dir / f"{book_name}.pdf"
    pages: list[Image.Image] = []

    try:
        for index, image_url in enumerate(image_urls, start=1):
            response = requests.get(image_url, headers=HEADERS, timeout=30)
            response.raise_for_status()
            image = Image.open(io.BytesIO(response.content)).convert("RGB")
            pages.append(image)
            print(f"    ✅ Downloaded page image {index}/{len(image_urls)}")

        if not pages:
            print(f"❌ No images downloaded for {book_name}")
            return False

        first_page, rest_pages = pages[0], pages[1:]
        first_page.save(pdf_path, save_all=True, append_images=rest_pages)
        print(f"    ✅ Rebuilt PDF from images: {pdf_path}")
        return True
    except requests.RequestException as exc:
        print(f"❌ Failed while downloading page images: {exc}")
        return False
    finally:
        for page in pages:
            page.close()


def download_book(details: dict, book_name: str, output_dir: Path) -> bool:
    pdf_urls = get_pdf_urls_from_details(details)
    if download_pdf_with_fallback(pdf_urls, book_name, output_dir):
        return True
    return rebuild_pdf_from_images(details, book_name, output_dir)


def get_book_by_sequence(sequence_number: int) -> tuple[Optional[dict], Optional[int], Optional[int]]:
    if sequence_number < 1:
        return None, None, None

    current = 1
    for catalog_index, catalog_url in enumerate(get_catalog_urls()):
        info = get_catalog(catalog_url)
        catalog_size = len(info)
        if current <= sequence_number < current + catalog_size:
            catalog_position = sequence_number - current
            if catalog_position < len(info):
                return info[catalog_position], catalog_index, catalog_position
        current += catalog_size
    return None, None, None


def download_by_book_id(book_id: str) -> None:
    print(f"🔍 Downloading by book id: {book_id}")
    details = get_book_details(book_id)
    title = sanitize_filename(details.get("title", f"Book_{book_id}"))
    success = download_book(details, title, downloads_dir())
    if not success:
        raise SystemExit(1)


def download_by_sequence(sequence_number: int) -> None:
    print(f"🔍 Downloading by sequence: {sequence_number}")
    book, catalog_index, catalog_position = get_book_by_sequence(sequence_number)
    if not book:
        print(f"❌ Sequence {sequence_number} not found")
        raise SystemExit(1)

    print(f"📍 Catalog {catalog_index + 1}, position {catalog_position + 1}")
    success = download_book(get_book_details(book["id"]), book_name_from_book(book), downloads_dir())
    if not success:
        raise SystemExit(1)


def download_by_range(book_range: str) -> None:
    if "-" in book_range:
        start, end = map(int, book_range.split("-", 1))
        if start > end:
            start, end = end, start
    else:
        start = end = int(book_range)

    print(f"📚 Downloading sequence range {start}-{end}")
    failures: list[int] = []
    for seq in range(start, end + 1):
        book, _, _ = get_book_by_sequence(seq)
        if not book:
            print(f"⚠️ Sequence {seq} not found")
            failures.append(seq)
            continue
        ok = download_book(get_book_details(book["id"]), book_name_from_book(book), downloads_dir())
        if not ok:
            failures.append(seq)
        time.sleep(1)

    if failures:
        print(f"⚠️ Failed sequences: {', '.join(map(str, failures))}")


def search_by_title(query: str, limit: int) -> None:
    print(f"🔎 Searching textbooks by title: {query}")
    missing = get_missing_dimensions(query)
    if missing:
        print(f"ℹ️ Missing dimensions in query: {', '.join(missing)}")
    print_book_candidates(search_books(query, limit=limit))


def download_by_title(query: str, select: Optional[int]) -> None:
    print(f"🔍 Matching textbook title: {query}")
    best_match = resolve_selection(query, select)

    print(
        f"✅ Matched seq={best_match['_sequence_number']} "
        f"title={book_name_from_book(best_match)} "
        f"book_id={best_match.get('id', '')}"
    )
    success = download_book(
        get_book_details(best_match["id"]),
        book_name_from_book(best_match),
        downloads_dir(),
    )
    if not success:
        raise SystemExit(1)


def download_legacy(table: int, item: int, single_book: Optional[int], download_limit: Optional[int]) -> None:
    output_dir = downloads_dir()
    catalog_urls = get_catalog_urls()
    processed = 0
    book_counter = item

    for catalog_index, catalog_url in enumerate(catalog_urls[table:], start=table):
        print(f"正在下载目录 {catalog_index + 1}/{len(catalog_urls)}")
        info = get_catalog(catalog_url)
        for book in info[item:]:
            book_counter += 1
            if single_book is not None and book_counter != single_book:
                continue
            if download_limit is not None and processed >= download_limit:
                print(f"已达到下载限制: {download_limit}")
                return

            book_name = book_name_from_book(book)
            print(f"📖 Processing: {book_name}")
            if download_book(get_book_details(book["id"]), book_name, output_dir):
                processed += 1

            if single_book is not None and book_counter == single_book:
                return
        item = 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download PDF textbooks from the National Smart Education Platform."
    )
    parser.add_argument("--title", type=str, help='Smart-download by textbook title, e.g. "八年级历史下册"')
    parser.add_argument("--search", type=str, help='Search textbooks by keyword without downloading')
    parser.add_argument("--select", type=int, help="Choose one candidate from a --title/--search result list")
    parser.add_argument("--limit-results", type=int, default=10, help="Maximum number of search results to show")
    parser.add_argument("--sequence", type=int, help="Download by global sequence number")
    parser.add_argument("--range", dest="book_range", type=str, help='Download by range, e.g. "1-5"')
    parser.add_argument("--book-id", type=str, help="Download by book UUID")
    parser.add_argument("--single", type=int, help="Legacy mode: only download the Nth book")
    parser.add_argument("--limit", type=int, help="Legacy mode: download at most N books")
    parser.add_argument("--table", type=int, default=0, help="Legacy mode: start from catalog index")
    parser.add_argument("--item", type=int, default=0, help="Legacy mode: start from item index")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.search:
        search_by_title(args.search, args.limit_results)
        return
    if args.title:
        download_by_title(args.title, args.select)
        return
    if args.book_id:
        download_by_book_id(args.book_id)
        return
    if args.sequence:
        download_by_sequence(args.sequence)
        return
    if args.book_range:
        download_by_range(args.book_range)
        return
    if args.single is not None or args.limit is not None or args.table > 0 or args.item > 0:
        download_legacy(args.table, args.item, args.single, args.limit)
        return
    raise SystemExit("No download mode specified. Use --help for available options.")


if __name__ == "__main__":
    main()
