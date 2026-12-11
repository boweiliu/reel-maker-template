"""The pages in a real browser: the example run, a real reel driven through every screen by a stand-in agent, the
phone page, and the waiting screen's stall messages. The chat app is faked; nothing leaves the machine."""

import io
import re
import shutil
import time
from collections.abc import Iterator
from pathlib import Path
from threading import Event
from typing import Any

import pytest
from playwright.sync_api import Browser, Dialog, FilePayload, FrameLocator, Page, expect

from reel_maker import reels, runner
from reel_maker.fake_chat import FakeChat, StandInAgent, wait_until, write_reel

pytestmark = [pytest.mark.browser, pytest.mark.timeout(240, func_only=False)]

REEL = "abcdef123456"
# The wait for something Studio is doing: the page polls every 2.5 seconds.
STUDIO_WAIT = 20_000
TAKE: FilePayload = {"name": "take.mp4", "mimeType": "video/mp4", "buffer": b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 2000}


@pytest.fixture
def dialogs() -> list[str]:
    """The alerts the page showed, which a test that expects one clears."""
    return []


@pytest.fixture
def page(browser: Browser, dialogs: list[str]) -> Iterator[Page]:
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    opened = context.new_page()
    errors: list[str] = []
    opened.on("pageerror", lambda error: errors.append(str(error)))

    def note_dialog(dialog: Dialog) -> None:
        dialogs.append(dialog.message)
        dialog.dismiss()

    opened.on("dialog", note_dialog)
    yield opened
    context.close()
    assert errors == []
    assert dialogs == []


@pytest.fixture
def phone(browser: Browser) -> Iterator[Page]:
    context = browser.new_context(viewport={"width": 393, "height": 852}, has_touch=True, is_mobile=True)
    opened = context.new_page()
    errors: list[str] = []
    opened.on("pageerror", lambda error: errors.append(str(error)))
    yield opened
    context.close()
    assert errors == []


def visible_step(page: Page, key: str) -> Any:
    return page.locator(f'section[data-step="{key}"]')


def seed_reel(data_dir: Path, stage: str = "footage", state: str = "done", reel_id: str = REEL, **files: Any) -> Path:
    """A reel folder as if the agent had got as far as ``stage``."""
    folder = reels.reels_dir(data_dir) / reel_id
    write_reel(
        folder,
        request={"app": {"name": "deck-list", "display_name": "Deck List", "description": "Magic deck builder"}},
        state={"app": "deck-list", "chat_id": "chat-1", "created_at": time.time()},
        status={"stage": stage, "state": state, "requested_at": time.time() - 30},
        **files,
    )
    return folder


EMPTY_TAKE: FilePayload = {"name": "empty.mp4", "mimeType": "video/mp4", "buffer": b""}
SCRIPT = {"lines": [{"say": "First line to read.", "screen": "face", "shot": "face"}, {"say": "Second line to read.", "screen": "app", "shot": "app"}]}


# ---- the example run ----


def test_every_step_of_the_example_run_can_be_reached_from_the_step_list(server: str, page: Page) -> None:
    page.goto(f"{server}/?example=1")
    expect(page.locator("#example-banner")).to_be_visible()
    expect(page.locator("#welcome")).to_be_hidden()
    buttons = page.locator("#stepper button")
    expect(buttons).to_have_count(7)
    expect(buttons).to_have_text([re.compile(title) for title in (
        "Pick your app", "Answer a few questions", "Pick a tone", "See your script", "Check the footage", "Film your take", "Watch your reel")])
    for key, index in (("edit", 6), ("film", 5), ("footage", 4), ("script", 3), ("tone", 2), ("interview", 1), ("app", 0)):
        buttons.nth(index).click()
        expect(visible_step(page, key)).to_be_visible()
        assert [step for step in ("app", "interview", "tone", "script", "footage", "film", "edit") if visible_step(page, step).is_visible()] == [key]

    expect(visible_step(page, "app")).to_contain_text("Deck List")
    page.locator("#stepper button").nth(1).click()
    expect(page.locator("#q-count")).to_have_text("Question 1 of 7")
    expect(page.locator("#question-host h1")).to_contain_text("most interesting thing about Deck List")
    page.locator("#stepper button").nth(2).click()
    expect(page.locator("#tones .tone")).to_have_count(3)
    expect(page.locator("#story-line")).to_contain_text("Before and after")
    page.locator("#stepper button").nth(3).click()
    expect(page.locator("#script-lines li")).to_have_count(8)
    expect(page.locator("#animatic-caption")).to_have_text("Putting one card in three categories on Archidekt? That's a lot of clicking.")
    page.locator("#stepper button").nth(4).click()
    expect(page.locator("#clips figure")).to_have_count(6)
    expect(page.locator("#clips video").first).to_have_attribute("src", "/_media/deck-list-reel/shots/2-first-prompt.mp4")
    expect(page.locator("#privacy-list li")).to_have_count(2)
    page.locator("#stepper button").nth(5).click()
    expect(page.locator("#phone-link")).to_have_attribute("href", "/phone?example=1")
    expect(page.locator("#qr-card")).to_be_hidden()
    expect(page.locator("#desk-takes .take-row.got")).to_have_count(2)
    expect(page.locator("#desk-takes .chosen")).to_contain_text("Take 2")
    page.locator("#stepper button").nth(6).click()
    expect(page.locator("#edit-version")).to_have_text("Version 1")
    expect(page.locator("#final-video")).to_have_attribute("src", "/_media/deck-list-reel/deck-list-reel.mp4")
    expect(page.locator("#reel-checks li")).to_have_count(4)
    expect(page.locator("#desk-share textarea")).to_have_value(re.compile("Archidekt made me click through menus"))
    expect(page.locator("#desk-share .platform")).to_have_count(5)
    expect(page.locator('#desk-share a[data-role="save"]')).to_have_attribute("download", "deck-list-reel.mp4")
    assert page.request.get(f"{server}/_media/deck-list-reel/deck-list-reel.mp4").status == 200


def test_the_example_run_waits_between_steps_and_skips_ahead(server: str, page: Page) -> None:
    page.goto(f"{server}/?example=1")
    page.locator("#next").click()
    expect(visible_step(page, "pending")).to_be_visible()
    expect(page.locator("#pending-title")).to_have_text("Studio is reading up on Deck List")
    expect(page.locator("#pending-list li")).to_have_count(3)
    expect(page.locator("#skip-wait")).to_have_text("Skip ahead")
    # The example run shows the same estimate a first real run is given.
    expect(page.locator("#pending-estimate")).to_have_text("About 6 min for this step.")
    page.locator("#skip-wait").click()
    expect(visible_step(page, "interview")).to_be_visible()
    for _ in range(6):
        page.locator("#q-next").click()
    expect(page.locator("#q-next")).to_have_text("Done with questions")
    page.locator("#q-next").click()
    expect(page.locator("#pending-title")).to_have_text("Studio is finding your story")
    page.locator("#skip-wait").click()
    expect(visible_step(page, "tone")).to_be_visible()


def test_the_example_run_changes_the_script_and_the_cut(server: str, page: Page) -> None:
    page.goto(f"{server}/?example=1")
    page.locator("#stepper button").nth(3).click()
    page.locator("#script-ask").fill("make line 3 sound more like me")
    page.locator("#script-ask-send").click()
    expect(page.locator("#pending-title")).to_have_text("Studio is rewriting your script")
    page.locator("#skip-wait").click()
    expect(visible_step(page, "script")).to_be_visible()
    page.locator("#stepper button").nth(6).click()
    page.locator("#edit-ask").fill("music too busy")
    page.locator("#edit-ask-send").click()
    expect(page.locator("#pending-title")).to_have_text("Studio is making your changes")
    page.locator("#skip-wait").click()
    expect(page.locator("#edit-version")).to_have_text("Version 2")


def test_the_example_phone_page_shows_the_finished_reel_and_sends_nothing(server: str, phone: Page) -> None:
    phone.goto(f"{server}/phone?example=1")
    expect(phone.locator("#example-banner")).to_be_visible()
    expect(phone.locator("#phone-ready")).to_be_visible()
    expect(phone.locator("#ready-video")).to_have_attribute("src", "/_media/deck-list-reel/deck-list-reel.mp4")
    expect(phone.locator("#prompter p")).to_have_count(8)
    expect(phone.locator("#phone-share textarea")).to_have_value(re.compile("Archidekt"))
    phone.locator("#record-input").set_input_files(TAKE)
    expect(phone.locator("#phone-message")).to_contain_text("example run")
    expect(phone.locator("#phone-takes")).to_be_hidden()


# ---- a real reel, every screen ----


def test_a_real_reel_goes_through_every_screen_with_a_stand_in_agent(
    server: str, page: Page, agent: StandInAgent, fake_chat: FakeChat, isolated_app: Path
) -> None:
    fake_chat.inventory = [{"name": "chat", "share_url": "https://chat.example.test/"}]
    release_research = Event()

    def respond_after_pending_screen(text: str) -> None:
        if release_research.wait(timeout=20):
            agent.respond(text)

    fake_chat.on_message = respond_after_pending_screen
    page.goto(f"{server}/")
    expect(page.locator("#welcome")).to_be_visible()
    expect(page.locator("#layout")).to_be_hidden()
    page.locator("#start-own").click()

    # 1. Pick the app.
    expect(visible_step(page, "app")).to_be_visible()
    expect(page.locator("#app-grid .app-tile")).to_have_count(1)
    expect(page.locator("#app-grid .app-tile")).to_contain_text("Magic deck builder")
    expect(page.locator("#next")).to_be_disabled()
    page.locator("#app-grid .app-tile").click()
    expect(page.locator("#next")).to_be_enabled()
    try:
        page.locator("#next").click()
        expect(page.locator("#pending-title")).to_have_text("Studio is reading up on Deck List")
        expect(page.locator("#stepper button.current")).to_have_text(re.compile("Answer a few questions"))
        expect(page.locator("#stepper button.current")).to_be_disabled()
        expect(page.locator("#stepper button").nth(0)).to_contain_text("\u2713")
        expect(page.locator("#stepper button").nth(2)).to_be_disabled()
        reel_id = page.url.split("reel=")[1]
        assert re.fullmatch(r"[a-z0-9]{12}", reel_id)
        expect(page.locator("#pending-chat")).to_have_attribute("href", "https://chat.example.test/?chat=chat-1")
        # A first run is told the stage's usual time, not that there is nothing to go on.
        expect(page.locator("#pending-estimate")).to_have_text("About 6 min for this step.")
    finally:
        release_research.set()

    # 2. The interview, with Studio's guesses.
    expect(visible_step(page, "interview")).to_be_visible(timeout=STUDIO_WAIT)
    expect(page.locator("#q-count")).to_have_text("Question 1 of 2")
    expect(page.locator("#question-host h1")).to_have_text("What is it for?")
    expect(page.locator("#question-host textarea")).to_have_value("")
    page.locator("#use-guess").click()
    expect(page.locator("#question-host textarea")).to_have_value("Tracking decks.")
    page.locator("#q-next").click()
    expect(page.locator("#q-count")).to_have_text("Question 2 of 2")
    expect(page.locator("blockquote")).to_have_text("make me a deck list")
    page.locator("#answer").fill("my own words")
    page.locator("#q-prev").click()
    expect(page.locator("#question-host textarea")).to_have_value("Tracking decks.")
    page.locator("#q-next").click()
    expect(page.locator("#question-host textarea")).to_have_value("my own words")
    expect(page.locator("#q-next")).to_have_text("Done with questions")
    page.locator("#q-next").click()

    # 3. Tones come back knowing the answers.
    expect(page.locator("#pending-title")).to_have_text("Studio is finding your story")
    expect(visible_step(page, "tone")).to_be_visible(timeout=STUDIO_WAIT)
    expect(page.locator("#story-line")).to_have_text("The story: You said: Tracking decks. / my own words")
    expect(page.locator("#tones .tone")).to_have_count(2)
    expect(page.locator('input[name="tone"]:checked')).to_have_value("calm")
    page.locator('input[name="tone"][value="dry"]').check()
    page.locator("#next").click()

    # 4. The script follows the chosen tone, and a change comes back to the same screen.
    expect(page.locator("#pending-title")).to_have_text("Studio is writing your script")
    expect(visible_step(page, "script")).to_be_visible(timeout=STUDIO_WAIT)
    expect(page.locator("#script-lines li .say")).to_have_text(["A dry opening line.", "Then the app does its thing.", "Made with Studio."])
    expect(page.locator("#direction-text")).to_contain_text("Before and after")
    page.locator("#animatic-play").click()
    expect(page.locator("#animatic-caption")).to_have_text("A dry opening line.")
    page.locator("#script-ask").fill("make it punchier")
    page.locator("#script-ask-send").click()
    expect(page.locator("#pending-title")).to_have_text("Studio is rewriting your script")
    expect(visible_step(page, "script")).to_be_visible(timeout=STUDIO_WAIT)
    expect(page.locator("#script-lines li .say").nth(1)).to_have_text("Changed: make it punchier")
    page.locator("#next").click()

    # 5. Footage.
    expect(page.locator("#pending-title")).to_have_text("Studio is filming Deck List")
    expect(visible_step(page, "footage")).to_be_visible(timeout=STUDIO_WAIT)
    expect(page.locator("#clips video")).to_have_attribute("src", f"/api/reels/{reel_id}/files/footage/clip-1.mp4")
    expect(page.locator("#clips figcaption")).to_have_text("1. The app")
    expect(page.locator("#privacy-list li")).to_have_text("Everything shown is made up.")
    assert page.request.get(f"{server}/api/reels/{reel_id}/files/footage/clip-1.mp4").status == 200
    page.locator("#next").click()

    # 6. Film with the desktop recorder and the browser's synthetic webcam and microphone.
    expect(visible_step(page, "film")).to_be_visible()
    expect(page.locator("#next")).to_have_text("Edit my reel")
    expect(page.locator("#next")).to_be_disabled()
    expect(page.locator("#desk-takes .take-row.waiting")).to_be_visible()
    expect(page.locator("#phone-sharing-unavailable")).to_be_visible()
    with page.expect_popup() as popup:
        page.get_by_role("link", name="Record on this device").click()
    phone_page = popup.value
    expect(phone_page).to_have_url(f"{server}/phone?reel={reel_id}")
    expect(phone_page.locator("#prompter p")).to_have_count(4)
    record_with_camera(phone_page)
    take_name = uploaded_video_name(phone_page)
    phone_page.close()
    expect(page.locator("#desk-takes .take-row.got")).to_have_count(1, timeout=10_000)
    expect(page.locator("#desk-takes .chosen")).to_contain_text("Using this one")
    expect(page.locator("#next")).to_be_enabled()
    page.locator("#next").click()

    # 7. The reel, then a change to it.
    expect(page.locator("#pending-title")).to_have_text("Studio is editing your reel")
    expect(visible_step(page, "edit")).to_be_visible(timeout=STUDIO_WAIT)
    expect(page.locator("#edit-version")).to_have_text("Version 1")
    expect(page.locator("#final-video")).to_have_attribute("src", f"/api/reels/{reel_id}/files/reel.mp4?v=1")
    expect(page.locator("#reel-checks li")).to_have_text("Every word kept")
    expect(page.locator("#reel-notes li")).to_have_text("Watch it with sound on.")
    expect(page.locator("#desk-share textarea")).to_have_value(f"Cut from {take_name}")
    expect(page.locator('#desk-share a[data-role="save"]')).to_have_attribute("download", "deck-list-reel.mp4")
    assert page.request.get(f"{server}/api/reels/{reel_id}/files/reel.mp4?v=1").body() == b"not really a reel"
    page.locator("#edit-ask").fill("quieter music")
    page.locator("#edit-ask-send").click()
    expect(page.locator("#pending-title")).to_have_text("Studio is making your changes")
    expect(visible_step(page, "edit")).to_be_visible(timeout=STUDIO_WAIT)
    expect(page.locator("#edit-version")).to_have_text("Version 2")
    expect(page.locator("#final-video")).to_have_attribute("src", f"/api/reels/{reel_id}/files/reel.mp4?v=2")
    expect(page.locator("#desk-share textarea")).to_have_value(f"Cut from {take_name} with: quieter music")

    assert agent.handled == ["research", "story", "script", "script", "footage", "edit", "edit"]

    # Coming back to the reel later lands on its last screen, and the reel is listed on the first.
    page.goto(f"{server}/?reel={reel_id}")
    expect(visible_step(page, "edit")).to_be_visible()
    expect(page.locator("#edit-version")).to_have_text("Version 2")
    page.goto(f"{server}/")
    page.locator("#start-own").click()
    expect(page.locator("#past-reel-list a")).to_have_attribute("href", f"/?reel={reel_id}")


def test_a_chat_that_refuses_to_start_shows_a_message_and_lets_the_creator_try_again(
    server: str, page: Page, dialogs: list[str], fake_chat: FakeChat, isolated_app: Path
) -> None:
    fake_chat.refuse_create = True
    page.goto(f"{server}/")
    page.locator("#start-own").click()
    page.locator("#app-grid .app-tile").click()
    with page.expect_event("dialog") as notice:
        page.locator("#next").click()
    assert "couldn't start a chat" in notice.value.message
    dialogs.clear()
    expect(visible_step(page, "app")).to_be_visible()
    expect(page.locator("#next")).to_be_enabled()
    assert list(reels.reels_dir(isolated_app).iterdir()) == []


def test_a_reel_id_that_does_not_exist_falls_back_to_the_welcome_screen(server: str, page: Page) -> None:
    page.goto(f"{server}/?reel=abcdefabcdef")
    expect(page.locator("#welcome")).to_be_visible()
    assert page.url.endswith("/")


def test_the_welcome_screen_says_how_long_the_whole_reel_takes(server: str, page: Page) -> None:
    """Somebody deciding whether to start is told the waiting time first, not halfway through the reel."""
    page.goto(f"{server}/")
    expect(page.locator("#welcome-time")).to_contain_text(re.compile(r"About \d+ minutes of Studio work"))
    expect(page.locator("#welcome-time")).to_contain_text("you can leave the window and come back.")


def test_reviewing_previous_screens_preserves_the_saved_cut(
    server: str, page: Page, isolated_app: Path, fake_chat: FakeChat,
) -> None:
    folder = seed_reel(
        isolated_app, stage="edit", script=SCRIPT, footage={"clips": [], "privacy": []},
        reel={"caption": "The original saved cut"},
    )
    (folder / "reel.mp4").write_bytes(b"original cut")
    reels.save_take(isolated_app, REEL, "video/mp4", io.BytesIO(b"take"))
    page.goto(f"{server}/?reel={REEL}")
    expect(visible_step(page, "edit")).to_be_visible()
    page.get_by_role("button", name="Back", exact=True).click()
    expect(visible_step(page, "film")).to_be_visible()
    page.locator("#next").click()
    expect(visible_step(page, "edit")).to_be_visible()

    page.get_by_role("button", name=re.compile("See your script")).click()
    page.get_by_role("button", name="See saved footage").click()
    expect(visible_step(page, "footage")).to_be_visible()
    page.get_by_role("button", name="Watch saved reel").click()
    expect(page.locator("#desk-share textarea")).to_have_value("The original saved cut")
    assert (folder / "reel.mp4").read_bytes() == b"original cut"
    assert fake_chat.messages == []

    # Older versions could leave a previous stage as the latest status even with a cut still on disk.
    reels.write_json(folder, "status.json", {"stage": "footage", "state": "done"})
    page.get_by_role("link", name="Your reels").click()
    saved = page.locator("#welcome-reel-list a")
    expect(saved).to_contain_text("Has video")
    saved.click()
    expect(visible_step(page, "edit")).to_be_visible()
    expect(page.locator("#desk-share textarea")).to_have_value("The original saved cut")

    page.get_by_role("link", name="See an example run").click()
    page.get_by_role("link", name="Back to your reel").click()
    expect(visible_step(page, "edit")).to_be_visible()
    expect(page.locator("#desk-share textarea")).to_have_value("The original saved cut")
    assert fake_chat.messages == []

    (folder / "reel.json").unlink()
    page.reload()
    expect(visible_step(page, "edit")).to_be_visible()
    expect(page.locator("#final-video")).to_have_attribute("src", f"/api/reels/{REEL}/files/reel.mp4?v=1")


def test_example_returns_to_the_same_interview_and_keeps_unsubmitted_answers(
    server: str, page: Page, isolated_app: Path, fake_chat: FakeChat,
) -> None:
    seed_reel(isolated_app, stage="research", interview={"questions": [
        {"q": "What is it for?", "guess": "Tracking decks."},
        {"q": "What surprised you?", "guess": "Finding a card."},
    ]})
    page.goto(f"{server}/?reel={REEL}")
    page.locator("#answer").fill("My first draft")
    page.get_by_role("button", name="Next question").click()
    page.locator("#answer").fill("My second draft")
    page.get_by_role("link", name="See an example run").click()
    expect(page.locator("#example-banner")).to_be_visible()
    page.get_by_role("link", name="Back to your reel").click()
    expect(page).to_have_url(f"{server}/?reel={REEL}")
    expect(page.locator("#q-count")).to_have_text("Question 2 of 2")
    expect(page.locator("#answer")).to_have_value("My second draft")
    page.get_by_role("button", name="Previous question").click()
    expect(page.locator("#answer")).to_have_value("My first draft")
    assert fake_chat.messages == []


def test_temporary_load_failure_keeps_the_reel_link_and_allows_retry(
    server: str, page: Page, isolated_app: Path,
) -> None:
    folder = seed_reel(isolated_app, stage="edit", reel={"caption": "Still here"})
    (folder / "reel.mp4").write_bytes(b"saved cut")
    page.route(f"**/api/reels/{REEL}", lambda route: route.fulfill(status=503, body="Unavailable"), times=1)
    page.goto(f"{server}/?reel={REEL}")
    expect(page.locator("#resume-message")).to_contain_text("Couldn’t open this reel")
    expect(page).to_have_url(f"{server}/?reel={REEL}")
    page.get_by_role("button", name="Try again").click()
    expect(visible_step(page, "edit")).to_be_visible()
    expect(page.locator("#desk-share textarea")).to_have_value("Still here")


def test_a_first_run_is_told_the_stage_s_usual_time_before_any_run_is_measured(
    server: str, page: Page, isolated_app: Path,
) -> None:
    folder = seed_reel(isolated_app, stage="footage", state="working")
    reels.mark_working(folder, "footage")
    page.goto(f"{server}/?reel={REEL}")
    expect(page.locator("#pending-estimate")).to_have_text("About 20 min for this step.")
    expect(page.locator("#pending-timing")).to_be_hidden()

    # Past the usual time, the same estimate is carried as the reassurance rather than dropped.
    timing = reels.read_json(folder, "timing.json") or {}
    timing["active"]["started_at"] = time.time() - 1500
    reels.write_json(folder, "timing.json", timing)
    page.reload()
    expect(page.locator("#pending-estimate")).to_have_text("Still working. Usually takes about 20 min.")


def test_pending_step_shows_a_measured_estimate_and_opens_the_registered_chat(
    server: str, page: Page, isolated_app: Path, fake_chat: FakeChat,
) -> None:
    fake_chat.inventory = [{"name": "chat", "label": "chat-actual"}]
    previous_id = "abcdef654321"
    previous = seed_reel(isolated_app, stage="footage", reel_id=previous_id)
    finished_at = time.time() - 1800
    reels.write_json(previous, "timing.json", {"completed": [{
        "stage": "footage", "kind": "footage", "started_at": finished_at - 600, "finished_at": finished_at,
    }]})
    folder = seed_reel(isolated_app, stage="footage", state="working")
    reels.mark_working(folder, "footage")
    app_address = server.replace("127.0.0.1", "reel-maker-unrelated.agent-test.localhost")
    chat_address = server.replace("127.0.0.1", "chat-actual.agent-test.localhost") + "/?chat=chat-1"
    page.context.route(chat_address, lambda route: route.fulfill(status=200, content_type="text/html", body="Working chat"))
    page.goto(f"{app_address}/?reel={REEL}")
    expect(page.locator("#pending-estimate")).to_have_text("About 10 min for this step.")
    page.get_by_text("Past runs", exact=True).click()
    expect(page.locator("#pending-samples a")).to_have_attribute("href", f"/?reel={previous_id}")
    expect(page.locator("#pending-samples li")).to_contain_text("10 min")
    with page.expect_popup() as popup:
        page.get_by_role("link", name="Watch Studio work in its chat").click()
    expect(popup.value).to_have_url(chat_address)
    expect(popup.value.locator("body")).to_have_text("Working chat")


@pytest.mark.parametrize(
    ("stage", "files", "lands_on"),
    [
        ("research", {"interview": {"questions": [{"q": "Q one", "help": "h", "guess": "g"}]}}, "interview"),
        ("story", {"interview": {"questions": [{"q": "Q one", "help": "h", "guess": "g"}]}, "tones": {"tones": [{"key": "a", "name": "A", "hook": "h"}], "directions": []}}, "tone"),
        ("script", {"tones": {"tones": [], "directions": []}, "script": SCRIPT}, "script"),
        ("footage", {"footage": {"clips": [], "privacy": []}}, "footage"),
        ("edit", {"reel": {"caption": "cap", "checks": []}}, "edit"),
    ],
)
def test_a_reel_opened_again_lands_on_the_screen_its_last_finished_stage_leads_to(
    server: str, page: Page, isolated_app: Path, stage: str, files: dict[str, Any], lands_on: str
) -> None:
    seed_reel(isolated_app, stage=stage, **files)
    page.goto(f"{server}/?reel={REEL}")
    expect(visible_step(page, lands_on)).to_be_visible()


def test_a_reel_with_a_take_already_filmed_opens_on_the_film_screen(server: str, page: Page, isolated_app: Path) -> None:
    folder = seed_reel(isolated_app, stage="footage", script=SCRIPT, footage={"clips": [], "privacy": []})
    reels.save_take(isolated_app, REEL, "video/mp4", io.BytesIO(b"take"))
    page.goto(f"{server}/?reel={REEL}")
    expect(visible_step(page, "film")).to_be_visible()
    expect(page.locator("#desk-takes .take-row.got")).to_have_count(1)
    expect(page.locator("#next")).to_be_enabled()
    assert (folder / "takes" / "take-1.mp4").exists()


# ---- the waiting screen when Studio stalls ----


def test_a_stalled_chat_shows_what_happened_and_try_again_asks_for_the_step_again(
    server: str, page: Page, fake_chat: FakeChat, agent: StandInAgent, isolated_app: Path
) -> None:
    folder = seed_reel(isolated_app, stage="footage", state="working", script=SCRIPT)
    status = reels.read_json(folder, "status.json")
    fake_chat.created.append({})
    stuck = "Studio's chat stopped before finishing this step. It has been asked to carry on 3 times. Try again, or open its chat to see what happened."
    reels.write_json(folder, "health.json", {
        "stage": "footage", "requested_at": status["requested_at"], "repairs": 3, "condition": "gave_up", "message": stuck,
        "last_activity_at": time.time() - 600,
        "history": [{"at": time.time() - 300, "text": "Studio's chat stopped before finishing this step. The app asked it to carry on (1 of 3)."}],
    })
    page.goto(f"{server}/?reel={REEL}")
    expect(page.locator("#pending-title")).to_have_text("Studio is filming Deck List")
    expect(page.locator("#pending-health")).to_be_visible()
    expect(page.locator("#pending-health-text")).to_have_text(stuck)
    expect(page.locator("#pending-health")).to_have_class(re.compile("stuck"))
    expect(page.locator("#pending-retry")).to_be_visible()
    expect(page.locator("#pending-live")).to_contain_text("Working on this for")
    expect(page.locator("#pending-live")).to_contain_text("last did something 10 min ago")
    expect(page.locator("#pending-history li")).to_have_count(1)
    expect(page.locator("#pending-history li")).to_contain_text("asked it to carry on (1 of 3)")
    expect(page.locator("#pending-list li")).to_have_count(5)
    assert fake_chat.messages == []

    page.locator("#pending-retry").click()
    expect(visible_step(page, "footage")).to_be_visible(timeout=STUDIO_WAIT)
    assert wait_until(lambda: [text for _, text in fake_chat.messages if "REEL STAGE: footage" in text])
    assert agent.handled == ["footage"]
    assert reels.read_json(folder, "health.json")["repairs"] == 0


def test_the_waiting_screen_tells_a_repair_in_progress_without_offering_try_again(server: str, page: Page, isolated_app: Path) -> None:
    folder = seed_reel(isolated_app, stage="edit", state="working", script=SCRIPT)
    status = reels.read_json(folder, "status.json")
    message = "Studio's chat went quiet for 31 minutes. The app restarted it and asked it to carry on (1 of 3)."
    reels.write_json(folder, "health.json", {"stage": "edit", "requested_at": status["requested_at"], "repairs": 1, "condition": "repairing", "message": message, "history": []})
    page.goto(f"{server}/?reel={REEL}")
    expect(page.locator("#pending-title")).to_have_text("Studio is editing your reel")
    expect(page.locator("#pending-health-text")).to_have_text(message)
    expect(page.locator("#pending-health")).not_to_have_class(re.compile("stuck"))
    expect(page.locator("#pending-retry")).to_be_hidden()


def test_a_message_about_an_earlier_request_is_not_shown_for_a_new_one(server: str, page: Page, isolated_app: Path) -> None:
    folder = seed_reel(isolated_app, stage="edit", state="working", script=SCRIPT)
    reels.write_json(folder, "health.json", {"stage": "edit", "requested_at": 1.0, "repairs": 3, "condition": "gave_up", "message": "old trouble", "history": []})
    page.goto(f"{server}/?reel={REEL}")
    expect(page.locator("#pending-title")).to_have_text("Studio is editing your reel")
    expect(page.locator("#pending-live")).to_contain_text("Working on this for")
    expect(page.locator("#pending-health")).to_be_hidden()
    expect(page.locator("#pending-retry")).to_be_hidden()


def test_a_stage_the_agent_reports_as_failed_keeps_the_waiting_screen_and_the_reason(server: str, page: Page, isolated_app: Path) -> None:
    folder = seed_reel(isolated_app, stage="footage", state="failed", script=SCRIPT)
    status = {**reels.read_json(folder, "status.json"), "error": "ran out of memory"}
    reels.write_json(folder, "status.json", status)
    reels.write_json(folder, "health.json", {"stage": "footage", "requested_at": status["requested_at"], "repairs": 1, "condition": "repairing",
                                             "message": "Studio's chat couldn't finish: ran out of memory. The app asked it to carry on (1 of 3).", "history": []})
    page.goto(f"{server}/?reel={REEL}")
    expect(page.locator("#pending-title")).to_have_text("Studio is filming Deck List")
    expect(page.locator("#pending-health-text")).to_contain_text("ran out of memory")


def test_the_waiting_screen_moves_on_by_itself_when_the_stage_finishes(server: str, page: Page, isolated_app: Path) -> None:
    folder = seed_reel(isolated_app, stage="script", state="working", tones={"tones": [], "directions": []})
    page.goto(f"{server}/?reel={REEL}")
    expect(page.locator("#pending-title")).to_have_text("Studio is writing your script")
    expect(page.locator("#skip-wait")).to_be_hidden()
    write_reel(folder, script=SCRIPT)
    reels.write_json(folder, "status.json", {"stage": "script", "state": "done"})
    expect(visible_step(page, "script")).to_be_visible(timeout=STUDIO_WAIT)
    expect(page.locator("#script-lines li")).to_have_count(2)


# ---- the phone page ----


def record_with_camera(page: Page) -> None:
    page.get_by_role("button", name="Turn on camera").click()
    preview = page.locator("#camera-preview")
    expect(preview).to_be_in_viewport()
    expect(page.locator("#prompter p").first).to_be_in_viewport()
    page.get_by_role("button", name="Record take").click()
    expect(page.locator("#record-status")).to_have_text("Recording")
    assert preview.evaluate("v => v.srcObject.getAudioTracks().length") == 1
    page.wait_for_function(
        """() => {
            const preview = document.querySelector('#camera-preview');
            window.recordedFrom ??= preview.currentTime;
            return preview.currentTime - window.recordedFrom > 0.4;
        }"""
    )
    expect(page.locator("#prompter p").first).to_be_in_viewport()
    page.get_by_role("button", name="Stop recording").click()
    expect(preview).to_be_hidden()
    assert preview.evaluate("v => v.srcObject") is None


def uploaded_video_name(page: Page) -> str:
    video = page.locator(".phone-take.chosen video")
    expect(video).to_have_count(1)
    src = video.get_attribute("src")
    assert src is not None
    video.evaluate("v => v.play()")
    page.wait_for_function("() => document.querySelector('.phone-take.chosen video').currentTime > 0.1")
    return src.rsplit("/", 1)[-1]


def test_phone_link_uses_shared_address_and_keeps_reel_id(
    server: str, page: Page, isolated_app: Path, fake_chat: FakeChat,
) -> None:
    fake_chat.inventory = [{"name": "reel-maker", "share_url": "https://reel-maker.example.test/"}]
    seed_reel(isolated_app, script=SCRIPT)
    reels.save_take(isolated_app, REEL, "video/mp4", io.BytesIO(b"take"))
    page.goto(f"{server}/?reel={REEL}")
    expect(visible_step(page, "film")).to_be_visible()
    expect(page.locator("#phone-url")).to_have_attribute("href", f"https://reel-maker.example.test/phone?reel={REEL}")
    expect(page.locator("#qr")).to_have_attribute(
        "src", f"/qr.svg?data=https%3A%2F%2Freel-maker.example.test%2Fphone%3Freel%3D{REEL}",
    )


def frame_in_workspace(server: str, page: Page, monkeypatch: pytest.MonkeyPatch) -> FrameLocator:
    modules = Path(__file__).resolve().parents[4] / runner.SHELL_STATIC_MODULES_DIR
    monkeypatch.setattr(runner, "SHELL_STATIC_MODULES_DIR", modules)
    page.goto(server.replace("127.0.0.1", "localhost") + "/health")
    page.evaluate("""(url) => {
        window.addEventListener('message', (event) => {
            if (event.data?.type === 'shell:location') window.gotLocation = true;
            if (event.data?.type === 'shell:open-link') window.openedLink = event.data.url;
        });
        const app = document.createElement('iframe');
        app.width = '1000';
        app.height = '760';
        app.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox');
        app.src = url;
        app.addEventListener('load', () => app.contentWindow.postMessage({
            type: 'shell:handshake', app: 'reel-maker', windowId: 'w1', desktopId: 'd1',
            clientId: 'c1', path: location.pathname,
        }, '*'));
        document.body.append(app);
    }""", f"{server}/?reel={REEL}")
    page.wait_for_function("() => window.gotLocation === true")
    return page.frame_locator("iframe")


def test_recorder_opens_outside_the_workspace_frame(
    server: str, page: Page, isolated_app: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    seed_reel(isolated_app, script=SCRIPT)
    reels.save_take(isolated_app, REEL, "video/mp4", io.BytesIO(b"take"))
    frame = frame_in_workspace(server, page, monkeypatch)
    with page.expect_popup() as popup:
        frame.get_by_role("link", name="Record on this device").click()
    recorder_page = popup.value
    expect(recorder_page).to_have_url(f"{server}/phone?reel={REEL}")
    assert recorder_page.evaluate("window.top === window.self && window.opener === null")
    expect(recorder_page.get_by_role("button", name="Turn on camera")).to_be_enabled()
    recorder_page.close()


def test_finished_video_plays_and_opens_its_exact_file_in_studio(
    server: str, page: Page, isolated_app: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    folder = seed_reel(isolated_app, stage="edit", reel={"caption": "Made with Imbue Studio"})
    target = folder / "reel.mp4"
    shutil.copyfile(reels.STUDIO_END_CARD, target)
    frame = frame_in_workspace(server, page, monkeypatch)
    video = frame.locator("#final-video")
    assert video.evaluate("""async (video) => {
        video.muted = true;
        await video.play();
        return [video.videoWidth, video.videoHeight, video.duration];
    }""") == [1080, 1920, 2]
    expect(frame.get_by_role("link", name="Save the video")).to_be_hidden()
    link = frame.get_by_role("link", name="Open in Files")
    expect(link).to_have_attribute("href", target.as_uri())
    link.click()
    page.wait_for_function("(url) => window.openedLink === url", arg=target.as_uri())


def test_phone_records_with_script_visible_and_can_retry_the_same_video(
    server: str, phone: Page, isolated_app: Path,
) -> None:
    folder = seed_reel(isolated_app, script=SCRIPT)
    phone.route("**/takes", lambda route: route.abort(), times=1)
    phone.goto(f"{server}/phone?reel={REEL}")
    expect(phone.locator("#prompter p").first).to_contain_text("First line to read.")
    record_with_camera(phone)
    expect(phone.locator("#upload-text")).to_have_text("Couldn't send that take.")
    assert reels.list_takes(folder) == []
    phone.get_by_role("button", name="Retry upload").click()
    take = uploaded_video_name(phone)
    assert reels.read_json(folder, "choice.json") == {"take": take}
    assert (folder / "takes" / take).stat().st_size > 1000
    phone.get_by_role("button", name="Turn on camera").click()
    expect(phone.locator("#camera-preview")).to_be_in_viewport()
    expect(phone.locator("#prompter p").first).to_be_in_viewport()
    phone.get_by_role("button", name="Turn off camera").click()
    expect(phone.locator("#camera-preview")).to_be_hidden()


def test_camera_denial_keeps_script_and_file_upload_available(server: str, phone: Page, isolated_app: Path) -> None:
    seed_reel(isolated_app, script=SCRIPT)
    phone.add_init_script(
        """navigator.mediaDevices.getUserMedia = () =>
            Promise.reject(new DOMException('Denied', 'NotAllowedError'));"""
    )
    phone.goto(f"{server}/phone?reel={REEL}")
    phone.get_by_role("button", name="Turn on camera").click()
    expect(phone.locator("#record-status")).to_contain_text("Allow camera and microphone access")
    expect(phone.locator("#prompter p").first).to_be_in_viewport()
    with phone.expect_file_chooser() as picker:
        phone.get_by_role("button", name="Upload a video").click()
    picker.value.set_files(TAKE)
    expect(phone.locator(".phone-take.chosen")).to_be_visible()


def test_the_phone_page_without_a_reel_says_where_to_start(server: str, phone: Page) -> None:
    phone.goto(f"{server}/phone")
    expect(phone.locator("#phone-message")).to_contain_text("Film your take")
    expect(phone.locator("#record-label")).to_be_hidden()
    phone.goto(f"{server}/phone?reel=abcdefabcdef")
    expect(phone.locator("#phone-message")).to_contain_text("couldn't be found")


def test_the_phone_page_waits_for_a_script_and_then_shows_it_in_order(server: str, phone: Page, isolated_app: Path) -> None:
    seed_reel(isolated_app, stage="script", state="working")
    phone.goto(f"{server}/phone?reel={REEL}")
    expect(phone.locator("#phone-title")).to_have_text("Deck List reel")
    expect(phone.locator("#phone-message")).to_contain_text("hasn't written your script yet")
    expect(phone.locator("#phone-takes")).to_be_hidden()
    expect(phone.locator("#phone-ready")).to_be_hidden()
    expect(phone.locator("#record-text")).to_have_text("Turn on camera")
    seed_reel(isolated_app, stage="script", script=SCRIPT)
    phone.goto(f"{server}/phone?reel={REEL}")
    expect(phone.locator("#prompter p")).to_have_text(["1First line to read.", "2Second line to read."])
    expect(phone.locator("#phone-message")).to_be_hidden()


UPLOAD_SPY = """
(() => {
  window.__progress = [];
  window.__texts = [];
  const send = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.send = function (body) {
    this.upload.addEventListener("progress", (e) => window.__progress.push(Math.round((e.loaded / e.total) * 100)));
    // Hold the upload for a moment so the screen while sending can be seen.
    setTimeout(() => send.call(this, body), 600);
  };
})();
"""


def test_a_take_is_sent_with_progress_and_listed_as_the_one_in_use(server: str, phone: Page, isolated_app: Path) -> None:
    seed_reel(isolated_app, stage="script", script=SCRIPT)
    phone.add_init_script(UPLOAD_SPY)
    phone.goto(f"{server}/phone?reel={REEL}")
    expect(phone.locator("#prompter p")).to_have_count(2)
    video: FilePayload = {"name": "clip.mov", "mimeType": "video/quicktime", "buffer": b"\x00" * (6 * 1024 * 1024)}
    phone.locator("#record-input").set_input_files(video)
    expect(phone.locator("#upload-progress")).to_be_visible()
    expect(phone.locator("#upload-text")).to_have_text("Sending your take to Studio...")
    expect(phone.locator("#phone-takes .phone-take")).to_have_count(1, timeout=15_000)
    expect(phone.locator("#upload-progress")).to_be_hidden()
    assert phone.evaluate("window.__progress.at(-1)") == 100
    expect(phone.locator(".phone-take .badge")).to_have_text("Using this one")
    expect(phone.locator(".phone-take .sent")).to_have_text("Sent to Studio")
    expect(phone.locator("#record-text")).to_have_text("Turn on camera")
    expect(phone.locator(".phone-take video")).to_have_attribute("src", f"/api/reels/{REEL}/files/takes/take-1.mov")
    stored = reels.reels_dir(isolated_app) / REEL / "takes" / "take-1.mov"
    assert stored.stat().st_size == 6 * 1024 * 1024
    assert reels.read_json(reels.reels_dir(isolated_app) / REEL, "choice.json") == {"take": "take-1.mov"}


def test_a_take_that_cannot_be_sent_says_so_and_nothing_is_kept(server: str, phone: Page, isolated_app: Path) -> None:
    seed_reel(isolated_app, stage="script", script=SCRIPT)
    phone.goto(f"{server}/phone?reel={REEL}")
    phone.locator("#record-input").set_input_files(EMPTY_TAKE)
    expect(phone.locator("#upload-text")).to_have_text("Couldn't send that take.")
    expect(phone.locator("#phone-takes")).to_be_hidden()
    assert reels.list_takes(reels.reels_dir(isolated_app) / REEL) == []
    phone.route("**/takes", lambda route: route.abort())
    phone.locator("#record-input").set_input_files(TAKE)
    expect(phone.locator("#upload-text")).to_have_text("Couldn't send that take.")
    assert reels.list_takes(reels.reels_dir(isolated_app) / REEL) == []


def test_any_take_can_be_chosen_again_from_the_phone(server: str, phone: Page, isolated_app: Path) -> None:
    folder = seed_reel(isolated_app, stage="script", script=SCRIPT)
    reels.save_take(isolated_app, REEL, "video/mp4", io.BytesIO(b"one"))
    reels.save_take(isolated_app, REEL, "video/mp4", io.BytesIO(b"two"))
    phone.goto(f"{server}/phone?reel={REEL}")
    cards = phone.locator(".phone-take")
    expect(cards).to_have_count(2)
    expect(cards.first.locator("b")).to_have_text("Take 2")
    expect(cards.first.locator(".badge")).to_have_text("Using this one")
    expect(cards.nth(1).locator("b")).to_have_text("Take 1")
    cards.nth(1).get_by_role("button", name="Use this take").click()
    expect(phone.locator(".phone-take.chosen b")).to_have_text("Take 1")
    expect(phone.locator(".phone-take .badge")).to_have_count(1)
    assert reels.read_json(folder, "choice.json") == {"take": "take-1.mp4"}


def test_takes_being_watched_are_not_reset_while_the_page_checks_for_news(server: str, phone: Page, isolated_app: Path) -> None:
    seed_reel(isolated_app, stage="script", script=SCRIPT)
    reels.save_take(isolated_app, REEL, "video/mp4", io.BytesIO(b"one"))
    phone.goto(f"{server}/phone?reel={REEL}")
    expect(phone.locator(".phone-take video")).to_have_count(1)
    phone.evaluate("document.querySelector('.phone-take video').dataset.mark = 'kept'")
    # The page checks every 5 seconds; wait out a check.
    phone.wait_for_timeout(5600)
    assert phone.evaluate("document.querySelector('.phone-take video')?.dataset.mark") == "kept"


def test_the_finished_reel_appears_on_the_phone_only_once_the_edit_is_done(server: str, phone: Page, isolated_app: Path) -> None:
    folder = seed_reel(isolated_app, stage="edit", state="working", script=SCRIPT)
    (folder / "reel.mp4").write_bytes(b"half written")
    write_reel(folder, reel={"caption": "Final caption", "checks": []})
    phone.goto(f"{server}/phone?reel={REEL}")
    expect(phone.locator("#prompter p")).to_have_count(2)
    expect(phone.locator("#phone-ready")).to_be_hidden()
    reels.write_json(folder, "status.json", {"stage": "edit", "state": "done"})
    expect(phone.locator("#phone-ready")).to_be_visible(timeout=10_000)
    expect(phone.locator("#ready-video")).to_have_attribute("src", f"/api/reels/{REEL}/files/reel.mp4?v=1")
    expect(phone.locator("#phone-share textarea")).to_have_value("Final caption")
    expect(phone.locator('#phone-share a[data-role="save"]')).to_have_attribute("download", "deck-list-reel.mp4")
    expect(phone.locator('#phone-share a[data-role="save"]')).to_have_attribute("href", f"/api/reels/{REEL}/files/reel.mp4?v=1")
    expect(phone.locator("#phone-share .platform")).to_have_count(5)


def test_a_reel_that_is_already_finished_shows_straight_away_and_a_new_cut_replaces_it(server: str, phone: Page, isolated_app: Path) -> None:
    folder = seed_reel(isolated_app, stage="edit", script=SCRIPT)
    (folder / "reel.mp4").write_bytes(b"cut one")
    write_reel(folder, reel={"caption": "One", "checks": []})
    phone.goto(f"{server}/phone?reel={REEL}")
    expect(phone.locator("#ready-video")).to_have_attribute("src", f"/api/reels/{REEL}/files/reel.mp4?v=1")
    state = reels.read_json(folder, "state.json")
    reels.write_json(folder, "state.json", {**state, "cuts": 2})
    write_reel(folder, reel={"caption": "Two", "checks": []})
    expect(phone.locator("#ready-video")).to_have_attribute("src", f"/api/reels/{REEL}/files/reel.mp4?v=2", timeout=10_000)


def test_share_sheet_gets_the_mp4_and_current_caption_only_after_a_fresh_click(
    server: str, phone: Page, isolated_app: Path,
) -> None:
    folder = seed_reel(isolated_app, stage="edit", reel={"caption": "Original caption"})
    sample = b"video for the share sheet"
    (folder / "reel.mp4").write_bytes(sample)
    phone.add_init_script("""(() => {
        window.handoffs = [];
        Object.defineProperty(navigator, 'canShare', {value: ({files}) => files[0]?.type === 'video/mp4'});
        Object.defineProperty(navigator, 'share', {value: async ({files, text}) => {
            const active = navigator.userActivation.isActive;
            const file = files[0];
            window.handoffs.push({active, text, name: file.name, type: file.type, bytes: await file.text()});
        }});
    })();""")
    fetches = 0

    def fail_first_fetch(route: Any) -> None:
        nonlocal fetches
        if route.request.resource_type == "fetch":
            fetches += 1
            if fetches == 1:
                # An expired sign-in can return HTML rather than the video.
                route.fulfill(status=200, content_type="text/html", body="Sign in")
                return
        route.continue_()

    phone.route("**/files/reel.mp4?*", fail_first_fetch)
    phone.goto(f"{server}/phone?reel={REEL}")
    prepare = phone.get_by_role("button", name="Prepare to share")
    prepare.click()
    expect(phone.get_by_role("status").filter(has_text="Couldn’t get the video")).to_be_visible()
    expect(prepare).to_be_enabled()
    prepare.click()
    share = phone.get_by_role("button", name="Share video", exact=True)
    expect(share).to_be_enabled()
    assert phone.evaluate("window.handoffs") == []

    phone.get_by_role("textbox", name="Caption").fill("My edited caption")
    share.click()
    expect(phone.get_by_role("status").filter(has_text="Video handed to your device")).to_be_visible()
    assert phone.evaluate("window.handoffs") == [{
        "active": True, "text": "My edited caption", "name": "deck-list-reel.mp4",
        "type": "video/mp4", "bytes": sample.decode(),
    }]


def test_a_platform_link_opens_the_site_without_sending_the_video_or_caption(
    server: str, page: Page, isolated_app: Path,
) -> None:
    folder = seed_reel(isolated_app, stage="edit", reel={"caption": "Keep this caption in Reel Maker"})
    (folder / "reel.mp4").write_bytes(b"manual upload")
    target = "https://www.linkedin.com/feed/"
    page.context.route(target, lambda route: route.fulfill(status=200, content_type="text/html", body="LinkedIn"))
    page.goto(f"{server}/?reel={REEL}")

    expect(page.get_by_text("Upload manually", exact=True)).to_be_visible()
    with page.expect_popup() as popup:
        page.get_by_role("link", name="Open LinkedIn").click()
    expect(popup.value).to_have_url(target)
    expect(page.get_by_role("textbox", name="Caption")).to_have_value("Keep this caption in Reel Maker")
    expect(page.get_by_role("link", name="Save the video")).to_be_visible()


def test_framed_reel_can_open_for_sharing_in_a_regular_tab(
    server: str, page: Page, isolated_app: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    folder = seed_reel(isolated_app, stage="edit", reel={"caption": "Ready to share"})
    (folder / "reel.mp4").write_bytes(b"manual upload")
    page.add_init_script("Object.defineProperty(navigator, 'canShare', {value: () => false});")
    frame = frame_in_workspace(server, page, monkeypatch)
    with page.expect_popup() as popup:
        frame.get_by_role("link", name="Share in browser").click()
    expect(popup.value).to_have_url(f"{server}/phone?reel={REEL}")
    expect(popup.value.locator("#phone-share").get_by_role("textbox", name="Caption")).to_have_value("Ready to share")
    expect(popup.value.get_by_role("link", name="Share in browser")).to_be_hidden()


def test_a_caption_with_markup_in_it_is_shown_as_text_not_run(server: str, page: Page, isolated_app: Path) -> None:
    caption = '</textarea><img src=x onerror="window.pwned=1"> & more'
    folder = seed_reel(isolated_app, stage="edit", script=SCRIPT)
    (folder / "reel.mp4").write_bytes(b"cut")
    write_reel(folder, reel={"caption": caption, "checks": ["<b>bold</b> check"], "notes": ["a <i>note</i>"]})
    page.goto(f"{server}/?reel={REEL}")
    expect(visible_step(page, "edit")).to_be_visible()
    expect(page.locator("#desk-share textarea")).to_have_value(caption)
    expect(page.locator("#reel-checks li")).to_have_text("<b>bold</b> check")
    expect(page.locator("#reel-notes li")).to_have_text("a <i>note</i>")
    assert page.evaluate("window.pwned") is None
