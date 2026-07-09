#!/usr/bin/env python3
import argparse
import csv
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "outputs" / "region-reference"
DEFAULT_CODE_GO_KR_CANDIDATES = (
    ROOT
    / "outputs"
    / "code-go-kr-lawdong-changes"
    / "processed"
    / "code_go_kr_lawdong_change_mapping_candidates.csv"
)


@dataclass
class RegionSummary:
    code: str
    name: str
    level: str
    parent_code: str
    active: bool
    created_at: str = ""
    abolished_at: str = ""
    source: str = "KIKMIX"


@dataclass
class Evidence:
    source: str
    detail: str
    confidence: str
    relation_type: str
    note: str = ""
    source_file: str = ""
    source_row: str = ""
    link_number: str = ""
    old_code: str = ""
    new_code: str = ""
    successor_code: str = ""
    overlap_count: str = ""
    old_child_count: str = ""
    overlap_ratio: str = ""
    route: str = ""


@dataclass
class KikmixRegionRow:
    code: str
    name: str
    level: str
    parent_code: str
    active: bool
    created_at: str
    abolished_at: str


@dataclass
class MappingCandidate:
    search_region_code: str
    search_region_name: str
    target_region_code: str
    target_region_name: str
    include_descendants: str = "true"
    review_status: str = "NEEDS_REVIEW"
    auto_apply: str = "false"
    evidences: list[Evidence] = field(default_factory=list)

    def add_evidence(self, evidence: Evidence) -> None:
        unique_key = (evidence.source, evidence.detail, evidence.relation_type)
        if unique_key not in {(e.source, e.detail, e.relation_type) for e in self.evidences}:
            self.evidences.append(evidence)

    @property
    def confidence(self) -> str:
        if any(e.confidence == "HIGH" for e in self.evidences):
            return "HIGH"
        if any(e.confidence == "MEDIUM" for e in self.evidences):
            return "MEDIUM"
        return "LOW"

    @property
    def relation_type(self) -> str:
        types = {e.relation_type for e in self.evidences}
        if "MERGED_OR_RECODED" in types:
            return "MERGED_OR_RECODED"
        if "RENAMED_OR_RECODED" in types:
            return "RENAMED_OR_RECODED"
        if len(types) == 1:
            return next(iter(types))
        return "MULTI_SOURCE"

    @property
    def source(self) -> str:
        return "+".join(sorted({e.source for e in self.evidences}))

    @property
    def source_detail(self) -> str:
        details = [e.detail for e in self.evidences]
        if len(details) <= 8:
            return " | ".join(details)
        return " | ".join(details[:8]) + f" | ...(+{len(details) - 8})"

    @property
    def note(self) -> str:
        notes = []
        for evidence in self.evidences:
            if evidence.note and evidence.note not in notes:
                notes.append(evidence.note)
        return " | ".join(notes)


def normalized_text(value: str) -> str:
    return unicodedata.normalize("NFC", value)


def find_latest_in_downloads(*required_parts: str, suffix: str) -> Path:
    required = [normalized_text(part) for part in required_parts]
    matches: list[Path] = []
    for path in Path("/Users/sanghoon/Downloads").rglob(f"*{suffix}"):
        normalized = normalized_text(str(path))
        if all(part in normalized for part in required):
            matches.append(path)
    if not matches:
        raise FileNotFoundError(f"No file matched in Downloads: parts={required_parts}, suffix={suffix}")
    return matches[-1]


def default_kikmix_path() -> Path:
    return find_latest_in_downloads("KIKmix", "말소코드포함", suffix=".xlsx")


def default_linkage_path() -> Path:
    return find_latest_in_downloads("법정동", "연계정보", suffix=".csv")


def clean(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def mapping_key(search_region_code: str, target_region_code: str) -> str:
    return f"{search_region_code}__{target_region_code}"


def split_link_numbers(value: str) -> list[str]:
    return [part.strip() for part in re.split(r"[,/]", clean(value)) if part.strip()]


def prefix5(code: str) -> str:
    digits = re.sub(r"\D", "", clean(code))
    return digits[:5] if len(digits) >= 5 else digits


def is_sido_code(code: str) -> bool:
    digits = re.sub(r"\D", "", clean(code))
    return len(digits) == 10 and digits[2:] == "00000000"


def is_sigungu_code(code: str) -> bool:
    digits = re.sub(r"\D", "", clean(code))
    return len(digits) == 10 and digits[:2] != "00" and digits[5:] == "00000" and digits[2:5] != "000"


def region_name(sido: str, sigungu: str) -> str:
    return f"{sido} {sigungu}".strip()


def row_region_code(row: dict[str, str]) -> str:
    law_code = clean(row.get("법정동코드", ""))
    digits = re.sub(r"\D", "", law_code)
    if len(digits) == 10 and digits[2:] == "00000000":
        return digits[:2]
    if clean(row.get("시군구명")) and clean(row.get("시군구명")) != clean(row.get("시도명")):
        return prefix5(law_code)
    return digits[:2]


def row_region_name(row: dict[str, str]) -> str:
    if clean(row.get("시군구명")) == clean(row.get("시도명")):
        return clean(row.get("시도명"))
    return region_name(clean(row.get("시도명")), clean(row.get("시군구명")))


def read_kikmix_regions(path: Path) -> dict[str, RegionSummary]:
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows = ws.iter_rows(values_only=True)
    header = [clean(v) for v in next(rows)]
    idx = {name: i for i, name in enumerate(header)}

    regions: dict[str, RegionSummary] = {}
    for row in rows:
        law_code = clean(row[idx["법정동코드"]])
        sido = clean(row[idx["시도명"]])
        sigungu = clean(row[idx["시군구명"]])
        created_at = clean(row[idx["생성일자"]])
        abolished_at = clean(row[idx["말소일자"]])
        active = abolished_at == ""

        if is_sido_code(law_code):
            code = law_code[:2]
            candidate = RegionSummary(
                code=code,
                name=sido,
                level="SIDO",
                parent_code="",
                active=active,
                created_at=created_at,
                abolished_at=abolished_at,
            )
        elif is_sigungu_code(law_code):
            code = law_code[:5]
            candidate = RegionSummary(
                code=code,
                name=region_name(sido, sigungu),
                level="SIGUNGU",
                parent_code=law_code[:2],
                active=active,
                created_at=created_at,
                abolished_at=abolished_at,
            )
        else:
            continue

        existing = regions.get(candidate.code)
        if existing is None or (candidate.active and not existing.active):
            regions[candidate.code] = candidate

    return regions


def read_kikmix_region_rows(path: Path) -> list[KikmixRegionRow]:
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows = ws.iter_rows(values_only=True)
    header = [clean(v) for v in next(rows)]
    idx = {name: i for i, name in enumerate(header)}

    region_rows: list[KikmixRegionRow] = []
    for row in rows:
        law_code = clean(row[idx["법정동코드"]])
        sido = clean(row[idx["시도명"]])
        sigungu = clean(row[idx["시군구명"]])
        created_at = clean(row[idx["생성일자"]])
        abolished_at = clean(row[idx["말소일자"]])
        active = abolished_at == ""

        if is_sido_code(law_code):
            region_rows.append(
                KikmixRegionRow(
                    code=law_code[:2],
                    name=sido,
                    level="SIDO",
                    parent_code="",
                    active=active,
                    created_at=created_at,
                    abolished_at=abolished_at,
                )
            )
        elif is_sigungu_code(law_code):
            region_rows.append(
                KikmixRegionRow(
                    code=law_code[:5],
                    name=region_name(sido, sigungu),
                    level="SIGUNGU",
                    parent_code=law_code[:2],
                    active=active,
                    created_at=created_at,
                    abolished_at=abolished_at,
                )
            )

    return region_rows


def read_kikmix_child_names(path: Path) -> dict[str, set[tuple[str, str]]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows = ws.iter_rows(values_only=True)
    header = [clean(v) for v in next(rows)]
    idx = {name: i for i, name in enumerate(header)}

    child_names: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for row in rows:
        law_code = clean(row[idx["법정동코드"]])
        if len(re.sub(r"\D", "", law_code)) != 10:
            continue
        if is_sido_code(law_code):
            continue

        region_code = prefix5(law_code)
        eup_myeon_dong = clean(row[idx["읍면동명"]])
        dong_ri = clean(row[idx["동리명"]])
        if eup_myeon_dong or dong_ri:
            child_names[region_code].add((eup_myeon_dong, dong_ri))

    return child_names


def read_linkage_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="cp949", newline="") as f:
        return list(csv.DictReader(f))


def add_or_update_candidate(
    candidates: dict[tuple[str, str], MappingCandidate],
    *,
    search_code: str,
    search_name: str,
    target_code: str,
    target_name: str,
    evidence: Evidence,
) -> None:
    if not search_code or not target_code or search_code == target_code:
        return
    key = (search_code, target_code)
    if key not in candidates:
        candidates[key] = MappingCandidate(
            search_region_code=search_code,
            search_region_name=search_name,
            target_region_code=target_code,
            target_region_name=target_name,
        )
    candidates[key].add_evidence(evidence)


def build_linkage_candidates(
    linkage_rows: list[dict[str, str]],
    regions: dict[str, RegionSummary],
) -> dict[tuple[str, str], MappingCandidate]:
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in linkage_rows:
        link_no = clean(row.get("연결번호"))
        if link_no:
            groups[link_no].append(row)

    candidates: dict[tuple[str, str], MappingCandidate] = {}
    for link_no, rows in groups.items():
        by_prefix: dict[str, dict[str, str]] = {}
        for row in rows:
            code = row_region_code(row)
            if not code:
                continue
            name = row_region_name(row)
            date = clean(row.get("개정일자"))
            current = by_prefix.get(code)
            if current is None or date > current.get("date", ""):
                by_prefix[code] = {"code": code, "name": name, "date": date}

        if len(by_prefix) < 2:
            continue

        active_codes = [code for code in by_prefix if regions.get(code, None) and regions[code].active]
        if len(active_codes) == 1:
            search_code = active_codes[0]
            search_name = regions[search_code].name
            confidence = "HIGH"
            note = "연결번호 그룹 안에서 현재 활성 시군구가 하나로 확인됨"
        else:
            latest = max(by_prefix.values(), key=lambda item: item.get("date", ""))
            search_code = latest["code"]
            search_name = regions.get(search_code, RegionSummary(search_code, latest["name"], "SIGUNGU", "", True)).name
            confidence = "MEDIUM"
            note = "연결번호 그룹 안에서 현재 활성 시군구가 하나로 좁혀지지 않아 최신 개정일 기준 후보로 생성"

        for target_code, target in by_prefix.items():
            if target_code == search_code:
                continue
            target_name = regions.get(target_code, RegionSummary(target_code, target["name"], "SIGUNGU", "", False)).name
            for link_number in split_link_numbers(link_no):
                add_or_update_candidate(
                    candidates,
                    search_code=search_code,
                    search_name=search_name,
                    target_code=target_code,
                    target_name=target_name,
                    evidence=Evidence(
                        source="LINK_NUMBER",
                        detail=f"연결번호={link_number}",
                        confidence=confidence,
                        relation_type="RENAMED_OR_RECODED",
                        note=note,
                        link_number=link_number,
                        old_code=target_code,
                        new_code=search_code,
                    ),
                )

    return candidates


def build_kikmix_child_overlap_candidates(
    kikmix_path: Path,
    regions: dict[str, RegionSummary],
) -> dict[tuple[str, str], MappingCandidate]:
    region_rows = read_kikmix_region_rows(kikmix_path)
    child_names = read_kikmix_child_names(kikmix_path)

    sigungu_rows = [row for row in region_rows if row.level == "SIGUNGU"]
    by_code = {row.code: row for row in sigungu_rows}
    candidates: dict[tuple[str, str], MappingCandidate] = {}

    for old in sigungu_rows:
        if old.active or not old.abolished_at:
            continue

        old_children = child_names.get(old.code, set())
        if len(old_children) < 5:
            continue

        best_target: KikmixRegionRow | None = None
        best_overlap = 0
        best_ratio = 0.0
        for target in sigungu_rows:
            if target.code == old.code or target.parent_code != old.parent_code:
                continue
            if target.abolished_at and target.abolished_at <= old.abolished_at:
                continue

            target_children = child_names.get(target.code, set())
            overlap = len(old_children & target_children)
            if overlap < 5:
                continue
            ratio = overlap / len(old_children)
            if ratio > best_ratio or (ratio == best_ratio and overlap > best_overlap):
                best_target = target
                best_overlap = overlap
                best_ratio = ratio

        if best_target is None or best_ratio < 0.5:
            continue

        confidence = "HIGH" if best_ratio >= 0.75 else "MEDIUM"
        ratio_text = f"{best_ratio:.2f}"
        target_region = regions.get(best_target.code)
        old_region = regions.get(old.code)
        add_or_update_candidate(
            candidates,
            search_code=best_target.code,
            search_name=target_region.name if target_region else by_code[best_target.code].name,
            target_code=old.code,
            target_name=old_region.name if old_region else old.name,
            evidence=Evidence(
                source="KIKMIX_CHILD_OVERLAP",
                detail=f"old={old.code}, successor={best_target.code}, overlap={best_overlap}/{len(old_children)} ({ratio_text})",
                confidence=confidence,
                relation_type="MERGED_OR_RECODED",
                note="KIKmix 말소코드 포함 자료에서 하위 법정동 이름이 많이 겹쳐 후속 시군구 후보로 생성",
                old_code=old.code,
                successor_code=best_target.code,
                overlap_count=str(best_overlap),
                old_child_count=str(len(old_children)),
                overlap_ratio=ratio_text,
            ),
        )

    return candidates


def build_code_go_kr_candidates(
    path: Path,
    regions: dict[str, RegionSummary],
) -> dict[tuple[str, str], MappingCandidate]:
    candidates: dict[tuple[str, str], MappingCandidate] = {}
    if not path.exists():
        return candidates

    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if clean(row.get("parser")) != "A_TO_E_INSTITUTION":
                continue
            old_code = clean(row.get("old_prefix5"))
            new_code = clean(row.get("new_prefix5"))
            if not old_code or not new_code:
                continue
            old_name = regions.get(old_code, RegionSummary(old_code, clean(row.get("old_region_name")), "SIGUNGU", "", False)).name
            new_name = regions.get(new_code, RegionSummary(new_code, clean(row.get("new_region_name")), "SIGUNGU", "", True)).name
            source_file = clean(row.get("source_file"))
            source_row = clean(row.get("row"))
            add_or_update_candidate(
                candidates,
                search_code=new_code,
                search_name=new_name,
                target_code=old_code,
                target_name=old_name,
                evidence=Evidence(
                    source="CODE_GO_KR_CHANGE_NOTICE_XLSX",
                    detail=f"{source_file} row={source_row}",
                    confidence="HIGH",
                    relation_type="MERGED_OR_RECODED",
                    note="code.go.kr 법정동 변경안내 XLSX에서 변경 전/후 코드 확인",
                    source_file=source_file,
                    source_row=source_row,
                    old_code=old_code,
                    new_code=new_code,
                ),
            )

    return candidates


def build_kikmix_admin_promotion_candidates(
    regions: dict[str, RegionSummary],
) -> dict[tuple[str, str], MappingCandidate]:
    mappings = [
        ("29", "24", "광주직할시가 광주광역시로 변경됨"),
        ("12", "29", "광주광역시가 전남광주통합특별시로 변경됨"),
        ("24", "46010", "전라남도 광주시가 광주직할시로 승격/분리됨"),
        ("29110", "24110", "광주직할시 동구가 광주광역시 동구로 변경됨"),
        ("29140", "24140", "광주직할시 서구가 광주광역시 서구로 변경됨"),
        ("29170", "24170", "광주직할시 북구가 광주광역시 북구로 변경됨"),
        ("29200", "24200", "광주직할시 광산구가 광주광역시 광산구로 변경됨"),
        ("24110", "46011", "전라남도 광주시 동구가 광주직할시 동구로 승격/분리됨"),
        ("24140", "46012", "전라남도 광주시 서구가 광주직할시 서구로 승격/분리됨"),
        ("24170", "46013", "전라남도 광주시 북구가 광주직할시 북구로 승격/분리됨"),
        ("24200", "46050", "전라남도 광산군이 광주직할시 광산구로 편입/개편됨"),
    ]

    candidates: dict[tuple[str, str], MappingCandidate] = {}
    for search_code, target_code, note in mappings:
        search = regions.get(search_code)
        target = regions.get(target_code)
        if search is None or target is None:
            continue
        add_or_update_candidate(
            candidates,
            search_code=search.code,
            search_name=search.name,
            target_code=target.code,
            target_name=target.name,
            evidence=Evidence(
                source="KIKMIX_ADMIN_PROMOTION",
                detail=f"{search.code} {search.name} <- {target.code} {target.name}",
                confidence="HIGH",
                relation_type="ADMIN_PROMOTION_OR_RECODED",
                note=note,
                old_code=target.code,
                new_code=search.code,
            ),
        )

    return candidates


def add_transitive_candidates(
    candidates: list[MappingCandidate],
) -> list[MappingCandidate]:
    by_search: dict[str, list[MappingCandidate]] = defaultdict(list)
    by_key: dict[tuple[str, str], MappingCandidate] = {}
    for candidate in candidates:
        by_search[candidate.search_region_code].append(candidate)
        by_key[(candidate.search_region_code, candidate.target_region_code)] = candidate

    added: dict[tuple[str, str], MappingCandidate] = {}
    for candidate in candidates:
        stack = [(candidate.target_region_code, candidate.target_region_name, [candidate])]
        seen = {candidate.search_region_code}
        while stack:
            current_code, current_name, path = stack.pop()
            if current_code in seen:
                continue
            seen.add(current_code)

            for next_candidate in by_search.get(current_code, []):
                if candidate.confidence != "HIGH":
                    continue
                if (
                    "KIKMIX_CHILD_OVERLAP" not in next_candidate.source
                    and "KIKMIX_ADMIN_PROMOTION" not in next_candidate.source
                ):
                    continue

                key = (candidate.search_region_code, next_candidate.target_region_code)
                if key in by_key or key in added:
                    continue

                confidence = "HIGH"
                if any(step.confidence != "HIGH" for step in [*path, next_candidate]):
                    confidence = "MEDIUM"
                route = " <- ".join(
                    [
                        candidate.search_region_name,
                        *[step.target_region_name for step in path],
                        next_candidate.target_region_name,
                    ]
                )
                transitive = MappingCandidate(
                    search_region_code=candidate.search_region_code,
                    search_region_name=candidate.search_region_name,
                    target_region_code=next_candidate.target_region_code,
                    target_region_name=next_candidate.target_region_name,
                )
                transitive.add_evidence(
                    Evidence(
                        source="TRANSITIVE_REGION_HISTORY",
                        detail=route,
                        confidence=confidence,
                        relation_type="MERGED_OR_RECODED",
                        note="직접 매핑과 과거 시군구 후속 매핑을 연결해 생성한 검색 확장 후보",
                        old_code=next_candidate.target_region_code,
                        new_code=candidate.search_region_code,
                        route=route,
                    )
                )
                added[key] = transitive
                stack.append((next_candidate.target_region_code, next_candidate.target_region_name, [*path, next_candidate]))

    return merge_candidates(by_key, added)


def merge_candidates(*sources: dict[tuple[str, str], MappingCandidate]) -> list[MappingCandidate]:
    merged: dict[tuple[str, str], MappingCandidate] = {}
    for source in sources:
        for key, candidate in source.items():
            if key not in merged:
                merged[key] = candidate
                continue
            for evidence in candidate.evidences:
                merged[key].add_evidence(evidence)
    return sorted(
        merged.values(),
        key=lambda c: (c.search_region_name, c.target_region_name, c.source),
    )


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def build_evidence_rows(mapping_candidates: list[MappingCandidate]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for candidate in mapping_candidates:
        key = mapping_key(candidate.search_region_code, candidate.target_region_code)
        for index, evidence in enumerate(candidate.evidences, start=1):
            rows.append(
                {
                    "mapping_key": key,
                    "evidence_no": str(index),
                    "search_region_code": candidate.search_region_code,
                    "target_region_code": candidate.target_region_code,
                    "source": evidence.source,
                    "confidence": evidence.confidence,
                    "relation_type": evidence.relation_type,
                    "detail": evidence.detail,
                    "source_file": evidence.source_file,
                    "source_row": evidence.source_row,
                    "link_number": evidence.link_number,
                    "old_code": evidence.old_code,
                    "new_code": evidence.new_code,
                    "successor_code": evidence.successor_code,
                    "overlap_count": evidence.overlap_count,
                    "old_child_count": evidence.old_child_count,
                    "overlap_ratio": evidence.overlap_ratio,
                    "route": evidence.route,
                    "note": evidence.note,
                }
            )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build Mate region seed CSVs from public lawdong reference data."
    )
    parser.add_argument("--kikmix", type=Path, default=default_kikmix_path())
    parser.add_argument("--linkage", type=Path, default=default_linkage_path())
    parser.add_argument("--code-go-kr-candidates", type=Path, default=DEFAULT_CODE_GO_KR_CANDIDATES)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    regions = read_kikmix_regions(args.kikmix)
    linkage_rows = read_linkage_rows(args.linkage)
    linkage_candidates = build_linkage_candidates(linkage_rows, regions)
    kikmix_overlap_candidates = build_kikmix_child_overlap_candidates(args.kikmix, regions)
    kikmix_admin_promotion_candidates = build_kikmix_admin_promotion_candidates(regions)
    code_go_kr_candidates = build_code_go_kr_candidates(args.code_go_kr_candidates, regions)
    mapping_candidates = add_transitive_candidates(
        merge_candidates(
            linkage_candidates,
            kikmix_overlap_candidates,
            kikmix_admin_promotion_candidates,
            code_go_kr_candidates,
        )
    )

    region_rows = [
        {
            "code": region.code,
            "name": region.name,
            "level": region.level,
            "parent_code": region.parent_code,
            "active": str(region.active).lower(),
            "created_at": region.created_at,
            "abolished_at": region.abolished_at,
            "source": region.source,
        }
        for region in sorted(regions.values(), key=lambda r: (r.level, r.code))
    ]
    write_csv(
        args.output_dir / "region_master_seed.csv",
        region_rows,
        [
            "code",
            "name",
            "level",
            "parent_code",
            "active",
            "created_at",
            "abolished_at",
            "source",
        ],
    )

    mapping_rows = [
        {
            "mapping_key": mapping_key(c.search_region_code, c.target_region_code),
            "search_region_code": c.search_region_code,
            "search_region_name": c.search_region_name,
            "target_region_code": c.target_region_code,
            "target_region_name": c.target_region_name,
            "include_descendants": c.include_descendants,
            "relation_type": c.relation_type,
            "confidence": c.confidence,
            "review_status": c.review_status,
            "auto_apply": c.auto_apply,
            "source": c.source,
            "source_detail": c.source_detail,
            "evidence_count": str(len(c.evidences)),
            "note": c.note,
        }
        for c in mapping_candidates
    ]
    write_csv(
        args.output_dir / "region_search_mapping_seed.csv",
        mapping_rows,
        [
            "mapping_key",
            "search_region_code",
            "search_region_name",
            "target_region_code",
            "target_region_name",
            "include_descendants",
            "relation_type",
            "confidence",
            "review_status",
            "auto_apply",
            "source",
            "source_detail",
            "evidence_count",
            "note",
        ],
    )

    evidence_rows = build_evidence_rows(mapping_candidates)
    write_csv(
        args.output_dir / "region_search_mapping_evidence_seed.csv",
        evidence_rows,
        [
            "mapping_key",
            "evidence_no",
            "search_region_code",
            "target_region_code",
            "source",
            "confidence",
            "relation_type",
            "detail",
            "source_file",
            "source_row",
            "link_number",
            "old_code",
            "new_code",
            "successor_code",
            "overlap_count",
            "old_child_count",
            "overlap_ratio",
            "route",
            "note",
        ],
    )

    print(f"kikmix={args.kikmix}")
    print(f"linkage={args.linkage}")
    print(f"code_go_kr_candidates={args.code_go_kr_candidates}")
    print(f"regions={len(region_rows)}")
    print(f"linkage_mapping_candidates={len(linkage_candidates)}")
    print(f"kikmix_overlap_mapping_candidates={len(kikmix_overlap_candidates)}")
    print(f"kikmix_admin_promotion_mapping_candidates={len(kikmix_admin_promotion_candidates)}")
    print(f"code_go_kr_mapping_candidates={len(code_go_kr_candidates)}")
    print(f"merged_mapping_candidates={len(mapping_rows)}")
    print(f"mapping_evidences={len(evidence_rows)}")
    print(args.output_dir)


if __name__ == "__main__":
    main()
