#!/usr/bin/env python3
"""
파일: tests/e2e_personas.py
목적: 실제 페이지를 헤드리스 브라우저로 열고, 성향이 다른 가상 학생(페르소나)이 설문 53문항을 끝까지 답하게 한 뒤
      결과 화면의 일치도 분포·상위 직무·전공을 출력한다. 알고리즘이나 데이터를 바꾼 뒤 회귀 확인용으로 쓴다.

준비: pip install playwright && python -m playwright install chromium
실행: python3 tests/e2e_personas.py                 (전체 페르소나)
      python3 tests/e2e_personas.py IR_기계형 평평      (일부만)
      SHOT=1 python3 tests/e2e_personas.py           (페르소나별 결과 화면 스크린샷을 tests/out/에 저장)

판정 기준(경고로만 표시, 종료 코드는 페이지 오류가 있을 때만 1)
  - 뚜렷한 성향인데 '매우 잘 맞음'이 0개거나 30개 초과 → 변별력 문제 의심
  - '평평' 페르소나에서 선명도가 '흐림'이 아니거나 '매우 잘 맞음'이 있음 → 신뢰도 보정 문제 의심
"""
import asyncio
import os
import random
import re
import sys
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT / "index.html").as_uri()
FC_PAIRS = [("R", "I"), ("R", "A"), ("R", "S"), ("R", "E"), ("R", "C"), ("I", "A"), ("I", "S"), ("I", "E"),
            ("I", "C"), ("A", "S"), ("A", "E"), ("A", "C"), ("S", "E"), ("S", "C"), ("E", "C")]

# 페르소나: (유형별 선호 0~1, 좋아하는 과목 2개, 2단계 답 {문항키: 답코드})
# 답코드는 index.html의 DQ 보기 코드와 같다. '*' = 상관없어요
PERSONAS = {
    "IR_자료형": ({"R": .75, "I": .9, "A": .3, "S": .25, "E": .3, "C": .45}, ["수학", "정보"],
                {"w": "D", "pl": "O", "m": "M", "edu": "Y", "lic": "*", "sh": "N", "st": "A", "ai": "Y"}),
    "IR_기계형": ({"R": .75, "I": .9, "A": .3, "S": .25, "E": .3, "C": .45}, ["과학", "기술·가정"],
                {"w": "T", "pl": "F", "m": "M", "edu": "N", "lic": "*", "sh": "Y", "st": "*", "ai": "Y"}),
    "SA": ({"R": .2, "I": .35, "A": .8, "S": .9, "E": .45, "C": .3}, ["국어", "음악·미술"],
           {"w": "P", "pl": "H", "m": "L", "edu": "N", "lic": "Y", "sh": "N", "st": "A", "ai": "N"}),
    "EC": ({"R": .3, "I": .4, "A": .3, "S": .5, "E": .85, "C": .8}, ["수학", "사회"],
           {"w": "D", "pl": "O", "m": "*", "edu": "Y", "lic": "Y", "sh": "N", "st": "A", "ai": "*"}),
    "평평": ({"R": .65, "I": .7, "A": .65, "S": .7, "E": .6, "C": .65}, ["체육", "과학"],
           {"w": "P", "pl": "F", "m": "*", "edu": "*", "lic": "*", "sh": "Y", "st": "*", "ai": "*"}),
}


async def run_persona(page, name, dq_text_to_key):
    pref, subjects, d_answers = PERSONAS[name]
    rnd = random.Random(11)
    # 저장 상태를 지우고 새로 시작 (같은 URL로 해시만 바꾸면 새로고침되지 않으므로 about:blank를 거친다)
    await page.goto(URL)
    await page.evaluate("localStorage.clear()")
    await page.goto("about:blank")
    await page.goto(URL + "#quiz")
    await page.wait_for_timeout(300)
    asked = []
    for _ in range(70):
        await page.wait_for_timeout(420)  # 카드 전환 애니메이션(약 360ms) 대기
        if await page.evaluate("location.hash") == "#result":
            break
        quiz = page.locator("#v-quiz")
        if await quiz.locator(".op").count():                      # 5점 척도
            k = (await quiz.locator(".qcard .deco").inner_text()).strip()
            v = max(1, min(5, round(1 + 4 * pref[k] + rnd.uniform(-.8, .8))))
            await quiz.locator(f'.op[data-v="{v}"]').click()
        elif await quiz.locator(".pc").count():                    # 양자택일
            idx = int(re.search(r"(\d+)\s*/", await quiz.locator(".qcard .qn").inner_text()).group(1)) - 1
            a, b = FC_PAIRS[idx]
            pick = 0 if pref[a] + rnd.uniform(-.2, .2) >= pref[b] else 1
            await quiz.locator(f'.pc[data-p="{pick}"]').click()
        elif await quiz.locator("[data-d]").count():               # 2단계 판단(적응형)
            q = (await quiz.locator(".qcard h2").inner_text()).strip()
            key = dq_text_to_key[q]
            asked.append(key)
            await quiz.locator(f'[data-d="{d_answers[key]}"]').click()
        elif await quiz.locator("#bNext").count():                 # 좋아하는 과목(2개 선택)
            for s in subjects:
                await quiz.locator(f'.chip[data-b="{s}"]').click()
            await quiz.locator("#bNext").click()
        else:                                                      # 동아리 등 단일 선택
            await quiz.locator(".chip").nth(1).click()
    await page.wait_for_timeout(1200)

    note = await page.locator("#resBox .note").inner_text()
    cards = await page.evaluate(
        "[...document.querySelectorAll('#resCards .jc')].map(c=>c.querySelector('h3').textContent+' '+"
        "c.querySelector('.match').textContent.replace('일치 ',''))")
    majors = await page.evaluate("[...document.querySelectorAll('#resMaj .mj h3')].slice(0,4).map(h=>h.textContent)")
    if os.environ.get("SHOT"):
        (ROOT / "tests" / "out").mkdir(exist_ok=True)
        await page.screenshot(path=str(ROOT / "tests" / "out" / f"{name}.png"), full_page=True)

    very = int(re.search(r"매우 잘 맞음 (\d+)", note).group(1))
    clarity = re.search(r"결과 선명도: (\S+)", note).group(1)
    print(f"\n■ {name}  선명도 {clarity} · 매우 잘 맞음 {very}개 · 2단계 순서 {asked}")
    print("  직무:", ", ".join(cards))
    print("  전공:", ", ".join(majors))
    if name == "평평" and (clarity != "흐림" or very > 0):
        print("  경고: 평평한 응답인데 결과가 너무 확신에 차 있음")
    if name != "평평" and not 1 <= very <= 30:
        print("  경고: '매우 잘 맞음' 개수가 비정상 범위")


async def main(names):
    src = (ROOT / "index.html").read_text(encoding="utf-8")
    dq_text_to_key = {q: k for k, q in re.findall(r"\n (\w+):\{q:'([^']+)'", src)}
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        for n in names:
            await run_persona(page, n, dq_text_to_key)
        await browser.close()
    print("\n페이지 오류:", errors or "없음")
    return 1 if errors else 0


if __name__ == "__main__":
    picked = sys.argv[1:] or list(PERSONAS)
    sys.exit(asyncio.run(main(picked)))
