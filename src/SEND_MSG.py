import random
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple
from playwright.async_api import async_playwright, TimeoutError as PWTimeout

BASE_DIR = Path(__file__).parent
PROFILE_DIR = BASE_DIR / "wa_profile"
DEBUG_DIR = BASE_DIR / "wa_debug"
LOG_FILE = "PyWhatKit_DB.txt"

MSG_BOX = 'footer div[contenteditable="true"]'
DIALOG = 'div[role="dialog"]'
PENDING_ICON = '[data-icon="msg-time"]'


async def _accept_dialog(dialog):
    await dialog.accept()


async def _launch(p):
    last_error = None

    for channel in ("chrome", "msedge", None):
        profile = PROFILE_DIR / (channel or "chromium")
        options = {"channel": channel} if channel else {}

        try:
            return await p.chromium.launch_persistent_context(
                str(profile),
                headless=False,
                args=["--disable-blink-features=AutomationControlled"],
                ignore_default_args=["--enable-automation"],
                **options,
            )
        except Exception as e:
            last_error = e

    raise RuntimeError("No browser found. Install Google Chrome or Microsoft Edge.") from last_error


async def _open_whatsapp(page) -> None:
    for _ in range(3):
        await page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")

        try:
            await page.locator("#pane-side, canvas").first.wait_for(state="visible", timeout=40_000)
        except PWTimeout:
            continue

        await page.wait_for_selector("#pane-side", timeout=120_000)
        return

    raise RuntimeError("WhatsApp Web did not load, check your internet and try again")


async def _wait_until_sent(page, timeout_ms: int = 90_000) -> bool:
    await page.wait_for_timeout(1500)

    try:
        await page.wait_for_function(
            """sel => !document.querySelector(sel)""",
            arg=PENDING_ICON,
            timeout=timeout_ms,
        )
    except PWTimeout:
        return False

    await page.wait_for_timeout(2000)
    return True


async def _send_one(page, number: str, message: str) -> Tuple[Optional[str], bool]:
    await page.goto(f"https://web.whatsapp.com/send?phone=2{number}", wait_until="domcontentloaded")

    box = page.locator(MSG_BOX).first

    try:
        await box.wait_for(state="visible", timeout=30_000)
    except PWTimeout:
        if await page.locator(DIALOG).first.is_visible():
            await page.keyboard.press("Escape")
            return "invalid number or not on WhatsApp", False
        return "chat did not open", True

    await box.click()

    for i, line in enumerate(message.split("\n")):
        if i:
            await page.keyboard.press("Shift+Enter")
        if line:
            await page.keyboard.insert_text(line)

    await page.wait_for_timeout(500)

    if not (await box.inner_text()).strip():
        return "text was not typed into the box", True

    await page.keyboard.press("Enter")

    try:
        await page.wait_for_function(
            """sel => (document.querySelector(sel)?.innerText || '').trim() === ''""",
            arg=MSG_BOX,
            timeout=10_000,
        )
    except PWTimeout:
        return "Enter pressed but sending was not confirmed", False

    if not await _wait_until_sent(page):
        return "message still pending after 90s (slow internet)", False

    return None, False


def _is_valid(number: str, message: str, locked: bool) -> bool:
    return not locked and len(number) == 11 and bool(message)


def _log(name: str, code: str, number: str, reason: Optional[str]) -> None:
    status = "SENT" if reason is None else f"NOT SENT - {reason}"
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(
            f"{datetime.now():%Y-%m-%d %H:%M} | {name or '-'} | {code or '-'} | {number} | {status}\n"
        )


async def send_whatsapp_multi_messages(student_list: List) -> List[str]:
    failed = []
    DEBUG_DIR.mkdir(exist_ok=True)

    async with async_playwright() as p:
        ctx = await _launch(p)
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        page.on("dialog", _accept_dialog)

        await _open_whatsapp(page)

        for s in student_list:
            if page.is_closed():
                raise RuntimeError("Browser or tab was closed before sending finished")

            if not _is_valid(s["parent_number"], s["message"], s["locked"]):
                continue

            reason = None

            for _ in range(2):
                try:
                    reason, retry = await _send_one(page, s["parent_number"], s["message"])
                except Exception as e:
                    reason, retry = f"{type(e).__name__}: {str(e).splitlines()[0]}", True

                if reason is None or not retry:
                    break

            s["sent"] = reason is None
            _log(s["student_name"], s["code"], s["parent_number"], reason)

            if reason is not None:
                label = s["student_name"] or s["parent_number"]
                failed.append(f"{label} ({reason})")
                try:
                    await page.screenshot(path=str(DEBUG_DIR / f"{s['parent_number']}.png"))
                except Exception:
                    pass

            await page.wait_for_timeout(int(random.uniform(2500, 5000)))

        closed_early = page.is_closed()

        try:
            await _wait_until_sent(page, 30_000)
            await ctx.close()
        except Exception:
            closed_early = True

        if closed_early and not failed:
            raise RuntimeError("Browser or tab was closed before the last message was confirmed")

    return failed


async def send_whatsapp_message(
        is_locked: bool, number: str, message: str, name: str = "", code: str = ""
) -> bool:
    row = {
        "parent_number": number,
        "message": message,
        "locked": is_locked,
        "student_name": name,
        "code": code,
    }
    failed = await send_whatsapp_multi_messages([row])
    return not failed


def clear_whatsapp_session() -> bool:
    for _ in range(3):
        shutil.rmtree(PROFILE_DIR, ignore_errors=True)

        if not PROFILE_DIR.exists():
            break

        time.sleep(1)

    shutil.rmtree(DEBUG_DIR, ignore_errors=True)
    return not PROFILE_DIR.exists()