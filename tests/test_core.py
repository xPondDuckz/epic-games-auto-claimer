import asyncio
import ctypes
import io
import logging
import os
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta, timezone
from unittest import mock

import epic_api
import epic_claimer
import notifier
import browser_cdp
import tray_app


class TestEpicApi(unittest.TestCase):
    def test_month_and_year_rollover_date_format(self):
        ict = timezone(timedelta(hours=7))
        oct_end = epic_api.format_local_date("2026-10-31T18:00:00.000Z", lang="th", tz=ict)
        self.assertEqual(oct_end, "1 พ.ย. 2026 เวลา 01:00 น.")

        year_end = epic_api.format_local_date("2026-12-31T18:30:00.000Z", lang="th", tz=ict)
        self.assertEqual(year_end, "1 ม.ค. 2027 เวลา 01:30 น.")

        en_fmt = epic_api.format_local_date("2026-10-31T18:00:00.000Z", lang="en", tz=ict)
        self.assertEqual(en_fmt, "1 Nov 2026, 01:00")

    def test_parse_free_games_slug_bundle_and_window(self):
        now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
        elements = [
            {
                "id": "game-home-slug",
                "title": "Home Slug Game",
                "productSlug": "cool-game/home",
                "offerType": "BASE_GAME",
                "price": {"totalPrice": {"discountPrice": 0, "originalPrice": 59900, "fmtPrice": {"originalPrice": "฿599.00"}}},
                "promotions": {
                    "promotionalOffers": [{
                        "promotionalOffers": [{
                            "startDate": "2026-12-10T16:00:00.000Z",
                            "endDate": "2026-12-17T16:00:00.000Z",
                            "discountSetting": {"discountPercentage": 0},
                        }]
                    }]
                },
            },
            {
                "id": "bundle-game",
                "title": "Mega Bundle",
                "productSlug": "mega-bundle",
                "offerType": "BUNDLE",
                "categories": [{"path": "bundles"}],
                "price": {"totalPrice": {"discountPrice": 0, "originalPrice": 99900, "currencyCode": "THB", "fmtPrice": {"originalPrice": "0"}}},
                "promotions": {
                    "promotionalOffers": [{
                        "promotionalOffers": [{
                            "startDate": "2026-12-10T16:00:00.000Z",
                            "endDate": "2026-12-17T16:00:00.000Z",
                            "discountSetting": {"discountPercentage": 0},
                        }]
                    }]
                },
            },
            {
                "id": "expired-game",
                "title": "Expired Freebie",
                "productSlug": "expired-game",
                "price": {"totalPrice": {"discountPrice": 0, "originalPrice": 10000}},
                "promotions": {
                    "promotionalOffers": [{
                        "promotionalOffers": [{
                            "startDate": "2026-12-01T16:00:00.000Z",
                            "endDate": "2026-12-08T16:00:00.000Z",
                            "discountSetting": {"discountPercentage": 0},
                        }]
                    }]
                },
            },
            {
                "id": "upcoming-game",
                "title": "Next Week Game",
                "promotions": {
                    "upcomingPromotionalOffers": [{
                        "promotionalOffers": [{
                            "startDate": "2026-12-17T16:00:00.000Z",
                            "endDate": "2026-12-24T16:00:00.000Z",
                            "discountSetting": {"discountPercentage": 0},
                        }]
                    }]
                },
            },
        ]

        active, upcoming = epic_api.parse_free_games(elements, lang="th", now_utc=now)
        self.assertEqual(len(active), 2)
        self.assertEqual(active[0]["slug"], "cool-game")
        self.assertEqual(active[0]["url"], "https://store.epicgames.com/th/p/cool-game")
        self.assertEqual(active[0]["formatted_price"], "฿599.00")

        self.assertTrue(active[1]["is_bundle"])
        self.assertEqual(active[1]["url"], "https://store.epicgames.com/th/bundles/mega-bundle")
        self.assertEqual(active[1]["formatted_price"], "999.00 THB")

        self.assertEqual(len(upcoming), 1)
        self.assertEqual(upcoming[0]["title"], "Next Week Game")


class TestNotifier(unittest.TestCase):
    def test_validate_and_mask_webhook(self):
        valid = "https://discord.com/api/webhooks/123456789012345678/abcDEF_123456-xyz"
        self.assertTrue(notifier.validate_webhook_url(valid))
        self.assertFalse(notifier.validate_webhook_url(""))
        self.assertFalse(notifier.validate_webhook_url("https://example.com/hook"))

        masked = notifier.mask_webhook_url(valid)
        self.assertIn("****-xyz", masked)
        self.assertNotIn("abcDEF_123456", masked)

    def test_throttled_alert_cooldown(self):
        now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
        self.assertTrue(notifier.should_send_throttled_alert(None, 24, now_utc=now))
        self.assertFalse(
            notifier.should_send_throttled_alert("2026-12-14T07:00:00+00:00", 24, now_utc=now)
        )
        self.assertTrue(
            notifier.should_send_throttled_alert("2026-12-13T11:00:00+00:00", 24, now_utc=now)
        )

    def test_disabled_webhook_noops_cleanly(self):
        ok, detail = notifier.send_claim_success({"title": "Test", "original_price": 0}, "")
        self.assertFalse(ok)
        self.assertEqual(detail, "skipped")

    def test_build_toast_ps_script_xml_escaping(self):
        script = notifier.build_toast_ps_script(
            'Claimed: <A & B> "Special"',
            "It's free & <ready> \"now\"!",
        )
        self.assertIn("Windows.UI.Notifications.ToastNotificationManager", script)
        self.assertIn(notifier.TOAST_APP_ID, script)
        self.assertIn("&lt;A &amp; B&gt; &quot;Special&quot;", script)
        self.assertIn("It&apos;s free &amp; &lt;ready&gt; &quot;now&quot;!", script)

        # Extract embedded XML between @' and '@ and verify it parses cleanly
        xml_body = script.split("@'\n", 1)[1].split("\n'@", 1)[0]
        root = ET.fromstring(xml_body)
        texts = [el.text for el in root.findall(".//text")]
        self.assertEqual(
            texts,
            ['Claimed: <A & B> "Special"', "It's free & <ready> \"now\"!"],
        )

        # Verify clickable redirect URL + action button XML
        url_script = notifier.build_toast_ps_script(
            "Free on Epic",
            "Click to claim",
            url="https://store.epicgames.com/p/test-game?a=1&b=2",
            action_label="Open Claim Page",
        )
        self.assertIn('activationType="protocol"', url_script)
        self.assertIn('launch="https://store.epicgames.com/p/test-game?a=1&amp;b=2"', url_script)
        self.assertIn('content="Open Claim Page"', url_script)
        url_xml = url_script.split("@'\n", 1)[1].split("\n'@", 1)[0]
        ET.fromstring(url_xml)

    def test_send_windows_toast_never_raises_on_error(self):
        with mock.patch("notifier.subprocess.run", side_effect=OSError("boom")):
            self.assertFalse(notifier.send_windows_toast("Title", "Body"))

    def test_is_windows_toast_enabled(self):
        fake_key = mock.MagicMock()
        fake_key.__enter__.return_value = fake_key
        fake_winreg = mock.MagicMock()
        fake_winreg.HKEY_CURRENT_USER = 0x80000001
        fake_winreg.OpenKey.return_value = fake_key

        with mock.patch.object(notifier, "winreg", fake_winreg), mock.patch("notifier.os.name", "nt"):
            fake_winreg.QueryValueEx.return_value = (0, 4)
            self.assertFalse(notifier.is_windows_toast_enabled())

            fake_winreg.QueryValueEx.return_value = (1, 4)
            self.assertTrue(notifier.is_windows_toast_enabled())

            fake_winreg.QueryValueEx.side_effect = FileNotFoundError("missing")
            self.assertTrue(notifier.is_windows_toast_enabled())

    def test_send_windows_toast_test(self):
        with mock.patch.object(notifier, "send_windows_toast", return_value=True) as mock_send:
            self.assertTrue(notifier.send_windows_toast_test(lang="en"))
            title_en, body_en = mock_send.call_args[0]
            self.assertIn("Test", title_en)
            self.assertIn("working", body_en)

            self.assertTrue(notifier.send_windows_toast_test(lang="th"))
            title_th, body_th = mock_send.call_args[0]
            self.assertIn("ทดสอบ", title_th)
            self.assertIn("ปกติ", body_th)


class TestClaimerUtilities(unittest.TestCase):
    def test_atomic_cache_and_screenshot_pruning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = os.path.join(tmpdir, "epic_history.json")
            epic_claimer.save_cache({"g1": {"claimed": True}}, cache_path=cache_path)
            loaded = epic_claimer.load_cache(cache_path=cache_path)
            self.assertTrue(loaded["g1"]["claimed"])
            self.assertFalse(os.path.exists(f"{cache_path}.tmp"))

            ss_dir = os.path.join(tmpdir, "screenshots")
            os.makedirs(ss_dir)
            for idx in range(5):
                p = os.path.join(ss_dir, f"img_{idx}.png")
                with open(p, "wb") as fh:
                    fh.write(b"png")
                os.utime(p, (time.time() + idx, time.time() + idx))

            removed = epic_claimer.prune_screenshots(ss_dir, max_keep=3)
            self.assertEqual(removed, 2)
            remaining = sorted(os.listdir(ss_dir))
            self.assertEqual(remaining, ["img_2.png", "img_3.png", "img_4.png"])

    def test_task_scheduler_xml_modes(self):
        self.assertEqual(epic_claimer.DEFAULT_SCHEDULE["mode"], "logon_only")
        self.assertTrue(epic_claimer.DEFAULT_SCHEDULE["on_logon"])

        # Default schedule (logon_only, on_logon=True) launches --tray with no 10m kill limit
        logon_xml = epic_claimer._build_task_xml(notify_only=False)
        self.assertIn("--tray", logon_xml)
        self.assertIn("<LogonTrigger>", logon_xml)
        self.assertIn("<ExecutionTimeLimit>PT0S</ExecutionTimeLimit>", logon_xml)
        self.assertNotIn("<CalendarTrigger>", logon_xml)
        ET.fromstring(logon_xml)

        # Daily-only (on_logon=False) keeps --claim / --notify-only with PT10M limit
        claim_xml = epic_claimer._build_task_xml(
            notify_only=False,
            schedule={"mode": "daily", "on_logon": False, "time": "10:00"},
        )
        self.assertIn("--claim", claim_xml)
        self.assertNotIn("--tray", claim_xml)
        self.assertIn("<ExecutionTimeLimit>PT10M</ExecutionTimeLimit>", claim_xml)
        self.assertNotIn("<LogonTrigger>", claim_xml)
        ET.fromstring(claim_xml)

        notify_xml = epic_claimer._build_task_xml(
            notify_only=True,
            schedule={"mode": "daily", "on_logon": False, "time": "10:00"},
        )
        self.assertIn("--notify-only", notify_xml)
        self.assertNotIn("--tray", notify_xml)
        self.assertIn("<CalendarTrigger>", notify_xml)
        ET.fromstring(notify_xml)

    def test_parse_time_hhmm(self):
        self.assertEqual(epic_claimer.parse_time_hhmm("00:00"), "00:00")
        self.assertEqual(epic_claimer.parse_time_hhmm("9:05"), "09:05")
        self.assertEqual(epic_claimer.parse_time_hhmm(" 10:00 "), "10:00")
        self.assertEqual(epic_claimer.parse_time_hhmm("23:59"), "23:59")
        for bad in ("", "24:00", "12:60", "-1:00", "9:5", "100:00", "abc", "10:00:00", None, 1000):
            self.assertIsNone(epic_claimer.parse_time_hhmm(bad))

    def test_task_scheduler_xml_custom_schedules(self):
        # 1) Daily + logon at custom time
        daily_logon = epic_claimer._build_task_xml(
            schedule={"mode": "daily", "on_logon": True, "time": "21:30"}
        )
        ET.fromstring(daily_logon)
        self.assertIn("<LogonTrigger>", daily_logon)
        self.assertIn("<CalendarTrigger>", daily_logon)
        self.assertIn("2026-01-01T21:30:00", daily_logon)
        self.assertNotIn("<Repetition>", daily_logon)

        # 2) Interval + logon
        interval_logon = epic_claimer._build_task_xml(
            schedule={"mode": "interval", "on_logon": True, "interval_hours": 12}
        )
        ET.fromstring(interval_logon)
        self.assertIn("<LogonTrigger>", interval_logon)
        self.assertIn("<CalendarTrigger>", interval_logon)
        self.assertIn("<Interval>PT12H</Interval>", interval_logon)
        self.assertIn("<Duration>P1D</Duration>", interval_logon)
        self.assertIn("2026-01-01T00:00:00", interval_logon)

        # 3) Logon only
        logon_only = epic_claimer._build_task_xml(
            schedule={"mode": "logon_only", "on_logon": True}
        )
        ET.fromstring(logon_only)
        self.assertIn("<LogonTrigger>", logon_only)
        self.assertNotIn("<CalendarTrigger>", logon_only)

        # 4) Daily only (no logon trigger)
        daily_only = epic_claimer._build_task_xml(
            schedule={"mode": "daily", "on_logon": False, "time": "08:15"}
        )
        ET.fromstring(daily_only)
        self.assertNotIn("<LogonTrigger>", daily_only)
        self.assertIn("<CalendarTrigger>", daily_only)
        self.assertIn("2026-01-01T08:15:00", daily_only)

    def test_format_schedule_summary(self):
        self.assertEqual(epic_claimer.format_schedule_summary({"enabled": False}, lang="en"), "Disabled")
        self.assertEqual(epic_claimer.format_schedule_summary({"enabled": False}, lang="th"), "ปิดใช้งาน")
        self.assertIn("09:30", epic_claimer.format_schedule_summary(
            {"enabled": True, "mode": "daily", "on_logon": True, "time": "9:30"}, lang="en"
        ))
        self.assertIn("6", epic_claimer.format_schedule_summary(
            {"enabled": True, "mode": "interval", "on_logon": True, "interval_hours": 6}, lang="th"
        ))
        self.assertEqual(
            epic_claimer.format_schedule_summary({"enabled": True, "mode": "logon_only"}, lang="en"),
            "On Windows logon only",
        )
        self.assertEqual(
            epic_claimer.format_schedule_summary({"enabled": True, "mode": "daily", "on_logon": False, "time": "18:00"}, lang="en"),
            "Daily at 18:00",
        )

    def test_browser_detection_and_custom_path(self):
        installed = browser_cdp.list_installed_browsers()
        self.assertIsInstance(installed, list)
        with tempfile.NamedTemporaryFile(suffix=".exe", delete=False) as fh:
            fake_exe = fh.name
        try:
            self.assertEqual(browser_cdp.find_browser(fake_exe), fake_exe)
        finally:
            os.remove(fake_exe)

    def test_auth_cookie_filter_rejects_prelogin_id(self):
        self.assertFalse(
            browser_cdp.is_authenticated_cookie_set(
                ["EPIC_DEVICE", "EPIC_LOGIN_ID", "EPIC_SESSION_AP", "cf_clearance", "__cf_bm"]
            )
        )
        self.assertTrue(browser_cdp.is_authenticated_cookie_set(["EPIC_LOGIN_ID", "EPIC_BEARER_TOKEN"]))
        self.assertTrue(browser_cdp.is_authenticated_cookie_set(["EPIC_SSO"]))

    def test_extract_epic_cookies_and_store_url_guard(self):
        extracted = browser_cdp._extract_epic_cookie_names([
            {"name": "EPIC_BEARER_TOKEN", "value": "", "domain": ".epicgames.com"},
            {"name": "EPIC_SSO", "value": "   ", "domain": "store.epicgames.com"},
            {"name": "EPIC_BEARER_TOKEN", "value": "tok", "domain": "evil-epicgames.com"},
            {"name": "EPIC_LOGIN_ID", "value": "prelogin", "domain": ".epicgames.com"},
            {"name": "EPIC_SESSION_AP", "value": "anon-session", "domain": ".epicgames.com"},
        ])
        self.assertEqual(extracted, {"EPIC_LOGIN_ID", "EPIC_SESSION_AP"})
        self.assertFalse(browser_cdp.is_authenticated_cookie_set(extracted))

        authed = browser_cdp._extract_epic_cookie_names([
            {"name": "EPIC_SESSION_AP", "value": "anon-session", "domain": ".epicgames.com"},
            {"name": "EPIC_BEARER_TOKEN", "value": "jwt-token", "domain": ".epicgames.com"},
        ])
        self.assertTrue(browser_cdp.is_authenticated_cookie_set(authed))

        self.assertFalse(browser_cdp.is_store_page_url("https://www.epicgames.com/id/login?redirectUrl=https%3A%2F%2Fstore.epicgames.com%2Fen-US%2F"))
        self.assertFalse(browser_cdp.is_store_page_url("https://www.epicgames.com/id/mfa?redirectUrl=https://store.epicgames.com/en-US/"))
        self.assertFalse(browser_cdp.is_store_page_url("https://accounts.google.com/o/oauth2?redirect=store.epicgames.com"))
        self.assertFalse(browser_cdp.is_store_page_url("https://store.epicgames.com/id/login"))
        self.assertTrue(browser_cdp.is_store_page_url("https://store.epicgames.com/en-US/"))
        self.assertTrue(browser_cdp.is_store_page_url("https://store.epicgames.com/th/free-games"))

    def test_print_history_formatting_and_sorting(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = os.path.join(tmpdir, "epic_history.json")
            epic_claimer.save_cache(
                {
                    "_meta": {"last_checked_at": "2026-12-14T10:00:00+00:00"},
                    "g-old": {
                        "title": "Old Pending Game",
                        "notified_at": "2026-12-10T10:00:00+00:00",
                    },
                    "g-fail": {
                        "title": "Captcha Blocked Game",
                        "notified_at": "2026-12-12T10:00:00+00:00",
                        "last_error": "captcha_required",
                    },
                    "g-new": {
                        "title": "Newest Claimed Game",
                        "claimed": True,
                        "claimed_at": "2026-12-14T09:00:00+00:00",
                    },
                },
                cache_path=cache_path,
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                epic_claimer.print_history({"language": "en"}, cache_path=cache_path)
            out = buf.getvalue()

            self.assertNotIn("_meta", out)
            self.assertIn("[Claimed]", out)
            self.assertIn("Newest Claimed Game", out)
            self.assertIn("[Failed]", out)
            self.assertIn("Captcha Blocked Game", out)
            self.assertIn("captcha_required", out)
            self.assertIn("[Pending]", out)
            self.assertIn("Old Pending Game", out)

            # Verify newest-first ordering
            self.assertLess(out.index("Newest Claimed Game"), out.index("Captcha Blocked Game"))
            self.assertLess(out.index("Captcha Blocked Game"), out.index("Old Pending Game"))

            # Verify CLI --history flag parses cleanly
            args = epic_claimer.parse_args(["--history"])
            self.assertTrue(args.history)

    def test_last_checked_at_recorded_on_early_returns(self):
        logger = logging.getLogger("test_epic_claimer_noop")
        logger.addHandler(logging.NullHandler())

        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = os.path.join(tmpdir, "epic_history.json")
            cfg = dict(epic_claimer.DEFAULT_CONFIG)
            cfg["discord_webhook_url"] = ""
            cfg["windows_notifications"] = True

            # Case 1: 0 active games -> returns 0 and still records last_checked_at
            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_claimer, "fetch_free_games", return_value=([], [])):
                rc = asyncio.run(epic_claimer.run_claim_cycle(cfg, logger, notify_only=False))
                self.assertEqual(rc, 0)
                saved = epic_claimer.load_cache(cache_path)
                self.assertIn("_meta", saved)
                self.assertTrue(saved["_meta"].get("last_checked_at"))
                first_ts = saved["_meta"]["last_checked_at"]

            # Case 2: All active games already claimed -> still updates last_checked_at
            saved["game-1"] = {"title": "Already Owned", "claimed": True, "notified_at": first_ts}
            epic_claimer.save_cache(saved, cache_path)
            time.sleep(0.01)
            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(
                     epic_claimer,
                     "fetch_free_games",
                     return_value=([{"id": "game-1", "title": "Already Owned", "end": ""}], []),
                 ):
                rc = asyncio.run(epic_claimer.run_claim_cycle(cfg, logger, notify_only=False))
                self.assertEqual(rc, 0)
                updated = epic_claimer.load_cache(cache_path)
                self.assertNotEqual(updated["_meta"]["last_checked_at"], first_ts)

    def test_notify_only_windows_toast_without_discord(self):
        logger = logging.getLogger("test_epic_claimer_toast")
        logger.addHandler(logging.NullHandler())

        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = os.path.join(tmpdir, "epic_history.json")
            cfg = dict(epic_claimer.DEFAULT_CONFIG)
            cfg["language"] = "en"
            cfg["discord_webhook_url"] = ""
            cfg["windows_notifications"] = True

            games = [{"id": "g-toast", "title": "Cool Free Game", "end": ""}]
            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_claimer, "fetch_free_games", return_value=(games, [])), \
                 mock.patch.object(epic_claimer, "send_windows_toast", return_value=True) as mock_toast:
                rc = asyncio.run(epic_claimer.run_claim_cycle(cfg, logger, notify_only=True))
                self.assertEqual(rc, 0)
                mock_toast.assert_called_once()
                title_arg = mock_toast.call_args[0][0]
                self.assertIn("Free on Epic: Cool Free Game", title_arg)

    def test_configure_schedule_interactive_reordered_choices(self):
        # Choice [1] (Enter default) -> logon_only
        cfg1 = dict(epic_claimer.DEFAULT_CONFIG)
        cfg1["schedule"] = dict(epic_claimer.DEFAULT_SCHEDULE)
        with mock.patch("builtins.input", side_effect=["", ""]), \
             mock.patch.object(epic_claimer, "install_schedule", return_value=True) as mock_install, \
             redirect_stdout(io.StringIO()):
            epic_claimer._configure_schedule_interactive(cfg1, epic_claimer.STRINGS["en"], "en", False)
        self.assertEqual(cfg1["schedule"]["mode"], "logon_only")
        self.assertTrue(cfg1["schedule"]["on_logon"])
        self.assertTrue(cfg1["schedule"]["enabled"])
        mock_install.assert_called_once()

        # Choice [2] -> daily + on_logon with custom time
        cfg2 = dict(epic_claimer.DEFAULT_CONFIG)
        cfg2["schedule"] = dict(epic_claimer.DEFAULT_SCHEDULE)
        with mock.patch("builtins.input", side_effect=["y", "2", "21:15"]), \
             mock.patch.object(epic_claimer, "install_schedule", return_value=True), \
             redirect_stdout(io.StringIO()):
            epic_claimer._configure_schedule_interactive(cfg2, epic_claimer.STRINGS["en"], "en", False)
        self.assertEqual(cfg2["schedule"]["mode"], "daily")
        self.assertTrue(cfg2["schedule"]["on_logon"])
        self.assertEqual(cfg2["schedule"]["time"], "21:15")
        self.assertTrue(cfg2["schedule"]["enabled"])

    def test_clear_login_profile_removes_temp_dir(self):
        with tempfile.TemporaryDirectory() as parent:
            prof = os.path.join(parent, "fake_profile")
            os.makedirs(os.path.join(prof, "Default"))
            with open(os.path.join(prof, "Default", "Cookies"), "wb") as fh:
                fh.write(b"cookie-data")

            cache_path = os.path.join(parent, "epic_history.json")
            epic_claimer.set_auth_verified(True, account_name="Tester", cache_path=cache_path)
            with mock.patch.object(epic_claimer, "cleanup_profile_browser") as mock_clean:
                gone = epic_claimer.clear_login_profile(prof, cache_path=cache_path)

            mock_clean.assert_called_once_with(prof)
            self.assertTrue(gone)
            self.assertFalse(os.path.exists(prof))
            self.assertFalse(epic_claimer.load_cache(cache_path).get("_meta", {}).get("auth_verified"))

    def test_reset_all_data_cleans_files_logs_and_profile(self):
        with tempfile.TemporaryDirectory() as parent:
            app_dir = os.path.join(parent, "app")
            prof_dir = os.path.join(parent, "profile")
            ss_dir = os.path.join(app_dir, "screenshots")
            os.makedirs(ss_dir)
            os.makedirs(prof_dir)

            cfg_p = os.path.join(app_dir, "config.json")
            hist_p = os.path.join(app_dir, "epic_history.json")
            log_p = os.path.join(app_dir, "epic_claimer.log")
            log1_p = os.path.join(app_dir, "epic_claimer.log.1")
            ss_p = os.path.join(ss_dir, "shot.png")
            prof_file = os.path.join(prof_dir, "session.dat")

            for p in (cfg_p, hist_p, log_p, log1_p, ss_p, prof_file):
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write("data")

            # Attach an active FileHandler to verify Windows lock release before delete
            logger = logging.getLogger("epic_claimer")
            fh_handler = logging.FileHandler(log_p, encoding="utf-8")
            logger.addHandler(fh_handler)

            with mock.patch.object(epic_claimer, "cleanup_profile_browser") as mock_clean:
                summary = epic_claimer.reset_all_data(
                    app_dir=app_dir,
                    profile_dir=prof_dir,
                    remove_task=False,
                    lang="en",
                )

            mock_clean.assert_called_once_with(prof_dir)
            self.assertTrue(summary["config"])
            self.assertTrue(summary["history"])
            self.assertTrue(summary["screenshots"])
            self.assertTrue(summary["profile"])
            self.assertFalse(summary["task_removed"])
            self.assertIn("epic_claimer.log", summary["logs"])
            self.assertIn("epic_claimer.log.1", summary["logs"])

            self.assertFalse(os.path.exists(cfg_p))
            self.assertFalse(os.path.exists(hist_p))
            self.assertFalse(os.path.exists(ss_dir))
            self.assertFalse(os.path.exists(log_p))
            self.assertFalse(os.path.exists(log1_p))
            self.assertFalse(os.path.exists(prof_dir))

    def test_cli_new_flags_and_test_notifications(self):
        args = epic_claimer.parse_args(["--test-notify", "--logout", "--reset", "--yes"])
        self.assertTrue(args.test_notify)
        self.assertTrue(args.logout)
        self.assertTrue(args.reset)
        self.assertTrue(args.yes)

        cfg = dict(epic_claimer.DEFAULT_CONFIG)
        cfg["windows_notifications"] = True
        cfg["discord_webhook_url"] = "https://discord.com/api/webhooks/123456789012345678/abcDEF_123456-xyz"
        with mock.patch.object(epic_claimer, "is_windows_toast_enabled", return_value=False), \
             mock.patch.object(epic_claimer, "send_windows_toast", return_value=True) as mock_toast, \
             mock.patch.object(epic_claimer, "send_test_notification", return_value=(True, "ok")) as mock_disc, \
             redirect_stdout(buf := io.StringIO()):
            res = epic_claimer.run_test_notifications(cfg, lang="en")
        mock_toast.assert_called_once()
        mock_disc.assert_called_once()
        self.assertEqual(res, {"windows_toast": True, "discord": True})
        self.assertIn("turned OFF in Windows Settings", buf.getvalue())

    def test_cli_tray_menu_pause_flags(self):
        args = epic_claimer.parse_args(["--tray", "--menu", "--pause"])
        self.assertTrue(args.tray)
        self.assertTrue(args.menu)
        self.assertTrue(args.pause)

    def test_read_single_key_fallback_and_validation(self):
        # Default returned on empty input
        with mock.patch("builtins.input", side_effect=[""]):
            self.assertEqual(epic_claimer.read_single_key("Choice: ", ("1", "2"), default="1"), "1")

        # Invalid inputs rejected until a valid key (case-insensitive) is supplied
        with mock.patch("builtins.input", side_effect=["9", "x", "Y"]):
            self.assertEqual(epic_claimer.read_single_key("Confirm? ", ("y", "n"), default="n"), "y")

        # Full yes/no words still work in fallback mode
        with mock.patch("builtins.input", side_effect=["yes"]):
            self.assertTrue(epic_claimer._ask_yes_no("Proceed? ", default=False))
        with mock.patch("builtins.input", side_effect=["no"]):
            self.assertFalse(epic_claimer._ask_yes_no("Proceed? ", default=True))

    def test_tray_app_struct_sizes_and_icon_dib(self):
        nid = tray_app.NOTIFYICONDATAW()
        cb_size = ctypes.sizeof(nid)
        if ctypes.sizeof(ctypes.c_void_p) == 8:
            self.assertEqual(cb_size, 976)
        else:
            self.assertGreaterEqual(cb_size, 952)

        dib = tray_app._build_blue_icon_dib()
        # 40-byte BITMAPINFOHEADER + 16*16*4 XOR + 16*4 AND = 1128 bytes
        self.assertEqual(len(dib), 1128)

    def test_tray_schedule_due_logic(self):
        now_10_05 = datetime(2026, 12, 14, 10, 5)
        now_09_55 = datetime(2026, 12, 14, 9, 55)

        # Disabled -> never due
        self.assertFalse(tray_app.is_schedule_due({"enabled": False, "mode": "daily", "time": "10:00"}, now_10_05))

        # Logon-only -> handled on startup, not periodic loop
        self.assertFalse(tray_app.is_schedule_due({"enabled": True, "mode": "logon_only"}, now_10_05))

        # Daily: before target time -> False
        daily_sched = {"enabled": True, "mode": "daily", "time": "10:00"}
        self.assertFalse(tray_app.is_schedule_due(daily_sched, now_09_55, last_run_date=None))
        # Daily: at/after target time and not run today -> True
        self.assertTrue(tray_app.is_schedule_due(daily_sched, now_10_05, last_run_date=date(2026, 12, 13)))
        # Daily: already ran today -> False
        self.assertFalse(tray_app.is_schedule_due(daily_sched, now_10_05, last_run_date=date(2026, 12, 14)))

        # Interval: first run -> True; too soon -> False; >= 6h -> True
        int_sched = {"enabled": True, "mode": "interval", "interval_hours": 6}
        self.assertTrue(tray_app.is_schedule_due(int_sched, now_10_05, last_run_ts=None))
        self.assertFalse(tray_app.is_schedule_due(int_sched, now_10_05, last_run_ts=(now_10_05 - timedelta(hours=5)).timestamp()))
        self.assertTrue(tray_app.is_schedule_due(int_sched, now_10_05, last_run_ts=(now_10_05 - timedelta(hours=6, minutes=1)).timestamp()))

    def test_run_claim_cycle_closes_browser_and_cleans_profile_unconditionally(self):
        logger = logging.getLogger("test_epic_claimer_cleanup")
        logger.addHandler(logging.NullHandler())

        sent_methods = []

        class FakeCDP:
            def __init__(self, ws):
                pass

            async def send(self, method, params=None, timeout=10):
                sent_methods.append(method)
                return {}

        class FakeWS:
            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

        fake_proc = mock.MagicMock()
        fake_proc.wait.return_value = 0

        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = os.path.join(tmpdir, "epic_history.json")
            cfg = dict(epic_claimer.DEFAULT_CONFIG)
            cfg["discord_webhook_url"] = ""
            cfg["windows_notifications"] = False
            games = [{"id": "g-clean", "title": "Cleanup Test Game", "end": ""}]

            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_claimer, "fetch_free_games", return_value=(games, [])), \
                 mock.patch.object(epic_claimer, "find_browser", return_value="C:\\fake\\msedge.exe"), \
                 mock.patch.object(epic_claimer, "get_free_port", return_value=9222), \
                 mock.patch.object(epic_claimer, "launch_browser", return_value=fake_proc), \
                 mock.patch.object(epic_claimer, "get_page_target", return_value={"webSocketDebuggerUrl": "ws://127.0.0.1:9222/page/1"}), \
                 mock.patch.object(epic_claimer.websockets, "connect", return_value=FakeWS()), \
                 mock.patch.object(epic_claimer, "CDPClient", FakeCDP), \
                 mock.patch.object(epic_claimer, "has_epic_auth_cookies", new=mock.AsyncMock(return_value=(True, ["EPIC_SSO"]))), \
                 mock.patch.object(epic_claimer, "claim_single_game", new=mock.AsyncMock(return_value={"status": "already_owned"})), \
                 mock.patch.object(epic_claimer, "cleanup_profile_browser") as mock_clean:
                summary = {}
                rc = asyncio.run(epic_claimer.run_claim_cycle(cfg, logger, notify_only=False, summary_out=summary))

            self.assertEqual(rc, 0)
            self.assertIn("Browser.close", sent_methods)
            mock_clean.assert_called_once_with(epic_claimer.PROFILE_DIR)
            self.assertEqual(summary["already_owned_titles"], ["Cleanup Test Game"])

    def test_browser_lock_blocks_second_owner_and_releases(self):
        token = browser_cdp.acquire_browser_lock(timeout=0)
        self.assertIsNotNone(token)
        try:
            self.assertIsNone(browser_cdp.acquire_browser_lock(timeout=0))
        finally:
            browser_cdp.release_browser_lock(token)

        again = browser_cdp.acquire_browser_lock(timeout=0)
        self.assertIsNotNone(again)
        browser_cdp.release_browser_lock(again)

    def test_run_claim_cycle_skips_when_browser_profile_busy(self):
        logger = logging.getLogger("test_busy")
        logger.addHandler(logging.NullHandler())
        games = [{"id": "g-busy", "title": "Busy Game", "end": ""}]

        with tempfile.TemporaryDirectory() as tmpdir:
            cfg = dict(epic_claimer.DEFAULT_CONFIG, windows_notifications=False)
            summary = {}
            with mock.patch.object(epic_claimer, "CACHE_FILE", os.path.join(tmpdir, "cache.json")), \
                 mock.patch.object(epic_claimer, "fetch_free_games", return_value=(games, [])), \
                 mock.patch.object(epic_claimer, "find_browser", return_value="C:\\fake\\msedge.exe"), \
                 mock.patch.object(epic_claimer, "acquire_browser_lock", return_value=None), \
                 mock.patch.object(epic_claimer, "launch_browser") as mock_launch:
                rc = asyncio.run(epic_claimer.run_claim_cycle(cfg, logger, summary_out=summary))

        self.assertEqual(rc, 3)
        self.assertTrue(summary["busy"])
        mock_launch.assert_not_called()

    def test_clear_login_profile_reports_busy_and_keeps_profile(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            profile = os.path.join(tmpdir, "profile")
            os.makedirs(profile, exist_ok=True)
            with open(os.path.join(profile, "Local State"), "w", encoding="utf-8") as fh:
                fh.write("{}")
            cache_path = os.path.join(tmpdir, "cache.json")

            token = browser_cdp.acquire_browser_lock(timeout=0)
            self.assertIsNotNone(token)
            try:
                self.assertFalse(epic_claimer.clear_login_profile(profile, cache_path=cache_path))
                self.assertTrue(os.path.isdir(profile))
            finally:
                browser_cdp.release_browser_lock(token)

            self.assertTrue(epic_claimer.clear_login_profile(profile, cache_path=cache_path))
            self.assertFalse(os.path.exists(profile))

    def test_settings_gui_import_and_validation(self):
        import settings_gui

        self.assertEqual(set(settings_gui.GUI_STRINGS["en"].keys()), set(settings_gui.GUI_STRINGS["th"].keys()))

        self.assertEqual(settings_gui.schedule_to_choice_key({"mode": "logon_only", "on_logon": True}), "logon_only")
        self.assertEqual(settings_gui.schedule_to_choice_key({"mode": "daily", "on_logon": True}), "logon_daily")
        self.assertEqual(settings_gui.schedule_to_choice_key({"mode": "daily", "on_logon": False}), "daily_only")
        self.assertEqual(settings_gui.schedule_to_choice_key({"mode": "interval", "on_logon": True}), "logon_interval")

        # Valid daily schedule + valid webhook
        ok, err, sched = settings_gui.validate_settings_form(
            True, "logon_daily", "9:30", "6", "https://discord.com/api/webhooks/123456/abcdef_123", lang="en"
        )
        self.assertTrue(ok)
        self.assertEqual(err, "")
        self.assertEqual(sched, {"enabled": True, "on_logon": True, "mode": "daily", "time": "09:30", "interval_hours": 6})

        # Invalid time
        ok, err, sched = settings_gui.validate_settings_form(True, "daily_only", "25:99", "6", "", lang="en")
        self.assertFalse(ok)
        self.assertIn("HH:MM", err)
        self.assertIsNone(sched)

        # Invalid interval
        ok, err, sched = settings_gui.validate_settings_form(True, "logon_interval", "10:00", "25", "", lang="en")
        self.assertFalse(ok)
        self.assertIn("1", err)
        self.assertIsNone(sched)

        # Invalid webhook
        ok, err, sched = settings_gui.validate_settings_form(False, "logon_only", "10:00", "6", "https://example.com/hook", lang="en")
        self.assertFalse(ok)
        self.assertTrue(bool(err))
        self.assertIsNone(sched)

    def test_start_menu_shortcuts_install_remove_and_reset(self):
        if os.name != "nt":
            self.skipTest("Windows Start Menu shortcuts are Windows-only")
        with tempfile.TemporaryDirectory() as tmpdir:
            ok = epic_claimer.install_start_menu_shortcuts(lang="en", programs_dir=tmpdir)
            self.assertTrue(ok)
            folder = os.path.join(tmpdir, epic_claimer.START_MENU_FOLDER)
            for name in (
                "Epic Games Auto-Claimer.lnk",
                "Settings.lnk",
                "Switch Account.lnk",
                "Reset & Uninstall.lnk",
            ):
                self.assertTrue(os.path.isfile(os.path.join(folder, name)), f"Missing shortcut: {name}")

            self.assertTrue(epic_claimer.remove_start_menu_shortcuts(programs_dir=tmpdir))
            self.assertFalse(os.path.exists(folder))
            self.assertFalse(epic_claimer.remove_start_menu_shortcuts(programs_dir=tmpdir))

            # Verify reset_all_data removes Start Menu shortcuts too
            self.assertTrue(epic_claimer.install_start_menu_shortcuts(lang="en", programs_dir=tmpdir))
            app_dir = os.path.join(tmpdir, "app")
            os.makedirs(app_dir, exist_ok=True)
            with mock.patch.object(epic_claimer, "cleanup_profile_browser"):
                summary = epic_claimer.reset_all_data(
                    app_dir=app_dir,
                    profile_dir=os.path.join(tmpdir, "prof"),
                    remove_task=False,
                    remove_shortcuts=True,
                    programs_dir=tmpdir,
                    lang="en",
                )
            self.assertTrue(summary["shortcuts_removed"])
            self.assertFalse(os.path.exists(folder))

    def test_parse_args_settings_and_gui_flags(self):
        args_settings = epic_claimer.parse_args(["--settings"])
        self.assertTrue(args_settings.settings)
        self.assertFalse(args_settings.gui)

        args_logout = epic_claimer.parse_args(["--logout", "--gui"])
        self.assertTrue(args_logout.logout)
        self.assertTrue(args_logout.gui)

        args_reset = epic_claimer.parse_args(["--reset", "--gui", "--yes"])
        self.assertTrue(args_reset.reset)
        self.assertTrue(args_reset.gui)
        self.assertTrue(args_reset.yes)

        args_hist = epic_claimer.parse_args(["--history", "--gui"])
        self.assertTrue(args_hist.history)
        self.assertTrue(args_hist.gui)

    def test_is_gui_build_and_null_stdout_safety(self):
        with mock.patch.object(epic_claimer.sys, "frozen", False, create=True):
            self.assertFalse(epic_claimer.is_gui_build())
        with mock.patch.object(epic_claimer.sys, "frozen", True, create=True), \
             mock.patch.object(epic_claimer.sys, "stdout", None), \
             mock.patch.object(epic_claimer.sys, "stdin", io.StringIO()):
            self.assertTrue(epic_claimer.is_gui_build())
            # cprint must not raise when sys.stdout is None
            epic_claimer.cprint("silent message")
        with mock.patch.object(epic_claimer.sys, "frozen", True, create=True), \
             mock.patch.object(epic_claimer.sys, "stdout", io.StringIO()), \
             mock.patch.object(epic_claimer.sys, "stdin", None):
            self.assertTrue(epic_claimer.is_gui_build())
        with mock.patch.object(epic_claimer.sys, "frozen", True, create=True), \
             mock.patch.object(epic_claimer.sys, "stdout", io.StringIO()), \
             mock.patch.object(epic_claimer.sys, "stdin", io.StringIO()):
            self.assertFalse(epic_claimer.is_gui_build())
        with mock.patch.object(epic_claimer.sys, "frozen", False, create=True), \
             mock.patch.object(epic_claimer.sys, "executable", r"C:\Portable\python\pythonw.exe"):
            self.assertTrue(epic_claimer.is_gui_build())

    def test_setup_logging_with_none_stdout(self):
        logger = logging.getLogger("epic_claimer")
        orig_handlers = list(logger.handlers)
        for h in orig_handlers:
            logger.removeHandler(h)
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                log_path = os.path.join(tmpdir, "test_gui.log")
                with mock.patch.object(epic_claimer.sys, "stdout", None):
                    configured = epic_claimer.setup_logging(log_path=log_path)
                file_handlers = [h for h in configured.handlers if isinstance(h, logging.handlers.RotatingFileHandler)]
                stream_only_handlers = [
                    h for h in configured.handlers
                    if type(h) is logging.StreamHandler
                ]
                self.assertEqual(len(file_handlers), 1)
                self.assertEqual(len(stream_only_handlers), 0)
                configured.info("gui build log test")
                for h in list(configured.handlers):
                    h.close()
                    configured.removeHandler(h)
                with open(log_path, "r", encoding="utf-8") as fh:
                    self.assertIn("gui build log test", fh.read())
        finally:
            for h in list(logger.handlers):
                logger.removeHandler(h)
            for h in orig_handlers:
                logger.addHandler(h)

    def test_gui_build_routing_and_history_window_smoke(self):
        import settings_gui

        # Verify open_history_window & first_run strings/signature
        self.assertTrue(callable(settings_gui.open_history_window))
        self.assertIn("header_sub_first_run", settings_gui.GUI_STRINGS["en"])
        self.assertIn("btn_save_first_run", settings_gui.GUI_STRINGS["en"])
        self.assertIn("btn_sign_in", settings_gui.GUI_STRINGS["th"])

        # has_saved_login_profile check
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = os.path.join(tmpdir, "epic_history.json")
            self.assertFalse(settings_gui.has_saved_login_profile(os.path.join(tmpdir, "missing"), cache_path=cache_path))
            os.makedirs(os.path.join(tmpdir, "Default", "Network"), exist_ok=True)
            with open(os.path.join(tmpdir, "Default", "Network", "Cookies"), "w", encoding="utf-8") as fh:
                fh.write("cookie-data")
            self.assertFalse(settings_gui.has_saved_login_profile(tmpdir, cache_path=cache_path))
            epic_claimer.set_auth_verified(True, account_name="SmokeUser", cache_path=cache_path)
            self.assertTrue(settings_gui.has_saved_login_profile(tmpdir, cache_path=cache_path))

        # --history --gui opens standalone history window
        with mock.patch.object(settings_gui, "open_history_window", return_value=True) as mock_hist, \
             mock.patch.object(tray_app, "hide_console_window"):
            rc = epic_claimer.main(["--history", "--gui"])
        self.assertEqual(rc, 0)
        mock_hist.assert_called_once()

        # GUI build first run: no config -> open_settings_gui(first_run=True), then launches tray if saved
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = os.path.join(tmpdir, "config.json")

            def _fake_save(first_run=False):
                self.assertTrue(first_run)
                with open(cfg_path, "w", encoding="utf-8") as fh:
                    fh.write('{"language": "en"}')
                return True

            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path), \
                 mock.patch.object(epic_claimer, "is_gui_build", return_value=True), \
                 mock.patch.object(settings_gui, "open_settings_gui", side_effect=_fake_save) as mock_gui, \
                 mock.patch.object(tray_app, "is_tray_already_running", return_value=False), \
                 mock.patch.object(epic_claimer, "_launch_tray_detached") as mock_tray:
                rc = epic_claimer.main([])
            self.assertEqual(rc, 0)
            mock_gui.assert_called_once_with(first_run=True)
            mock_tray.assert_called_once()

            # GUI build second launch when tray is ALREADY running -> opens settings GUI
            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path), \
                 mock.patch.object(epic_claimer, "is_gui_build", return_value=True), \
                 mock.patch.object(tray_app, "is_tray_already_running", return_value=True), \
                 mock.patch.object(settings_gui, "open_settings_gui", return_value=True) as mock_gui2:
                rc = epic_claimer.main([])
            self.assertEqual(rc, 0)
            mock_gui2.assert_called_once_with()

    def test_tray_is_already_running_helper(self):
        # Verify helper exists and returns bool cleanly
        res = tray_app.is_tray_already_running()
        self.assertIsInstance(res, bool)

    def test_app_icon_asset_and_resolver(self):
        import struct

        icon_path = epic_claimer.get_app_icon_path()
        self.assertTrue(icon_path, "get_app_icon_path() should resolve assets/app_icon.ico")
        self.assertTrue(os.path.isfile(icon_path))
        self.assertTrue(icon_path.lower().endswith(os.path.join("assets", "app_icon.ico").lower()))

        with open(icon_path, "rb") as fh:
            data = fh.read()
        self.assertTrue(data.startswith(b"\x00\x00\x01\x00"), "ICO header must start with 00 00 01 00")
        _reserved, ico_type, count = struct.unpack_from("<HHH", data, 0)
        self.assertEqual(ico_type, 1)
        self.assertEqual(count, 4)

        sizes = []
        for idx in range(count):
            w, h, _cc, _res, _planes, _bpp, size_bytes, offset = struct.unpack_from(
                "<BBBBHHII", data, 6 + idx * 16
            )
            sizes.append((256 if w == 0 else w, 256 if h == 0 else h))
            self.assertEqual(data[offset:offset + 8], b"\x89PNG\r\n\x1a\n")
            self.assertGreater(size_bytes, 0)
        self.assertEqual(sizes, [(16, 16), (32, 32), (48, 48), (256, 256)])

        # Verify _MEIPASS frozen resolution
        with tempfile.TemporaryDirectory() as tmpdir:
            meipass_assets = os.path.join(tmpdir, "assets")
            os.makedirs(meipass_assets, exist_ok=True)
            fake_ico = os.path.join(meipass_assets, "app_icon.ico")
            with open(fake_ico, "wb") as fh:
                fh.write(data[:16])
            with mock.patch.object(epic_claimer.sys, "_MEIPASS", tmpdir, create=True):
                self.assertEqual(epic_claimer.get_app_icon_path(), fake_ico)

    def test_cli_ui_visible_width_ansi_and_thai(self):
        import cli_ui

        # ANSI escape sequences must count as 0 width
        colored = "\033[38;2;0;120;242m\033[1mEpic Blue\033[0m"
        self.assertEqual(cli_ui.visible_width(colored), len("Epic Blue"))
        self.assertEqual(cli_ui.visible_width("\033[48;2;0;120;242m[1]\033[0m"), 3)

        # Thai combining vowels & tone marks must count as 0 width
        self.assertEqual(cli_ui.visible_width("ตั้งค่า"), 4)
        self.assertEqual(cli_ui.visible_width("ในไลบรารี"), 8)
        self.assertEqual(cli_ui.visible_width("กู้คืน"), 3)
        self.assertEqual(cli_ui.visible_width("\033[32mตั้งค่า\033[0m"), 4)

        # pad_right must pad to exact visible width
        padded = cli_ui.pad_right("ตั้งค่า", 10)
        self.assertEqual(cli_ui.visible_width(padded), 10)

    def test_cli_ui_draw_card_alignment_invariant_en_and_th(self):
        import cli_ui

        en_card = cli_ui.draw_card(
            "Actions",
            [
                cli_ui.draw_option("1", "Check & Claim Free Games Now", recommended=True),
                "\033[38;2;46;204;113m✓ [Claimed]\033[0m Very Long Game Title That Should Wrap Cleanly Across Multiple Lines Inside The Card Border",
                cli_ui.draw_option("8", "Reset & Uninstall", danger=True),
            ],
            width=64,
            echo=False,
        )
        en_rows = en_card.splitlines()
        self.assertGreaterEqual(len(en_rows), 5)
        for row in en_rows:
            self.assertEqual(cli_ui.visible_width(row), 64, f"EN row misaligned: {row!r}")

        th_card = cli_ui.draw_card(
            "ตั้งค่า & กู้คืน",
            [
                cli_ui.draw_option("1", "ตรวจสอบและกดรับเกมฟรีตอนนี้", desc="ในไลบรารี", recommended=True),
                "กู้คืนข้อมูลทั้งหมดในไลบรารีและตั้งค่าระบบรับเกมฟรีอัตโนมัติแบบไม่ต้องกังวลเรื่องความกว้างของกรอบ",
                cli_ui.draw_option("8", "รีเซ็ตข้อมูลทั้งหมดและลบงานตั้งเวลา", danger=True),
            ],
            width=64,
            echo=False,
        )
        th_rows = th_card.splitlines()
        self.assertGreaterEqual(len(th_rows), 5)
        for row in th_rows:
            self.assertEqual(cli_ui.visible_width(row), 64, f"TH row misaligned: {row!r}")

        # Header alignment invariant with Thai status pills
        hdr = cli_ui.draw_header(
            "Epic Games Auto-Claimer  ·  เมนูหลัก",
            subtitle="ตั้งค่าในไลบรารีและกู้คืน",
            status_pills=[("โหมด", "รับเกมอัตโนมัติ", ""), ("บัญชี", "เข้าสู่ระบบแล้ว", ""), ("รับแล้ว", "5", "")],
            width=64,
            echo=False,
        )
        for row in hdr.splitlines():
            self.assertEqual(cli_ui.visible_width(row), 64, f"Header row misaligned: {row!r}")

    def test_cli_ui_draw_stepper_and_null_stdout_safety(self):
        import cli_ui

        rendered = cli_ui.draw_stepper(2, ["Account", "Notify", "Window", "Schedule"], echo=False)
        plain = cli_ui.strip_ansi(rendered)
        self.assertIn("✓ 1. Account", plain)
        self.assertIn("● 2. Notify", plain)
        self.assertIn("○ 3. Window", plain)
        self.assertIn("○ 4. Schedule", plain)

        # Null stdout safety (GUI builds)
        with mock.patch.object(cli_ui.sys, "stdout", None):
            self.assertFalse(cli_ui.set_console_title("Test"))
            cli_ui.clear_screen()
            cli_ui.draw_header("Silent")
            cli_ui.draw_stepper(1, ["A", "B"])
            cli_ui.draw_card("Silent", ["line"])
            cli_ui.print_badge("ok", "done")

    def test_settings_gui_webview_ui_and_bridge(self):
        import re
        import settings_gui

        # App metadata constants
        self.assertTrue(settings_gui.APP_VERSION)
        self.assertTrue(settings_gui.APP_AUTHOR)
        self.assertTrue(settings_gui.APP_GITHUB_URL)
        self.assertTrue(settings_gui.APP_LICENSE)
        self.assertEqual(
            settings_gui.NAV_TABS,
            ("dashboard", "history", "settings", "account", "about"),
        )

        # get_ui_html_path() resolves ui/index.html in source and frozen _MEIPASS modes
        html_path = settings_gui.get_ui_html_path()
        self.assertTrue(os.path.isfile(html_path), f"Missing UI HTML: {html_path}")
        self.assertTrue(html_path.lower().endswith(os.path.join("ui", "index.html").lower()))

        with tempfile.TemporaryDirectory() as tmpdir:
            frozen_ui = os.path.join(tmpdir, "ui")
            os.makedirs(frozen_ui, exist_ok=True)
            fake_html = os.path.join(frozen_ui, "index.html")
            with open(fake_html, "w", encoding="utf-8") as fh:
                fh.write("<html></html>")
            with mock.patch.object(settings_gui.sys, "_MEIPASS", tmpdir, create=True):
                self.assertEqual(settings_gui.get_ui_html_path(), os.path.abspath(fake_html))

        # Validate ui/index.html structure: 4 pages + embedded account card, EN & TH translations, zero external CDN links
        with open(html_path, "r", encoding="utf-8") as fh:
            html = fh.read()
        for page_id in ("page-dashboard", "page-history", "page-settings", "settings-account-card", "page-about"):
            self.assertIn(f'id="{page_id}"', html)
        self.assertNotIn('id="page-account"', html)
        self.assertIn("I18N", html)
        self.assertIn("แดชบอร์ด", html)
        self.assertIn("Dashboard", html)
        self.assertIn("get_free_games", html)
        for token in (
            'id="onboarding-overlay"',
            'id="btn-onb-signin"',
            'id="btn-onb-notify"',
            'id="onb-sel-browser"',
            'id="onb-browser-picker"',
            'id="sel-browser-icon"',
            'class="onb-trust-pills"',
            'class="card-icon-badge',
            'id="save-guard-hint"',
            "getBrowserBrandSvg",
            "BROWSER_PNG_ICONS",
            "browser-brand-img",
            "data:image/png;base64,",
            "_svgGradSeq",
            "updateBrowserVisuals",
            "max-width: 520px",
            "onb-mode-tabs",
            "btn-onb-cancel",
            "from_onboarding",
            "grid-template-columns: repeat(2, minmax(0, 1fr))",
            "browser-pill",
            "app-logo-sb-bg",
            "app-logo-about-bg",
            "app-logo-onb-bg",
            "text-overflow: ellipsis",
            "updateSaveButtonState",
            "handleOnboardingSignIn",
            "handleOnboardingNotifyOnly",
        ):
            self.assertIn(token, html)
        self.assertNotIn("${b.name} — ${b.path}", html)
        self.assertIsNone(re.search(r'<script[^>]+src=["\']https?://', html, re.IGNORECASE))
        self.assertIsNone(re.search(r'<link[^>]+href=["\']https?://', html, re.IGNORECASE))

        # Dict payload support in validate_settings_form
        ok, err, sched = settings_gui.validate_settings_form({
            "sched_enabled": True,
            "sched_choice": "logon_interval",
            "time": "10:00",
            "interval_hours": "8",
            "discord_webhook_url": "",
            "language": "th",
        })
        self.assertTrue(ok)
        self.assertEqual(err, "")
        self.assertEqual(sched["mode"], "interval")
        self.assertEqual(sched["interval_hours"], 8)

        # SettingsBridge.get_initial_state() & save_settings()
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = os.path.join(tmpdir, "config.json")
            cache_path = os.path.join(tmpdir, "epic_history.json")
            prof_dir = os.path.join(tmpdir, "profile")
            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path), \
                 mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_claimer, "PROFILE_DIR", prof_dir), \
                 mock.patch.object(notifier, "is_windows_toast_enabled", return_value=True), \
                 mock.patch.object(epic_claimer, "install_schedule", return_value=True), \
                 mock.patch.object(epic_claimer, "remove_schedule"), \
                 mock.patch.object(epic_claimer, "install_start_menu_shortcuts", return_value=True):
                bridge = settings_gui.SettingsBridge(first_run=True, initial_tab="settings")
                init = bridge.get_initial_state()
                self.assertTrue(init["first_run"])
                self.assertEqual(init["initial_tab"], "settings")
                self.assertEqual(init["app"]["version"], settings_gui.APP_VERSION)
                self.assertEqual(init["app"]["author"], settings_gui.APP_AUTHOR)
                self.assertEqual(init["app"]["github_url"], settings_gui.APP_GITHUB_URL)
                self.assertEqual(init["claimed_count"], 0)
                self.assertFalse(init["signed_in"])
                self.assertTrue(init["toast_enabled"])
                self.assertIsInstance(init["history"], list)
                self.assertIsInstance(init["browsers"], list)

                # First-run auto_claim MUST be rejected when no login profile exists
                res_blocked = bridge.save_settings({
                    "language": "th",
                    "mode": "auto_claim",
                    "browser_path": "",
                    "hide_window": True,
                    "windows_notifications": True,
                    "discord_webhook_url": "",
                    "sched_enabled": True,
                    "sched_choice": "logon_only",
                    "time": "10:00",
                    "interval_hours": "6",
                    "start_menu_shortcuts": True,
                })
                self.assertFalse(res_blocked["ok"])
                self.assertTrue(res_blocked.get("error"))
                self.assertFalse(os.path.isfile(cfg_path))

                # First-run notify_only MUST succeed without login
                res_notify = bridge.save_settings({
                    "language": "en",
                    "mode": "notify_only",
                    "browser_path": "",
                    "hide_window": True,
                    "windows_notifications": True,
                    "discord_webhook_url": "",
                    "sched_enabled": True,
                    "sched_choice": "logon_only",
                    "time": "10:00",
                    "interval_hours": "6",
                    "start_menu_shortcuts": True,
                })
                self.assertTrue(res_notify["ok"])
                self.assertTrue(os.path.isfile(cfg_path))

                # Once a saved login profile exists AND auth is verified, first-run auto_claim succeeds
                os.makedirs(prof_dir, exist_ok=True)
                with open(os.path.join(prof_dir, "Local State"), "w", encoding="utf-8") as fh:
                    fh.write("{}")
                epic_claimer.set_auth_verified(True, account_name="Tester", cache_path=cache_path)
                res_authed = bridge.save_settings({
                    "language": "th",
                    "mode": "auto_claim",
                    "browser_path": "",
                    "hide_window": True,
                    "windows_notifications": True,
                    "discord_webhook_url": "",
                    "sched_enabled": True,
                    "sched_choice": "logon_only",
                    "time": "10:00",
                    "interval_hours": "6",
                    "start_menu_shortcuts": True,
                })
                self.assertTrue(res_authed["ok"])
                self.assertTrue(os.path.isfile(cfg_path))

    def test_parse_semver_and_check_latest_release(self):
        import requests
        import settings_gui

        self.assertRegex(settings_gui.APP_VERSION, r"^\d+\.\d+\.\d+$")
        self.assertEqual(settings_gui.parse_semver("v1.1.0"), (1, 1, 0))
        self.assertEqual(settings_gui.parse_semver("1.2.3"), (1, 2, 3))
        self.assertEqual(settings_gui.parse_semver("V2.0"), (2, 0, 0))
        self.assertEqual(settings_gui.parse_semver("1.1.0-beta.1"), (1, 1, 0))
        self.assertEqual(settings_gui.parse_semver("invalid"), (0, 0, 0))
        self.assertGreater(settings_gui.parse_semver("v1.2.0"), settings_gui.parse_semver("1.1.0"))
        self.assertGreater(settings_gui.parse_semver("v1.1.1"), settings_gui.parse_semver("v1.1.0"))

        def _fake_resp(status_code=200, payload=None):
            r = mock.MagicMock()
            r.status_code = status_code
            r.json.return_value = payload if payload is not None else {}
            return r

        # Newer release available
        with mock.patch.object(
            requests,
            "get",
            return_value=_fake_resp(
                200,
                {
                    "tag_name": "v1.2.0",
                    "html_url": "https://github.com/xPondDuckz/epic-games-auto-claimer/releases/tag/v1.2.0",
                },
            ),
        ) as mock_get:
            res = settings_gui.check_latest_release(current_version="1.1.0", timeout=5)
            self.assertTrue(res["ok"])
            self.assertTrue(res["has_update"])
            self.assertEqual(res["current"], "1.1.0")
            self.assertEqual(res["latest"], "v1.2.0")
            self.assertIn("/releases/tag/v1.2.0", res["url"])
            mock_get.assert_called_once()

        # Same version (up to date)
        with mock.patch.object(
            requests,
            "get",
            return_value=_fake_resp(200, {"tag_name": "v1.1.0", "html_url": "https://example.com/r"}),
        ):
            res = settings_gui.check_latest_release(current_version="1.1.0")
            self.assertTrue(res["ok"])
            self.assertFalse(res["has_update"])
            self.assertEqual(res["latest"], "v1.1.0")

        # Older remote version (local dev ahead)
        with mock.patch.object(
            requests,
            "get",
            return_value=_fake_resp(200, {"tag_name": "v1.0.0", "html_url": "https://example.com/r"}),
        ):
            res = settings_gui.check_latest_release(current_version="1.1.0")
            self.assertTrue(res["ok"])
            self.assertFalse(res["has_update"])

        # Non-200 HTTP error
        with mock.patch.object(requests, "get", return_value=_fake_resp(403)):
            res = settings_gui.check_latest_release(current_version="1.1.0")
            self.assertFalse(res["ok"])
            self.assertIn("403", res["error"])

        # Network exception
        with mock.patch.object(requests, "get", side_effect=OSError("offline")):
            res = settings_gui.check_latest_release(current_version="1.1.0")
            self.assertFalse(res["ok"])
            self.assertIn("offline", res["error"])

        # SettingsBridge exposes check_for_updates()
        bridge = settings_gui.SettingsBridge()
        with mock.patch.object(
            settings_gui,
            "check_latest_release",
            return_value={"ok": True, "current": "1.1.0", "latest": "v1.1.0", "has_update": False, "url": ""},
        ) as mock_check:
            b_res = bridge.check_for_updates()
            self.assertTrue(b_res["ok"])
            self.assertFalse(b_res["has_update"])
            mock_check.assert_called_once_with(current_version=settings_gui.APP_VERSION)

    def test_portable_spec_and_ui_update_button(self):
        import settings_gui

        repo_dir = os.path.dirname(os.path.abspath(settings_gui.__file__))
        spec_path = os.path.join(repo_dir, "EpicAutoClaim-GUI-Portable.spec")
        self.assertTrue(os.path.isfile(spec_path), "Missing EpicAutoClaim-GUI-Portable.spec")
        with open(spec_path, "r", encoding="utf-8") as fh:
            spec_text = fh.read()
        self.assertIn("COLLECT(", spec_text)
        self.assertIn("exclude_binaries=True", spec_text)
        self.assertIn("upx=False", spec_text)
        self.assertIn("console=False", spec_text)
        self.assertIn('name="EpicAutoClaim-GUI-Portable"', spec_text)

        with open(settings_gui.get_ui_html_path(), "r", encoding="utf-8") as fh:
            html = fh.read()
        for token in (
            'id="btn-check-updates"',
            'id="about-update-status"',
            "handleCheckUpdates",
            "check_for_updates",
            "ตรวจสอบอัปเดต",
        ):
            self.assertIn(token, html)

    def test_has_saved_login_profile_requires_auth_verified(self):
        import settings_gui

        with tempfile.TemporaryDirectory() as tmpdir:
            prof_dir = os.path.join(tmpdir, ".epic_auto_claim_profile")
            cache_path = os.path.join(tmpdir, "epic_history.json")
            os.makedirs(os.path.join(prof_dir, "Default", "Network"), exist_ok=True)
            with open(os.path.join(prof_dir, "Default", "Network", "Cookies"), "w", encoding="utf-8") as fh:
                fh.write("stale-cookies")

            # Profile dir exists on disk, but _meta.auth_verified is missing -> False
            self.assertFalse(settings_gui.has_saved_login_profile(prof_dir, cache_path=cache_path))
            self.assertFalse(epic_claimer.has_saved_login_profile(prof_dir, cache_path=cache_path))

            # After set_auth_verified(True) -> True
            epic_claimer.set_auth_verified(True, account_name="PlayerOne", cache_path=cache_path)
            self.assertTrue(settings_gui.has_saved_login_profile(prof_dir, cache_path=cache_path))
            self.assertEqual(epic_claimer.load_cache(cache_path)["_meta"].get("account_name"), "PlayerOne")

            # After set_auth_verified(False) -> False and account_name cleared
            epic_claimer.set_auth_verified(False, cache_path=cache_path)
            self.assertFalse(settings_gui.has_saved_login_profile(prof_dir, cache_path=cache_path))
            self.assertNotIn("account_name", epic_claimer.load_cache(cache_path).get("_meta", {}))

            # SettingsBridge.check_now() returns logged_in=False and status="auth_expired" on rc=2
            cfg_path = os.path.join(tmpdir, "config.json")
            epic_claimer.save_config(dict(epic_claimer.DEFAULT_CONFIG), cfg_path)
            epic_claimer.set_auth_verified(True, account_name="PlayerOne", cache_path=cache_path)

            async def _fake_expired_cycle(cfg, logger, notify_only=False, summary_out=None, notify_fn=None):
                epic_claimer.set_auth_verified(False, cache_path=cache_path)
                if summary_out is not None:
                    summary_out["auth_expired"] = True
                return 2

            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path), \
                 mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_claimer, "PROFILE_DIR", prof_dir), \
                 mock.patch.object(epic_claimer, "run_claim_cycle", side_effect=_fake_expired_cycle):
                bridge = settings_gui.SettingsBridge()
                res = bridge.check_now()
            self.assertFalse(res["ok"])
            self.assertEqual(res["status"], "auth_expired")
            self.assertFalse(res["logged_in"])

    def test_flexibility_toggles_and_safe_mode_polish(self):
        import asyncio
        import settings_gui

        # 1. _capture_screenshot with screenshot_dir=None skips CDP completely
        fake_cdp = mock.AsyncMock()
        ss = asyncio.run(browser_cdp._capture_screenshot(fake_cdp, None, "claimed", "demo"))
        self.assertIsNone(ss)
        fake_cdp.send.assert_not_called()

        # 2. run_claim_cycle auto_open_store_on_new in notify_only mode
        fake_games = [
            {"id": "g1", "title": "Free Hit", "url": "https://store.epicgames.com/p/free-hit", "end": "2026-12-24T16:00:00Z"}
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = os.path.join(tmpdir, "cache.json")
            logger = logging.getLogger("test_flex")
            cfg_off = dict(epic_claimer.DEFAULT_CONFIG, mode="notify_only", auto_open_store_on_new=False, windows_notifications=False)
            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_claimer, "fetch_free_games", return_value=(fake_games, [])), \
                 mock.patch("webbrowser.open") as mock_open:
                rc = asyncio.run(epic_claimer.run_claim_cycle(cfg_off, logger, notify_only=True))
            self.assertEqual(rc, 0)
            mock_open.assert_not_called()

            os.remove(cache_path)
            cfg_on = dict(epic_claimer.DEFAULT_CONFIG, mode="notify_only", auto_open_store_on_new=True, windows_notifications=False)
            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_claimer, "fetch_free_games", return_value=(fake_games, [])), \
                 mock.patch("webbrowser.open") as mock_open:
                rc = asyncio.run(epic_claimer.run_claim_cycle(cfg_on, logger, notify_only=True))
            self.assertEqual(rc, 0)
            mock_open.assert_called_once_with("https://store.epicgames.com/p/free-hit")

            # 3. SettingsBridge.check_now() in notify_only mode returns status="found"
            cfg_path = os.path.join(tmpdir, "config.json")
            epic_claimer.save_config(cfg_off, cfg_path)

            async def _fake_safe_cycle(cfg, logger, notify_only=False, summary_out=None, notify_fn=None):
                if summary_out is not None:
                    summary_out["active_count"] = 1
                    summary_out["active_titles"] = ["Free Hit"]
                return 0

            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path), \
                 mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_claimer, "run_claim_cycle", side_effect=_fake_safe_cycle):
                bridge = settings_gui.SettingsBridge()
                res = bridge.check_now()
            self.assertTrue(res["ok"])
            self.assertEqual(res["status"], "found")
            self.assertIn("Free Hit", res["message"])

            # 4. SettingsBridge.save_settings() persists all new flexibility toggles
            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path), \
                 mock.patch.object(epic_claimer, "install_schedule", return_value=True), \
                 mock.patch.object(epic_claimer, "remove_schedule", return_value=True), \
                 mock.patch.object(epic_claimer, "install_start_menu_shortcuts", return_value=True), \
                 mock.patch.object(epic_claimer, "remove_start_menu_shortcuts", return_value=True):
                bridge = settings_gui.SettingsBridge()
                saved = bridge.save_settings({
                    "language": "th",
                    "mode": "notify_only",
                    "capture_screenshots": False,
                    "auto_open_store_on_new": True,
                    "notify_new_freebies": False,
                    "notify_on_error": False,
                    "sched_enabled": False,
                    "start_menu_shortcuts": False,
                })
            self.assertTrue(saved["ok"])
            reloaded = epic_claimer.load_config(cfg_path)
            self.assertFalse(reloaded["capture_screenshots"])
            self.assertTrue(reloaded["auto_open_store_on_new"])
            self.assertFalse(reloaded["notify_new_freebies"])
            self.assertFalse(reloaded["notify_on_error"])

        # 5. UI contains mode-aware containers & onboarding fix
        with open(settings_gui.get_ui_html_path(), "r", encoding="utf-8") as fh:
            html = fh.read()
        for token in (
            'id="safe-mode-only-settings"',
            'id="auto-claim-only-settings"',
            'id="chk-capture-ss"',
            'id="chk-auto-open-store"',
            'id="chk-notify-new"',
            'id="chk-notify-err"',
            'id="btn-dash-open-store"',
            'id="onb-tab-safe"',
            'id="onb-tab-auto"',
            'id="btn-onb-cancel"',
            "const shouldShowOnboarding = state.firstRun && !state.onboardingDismissed;",
        ):
            self.assertIn(token, html)

    def test_onboarding_cancel_and_one_click_autosave(self):
        import threading
        import settings_gui
        import tray_app

        bridge = settings_gui.SettingsBridge(first_run=True)
        self.assertFalse(bridge._login_cancel_event.is_set())
        res_cancel = bridge.cancel_sign_in()
        self.assertTrue(res_cancel["ok"])
        self.assertTrue(bridge._login_cancel_event.is_set())

        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = os.path.join(tmpdir, "config.json")
            cache_path = os.path.join(tmpdir, "epic_history.json")
            prof_dir = os.path.join(tmpdir, ".epic_auto_claim_profile")
            os.makedirs(os.path.join(prof_dir, "Default", "Network"), exist_ok=True)
            with open(os.path.join(prof_dir, "Default", "Network", "Cookies"), "w", encoding="utf-8") as fh:
                fh.write("ok")
            epic_claimer.set_auth_verified(True, account_name="ThaiGamer", cache_path=cache_path)

            # get_initial_state exposes account_name
            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path), \
                 mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_claimer, "PROFILE_DIR", prof_dir):
                init_state = bridge.get_initial_state()
            self.assertTrue(init_state["signed_in"])
            self.assertEqual(init_state["account_name"], "ThaiGamer")

            # save_settings with from_onboarding=True keeps window open, flips _first_run, starts tray
            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path), \
                 mock.patch.object(epic_claimer, "install_schedule", return_value=True), \
                 mock.patch.object(epic_claimer, "remove_schedule", return_value=True), \
                 mock.patch.object(epic_claimer, "install_start_menu_shortcuts", return_value=True), \
                 mock.patch.object(epic_claimer, "remove_start_menu_shortcuts", return_value=True), \
                 mock.patch.object(tray_app, "is_tray_already_running", return_value=False), \
                 mock.patch.object(epic_claimer, "_launch_tray_detached") as mock_tray, \
                 mock.patch.object(bridge, "_close_window") as mock_close:
                res = bridge.save_settings({
                    "language": "th",
                    "mode": "notify_only",
                    "sched_enabled": False,
                    "start_menu_shortcuts": False,
                    "from_onboarding": True,
                })
            self.assertTrue(res["ok"])
            self.assertFalse(bridge._first_run)
            self.assertTrue(os.path.isfile(cfg_path))
            mock_close.assert_not_called()
            if os.name == "nt":
                mock_tray.assert_called_once()

        # completeOnboardingStart keeps the overlay open when save_settings fails
        with open(settings_gui.get_ui_html_path(), "r", encoding="utf-8") as fh:
            ui_html = fh.read()
        fn = ui_html.split("async function completeOnboardingStart", 1)[1].split("\n}", 1)[0]
        self.assertIn("let failure = ''", fn)
        self.assertIn("return false", fn)
        self.assertLess(fn.index("if (failure)"), fn.index("state.onboardingDismissed = true"))

        # wait_for_login accepts cancel_event parameter
        import inspect
        sig = inspect.signature(browser_cdp.wait_for_login)
        self.assertIn("cancel_event", sig.parameters)

    def test_discord_mention_and_empty_test_notification(self):
        import settings_gui

        self.assertEqual(notifier.sanitize_discord_mention("@here"), "@here")
        self.assertEqual(notifier.sanitize_discord_mention(" @everyone "), "@everyone")
        self.assertEqual(notifier.sanitize_discord_mention("<@123456789012345678>"), "<@123456789012345678>")
        self.assertEqual(notifier.sanitize_discord_mention("<@&987654321098765432>"), "<@&987654321098765432>")
        self.assertEqual(notifier.sanitize_discord_mention("random text"), "")
        self.assertEqual(notifier.sanitize_discord_mention("<@123>"), "")

        with mock.patch.object(notifier, "_post_discord", return_value=(True, "HTTP 204")) as mock_post:
            ok, _ = notifier.send_test_notification(
                "https://discord.com/api/webhooks/123456789012345678/abcDEF_123456",
                lang="th",
                mention="@here",
            )
        self.assertTrue(ok)
        sent_payload = mock_post.call_args[0][1]
        self.assertEqual(sent_payload.get("content"), "@here")

        bridge = settings_gui.SettingsBridge()
        res_empty = bridge.test_notification(lang="th", win_notify=False, webhook_url="")
        self.assertFalse(res_empty["ok"])
        self.assertIn("Discord Webhook", res_empty["message"])

    def test_cprint_handles_charmap_unicode_error(self):
        class _Cp1252Stream:
            encoding = "cp1252"

            def __init__(self):
                self.buf = []

            def write(self, s):
                s.encode("cp1252")  # raises UnicodeEncodeError on Thai text
                self.buf.append(s)

            def flush(self):
                pass

        fake_out = _Cp1252Stream()
        with mock.patch.object(epic_claimer.sys, "stdout", fake_out):
            epic_claimer.cprint("[+] ยกเลิกงานตั้งเวลาอัตโนมัติ 'EpicGamesAutoClaimer' แล้ว")
        self.assertTrue("".join(fake_out.buf).startswith("[+] "))

        import cli_ui
        import settings_gui

        fake_cli_out = _Cp1252Stream()
        with mock.patch.object(cli_ui.sys, "stdout", fake_cli_out):
            cli_ui._safe_print("╭─ ทดสอบภาษาไทย ─╮")
        self.assertTrue(len(fake_cli_out.buf) > 0)

        bridge = settings_gui.SettingsBridge()
        bridge._busy_lock.acquire()
        try:
            res_sign = bridge.sign_in(lang="th")
            self.assertFalse(res_sign["ok"])
            self.assertEqual(res_sign["message"], settings_gui.GUI_STRINGS["th"]["status_busy"])
            with mock.patch.object(epic_claimer, "load_config", return_value={"language": "th"}):
                res_check = bridge.check_now()
            self.assertFalse(res_check["ok"])
            self.assertEqual(res_check["message"], settings_gui.GUI_STRINGS["th"]["status_busy"])
        finally:
            bridge._busy_lock.release()

    def test_resolve_data_dir_and_legacy_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = os.path.join(tmp, "app")
            local_app = os.path.join(tmp, "LocalAppData")
            os.makedirs(app_dir, exist_ok=True)
            # Source mode uses app_dir
            self.assertEqual(
                epic_claimer._resolve_data_dir(app_dir=app_dir, frozen=False, localappdata=local_app),
                app_dir,
            )
            # Frozen Windows build uses %LOCALAPPDATA%\EpicAutoClaim
            data_dir = epic_claimer._resolve_data_dir(app_dir=app_dir, frozen=True, localappdata=local_app)
            if os.name == "nt":
                self.assertEqual(data_dir, os.path.join(local_app, "EpicAutoClaim"))

            # Legacy config/history in app_dir auto-migrates once to data_dir
            legacy_cfg = os.path.join(app_dir, "config.json")
            with open(legacy_cfg, "w", encoding="utf-8") as fh:
                fh.write('{"language": "th"}')
            epic_claimer._migrate_legacy_data_files(app_dir, data_dir)
            migrated_cfg = os.path.join(data_dir, "config.json")
            self.assertTrue(os.path.isfile(migrated_cfg))
            with open(migrated_cfg, "r", encoding="utf-8") as fh:
                self.assertIn('"th"', fh.read())

    def test_updater_security_and_location_helpers(self):
        import hashlib
        import updater

        good_url = "https://github.com/xPondDuckz/epic-games-auto-claimer/releases/download/v1.3.0/EpicAutoClaim-Setup.exe"
        self.assertTrue(updater.is_allowed_release_url(good_url))
        self.assertFalse(updater.is_allowed_release_url("https://evil.example.com/EpicAutoClaim-Setup.exe"))
        self.assertFalse(updater.is_allowed_release_url(good_url + "/../evil.exe"))

        with tempfile.TemporaryDirectory() as tmp:
            sample = os.path.join(tmp, "sample.bin")
            data = b"epic-auto-claim-v1.3.0-verified"
            with open(sample, "wb") as fh:
                fh.write(data)
            digest = hashlib.sha256(data).hexdigest()
            sums = updater.parse_sha256sums(f"{digest}  EpicAutoClaim-Setup.exe\n")
            self.assertEqual(sums["EpicAutoClaim-Setup.exe"], digest)
            self.assertTrue(updater.verify_file_sha256(sample, digest))
            self.assertFalse(updater.verify_file_sha256(sample, "0" * 64))

            dl_dir = os.path.join(tmp, "Downloads", "EpicAutoClaim-GUI-Portable")
            safe_dir = os.path.join(tmp, "Tools", "EpicAutoClaim")
            inst_dir = os.path.join(tmp, "LocalApp", "Programs", "EpicAutoClaim")
            self.assertTrue(
                updater.is_risky_portable_location(
                    app_dir=dl_dir, frozen=True, localappdata=os.path.join(tmp, "LocalApp"), userprofile=tmp, temp_dir=os.path.join(tmp, "Temp")
                )
            )
            self.assertFalse(
                updater.is_risky_portable_location(
                    app_dir=safe_dir, frozen=True, localappdata=os.path.join(tmp, "LocalApp"), userprofile=tmp, temp_dir=os.path.join(tmp, "Temp")
                )
            )
            self.assertTrue(
                updater.is_installed_copy(app_dir=inst_dir, frozen=True, localappdata=os.path.join(tmp, "LocalApp"))
            )

    def test_fetch_free_games_retries_on_transient_network_error(self):
        import urllib.error

        fake_resp = mock.MagicMock()
        fake_resp.__enter__.return_value = fake_resp
        fake_resp.read.return_value = b'{"data":{"Catalog":{"searchStore":{"elements":[]}}}}'

        calls = {"n": 0}

        def _flaky_urlopen(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] < 2:
                raise urllib.error.URLError("temporary dns failure")
            return fake_resp

        with mock.patch("epic_api.urllib.request.urlopen", side_effect=_flaky_urlopen):
            active, upcoming = epic_api.fetch_free_games(lang="en", country="US", retry_delays=(0, 0))
        self.assertEqual(calls["n"], 2)
        self.assertEqual(active, [])
        self.assertEqual(upcoming, [])

    def test_repair_schedule_if_needed_heals_missing_exe(self):
        cfg = dict(epic_claimer.DEFAULT_CONFIG)
        cfg["schedule"] = dict(epic_claimer.DEFAULT_SCHEDULE, enabled=True)
        fake_query = mock.MagicMock(
            returncode=0,
            stdout="<Task><Actions><Exec><Command>C:\\DeletedFolder\\EpicAutoClaim-GUI.exe</Command></Exec></Actions></Task>",
        )
        with mock.patch("epic_claimer.subprocess.run", return_value=fake_query), \
             mock.patch.object(epic_claimer, "install_schedule", return_value=True) as mock_install:
            repaired = epic_claimer.repair_schedule_if_needed(cfg, frozen=True)
        if os.name == "nt":
            self.assertTrue(repaired)
            mock_install.assert_called_once()

    def test_quick_mode_switch_preserves_discord_webhook(self):
        import settings_gui

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "config.json")
            orig = dict(epic_claimer.DEFAULT_CONFIG)
            orig["mode"] = "auto_claim"
            orig["discord_webhook_url"] = "https://discord.com/api/webhooks/123456789012345678/abcDEF_123456"
            orig["discord_mention"] = "@here"
            epic_claimer.save_config(orig, cfg_path)

            bridge = settings_gui.SettingsBridge()
            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path), \
                 mock.patch.object(settings_gui, "has_saved_login_profile", return_value=True):
                res = bridge.save_settings({"mode": "notify_only", "language": "th", "quick_mode_switch": True})
            self.assertTrue(res["ok"])
            reloaded = epic_claimer.load_config(cfg_path)
            self.assertEqual(reloaded["mode"], "notify_only")
            self.assertEqual(reloaded["discord_webhook_url"], orig["discord_webhook_url"])
            self.assertEqual(reloaded["discord_mention"], "@here")

    def test_portable_swap_script_tray_detection_and_relaunch(self):
        import updater

        script = updater._build_portable_swap_script(
            r"C:\Temp\User's Update\EpicAutoClaim-GUI-Portable.zip",
            r"C:\Apps\Epic's AutoClaim",
            4242,
        )
        self.assertIn("Win32_Process", script)
        self.assertIn("Name='EpicAutoClaim-GUI.exe'", script)
        self.assertIn("StartsWith($dstPrefix, [System.StringComparison]::OrdinalIgnoreCase)", script)
        self.assertIn("$wasTray = $false", script)
        self.assertIn("if ($p.CommandLine -like '*--tray*') { $wasTray = $true }", script)
        self.assertIn("Stop-Process -Id $p.ProcessId -Force", script)
        self.assertIn("$currentPid = 4242", script)
        self.assertIn("Start-Process -FilePath $exe -ArgumentList '--tray'", script)
        self.assertIn("Start-Process -FilePath $exe -ArgumentList '--settings'", script)
        self.assertIn("C:\\Apps\\Epic''s AutoClaim", script)

    def test_compute_total_saved_text_and_load_history_rows(self):
        import settings_gui

        self.assertEqual(settings_gui.compute_total_saved_text([], lang="en"), "$0.00")
        self.assertEqual(settings_gui.compute_total_saved_text([], lang="th"), "฿0")
        self.assertEqual(
            settings_gui.compute_total_saved_text(
                [{"status": "claimed", "original_price": 599.0, "currency": "THB"}], lang="th"
            ),
            "฿599",
        )
        self.assertEqual(
            settings_gui.compute_total_saved_text(
                [{"status": "claimed", "original_price": 599.5, "currency": "THB"}], lang="th"
            ),
            "฿599.50",
        )
        self.assertEqual(
            settings_gui.compute_total_saved_text(
                [{"status": "claimed", "original_price": 19.99, "currency": "USD"}], lang="en"
            ),
            "$19.99",
        )
        mixed = [
            {"status": "claimed", "original_price": 300.0, "currency": "THB"},
            {"status": "claimed", "original_price": 199.25, "currency": "THB"},
            {"status": "claimed", "original_price": 15.0, "currency": "USD"},
            {"status": "pending", "original_price": 999.0, "currency": "THB"},
            {"status": "failed", "original_price": 50.0, "currency": "USD"},
        ]
        self.assertEqual(settings_gui.compute_total_saved_text(mixed, lang="th"), "฿499.25 + $15.00")

        with tempfile.TemporaryDirectory() as tmp:
            cache_path = os.path.join(tmp, "cache.json")
            epic_claimer.save_cache(
                {
                    "_meta": {"last_checked_at": "2026-12-20T10:00:00Z"},
                    "g1": {
                        "title": "Sample Game",
                        "claimed": True,
                        "claimed_at": "2026-12-20T10:00:00Z",
                        "image": "https://cdn1.epicgames.com/cover.jpg",
                        "url": "https://store.epicgames.com/en-US/p/sample-game",
                        "formatted_price": "฿599.00",
                        "original_price": 599,
                        "currency": "thb",
                    },
                },
                cache_path,
            )
            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path):
                result = settings_gui._load_history_rows(lang="th")
            self.assertEqual(len(result), 3)
            rows, claimed_count, last_checked = result
            self.assertEqual(claimed_count, 1)
            self.assertTrue(bool(last_checked))
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row["image"], "https://cdn1.epicgames.com/cover.jpg")
            self.assertEqual(row["url"], "https://store.epicgames.com/en-US/p/sample-game")
            self.assertEqual(row["formatted_price"], "฿599.00")
            self.assertEqual(row["original_price"], 599.0)
            self.assertEqual(row["currency"], "THB")

    def test_quick_lang_switch_preserves_existing_settings(self):
        import settings_gui

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "config.json")
            custom_sched = {
                "enabled": True,
                "on_logon": True,
                "mode": "daily",
                "time": "21:30",
                "interval_hours": 6,
            }
            orig = dict(epic_claimer.DEFAULT_CONFIG)
            orig["language"] = "en"
            orig["country"] = "US"
            orig["discord_webhook_url"] = "https://discord.com/api/webhooks/123456789012345678/abcDEF_123456"
            orig["discord_mention"] = "@here"
            orig["schedule"] = custom_sched
            epic_claimer.save_config(orig, cfg_path)

            bridge = settings_gui.SettingsBridge()
            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path):
                res = bridge.save_settings({"language": "th", "quick_lang_switch": True})
            self.assertTrue(res["ok"])
            reloaded = epic_claimer.load_config(cfg_path)
            self.assertEqual(reloaded["language"], "th")
            self.assertEqual(reloaded["country"], "TH")
            self.assertEqual(reloaded["discord_webhook_url"], orig["discord_webhook_url"])
            self.assertEqual(reloaded["discord_mention"], "@here")
            self.assertEqual(reloaded["schedule"], custom_sched)

    def test_get_free_games_backfills_missing_cache_metadata(self):
        import epic_api
        import settings_gui

        with tempfile.TemporaryDirectory() as tmp:
            cache_path = os.path.join(tmp, "cache.json")
            epic_claimer.save_cache(
                {
                    "game-1": {
                        "title": "Old Cached Game",
                        "claimed": True,
                        "claimed_at": "2026-12-19T12:00:00Z",
                    }
                },
                cache_path,
            )
            fake_active = [
                {
                    "id": "game-1",
                    "title": "Old Cached Game",
                    "url": "https://store.epicgames.com/th/p/old-cached-game",
                    "formatted_price": "฿499.00",
                    "original_price": 499.0,
                    "currency": "THB",
                    "image": "https://cdn1.epicgames.com/old-cached.jpg",
                    "end": "2026-12-26T16:00:00.000Z",
                }
            ]
            bridge = settings_gui.SettingsBridge()
            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_api, "fetch_free_games", return_value=(fake_active, [])):
                res = bridge.get_free_games(lang="th", country="TH")
            self.assertTrue(res["ok"])
            self.assertEqual(len(res["games"]), 1)
            reloaded = epic_claimer.load_cache(cache_path)
            entry = reloaded["game-1"]
            self.assertEqual(entry["image"], "https://cdn1.epicgames.com/old-cached.jpg")
            self.assertEqual(entry["url"], "https://store.epicgames.com/th/p/old-cached-game")
            self.assertEqual(entry["formatted_price"], "฿499.00")
            self.assertEqual(entry["original_price"], 499.0)
            self.assertEqual(entry["currency"], "THB")

    def test_quick_theme_switch_persists_and_syncs_titlebar(self):
        import settings_gui

        self.assertEqual(epic_claimer.DEFAULT_CONFIG.get("theme"), "dark")
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "config.json")
            orig = dict(epic_claimer.DEFAULT_CONFIG)
            orig["mode"] = "notify_only"
            orig["discord_webhook_url"] = "https://discord.com/api/webhooks/123456789012345678/abcDEF_123456"
            orig["schedule"] = dict(epic_claimer.DEFAULT_SCHEDULE, enabled=True, mode="daily", time="11:30")
            epic_claimer.save_config(orig, cfg_path)

            bridge = settings_gui.SettingsBridge()
            with mock.patch.object(epic_claimer, "CONFIG_FILE", cfg_path), \
                 mock.patch.object(settings_gui, "_apply_native_window_chrome") as mock_chrome:
                res = bridge.save_settings({"theme": "light", "quick_theme_switch": True})
            self.assertTrue(res["ok"])
            self.assertEqual(res["theme"], "light")
            mock_chrome.assert_called_once_with(settings_gui.WINDOW_TITLE, dark=False)
            reloaded = epic_claimer.load_config(cfg_path)
            self.assertEqual(reloaded["theme"], "light")
            self.assertEqual(reloaded["mode"], "notify_only")
            self.assertEqual(reloaded["discord_webhook_url"], orig["discord_webhook_url"])
            self.assertEqual(reloaded["schedule"]["time"], "11:30")

    def test_rich_statuses_offline_cache_and_tray_bridge(self):
        import epic_api
        import settings_gui
        import tray_app

        with tempfile.TemporaryDirectory() as tmp:
            cache_path = os.path.join(tmp, "cache.json")
            epic_claimer.save_cache(
                {
                    "g_owned": {
                        "title": "Owned Game",
                        "claimed": True,
                        "claim_source": "already_owned",
                        "claimed_at": "2026-12-20T10:00:00Z",
                        "original_price": 399.0,
                        "currency": "THB",
                    },
                    "g_failed": {
                        "title": "Captcha Game",
                        "claimed": False,
                        "last_error": "captcha_required",
                        "notified_at": "2026-12-20T10:00:00Z",
                    },
                    "g_missed": {
                        "title": "Missed Game",
                        "claimed": False,
                        "end": "2020-01-01T00:00:00Z",
                        "notified_at": "2020-01-01T00:00:00Z",
                    },
                },
                cache_path,
            )
            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path):
                rows, claimed_count, _ = settings_gui._load_history_rows(lang="th")
            by_id = {r["id"]: r for r in rows}
            self.assertEqual(claimed_count, 1)
            self.assertEqual(by_id["g_owned"]["status"], "already_owned")
            self.assertEqual(by_id["g_failed"]["status"], "failed")
            self.assertEqual(by_id["g_failed"]["error"], "captcha_required")
            self.assertEqual(by_id["g_missed"]["status"], "missed")
            self.assertEqual(settings_gui.compute_total_saved_text(rows, lang="th"), "฿399")

            # Offline cache fallback in get_free_games()
            bridge = settings_gui.SettingsBridge()
            fake_active = [{
                "id": "g_failed",
                "title": "Captcha Game",
                "url": "https://store.epicgames.com/th/p/captcha-game",
                "formatted_price": "฿599.00",
                "original_price": 599.0,
                "currency": "THB",
                "image": "",
                "end": "2026-12-27T16:00:00Z",
            }]
            fake_upcoming = [{
                "id": "up-1",
                "title": "Next Week Mystery",
                "url": "https://store.epicgames.com/p/next-week",
                "formatted_price": "$19.99",
                "image": "",
                "start": "2026-12-28T16:00:00Z",
                "end": "2027-01-04T16:00:00Z",
            }]
            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_api, "fetch_free_games", return_value=(fake_active, fake_upcoming)):
                online_res = bridge.get_free_games(lang="th", country="TH")
            self.assertTrue(online_res["ok"])
            self.assertFalse(online_res["offline"])
            self.assertEqual(online_res["games"][0]["claim_status"], "failed")
            self.assertEqual(online_res["games"][0]["claim_error"], "captcha_required")
            self.assertEqual(online_res["upcoming"][0]["start"], "2026-12-28T16:00:00Z")

            with mock.patch.object(epic_claimer, "CACHE_FILE", cache_path), \
                 mock.patch.object(epic_api, "fetch_free_games", side_effect=RuntimeError("offline")):
                offline_res = bridge.get_free_games(lang="th", country="TH")
            self.assertTrue(offline_res["ok"])
            self.assertTrue(offline_res["offline"])
            self.assertEqual(len(offline_res["games"]), 1)

            with mock.patch.object(tray_app, "is_tray_already_running", side_effect=[False, False, False, False, True, True]), \
                 mock.patch.object(epic_claimer, "_launch_tray_detached") as mock_launch, \
                 mock.patch("settings_gui.time.sleep") as mock_sleep:
                st = bridge.get_tray_status()
                self.assertFalse(st["running"])
                started = bridge.start_tray()
            self.assertTrue(started["ok"])
            self.assertTrue(started["running"])
            mock_launch.assert_called_once()
            self.assertEqual(mock_sleep.call_count, 3)

            iss_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "installer", "EpicAutoClaim.iss")
            with open(iss_path, "r", encoding="utf-8") as fh:
                iss_src = fh.read()
            self.assertIn("Sleep(600);", iss_src)

    def test_proof_screenshot_overlay_and_open_safety(self):
        import browser_cdp
        import settings_gui

        js = browser_cdp._build_proof_overlay_js("✓ CLAIMED · 2026-12-21")
        self.assertIn("ในไลบรารี", js)
        self.assertIn("__epic_claim_proof_badge__", js)
        self.assertIn("Escape", browser_cdp.JS_DISMISS_POST_CLAIM_MODAL)

        bridge = settings_gui.SettingsBridge()
        # Reject path traversal and non-image extensions
        self.assertFalse(bridge.open_screenshot("../config.json")["ok"])
        self.assertFalse(bridge.open_screenshot("nonexistent_proof.png")["ok"])

        with tempfile.TemporaryDirectory() as tmp:
            ss_path = os.path.join(tmp, "claimed_demo_123.png")
            with open(ss_path, "wb") as fh:
                fh.write(b"\x89PNG\r\n\x1a\n")
            with mock.patch.object(epic_claimer, "SCREENSHOT_DIR", tmp), \
                 mock.patch.object(os, "startfile", create=True) as mock_open:
                res = bridge.open_screenshot("claimed_demo_123.png")
            self.assertTrue(res["ok"])
            mock_open.assert_called_once_with(os.path.abspath(ss_path))


if __name__ == "__main__":
    unittest.main()
