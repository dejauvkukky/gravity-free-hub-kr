#!/usr/bin/env python3
"""
파일: tests/smoke.py
목적: 모든 화면(#start #quiz #cards #majors)을 열고 직무 카드 상세 창을 하나씩 열어 JS 오류가 없는지 빠르게 확인한다.
      SHOT=1 이면 데스크톱(1280)·모바일(390) 스크린샷을 tests/out/에 저장한다.
실행: python3 tests/smoke.py
"""
import asyncio
import os
import sys
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT / "index.html").as_uri()


async def main():
    shot = bool(os.environ.get("SHOT"))
    out = ROOT / "tests" / "out"
    if shot:
        out.mkdir(exist_ok=True)
    errors = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for w, h, tag in ((1280, 900, "desktop"), (390, 844, "mobile")):
            page = await browser.new_page(viewport={"width": w, "height": h})
            page.on("pageerror", lambda e, t=tag: errors.append(f"{t}: {e}"))
            for view in ("start", "quiz", "cards", "majors"):
                await page.goto(f"{URL}#{view}")
                await page.wait_for_timeout(600)
                if shot:
                    await page.screenshot(path=str(out / f"{tag}_{view}.png"))
            # 직무 카드 상세 창을 전부 한 번씩 열어 본다(데이터 누락으로 인한 렌더 오류 탐지)
            await page.goto(f"{URL}#cards")
            await page.wait_for_timeout(400)
            n = await page.locator("#grid .jc").count()
            for i in range(n):
                await page.locator("#grid .jc").nth(i).click()
                await page.wait_for_timeout(60)
                await page.keyboard.press("Escape")
            print(f"{tag}: 직무 카드 {n}장 상세 창 확인")
            await page.close()
        await browser.close()
    print("페이지 오류:", errors or "없음")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
