#!/usr/bin/env python3
"""
파일: tools/check_data.py
목적: index.html 안의 데이터 블록(직무·전공·AI·속성·급여·문항)이 서로 맞물려 있는지 정적으로 검사한다.
      직무나 전공을 추가·수정한 뒤 반드시 실행한다. 오류가 하나라도 있으면 종료 코드 1.

실행: python3 tools/check_data.py            (기본: ./index.html)
      python3 tools/check_data.py path/to/index.html

검사 항목
  1. 직무 행(J) 형식: [직무군 1~15, 이름, 흥미코드(RIASEC 1~3자), ... , 전망코드, 전망근거]
  2. 직무 이름 중복
  3. 모든 직무에 AI(영향), ATTR(2단계 속성), PAY(급여 수준) 항목이 있는지, 반대로 고아 항목은 없는지
  4. ATTR 문자열 7자리 형식 (대상·장소·공부·준비·자격·교대·안정)
  5. 전공(MR)이 참조하는 직무 이름이 실제로 있는지, 어느 전공에도 연결되지 않은 직무
  6. 문항 수: 척도 30(유형별 5), 양자택일 15(모든 유형 쌍 1회), 2단계 판단 문항 키
"""
import re
import sys
from collections import Counter
from itertools import combinations

ORD = "RIASEC"
OUTLOOK = {"up", "up2", "keep", "dn", "down", "ext", "ext2", "old", "na"}
AI_GRADES = {"low", "aug", "shift", "risk"}
ATTR_RE = re.compile(r"^[PTDI][OFHS][ML-][LS][YN][YN][AMC]$")


def block(src: str, start: str, end: str) -> str:
    """src에서 start 문자열부터 end 문자열 직전까지 잘라 반환한다."""
    a = src.index(start)
    b = src.index(end, a + len(start))
    return src[a:b]


def main(path: str) -> int:
    src = open(path, encoding="utf-8").read()
    errors, warns = [], []

    # ── 1·2. 직무 행 ─────────────────────────────────────────────
    jsec = block(src, "const J=[", "].map((r,i)=>")
    rows = re.findall(r"^\[(\d+),'([^']+)','([A-Z]+)',(.*)\],?$", jsec, re.M)
    names = [r[1] for r in rows]
    for g, n, code, rest in rows:
        if not 1 <= int(g) <= 15:
            errors.append(f"[직무] {n}: 직무군 번호 {g}가 1~15 범위 밖")
        if not set(code) <= set(ORD) or not 1 <= len(code) <= 3:
            errors.append(f"[직무] {n}: 흥미코드 '{code}' 형식 오류")
        m = re.search(r"'([a-z0-9]+)','[^']*'$", rest)
        if not m or m.group(1) not in OUTLOOK:
            errors.append(f"[직무] {n}: 전망 코드가 없거나 잘못됨")
    for n, c in Counter(names).items():
        if c > 1:
            errors.append(f"[직무] 이름 중복: {n} ×{c}")
    nameset = set(names)

    # ── 3·4. AI / ATTR / PAY ────────────────────────────────────
    ai = dict(re.findall(r"'([^']+)':\['(low|aug|shift|risk)'", block(src, "const AI={", "};")))
    attr = dict(re.findall(r"'([^']+)':'([^']+)'", block(src, "const ATTR={", "};")))
    pay = dict(re.findall(r"'([^']+)':([1-4])", block(src, "const PAY={", "};")))
    for label, table in (("AI", ai), ("ATTR", attr), ("PAY", pay)):
        for n in nameset - set(table):
            errors.append(f"[{label}] 항목 없음: {n}")
        for n in set(table) - nameset:
            errors.append(f"[{label}] 존재하지 않는 직무를 가리킴: {n}")
    for n, a in attr.items():
        if not ATTR_RE.match(a):
            errors.append(f"[ATTR] {n}: '{a}' 형식 오류(7자리: 대상 장소 공부 준비 자격 교대 안정)")

    # ── 5. 전공 ─────────────────────────────────────────────────
    msec = block(src, "const MR=[", "const M=MR")
    majors = re.findall(r"\['([^']+)','([^']+)','([A-Z]+)',\[([^\]]*)\]\]", msec)
    linked = set()
    for mn, kind, code, jl in majors:
        if not set(code) <= set(ORD):
            errors.append(f"[전공] {mn}: 흥미코드 '{code}' 형식 오류")
        refs = re.findall(r"'([^']+)'", jl)
        if not refs:
            errors.append(f"[전공] {mn}: 연결 직무가 없음")
        for r in refs:
            if r not in nameset:
                errors.append(f"[전공] {mn}: 없는 직무 '{r}' 참조")
            linked.add(r)
    for n in sorted(nameset - linked):
        warns.append(f"[전공] 어느 전공에도 연결되지 않은 직무: {n}")

    # ── 6. 문항 ─────────────────────────────────────────────────
    qt = block(src, "const QT={", "};")
    for k in ORD:
        m = re.search(rf"\n {k}:\[(.*?)\]", qt, re.S)
        cnt = len(re.findall(r"'[^']+'", m.group(1))) if m else 0
        if cnt != 5:
            errors.append(f"[문항] 척도 문항 {k}형 {cnt}개 (5개여야 함)")
    fc = re.findall(r"\['[^']+','[^']+','([A-Z])','[^']+','([A-Z])'\]", block(src, "const FC=[", "const BQ="))
    pairs = Counter(tuple(sorted(p, key=ORD.index)) for p in fc)
    want = set(combinations(ORD, 2))
    if set(pairs) != want or any(v != 1 for v in pairs.values()):
        errors.append(f"[문항] 양자택일이 15개 유형 쌍을 정확히 한 번씩 덮지 않음 (현재 {len(fc)}개)")
    dq = re.findall(r"\n (\w+):\{q:", block(src, "const DQ={", "const DMAX"))
    for k in ("w", "pl", "m", "edu", "lic", "sh", "st", "ai"):
        if k not in dq:
            errors.append(f"[문항] 2단계 판단 문항 '{k}' 없음")

    # ── 보고 ────────────────────────────────────────────────────
    print(f"직무 {len(names)}개 · 전공 {len(majors)}개 · AI {len(ai)} · ATTR {len(attr)} · PAY {len(pay)}")
    print(f"직무군별 직무 수: {dict(sorted(Counter(int(r[0]) for r in rows).items()))}")
    for w in warns:
        print("경고 ", w)
    for e in errors:
        print("오류 ", e)
    print("통과" if not errors else f"실패: 오류 {len(errors)}건")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "index.html"))
