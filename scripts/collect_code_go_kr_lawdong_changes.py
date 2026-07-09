#!/usr/bin/env python3
import csv
import html
import re
import time
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook


BASE_URL = "https://www.code.go.kr"
LIST_URL = f"{BASE_URL}/bbsmng/dataBbsL.do"
DOWNLOAD_URL = f"{BASE_URL}/bbsmng/filedownload.do"

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs" / "code-go-kr-lawdong-changes"
RAW_DOWNLOADS = OUTPUT / "raw_downloads"
EXTRACTED = OUTPUT / "extracted"
PROCESSED = OUTPUT / "processed"


@dataclass
class Notice:
    board_no: str
    sn: str
    title: str
    post_date: str
    view_count: str


def ensure_dirs() -> None:
    for path in (RAW_DOWNLOADS, EXTRACTED, PROCESSED):
        path.mkdir(parents=True, exist_ok=True)


def post_page(page: int) -> str:
    data = urllib.parse.urlencode(
        {
            "cPage": str(page),
            "pageSize": "10",
            "cmd": "D",
            "sn": "",
            "type": "",
            "btype": "dataBbs",
            "searchkeyword": "",
        }
    ).encode()
    req = urllib.request.Request(
        LIST_URL,
        data=data,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read().decode("utf-8", errors="replace")


def parse_total_count(page_html: str) -> int:
    match = re.search(r"var count = ([0-9]+);", page_html)
    if match:
        return int(match.group(1))
    match = re.search(r"총\s*([0-9,]+)\s*건", page_html)
    if match:
        return int(match.group(1).replace(",", ""))
    raise RuntimeError("Cannot find total count")


def parse_notices(page_html: str) -> list[Notice]:
    rows: list[Notice] = []
    for row_match in re.finditer(r"<tr>(.*?)</tr>", page_html, re.S):
        row = row_match.group(1)
        sn_match = re.search(r"func_view\('([0-9]+)'\).*?>(.*?)</a>", row, re.S)
        if not sn_match:
            continue
        sn = sn_match.group(1)
        title = html.unescape(re.sub(r"<.*?>", "", sn_match.group(2))).strip()
        cols = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
        clean_cols = [html.unescape(re.sub(r"<.*?>", "", col)).strip() for col in cols]
        if len(clean_cols) < 5:
            continue
        rows.append(
            Notice(
                board_no=clean_cols[0],
                sn=sn,
                title=title,
                post_date=clean_cols[2],
                view_count=clean_cols[4],
            )
        )
    return rows


def is_lawdong_notice(title: str) -> bool:
    compact = re.sub(r"\s+", "", title)
    return "법정동" in compact and ("변경안내" in compact or "신설안내" in compact)


def safe_filename(text: str, limit: int = 120) -> str:
    safe = re.sub(r"[\\/:*?\"<>|]+", "_", text)
    safe = re.sub(r"\s+", " ", safe).strip()
    return safe[:limit]


def infer_download_extension(data: bytes) -> str:
    if data.startswith(b"PK\x03\x04"):
        return ".zip"
    if data.startswith(b"\xd0\xcf\x11\xe0"):
        return ".hwp"
    return ".bin"


def existing_download(notice: Notice) -> Path | None:
    prefix = f"{notice.board_no}_{notice.sn}_"
    matches = sorted(RAW_DOWNLOADS.glob(f"{prefix}*"))
    for match in matches:
        if match.is_file() and match.stat().st_size > 0:
            return match
    return None


def download_notice(notice: Notice) -> Path:
    existing = existing_download(notice)
    if existing:
        return existing
    query = urllib.parse.urlencode(
        {
            "btype": "dataBbs",
            "sn": notice.sn,
            "type": "application/octet-stream",
        }
    )
    req = urllib.request.Request(
        f"{DOWNLOAD_URL}?{query}",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(req, timeout=60) as res:
        data = res.read()
    extension = infer_download_extension(data)
    filename = f"{notice.board_no}_{notice.sn}_{safe_filename(notice.title)}{extension}"
    target = RAW_DOWNLOADS / filename
    target.write_bytes(data)
    return target


def copy_single_download(download_path: Path, notice: Notice, extension: str) -> list[Path]:
    target_dir = EXTRACTED / f"{notice.board_no}_{notice.sn}"
    target_dir.mkdir(parents=True, exist_ok=True)
    out = target_dir / f"{download_path.stem}{extension}"
    if not out.exists() or out.stat().st_size == 0:
        out.write_bytes(download_path.read_bytes())
    return [out]


def zip_package_extension(zf: zipfile.ZipFile) -> str | None:
    names = set(zf.namelist())
    if any(name.startswith("xl/") for name in names):
        return ".xlsx"
    if "mimetype" in names:
        try:
            mimetype = zf.read("mimetype").decode("utf-8", errors="replace")
            if "hwp" in mimetype:
                return ".hwpx"
        except KeyError:
            pass
    if "content.hpf" in names or "section0.xml" in names:
        return ".hwpx"
    return None


def extract_download(download_path: Path, notice: Notice) -> list[Path]:
    if not zipfile.is_zipfile(download_path):
        extension = infer_download_extension(download_path.read_bytes()[:16])
        return copy_single_download(download_path, notice, extension)

    target_dir = EXTRACTED / f"{notice.board_no}_{notice.sn}"
    target_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    try:
        zf = zipfile.ZipFile(download_path, metadata_encoding="cp949")
    except TypeError:
        zf = zipfile.ZipFile(download_path)
    with zf:
        package_extension = zip_package_extension(zf)
        if package_extension:
            return copy_single_download(download_path, notice, package_extension)
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = safe_filename(Path(info.filename).name, 180)
            if not name:
                continue
            out = target_dir / name
            if out.exists() and out.stat().st_size > 0:
                extracted.append(out)
                continue
            out.write_bytes(zf.read(info))
            extracted.append(out)
    return extracted


CODE_IN_PARENS = re.compile(r"\((\d{5,10})\)")


def clean_cell(value) -> str:
    if value is None:
        return ""
    return str(value).replace("\r", "\n").strip()


def parse_name_and_code(value: str) -> tuple[str, str] | None:
    value = clean_cell(value)
    match = CODE_IN_PARENS.search(value)
    if not match:
        return None
    code = match.group(1)
    name = CODE_IN_PARENS.sub("", value)
    name = re.sub(r"\s+", " ", name.replace("\n", " ")).strip()
    return name, code


def code_prefix5(code: str) -> str:
    digits = re.sub(r"\D", "", code)
    return digits[:5] if len(digits) >= 5 else digits


def parse_xlsx_candidates(path: Path, notice: Notice) -> list[dict[str, str]]:
    candidates: list[dict[str, str]] = []
    try:
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        return [
            {
                "source_sn": notice.sn,
                "source_title": notice.title,
                "source_date": notice.post_date,
                "source_file": str(path.relative_to(OUTPUT)),
                "sheet": "",
                "row": "",
                "old_region_name": "",
                "old_code": "",
                "old_prefix5": "",
                "new_region_name": "",
                "new_code": "",
                "new_prefix5": "",
                "parser": "XLSX_ERROR",
                "note": str(exc)[:300],
            }
        ]

    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue

        # Common code.go.kr layout:
        # A: 기관명 before, B-D: 변경 전, E: 기관명 after, F-J: 변경 후.
        for idx, row in enumerate(rows, start=1):
            values = [clean_cell(v) for v in row[:12]]
            old = parse_name_and_code(values[0] if len(values) > 0 else "")
            new = parse_name_and_code(values[4] if len(values) > 4 else "")
            if old and new:
                old_name, old_code = old
                new_name, new_code = new
                if old_name and new_name and old_code != new_code:
                    candidates.append(
                        {
                            "source_sn": notice.sn,
                            "source_title": notice.title,
                            "source_date": notice.post_date,
                            "source_file": str(path.relative_to(OUTPUT)),
                            "sheet": ws.title,
                            "row": str(idx),
                            "old_region_name": old_name,
                            "old_code": old_code,
                            "old_prefix5": code_prefix5(old_code),
                            "new_region_name": new_name,
                            "new_code": new_code,
                            "new_prefix5": code_prefix5(new_code),
                            "parser": "A_TO_E_INSTITUTION",
                            "note": "변경 전 기관명(A열)과 변경 후 기관명(E열)에서 코드 추출",
                        }
                    )

        # Fallback: find rows where exactly two or more region-like cells with codes
        # exist and use leftmost as before, next changed code as after.
        for idx, row in enumerate(rows, start=1):
            parsed = []
            for col_idx, value in enumerate(row[:20], start=1):
                parsed_value = parse_name_and_code(clean_cell(value))
                if parsed_value:
                    parsed.append((col_idx, *parsed_value))
            if len(parsed) < 2:
                continue
            old_col, old_name, old_code = parsed[0]
            for new_col, new_name, new_code in parsed[1:]:
                if old_code != new_code and old_name != new_name:
                    key = (
                        notice.sn,
                        str(path),
                        ws.title,
                        idx,
                        old_code,
                        new_code,
                    )
                    if any(
                        c["source_sn"] == key[0]
                        and c["source_file"] == str(path.relative_to(OUTPUT))
                        and c["sheet"] == key[2]
                        and c["row"] == str(key[3])
                        and c["old_code"] == key[4]
                        and c["new_code"] == key[5]
                        for c in candidates
                    ):
                        break
                    candidates.append(
                        {
                            "source_sn": notice.sn,
                            "source_title": notice.title,
                            "source_date": notice.post_date,
                            "source_file": str(path.relative_to(OUTPUT)),
                            "sheet": ws.title,
                            "row": str(idx),
                            "old_region_name": old_name,
                            "old_code": old_code,
                            "old_prefix5": code_prefix5(old_code),
                            "new_region_name": new_name,
                            "new_code": new_code,
                            "new_prefix5": code_prefix5(new_code),
                            "parser": "ROW_CODE_PAIR_FALLBACK",
                            "note": f"같은 행의 코드 포함 셀 col {old_col} -> {new_col}",
                        }
                    )
                    break

    return candidates


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def main() -> None:
    ensure_dirs()

    first = post_page(1)
    total_count = parse_total_count(first)
    page_count = (total_count + 9) // 10

    notices: list[Notice] = []
    for page in range(1, page_count + 1):
        page_html = first if page == 1 else post_page(page)
        for notice in parse_notices(page_html):
            if is_lawdong_notice(notice.title):
                notices.append(notice)
        if page % 20 == 0:
            print(f"scanned pages {page}/{page_count}, lawdong notices={len(notices)}", flush=True)
        time.sleep(0.05)

    source_rows: list[dict[str, str]] = []
    file_rows: list[dict[str, str]] = []
    mapping_rows: list[dict[str, str]] = []

    for idx, notice in enumerate(notices, start=1):
        print(f"[{idx}/{len(notices)}] {notice.board_no} {notice.title}", flush=True)
        download_path = download_notice(notice)
        extracted_files = extract_download(download_path, notice)
        source_rows.append(
            {
                "board_no": notice.board_no,
                "sn": notice.sn,
                "title": notice.title,
                "post_date": notice.post_date,
                "view_count": notice.view_count,
                "download_url": f"{DOWNLOAD_URL}?btype=dataBbs&sn={notice.sn}&type=application/octet-stream",
                "download_file": str(download_path.relative_to(OUTPUT)),
                "extracted_file_count": str(len(extracted_files)),
            }
        )
        for file_path in extracted_files:
            suffix = file_path.suffix.lower()
            status = "UNSUPPORTED"
            candidates: list[dict[str, str]] = []
            if suffix == ".xlsx":
                candidates = parse_xlsx_candidates(file_path, notice)
                status = "PARSED_XLSX"
                mapping_rows.extend(candidates)
            elif suffix == ".xls":
                status = "UNSUPPORTED_XLS"
            elif suffix == ".hwp":
                status = "UNSUPPORTED_HWP"
            file_rows.append(
                {
                    "board_no": notice.board_no,
                    "sn": notice.sn,
                    "title": notice.title,
                    "post_date": notice.post_date,
                    "file": str(file_path.relative_to(OUTPUT)),
                    "extension": suffix,
                    "status": status,
                    "candidate_count": str(len(candidates)),
                }
            )

    write_csv(
        PROCESSED / "code_go_kr_lawdong_change_sources.csv",
        source_rows,
        [
            "board_no",
            "sn",
            "title",
            "post_date",
            "view_count",
            "download_url",
            "download_file",
            "extracted_file_count",
        ],
    )
    write_csv(
        PROCESSED / "code_go_kr_lawdong_change_files.csv",
        file_rows,
        [
            "board_no",
            "sn",
            "title",
            "post_date",
            "file",
            "extension",
            "status",
            "candidate_count",
        ],
    )
    write_csv(
        PROCESSED / "code_go_kr_lawdong_change_mapping_candidates.csv",
        mapping_rows,
        [
            "source_sn",
            "source_title",
            "source_date",
            "source_file",
            "sheet",
            "row",
            "old_region_name",
            "old_code",
            "old_prefix5",
            "new_region_name",
            "new_code",
            "new_prefix5",
            "parser",
            "note",
        ],
    )

    print("done")
    print(f"notices={len(notices)}")
    print(f"files={len(file_rows)}")
    print(f"mapping_candidates={len(mapping_rows)}")
    print(PROCESSED)


if __name__ == "__main__":
    main()
