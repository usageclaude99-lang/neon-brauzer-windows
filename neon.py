#!/usr/bin/env python3
"""Neon 2: QtWebEngine (Chromium) brauzeri."""
import argparse, html, ipaddress, json, logging, os, re, shlex, shutil, socket, sqlite3, subprocess
import sys, threading, time, urllib.request
from contextlib import contextmanager
from datetime import datetime
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS",
    "--process-per-site --renderer-process-limit=2 "
    "--enable-zero-copy --webrtc-ip-handling-policy=disable_non_proxied_udp")
from pathlib import Path
from PyQt6.QtCore import (
    QEasingCurve, QPropertyAnimation, Qt, QUrl, QTimer, QRectF, QSize, QByteArray, QLocale,
    QFile, QIODevice, QObject, QStandardPaths, pyqtSignal, pyqtSlot,
)
from PyQt6.QtGui import (
    QColor, QPainter, QPen, QShortcut, QKeySequence, QIcon, QCursor, QDesktopServices,
)
from PyQt6.QtWidgets import *
from PyQt6.QtWebEngineCore import *
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtNetwork import (
    QNetworkAccessManager, QNetworkCookieJar, QNetworkReply, QNetworkRequest,
)

APP_DIR = Path(__file__).resolve().parent
ASSETS = APP_DIR / "assets"
if os.name == "nt":
    CACHE = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
    CONF = Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming")
    CACHE /= "NeonBrowser/Cache"
    CONF /= "NeonBrowser"
else:
    CACHE = Path.home() / ".cache/neon-browser"
    CONF = Path.home() / ".config/neon-browser"
for d in (CACHE, CONF): d.mkdir(parents=True, exist_ok=True)
if os.name != "nt":
    os.chmod(CONF, 0o700)
DATABASE = CONF / "browser.sqlite3"
ACCENT = "#fa1e4e"
GAME_ACCENT = "#a78bfa"
PRIVATE_ACCENT = "#5b9cff"
REPORT_URL = "https://github.com/usageclaude99-lang/neon-brauzer/issues/new"
TOR_PROCESS = None
TOR_LOG_PATH = None
TOR_COUNTRY_OPTIONS = {}
TOR_KNOWN_BLOCKED_DOMAINS = set()
TOR_RETRY_ERROR_CODES = {-7, -100, -101, -102, -105, -109, -111, -118, -138}
SNOWFLAKE_BRIDGE = (
    "snowflake 192.0.2.3:1 2B280B23E1107BB62ABFC40DDCC8824814F80A72"
)
MOTION_EFFECTS = (
    Qt.UIEffect.UI_AnimateCombo,
    Qt.UIEffect.UI_AnimateMenu,
    Qt.UIEffect.UI_AnimateToolBox,
    Qt.UIEffect.UI_AnimateTooltip,
    Qt.UIEffect.UI_FadeMenu,
    Qt.UIEffect.UI_FadeTooltip,
)
DEFAULT_MOTION_EFFECTS = None
OPEN_PRIVATE_WINDOWS = set()
OPEN_NORMAL_WINDOWS = set()
ENGINES = {"Google": ("https://www.google.com/search", "q"),
           "Yandex": ("https://yandex.com/search/", "text"),
           "DuckDuckGo": ("https://duckduckgo.com/", "q")}
SEARCH_ENGINE_DOMAINS = {
    QUrl(url).host().removeprefix("www.") for url, _ in ENGINES.values()
}
SITES = {"YouTube": "youtube.com", "Telegram": "web.telegram.org",
         "Discord": "discord.com", "GitHub": "github.com"}
SITE_ICONS = {
    host: ASSETS / f"{name.lower()}.svg"
    for name, host in SITES.items()
}
BACKGROUND_IMAGES = {
    "Neon Glow": ASSETS / "neon-wallpaper.svg",
    "Anime qiz": ASSETS / "anime-girl.png",
    "Koinot": ASSETS / "milky-way.jpg",
    "Okean": ASSETS / "ocean-sunset.jpg",
}
UI_TEXT = {
    "uz": {
        "new_tab": "Yangi tab",
        "new_tab_title": "Neon — yangi tab",
        "private_tab": "Maxfiy tab",
        "private_tab_title": "Neon — Maxfiy tab",
        "private_prefix": "Maxfiy · ",
        "private_badge": "MAXFIY REJIM",
        "game_badge": "O'YIN REJIMI",
        "tor_badge": "TOR · {country}",
        "close": "Yopish (Ctrl+Q)",
        "back": "Orqaga",
        "forward": "Oldinga",
        "refresh": "Yangilash",
        "search_or_address": "Qidiring yoki manzil yozing",
        "normal": "Oddiy",
        "game": "O'yin",
        "normal_tip": "Oddiy rejim",
        "game_tip": "Binafsha tema va nofaol tablarni tez uxlatish",
        "language_tip": "Interfeys: o'zbekcha/inglizcha; veb-sahifalar: tanlangan til",
        "adblock": "Reklama bloklagich (Ctrl+Shift+B)",
        "private": "Yangi maxfiy oyna (Ctrl+Shift+N)",
        "private_short": "Maxfiy",
        "private_window": "Maxfiy oyna",
        "private_status": "Maxfiy rejim · tarix, cookie va sayt ma'lumotlari saqlanmaydi",
        "vpn_settings": "VPN / Tor sozlamalari",
        "tor_window": "Tor oynasini mamlakatni tanlab ochish…",
        "tor_dialog_title": "Tor chiqish mamlakatini tanlang",
        "tor_country_label": "Chiqish mamlakati",
        "tor_auto": "Avtomatik (Tor tanlaydi)",
        "tor_note": "Tor VPN emas va Tor Browser'ning barcha fingerprint himoyalarini bermaydi. To'g'ridan-to'g'ri ulanish bloklansa, sahifa alohida maxfiy Tor oynasida qayta ochiladi; Snowflake o'rnatilgan bo'lsa undan foydalaniladi. Ayrim tarmoqlarda Tor ham bloklangan bo'lishi mumkin.",
        "tor_open": "Tor oynasini ochish",
        "tor_status": "Tor orqali · chiqish mamlakati: {country}",
        "tor_not_installed": "Tor mijozi topilmadi. Tor dasturini o'rnating va qayta urinib ko'ring.",
        "tor_start_failed": "Tor oynasini ishga tushirib bo'lmadi:\n{details}",
        "tor_retry_title": "Tor orqali qayta urinish",
        "tor_retry_status": "Bu sahifa odatiy ulanishda ochilmadi. Snowflake orqali alohida maxfiy Tor oynasida qayta urinilmoqda. Bu biroz vaqt olishi mumkin va saytga qayta kirishingiz kerak bo'lishi mumkin.",
        "tor_retry_standard": "Snowflake mijozi o'rnatilmagan. Sahifa oddiy Tor ulanishi orqali alohida maxfiy oynada qayta ochilmoqda; bloklangan tarmoqlarda bu ishlamasligi mumkin va saytga qayta kirish talab qilinishi mumkin.",
        "tor_retry_error": "Bu sahifa Tor orqali ham ulanmayapti. Internet ulanishi yoki Tor ko'prigi bloklangan bo'lishi mumkin.",
        "tor_retry_missing": "Avtomatik qayta urinish uchun snowflake-pt-client kerak. Arch'da: yay -S snowflake-pt-client",
        "tor_retry_start_failed": "Tor orqali qayta urinishni ishga tushirib bo'lmadi. Tor o'rnatilganini tekshiring.",
        "local_network_error": "Mahalliy yoki ichki tarmoq manzili ochilmadi. Maxfiy manzillarni Tor orqali qayta yo'naltirmaymiz.",
        "network_unavailable": "Internet ulanishi uzildi yoki o'zgardi. Tarmoqqa qayta ulanganingizdan keyin sahifani yangilang.",
        "tor_retry_form": "Shakl yuborilgani uchun so'rov Tor orqali avtomatik takrorlanmadi; ma'lumotlaringizni qayta yubormaslik uchun uni qo'lda tekshiring.",
        "tor_memory_status": "Bu domen shu sessiyada Tor orqali ochishga muhtoj bo'lgan. U alohida maxfiy Tor oynasida ochilmoqda; qayta kirishingiz kerak bo'lishi mumkin.",
        "tor_memory_standard": "Bu domen shu sessiyada Tor orqali ochishga muhtoj bo'lgan. Snowflake mavjud emas, shuning uchun oddiy Tor oynasi ochilmoqda.",
        "tor_memory_count": "Tor uchun eslab qolingan domenlar: {count}",
        "tor_memory_note": "Yo'nalish xotirasi faqat domenlarni saqlaydi; URL, cookie va tarix saqlanmaydi.",
        "tor_memory_clear": "Eslab qolingan Tor yo'nalishlarini tozalash",
        "tor_memory_cleared": "{count} ta eslab qolingan domen tozalandi.",
        "suspend_inactive": "Nofaol tablarni hozir uxlatish",
        "tabs_suspended": "{count} ta nofaol tab uxlatildi · tablar yopilmadi",
        "no_tabs_to_suspend": "Uxlatish uchun nofaol tab yo'q",
        "new_window": "Yangi oyna",
        "settings_section": "Sozlamalar",
        "history": "Ko'rish tarixi",
        "history_search": "Tarixdan qidirish",
        "history_open": "Ochish",
        "history_delete": "Tanlanganni o'chirish",
        "history_clear": "Tarixni tozalash",
        "history_empty": "Tarix bo'sh",
        "history_clear_confirm": "Barcha ko'rish tarixini o'chirmoqchimisiz?",
        "downloads_manager": "Yuklab olishlar",
        "download_open": "Ochish",
        "download_show_folder": "Jildni ko'rsatish",
        "download_pause": "To'xtatish",
        "download_resume": "Davom ettirish",
        "download_remove": "Ro'yxatdan olib tashlash",
        "download_delete_file": "Faylni o'chirish",
        "download_no_selection": "Avval yuklamani tanlang.",
        "download_empty": "Yuklamalar yo'q",
        "download_not_complete": "Fayl hali to'liq yuklanmagan.",
        "download_open_failed": "Faylni ochib bo'lmadi.",
        "download_folder_failed": "Fayl jildini ochib bo'lmadi.",
        "download_delete_confirm": "Yuklama yozuvi va faylni diskdan o'chirasizmi?",
        "download_cannot_resume": "Bu yuklamani davom ettirib bo'lmaydi.",
        "download_pause_before_remove": "Avval yuklamani to'xtating.",
        "download_state_in_progress": "Yuklanmoqda",
        "download_state_interrupted": "Uzilgan",
        "download_state_paused": "To'xtatilgan",
        "download_state_failed": "Xatolik",
        "download_state_completed": "Tugallandi",
        "password_manager": "Parol menejeri",
        "password_add": "Parol qo'shish",
        "password_save": "Saqlash",
        "password_not_now": "Hozir emas",
        "save_password_prompt": "{host} sayti uchun {username} parolini saqlaysizmi?",
        "password_fill": "Tanlangan parolni to'ldirish",
        "password_delete": "Tanlanganni o'chirish",
        "password_host": "Sayt domeni",
        "password_username": "Foydalanuvchi nomi",
        "password_value": "Parol",
        "password_saved": "Parol xavfsiz kalitxonaga saqlandi.",
        "password_error": "Parolni saqlash yoki o'chirishda xatolik yuz berdi.",
        "password_fill_host": "Parolni faqat saqlangan sayt ochiq bo'lganda to'ldirish mumkin.",
        "password_no_selection": "Avval yozuvni tanlang.",
        "password_fields_required": "Domen, foydalanuvchi nomi va parolni kiriting.",
        "secret_service_missing": "Xavfsiz parol ombori mavjud emas yoki ishlamayapti.",
        "tools_section": "Asboblar va amallar",
        "zoom": "Masshtab",
        "fullscreen": "To'liq ekran",
        "exit": "Chiqish",
        "about": "Neon haqida",
        "about_message": "Neon — Qt WebEngine asosidagi brauzer. Faol bo'lmagan tablar 5 daqiqadan so'ng uyquga o'tadi.",
        "settings": "Sozlamalar",
        "home": "Bosh sahifa",
        "engine_menu": "Qidiruv tizimi",
        "backgrounds_menu": "Fon rasmlarini ko'rish…",
        "neon_background": "Neon",
        "download_title": "Yuklab olish",
        "download_progress": "{name} · {percent}%",
        "download_progress_unknown": "{name} · {received} bayt",
        "download_failed": "Yuklab olishda xatolik: {name}\n{error}",
        "custom_background_menu": "O'z rasmimni tanlash…",
        "report_problem": "Muammo haqida xabar berish (GitHub)",
        "report_open_failed": "GitHub sahifasini ochib bo'lmadi. Havolani qo'lda oching: {url}",
        "background_dialog": "Fon rasmini tanlang",
        "select": "Tanlash",
        "cancel": "Bekor qilish",
        "file_dialog": "Fon rasmi",
        "image_filter": "Rasm (*.png *.jpg *.jpeg *.webp *.gif)",
        "image_copy_failed": "Rasmni nusxalab bo'lmadi: {error}",
        "search_placeholder": "{engine} orqali qidiring",
        "anime_background": "Anime qiz",
        "space_background": "Koinot",
        "ocean_background": "Okean",
        "game_status": "O'yin rejimi · faol bo'lmagan tablar 5 daqiqada uxlatiladi",
        "normal_status": "Oddiy rejim · faol bo'lmagan tablar 5 daqiqada uxlatiladi",
        "tab_tooltip": "Yangi tab (Ctrl+T)",
    },
    "en": {
        "new_tab": "New tab",
        "new_tab_title": "Neon — New tab",
        "private_tab": "Private tab",
        "private_tab_title": "Neon — Private tab",
        "private_prefix": "Private · ",
        "private_badge": "PRIVATE BROWSING",
        "game_badge": "GAME MODE",
        "tor_badge": "TOR · {country}",
        "close": "Close (Ctrl+Q)",
        "back": "Back",
        "forward": "Forward",
        "refresh": "Reload",
        "search_or_address": "Search or enter an address",
        "normal": "Normal",
        "game": "Game",
        "normal_tip": "Normal mode",
        "game_tip": "Gaming theme and quick inactive-tab suspension",
        "language_tip": "Interface: English/Uzbek; websites: selected language",
        "adblock": "Ad blocker (Ctrl+Shift+B)",
        "private": "New private window (Ctrl+Shift+N)",
        "private_short": "Incognito",
        "private_window": "Private Window",
        "private_status": "Private browsing · history, cookies, and site data aren't saved",
        "vpn_settings": "VPN / Tor settings",
        "tor_window": "Open a Tor window by country…",
        "tor_dialog_title": "Choose a Tor exit country",
        "tor_country_label": "Exit country",
        "tor_auto": "Automatic (Tor chooses)",
        "tor_note": "Tor is not a VPN and this does not add all Tor Browser fingerprinting protections. If a direct connection is blocked, Neon retries the page in a separate private Tor window; it uses Snowflake when installed. Tor may also be blocked on some networks.",
        "tor_open": "Open Tor window",
        "tor_status": "Using Tor · exit country: {country}",
        "tor_not_installed": "Tor client not found. Install Tor and try again.",
        "tor_start_failed": "Could not start the Tor window:\n{details}",
        "tor_retry_title": "Retry through Tor",
        "tor_retry_status": "This page did not open over the direct connection. Retrying in a separate private Tor window through Snowflake. This may take a while, and you may need to sign in again.",
        "tor_retry_standard": "The Snowflake client is not installed. Retrying in a separate private window over standard Tor; this may not work on censored networks, and you may need to sign in again.",
        "tor_retry_error": "This page also failed through Tor. The network connection or Tor bridge may be blocked.",
        "tor_retry_missing": "Automatic retry requires snowflake-pt-client. On Arch: yay -S snowflake-pt-client",
        "tor_retry_start_failed": "Could not start the Tor retry. Check that the Tor client is installed.",
        "local_network_error": "This local or private-network address could not be reached. Private addresses are never retried through Tor.",
        "network_unavailable": "The internet connection was interrupted or changed. Reconnect, then reload the page.",
        "tor_retry_form": "This submitted form was not automatically replayed through Tor. Review it manually to avoid resending data.",
        "tor_memory_status": "This host needed Tor during this session. Opening it in a separate private Tor window; you may need to sign in again.",
        "tor_memory_standard": "This host needed Tor during this session. Snowflake is unavailable, so opening a standard Tor window.",
        "tor_memory_count": "Domains remembered for Tor: {count}",
        "tor_memory_note": "Route memory retains only hostnames for this session—not URLs, cookies, or history.",
        "tor_memory_clear": "Clear remembered Tor routes",
        "tor_memory_cleared": "Cleared {count} remembered domain(s).",
        "suspend_inactive": "Sleep inactive tabs now",
        "tabs_suspended": "Suspended {count} inactive tab(s) · tabs remain open",
        "no_tabs_to_suspend": "No inactive tabs to suspend",
        "new_window": "New window",
        "settings_section": "Settings",
        "history": "Browsing history",
        "history_search": "Search history",
        "history_open": "Open",
        "history_delete": "Delete selected",
        "history_clear": "Clear history",
        "history_empty": "No browsing history",
        "history_clear_confirm": "Clear all browsing history?",
        "downloads_manager": "Downloads",
        "download_open": "Open",
        "download_show_folder": "Show in folder",
        "download_pause": "Pause",
        "download_resume": "Resume",
        "download_remove": "Remove from list",
        "download_delete_file": "Delete file",
        "download_no_selection": "Select a download first.",
        "download_empty": "No downloads",
        "download_not_complete": "This file has not finished downloading.",
        "download_open_failed": "Could not open the file.",
        "download_folder_failed": "Could not open the containing folder.",
        "download_delete_confirm": "Remove the download record and delete its file?",
        "download_cannot_resume": "This download cannot be resumed.",
        "download_pause_before_remove": "Pause the download first.",
        "download_state_in_progress": "Downloading",
        "download_state_interrupted": "Interrupted",
        "download_state_paused": "Paused",
        "download_state_failed": "Failed",
        "download_state_completed": "Completed",
        "password_manager": "Password manager",
        "password_add": "Add password",
        "password_save": "Save",
        "password_not_now": "Not now",
        "save_password_prompt": "Save the password for {username} on {host}?",
        "password_fill": "Fill selected password",
        "password_delete": "Delete selected",
        "password_host": "Website domain",
        "password_username": "Username",
        "password_value": "Password",
        "password_saved": "Password saved to the secure keyring.",
        "password_error": "Could not save or delete the password.",
        "password_fill_host": "A password can only be filled while its saved website is open.",
        "password_no_selection": "Select an entry first.",
        "password_fields_required": "Enter a domain, username, and password.",
        "secret_service_missing": "The secure password store is unavailable or not working.",
        "tools_section": "Tools and actions",
        "zoom": "Zoom",
        "fullscreen": "Full screen",
        "exit": "Exit",
        "about": "About Neon",
        "about_message": "Neon is a Qt WebEngine browser. Inactive tabs are suspended after five minutes.",
        "settings": "Settings",
        "home": "Home",
        "engine_menu": "Search engine",
        "backgrounds_menu": "Browse backgrounds…",
        "neon_background": "Neon",
        "download_title": "Download",
        "download_progress": "{name} · {percent}%",
        "download_progress_unknown": "{name} · {received} bytes",
        "download_failed": "Download error: {name}\n{error}",
        "custom_background_menu": "Choose my own image…",
        "report_problem": "Report a problem (GitHub)",
        "report_open_failed": "Could not open GitHub. Open this link manually: {url}",
        "background_dialog": "Choose a background",
        "select": "Select",
        "cancel": "Cancel",
        "file_dialog": "Background image",
        "image_filter": "Images (*.png *.jpg *.jpeg *.webp *.gif)",
        "image_copy_failed": "Could not copy the image: {error}",
        "search_placeholder": "Search with {engine}",
        "anime_background": "Anime girl",
        "space_background": "Space",
        "ocean_background": "Ocean",
        "game_status": "Game mode · inactive tabs sleep after 5 minutes",
        "normal_status": "Normal mode · inactive tabs sleep after 5 minutes",
        "tab_tooltip": "New tab (Ctrl+T)",
    },
}


@contextmanager
def open_database():
    connection = sqlite3.connect(DATABASE, timeout=5)
    try:
        if os.name != "nt":
            os.chmod(DATABASE, 0o600)
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS history ("
            "id INTEGER PRIMARY KEY, url TEXT NOT NULL, title TEXT NOT NULL, visited_at INTEGER NOT NULL)")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS credentials ("
            "id INTEGER PRIMARY KEY, host TEXT NOT NULL, username TEXT NOT NULL, "
            "UNIQUE(host, username))")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS downloads ("
            "id INTEGER PRIMARY KEY, url TEXT NOT NULL, referer TEXT NOT NULL DEFAULT '', "
            "destination TEXT NOT NULL, etag TEXT NOT NULL DEFAULT '', "
            "last_modified TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT 'in_progress', "
            "created_at INTEGER NOT NULL DEFAULT 0, finished_at INTEGER)")
        download_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(downloads)")
        }
        if "created_at" not in download_columns:
            connection.execute(
                "ALTER TABLE downloads ADD COLUMN created_at INTEGER NOT NULL DEFAULT 0")
        if "finished_at" not in download_columns:
            connection.execute("ALTER TABLE downloads ADD COLUMN finished_at INTEGER")
        connection.execute(
            "UPDATE downloads SET created_at = ? WHERE created_at = 0",
            (int(time.time()),))
        yield connection
        connection.commit()
    finally:
        connection.close()


def secret_tool(operation, host, username, secret=None):
    if os.name == "nt":
        try:
            from keyring.backends.Windows import WinVaultKeyring
            from keyring.errors import PasswordDeleteError
        except ImportError as error:
            raise RuntimeError(
                "Windows Credential Manager support is unavailable.") from error

        keyring = WinVaultKeyring()
        service = f"Neon Browser: {host}"
        if operation == "store":
            if secret is None:
                raise ValueError("A password is required for storage.")
            keyring.set_password(service, username, secret)
            return ""
        if operation == "lookup":
            return keyring.get_password(service, username) or ""
        if operation == "clear":
            try:
                keyring.delete_password(service, username)
            except PasswordDeleteError:
                pass
            return ""
        raise ValueError(f"Unsupported password store operation: {operation}")

    command = ["secret-tool", operation]
    if operation == "store":
        command.append("--label=Neon Browser")
    command.extend(("application", "neon-browser", "host", host, "username", username))
    try:
        result = subprocess.run(
            command, input=secret, text=True, capture_output=True, check=True)
    except FileNotFoundError as error:
        raise RuntimeError("secret-tool is not installed.") from error
    except subprocess.CalledProcessError as error:
        details = error.stderr.strip() or error.stdout.strip()
        raise RuntimeError(details or "Secret Service request failed.") from error
    return result.stdout.removesuffix("\n")


def password_capture_source():
    resource = QFile(":/qtwebchannel/qwebchannel.js")
    if not resource.open(QIODevice.OpenModeFlag.ReadOnly):
        raise RuntimeError("Could not load Qt WebChannel's JavaScript resource.")
    try:
        web_channel_source = bytes(resource.readAll()).decode("utf-8")
    finally:
        resource.close()
    return web_channel_source + "\n;\n" + """
(() => {
    if (typeof qt === "undefined" || !qt.webChannelTransport) return;
    new QWebChannel(qt.webChannelTransport, channel => {
    const bridge = channel.objects.passwordBridge;
    const visible = field => field.getClientRects().length > 0 && !field.disabled;
    document.addEventListener("submit", event => {
        const form = event.target;
        if (!(form instanceof HTMLFormElement)) return;
        if (form.method.toLowerCase() === "get") return;
        const passwords = [...form.querySelectorAll('input[type="password"]')]
            .filter(visible);
        const passwordField = passwords.find(field => field.autocomplete === "new-password")
            || passwords.find(field => field.autocomplete === "current-password")
            || passwords[0];
        if (!passwordField || !passwordField.value) return;
        const fields = [...form.querySelectorAll("input")]
            .filter(field => visible(field) && field.type !== "password");
        const usernameField = fields.find(field => field.autocomplete === "username")
            || fields.find(field => field.type === "email")
            || fields.find(field => /user|login|email/i.test(field.name + " " + field.id))
            || fields.find(field => ["text", "tel"].includes(field.type));
        const username = usernameField ? usernameField.value : "";
        if (!username) return;
        bridge.saveCredentials(location.hostname, username, passwordField.value);
    }, true);
    });
})();
"""


class TorStartupError(RuntimeError):
    pass


def tor_country_options(language):
    if language in TOR_COUNTRY_OPTIONS:
        return TOR_COUNTRY_OPTIONS[language]
    countries = {}
    for locale in QLocale.matchingLocales(
            QLocale.Language.AnyLanguage, QLocale.Script.AnyScript, QLocale.Country.AnyCountry):
        parts = locale.name().rsplit("_", 1)
        if len(parts) != 2 or len(parts[1]) != 2 or not parts[1].isalpha():
            continue
        code = parts[1].upper()
        name = QLocale.countryToString(locale.country())
        preferred_language = parts[0].lower() == language
        if preferred_language:
            name = locale.nativeTerritoryName() or name
        if name and (code not in countries or preferred_language):
            countries[code] = name
    options = sorted(countries.items(), key=lambda item: item[1].casefold())
    TOR_COUNTRY_OPTIONS[language] = options
    return options


def reserve_tor_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def configure_tor_proxy(port):
    flags = shlex.split(os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", ""))
    proxy_flags = ("--proxy-server", "--proxy-bypass-list", "--proxy-pac-url")
    flags = [flag for flag in flags
             if not flag.startswith(proxy_flags)]
    flags.append(f"--proxy-server=socks5://127.0.0.1:{port}")
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = shlex.join(flags)


def is_public_web_url(url):
    parsed = QUrl(url)
    if parsed.scheme().lower() not in ("http", "https"):
        return False
    host = parsed.host().lower().rstrip(".")
    if (not host or host == "localhost" or "." not in host
            or host.endswith((".localhost", ".local", ".lan", ".home", ".internal",
                              ".test", ".example", ".invalid"))):
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        return True


def tor_log_excerpt(path):
    try:
        return "\n".join(path.read_text(errors="replace").splitlines()[-8:])
    except OSError as error:
        return f"Tor log could not be read: {error}"


def stop_tor():
    global TOR_PROCESS, TOR_LOG_PATH
    process, log_path = TOR_PROCESS, TOR_LOG_PATH
    TOR_PROCESS = TOR_LOG_PATH = None
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    if log_path is not None:
        log_path.unlink(missing_ok=True)


def start_tor(country, port, transport="standard"):
    global TOR_PROCESS, TOR_LOG_PATH
    executable = shutil.which("tor")
    if executable is None:
        raise TorStartupError("Tor is not installed. Install the Tor client and try again.")
    if transport not in ("standard", "snowflake"):
        raise TorStartupError(f"Unsupported Tor transport: {transport}")
    snowflake_client = None
    if transport == "snowflake":
        snowflake_client = shutil.which("snowflake-pt-client")
        if snowflake_client is None:
            raise TorStartupError(
                "Snowflake bridge helper not found. Install snowflake-pt-client and try again.")
    if TOR_PROCESS is not None:
        raise TorStartupError("A Tor client is already running in this window.")

    if transport == "snowflake":
        data_directory = CACHE / "tor-state" / transport / country / str(os.getpid())
    else:
        data_directory = CACHE / "tor-state" / country
    log_directory = CACHE / "tor-logs"
    try:
        data_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if os.name != "nt":
            os.chmod(data_directory, 0o700)
        log_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if os.name != "nt":
            os.chmod(log_directory, 0o700)
        empty_config = data_directory / "empty-torrc"
        empty_config.touch(exist_ok=True)
    except OSError as error:
        raise TorStartupError(f"Could not prepare Tor state: {error}") from error
    log_path = log_directory / f"tor-{transport}-{country}-{os.getpid()}.log"
    command = [
        executable,
        "--defaults-torrc", str(empty_config),
        "--torrc-file", str(empty_config),
        "--DataDirectory", str(data_directory),
        "--SocksPort", f"127.0.0.1:{port}",
        "--ClientOnly", "1",
        "--SafeLogging", "1",
        "--Log", "notice stdout",
    ]
    if country != "auto":
        command.extend(["--ExitNodes", f"{{{country.lower()}}}", "--StrictNodes", "1"])
    if transport == "snowflake":
        command.extend([
            "--UseBridges", "1",
            "--ClientTransportPlugin", f"snowflake exec {snowflake_client}",
            "--Bridge", SNOWFLAKE_BRIDGE,
        ])
    try:
        with log_path.open("w") as log_file:
            process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=log_file,
                stderr=subprocess.STDOUT, close_fds=True, start_new_session=True)
    except OSError as error:
        log_path.unlink(missing_ok=True)
        raise TorStartupError(f"Could not start Tor: {error}") from error

    TOR_PROCESS, TOR_LOG_PATH = process, log_path
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            details = tor_log_excerpt(log_path)
            stop_tor()
            raise TorStartupError(f"Tor exited during startup.\n{details}")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                return
        except OSError:
            time.sleep(0.1)
    details = tor_log_excerpt(log_path)
    stop_tor()
    raise TorStartupError(f"Tor did not open its local SOCKS port.\n{details}")
LEGACY_BACKGROUNDS = {
    "Neon": "Anime qiz",
    "Kosmos": "Koinot",
    "Shafaq": "Okean",
    "Zumrad": "Anime qiz",
}
DEFAULT_BACKGROUND = "Neon Glow"
COSMETIC = """(function(){const s=document.createElement('style');
s.textContent='ins.adsbygoogle,[id^="div-gpt-ad"],.ad-banner,ytd-ad-slot-renderer,#masthead-ad{display:none!important}';
document.documentElement.appendChild(s);
if(location.hostname.endsWith('youtube.com'))setInterval(()=>{const v=document.querySelector('.ad-showing video');
if(v&&isFinite(v.duration))v.currentTime=v.duration;
document.querySelector('.ytp-skip-ad-button,.ytp-ad-skip-button-modern')?.click()},700)})();"""


class AdBlocker(QWebEngineUrlRequestInterceptor):
    def __init__(self, allow_remote_update=True):
        super().__init__()
        self.enabled = True
        self.allow_remote_update = allow_remote_update
        self.accept_language = "en"
        self.allowed_hosts = {"duckduckgo.com", "duck.com"}
        self.domains = {"doubleclick.net", "googlesyndication.com", "googleadservices.com",
                        "adnxs.com", "taboola.com", "outbrain.com", "mc.yandex.ru", "an.yandex.ru"}
        threading.Thread(target=self.load, daemon=True).start()

    def load(self):
        f = CACHE / "hosts.txt"
        try:
            if not f.exists():
                if not self.allow_remote_update:
                    return
                f.write_bytes(urllib.request.urlopen(
                    "https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts", timeout=30).read())
            self.domains = self.domains | {p[1] for p in map(str.split, f.read_text(errors="ignore").splitlines())
                                           if len(p) > 1 and p[0] == "0.0.0.0"}
        except OSError as e:
            logging.getLogger(__name__).warning("Ad filter could not be loaded: %s", e)

    def interceptRequest(self, info):
        info.setHttpHeader(QByteArray(b"Accept-Language"),
                           QByteArray((self.accept_language + ",*;q=0.5").encode()))
        if not self.enabled or info.resourceType() == QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame:
            return
        host = info.requestUrl().host().lower().rstrip(".")
        if any(host == allowed or host.endswith("." + allowed) for allowed in self.allowed_hosts):
            return
        p = host.split(".")
        if any(".".join(p[i:]) in self.domains for i in range(len(p) - 1)):
            info.block(True)


class BrowserPage(QWebEnginePage):
    def __init__(self, view, profile):
        super().__init__(profile, view)
        self.browser_view = view
        self.password_bridge = PasswordBridge(view, self)
        self.web_channel = QWebChannel(self)
        self.web_channel.registerObject("passwordBridge", self.password_bridge)
        self.setWebChannel(
            self.web_channel, QWebEngineScript.ScriptWorldId.ApplicationWorld)

    def acceptNavigationRequest(self, url, navigation_type, is_main_frame):
        if is_main_frame:
            is_internal_status_page = (
                self.browser_view.internal_status_page_pending
                and url.scheme().lower() in ("about", "data"))
            host = url.host().lower().rstrip(".")
            home_search = self.browser_view.home and any(
                host == domain or host.endswith("." + domain)
                for domain in SEARCH_ENGINE_DOMAINS)
            if is_internal_status_page:
                self.browser_view.internal_status_page_pending = False
            elif navigation_type != QWebEnginePage.NavigationType.NavigationTypeRedirect:
                self.browser_view.failed_url = None
                self.browser_view.pending_tor_url = None
                self.browser_view.pending_status_message = None
                self.browser_view.tor_fallback_attempted = False
                self.browser_view.remembered_tor_route_pending = False
                self.browser_view.internal_status_page_pending = False
                self.browser_view.form_submission_in_progress = (
                    navigation_type == QWebEnginePage.NavigationType.NavigationTypeFormSubmitted
                    or home_search)
            if (not self.browser_view.form_submission_in_progress
                    and self.browser_view.win.should_route_known_url(self.browser_view, url)):
                return False
        return super().acceptNavigationRequest(url, navigation_type, is_main_frame)


class PasswordBridge(QObject):
    credentialsSubmitted = pyqtSignal(object, str, str, str)

    def __init__(self, view, parent):
        super().__init__(parent)
        self.view = view
        self.credentialsSubmitted.connect(
            view.win.offer_password_save, Qt.ConnectionType.QueuedConnection)

    @pyqtSlot(str, str, str)
    def saveCredentials(self, host, username, password):
        self.credentialsSubmitted.emit(self.view, host, username, password)


class ResumableDownloadManager(QObject):
    progressChanged = pyqtSignal(str, int, int)
    downloadFailed = pyqtSignal(str, str)

    def __init__(self, profile, parent):
        super().__init__(parent)
        self.profile = profile
        self.active = {}
        self._shutting_down = False
        self.network = QNetworkAccessManager(self)
        self.network.setRedirectPolicy(
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
        self.network.setTransferTimeout(60_000)
        self.cookie_jar = QNetworkCookieJar(self.network)
        self.network.setCookieJar(self.cookie_jar)
        cookie_store = profile.cookieStore()
        cookie_store.cookieAdded.connect(self.cookie_jar.insertCookie)
        cookie_store.cookieRemoved.connect(self.cookie_jar.deleteCookie)
        cookie_store.loadAllCookies()
        self.sync_timer = QTimer(self, interval=2000, timeout=self.sync_active_files)
        self.sync_timer.start()
        app = QApplication.instance()
        app.aboutToQuit.connect(self.prepare_shutdown)
        QTimer.singleShot(1500, self.resume_pending_downloads)

    @staticmethod
    def safe_filename(name):
        name = name.replace("\\", "/").rsplit("/", 1)[-1].replace("\x00", "").strip()
        return name if name not in ("", ".", "..") else "download"

    @staticmethod
    def download_directory():
        location = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DownloadLocation)
        return Path(location or (Path.home() / "Downloads"))

    def unique_destination(self, directory, filename):
        directory.mkdir(parents=True, exist_ok=True)
        name = self.safe_filename(filename)
        path = Path(name)
        stem, suffix = path.stem, path.suffix
        index = 0
        while True:
            candidate_name = name if index == 0 else f"{stem} ({index}){suffix}"
            candidate = directory / candidate_name
            part = Path(f"{candidate}.part")
            reserved = any(item["destination"] == candidate for item in self.active.values())
            if not candidate.exists() and not part.exists() and not reserved:
                return candidate
            index += 1

    def handle_download_requested(self, download):
        url = download.url()
        if (download.isSavePageDownload()
                or url.scheme().lower() not in ("http", "https")):
            download.accept()
            return
        referer = download.page().url().toString() if download.page() else ""
        try:
            row_id, destination = self.create_download(
                url.toString(), download.suggestedFileName(), referer)
        except (OSError, sqlite3.Error) as error:
            self.downloadFailed.emit(download.suggestedFileName(), str(error))
            download.accept()
            return
        download.cancel()
        self.start_download(row_id, url.toString(), referer, str(destination), "", "")

    def create_download(self, url, filename, referer=""):
        destination = self.unique_destination(self.download_directory(), filename)
        with open_database() as connection:
            cursor = connection.execute(
                "INSERT INTO downloads (url, referer, destination, state, created_at) "
                "VALUES (?, ?, ?, 'in_progress', ?)",
                (url, referer, str(destination), int(time.time())))
            row_id = cursor.lastrowid
        return row_id, destination

    def resume_pending_downloads(self):
        if self._shutting_down:
            return
        try:
            with open_database() as connection:
                downloads = connection.execute(
                    "SELECT id, url, referer, destination, etag, last_modified "
                    "FROM downloads WHERE state IN ('in_progress', 'interrupted') "
                    "ORDER BY id").fetchall()
        except (OSError, sqlite3.Error) as error:
            self.downloadFailed.emit("", str(error))
            return
        for row_id, url, referer, destination, etag, last_modified in downloads:
            final_path = Path(destination)
            part_path = Path(f"{destination}.part")
            if final_path.is_file() and not part_path.exists():
                try:
                    self.mark_completed(row_id)
                except (OSError, sqlite3.Error) as error:
                    self.downloadFailed.emit(final_path.name, str(error))
                continue
            self.start_download(
                row_id, url, referer, destination, etag, last_modified)

    def start_download(
            self, row_id, url, referer, destination, etag, last_modified, retry_count=0):
        if self._shutting_down or row_id in self.active:
            return
        final_path = Path(destination)
        part_path = Path(f"{destination}.part")
        try:
            final_path.parent.mkdir(parents=True, exist_ok=True)
            if final_path.exists() and not part_path.exists():
                self.mark_completed(row_id)
                return
            if final_path.exists():
                new_path = self.unique_destination(final_path.parent, final_path.name)
                new_part = Path(f"{new_path}.part")
                with open_database() as connection:
                    connection.execute(
                        "UPDATE downloads SET destination = ? WHERE id = ?",
                        (str(new_path), row_id))
                part_path.replace(new_part)
                final_path, part_path = new_path, new_part
            offset = part_path.stat().st_size if part_path.exists() else 0
            request = QNetworkRequest(QUrl(url))
            request.setRawHeader(b"Accept-Encoding", b"identity")
            user_agent = self.profile.httpUserAgent()
            if user_agent:
                request.setRawHeader(b"User-Agent", user_agent.encode())
            if referer:
                request.setRawHeader(b"Referer", referer.encode())
            if offset:
                request.setRawHeader(b"Range", f"bytes={offset}-".encode())
                validator = etag or last_modified
                if validator:
                    request.setRawHeader(b"If-Range", validator.encode())
            reply = self.network.get(request)
        except (OSError, sqlite3.Error, ValueError) as error:
            self.downloadFailed.emit(final_path.name, str(error))
            return
        transfer = {
            "id": row_id, "url": url, "referer": referer,
            "destination": final_path, "part": part_path,
            "etag": etag, "last_modified": last_modified, "offset": offset,
            "reply": reply, "file": None, "headers_ready": False,
            "status": None, "expected_total": None, "retry_zero": False,
            "complete_from_part": False, "retry_count": retry_count,
            "invalid_range": False, "received": offset, "user_paused": False,
        }
        self.active[row_id] = transfer
        reply.metaDataChanged.connect(lambda item=transfer: self.prepare_response(item))
        reply.readyRead.connect(lambda item=transfer: self.read_response(item))
        reply.finished.connect(lambda item=transfer: self.finish_response(item))
        self.progressChanged.emit(final_path.name, offset, -1)

    def pause_download(self, row_id):
        transfer = self.active.get(row_id)
        if transfer is None:
            return False
        try:
            with open_database() as connection:
                connection.execute(
                    "UPDATE downloads SET state = 'paused' WHERE id = ?", (row_id,))
        except (OSError, sqlite3.Error) as error:
            self.downloadFailed.emit(transfer["destination"].name, str(error))
            return False
        transfer["user_paused"] = True
        transfer["reply"].abort()
        return True

    def resume_download(self, row_id):
        try:
            with open_database() as connection:
                row = connection.execute(
                    "SELECT url, referer, destination, etag, last_modified, state "
                    "FROM downloads WHERE id = ?", (row_id,)).fetchone()
                if not row or row[5] not in ("paused", "interrupted", "failed"):
                    return False
                connection.execute(
                    "UPDATE downloads SET state = 'in_progress', finished_at = NULL "
                    "WHERE id = ?", (row_id,))
        except (OSError, sqlite3.Error) as error:
            self.downloadFailed.emit("", str(error))
            return False
        self.start_download(row_id, *row[:5])
        return True

    def prepare_response(self, transfer):
        if transfer["headers_ready"]:
            return
        reply = transfer["reply"]
        status_value = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        if status_value is None:
            return
        status = int(status_value)
        if 300 <= status < 400:
            return
        transfer["status"] = status
        if status == 416 and transfer["offset"]:
            content_range = bytes(reply.rawHeader(b"Content-Range")).decode(
                "ascii", errors="ignore")
            match = re.fullmatch(r"bytes \*/(\d+)", content_range.strip())
            if match and int(match.group(1)) == transfer["offset"]:
                transfer["complete_from_part"] = True
            elif transfer["retry_count"] == 0:
                transfer["retry_zero"] = True
            else:
                transfer["invalid_range"] = True
            transfer["headers_ready"] = True
            reply.abort()
            return
        if status not in (200, 206):
            transfer["headers_ready"] = True
            return
        content_range = bytes(reply.rawHeader(b"Content-Range")).decode(
            "ascii", errors="ignore")
        range_match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+|\*)",
                                   content_range.strip())
        offset = transfer["offset"]
        if status == 206 and (not range_match or int(range_match.group(1)) != offset):
            if transfer["retry_count"] == 0:
                transfer["retry_zero"] = True
            else:
                transfer["invalid_range"] = True
            transfer["headers_ready"] = True
            reply.abort()
            return
        if status == 200 and offset:
            transfer["offset"] = 0
            transfer["etag"] = ""
            transfer["last_modified"] = ""
        if range_match and range_match.group(3) != "*":
            transfer["expected_total"] = int(range_match.group(3))
        else:
            content_length = reply.header(QNetworkRequest.KnownHeaders.ContentLengthHeader)
            if content_length is not None:
                transfer["expected_total"] = int(content_length) + transfer["offset"]
        mode = "ab" if status == 206 and transfer["offset"] else "wb"
        try:
            transfer["file"] = open(transfer["part"], mode, buffering=0)
        except OSError as error:
            transfer["headers_ready"] = True
            self.downloadFailed.emit(transfer["destination"].name, str(error))
            reply.abort()
            return
        transfer["etag"] = bytes(reply.rawHeader(b"ETag")).decode(
            "latin-1", errors="ignore")
        transfer["last_modified"] = bytes(reply.rawHeader(b"Last-Modified")).decode(
            "latin-1", errors="ignore")
        transfer["headers_ready"] = True
        try:
            with open_database() as connection:
                connection.execute(
                    "UPDATE downloads SET etag = ?, last_modified = ?, state = 'in_progress' "
                    "WHERE id = ?",
                    (transfer["etag"], transfer["last_modified"], transfer["id"]))
        except (OSError, sqlite3.Error) as error:
            self.downloadFailed.emit(transfer["destination"].name, str(error))

    def read_response(self, transfer):
        if self._shutting_down or not transfer["reply"].isOpen():
            return
        if not transfer["headers_ready"]:
            self.prepare_response(transfer)
        data = bytes(transfer["reply"].readAll())
        output = transfer["file"]
        if not data or output is None:
            return
        try:
            output.write(data)
        except OSError as error:
            self.downloadFailed.emit(transfer["destination"].name, str(error))
            transfer["reply"].abort()
            return
        transfer["received"] += len(data)
        self.progressChanged.emit(
            transfer["destination"].name, transfer["received"],
            transfer["expected_total"] or -1)

    def finish_response(self, transfer):
        row_id = transfer["id"]
        reply = transfer["reply"]
        if self._shutting_down:
            self.close_transfer_file(transfer)
            self.active.pop(row_id, None)
            reply.deleteLater()
            return
        if transfer["user_paused"]:
            self.close_transfer_file(transfer)
            self.active.pop(row_id, None)
            reply.deleteLater()
            self.emit_idle_if_needed()
            return
        if transfer["retry_zero"]:
            self.close_transfer_file(transfer)
            try:
                transfer["part"].write_bytes(b"")
                with open_database() as connection:
                    connection.execute(
                        "UPDATE downloads SET etag = '', last_modified = '', "
                        "state = 'in_progress' WHERE id = ?", (row_id,))
            except (OSError, sqlite3.Error) as error:
                self.downloadFailed.emit(transfer["destination"].name, str(error))
                self.active.pop(row_id, None)
                reply.deleteLater()
                return
            self.active.pop(row_id, None)
            reply.deleteLater()
            QTimer.singleShot(0, lambda item=transfer: self.start_download(
                item["id"], item["url"], item["referer"],
                str(item["destination"]), "", "", item["retry_count"] + 1))
            return
        if transfer["complete_from_part"]:
            self.close_transfer_file(transfer)
            self.complete_download(transfer)
            self.active.pop(row_id, None)
            reply.deleteLater()
            self.emit_idle_if_needed()
            return
        if reply.isOpen():
            self.read_response(transfer)
        self.close_transfer_file(transfer)
        if transfer["invalid_range"]:
            self.interrupt_download(
                transfer, "The server returned an invalid byte range.", "failed")
        elif transfer["status"] not in (200, 206):
            error = f"HTTP {transfer['status']}" if transfer["status"] else reply.errorString()
            status = transfer["status"]
            state = ("interrupted" if status in (408, 429) or status is None or status >= 500
                     else "failed")
            self.interrupt_download(transfer, error, state)
        elif reply.error() != QNetworkReply.NetworkError.NoError:
            self.interrupt_download(transfer, reply.errorString())
        else:
            try:
                size = transfer["part"].stat().st_size
            except OSError as error:
                self.interrupt_download(transfer, str(error))
            else:
                expected = transfer["expected_total"]
                if expected is not None and size != expected:
                    self.interrupt_download(
                        transfer, f"Incomplete response ({size} of {expected} bytes).")
                else:
                    self.complete_download(transfer)
        self.active.pop(row_id, None)
        reply.deleteLater()
        self.emit_idle_if_needed()

    @staticmethod
    def close_transfer_file(transfer):
        output = transfer["file"]
        if output is not None:
            output.close()
            transfer["file"] = None

    def complete_download(self, transfer):
        try:
            os.replace(transfer["part"], transfer["destination"])
            self.mark_completed(transfer["id"])
        except (OSError, sqlite3.Error) as error:
            self.downloadFailed.emit(transfer["destination"].name, str(error))

    def interrupt_download(self, transfer, message, state="interrupted"):
        try:
            with open_database() as connection:
                connection.execute(
                    "UPDATE downloads SET state = ? WHERE id = ?",
                    (state, transfer["id"]))
        except (OSError, sqlite3.Error) as error:
            message = f"{message}; {error}"
        self.downloadFailed.emit(transfer["destination"].name, message)

    def remove_download(self, row_id):
        with open_database() as connection:
            connection.execute("DELETE FROM downloads WHERE id = ?", (row_id,))

    def mark_completed(self, row_id):
        with open_database() as connection:
            connection.execute(
                "UPDATE downloads SET state = 'completed', finished_at = ? WHERE id = ?",
                (int(time.time()), row_id))

    def sync_active_files(self):
        for transfer in self.active.values():
            output = transfer["file"]
            if output is None:
                continue
            try:
                output.flush()
                os.fsync(output.fileno())
            except OSError as error:
                self.downloadFailed.emit(transfer["destination"].name, str(error))

    def prepare_shutdown(self):
        self._shutting_down = True
        self.sync_timer.stop()
        self.sync_active_files()
        for transfer in list(self.active.values()):
            state = "paused" if transfer["user_paused"] else "interrupted"
            try:
                with open_database() as connection:
                    connection.execute(
                        "UPDATE downloads SET state = ? WHERE id = ?",
                        (state, transfer["id"]))
            except (OSError, sqlite3.Error) as error:
                self.downloadFailed.emit(transfer["destination"].name, str(error))
            self.close_transfer_file(transfer)
            transfer["reply"].abort()

    def emit_idle_if_needed(self):
        if not self.active:
            self.progressChanged.emit("", 0, 0)
            return
        transfer = next(reversed(self.active.values()))
        self.progressChanged.emit(
            transfer["destination"].name, transfer["received"],
            transfer["expected_total"] or -1)


class View(QWebEngineView):
    def __init__(self, win, profile, private):
        super().__init__()
        self.win, self.private, self.home, self.idle = win, private, False, 0
        self.page_title = ""
        self.failed_url = None
        self.pending_tor_url = None
        self.pending_status_message = None
        self.tor_fallback_attempted = False
        self.remembered_tor_route_pending = False
        self.internal_status_page_pending = False
        self.form_submission_in_progress = False
        page = BrowserPage(self, profile)
        self.setPage(page)
        page.fullScreenRequested.connect(win.fullscreen)
        page.loadingChanged.connect(
            lambda info, view=self: win.handle_page_loading(view, info))
        self.loadFinished.connect(
            lambda success, view=self: win.record_history(view, success))
        self.loadFinished.connect(
            lambda success, view=self: win.handle_page_finished(view, success))

    def createWindow(self, _):
        return self.win.new_tab(blank=True).page()


class Browser(QWidget):
    def __init__(
        self, private_window=False, initial_url=None, shared_browser=None, tor_country=None,
    ):
        super().__init__()
        self.private_window = private_window
        self.tor_country = tor_country
        self.download_manager = (
            shared_browser.download_manager if shared_browser is not None else None)
        self._opening_animation_started = False
        self._open_animation = None
        if shared_browser is not None:
            self.cfg = shared_browser.cfg
        else:
            self.cfg = {"engine": "Google", "bg": DEFAULT_BACKGROUND,
                        "language": "en", "mode": "normal"}
            try:
                config = json.loads((CONF / "config.json").read_text())
                if isinstance(config, dict):
                    self.cfg.update(config)
            except (OSError, ValueError):
                pass
        if self.cfg["engine"] not in ENGINES:
            self.cfg["engine"] = "Google"
        if not isinstance(self.cfg["bg"], str):
            self.cfg["bg"] = DEFAULT_BACKGROUND
        self.cfg["bg"] = LEGACY_BACKGROUNDS.get(self.cfg["bg"], self.cfg["bg"])
        if (self.cfg["bg"] not in BACKGROUND_IMAGES
                and not Path(self.cfg["bg"]).is_file()):
            self.cfg["bg"] = DEFAULT_BACKGROUND
        if self.cfg["mode"] not in ("normal", "game"):
            self.cfg["mode"] = "normal"
        if not isinstance(self.cfg["language"], str):
            self.cfg["language"] = "en"
        self.ui_language = "uz" if self.cfg["language"].lower().split("-")[0] == "uz" else "en"
        self.accent = GAME_ACCENT if self.cfg["mode"] == "game" else ACCENT
        if self.tor_country:
            self.setWindowTitle(f"Neon — Tor ({self.tor_country.upper()})")
        else:
            self.setWindowTitle(
                f"Neon — {self.ui_text('private_window')}" if self.private_window else "Neon")
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        if self.private_window or shared_browser is not None:
            self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(1280, 800)
        self.blocker = (shared_browser.blocker if shared_browser is not None else
                        AdBlocker(allow_remote_update=not self.tor_country))
        self.closed = []
        self.script = shared_browser.script if shared_browser is not None else QWebEngineScript()
        self.credential_script = (
            shared_browser.credential_script if shared_browser is not None else QWebEngineScript())
        self.pending_passwords = []
        self.active_password_prompt = None
        if shared_browser is None:
            self.script.setSourceCode(COSMETIC)
            self.script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
            self.script.setWorldId(QWebEngineScript.ScriptWorldId.ApplicationWorld)
            self.credential_script.setSourceCode(password_capture_source())
            self.credential_script.setInjectionPoint(
                QWebEngineScript.InjectionPoint.DocumentCreation)
            self.credential_script.setWorldId(
                QWebEngineScript.ScriptWorldId.ApplicationWorld)
        if self.private_window:
            self.profile = self.setup(QWebEngineProfile(self))
            self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
            self.profile.setPersistentCookiesPolicy(
                QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
        elif shared_browser is not None:
            self.profile = shared_browser.profile
        else:
            self.profile = QWebEngineProfile("neon", QApplication.instance())
            self.profile.setCachePath(str(CACHE / "http"))
            self.profile.setPersistentStoragePath(str(CONF / "storage"))
            self.profile.setHttpCacheMaximumSize(50 * 1024 * 1024)
            self.profile = self.setup(self.profile)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        top = QHBoxLayout()
        self.bar = QTabBar(tabsClosable=True, movable=True, expanding=False, documentMode=True,
                           drawBase=False, elideMode=Qt.TextElideMode.ElideRight)
        self.stack = QStackedWidget()
        self.bar.currentChanged.connect(self.switch)
        self.bar.tabCloseRequested.connect(self.close_tab)
        top.addWidget(self.bar)
        self.new_tab_button = self.button("", "Yangi tab (Ctrl+T)", self.new_tab)
        self.new_tab_button.setIcon(QIcon(str(ASSETS / "add.svg")))
        self.new_tab_button.setIconSize(QSize(19, 19))
        top.addWidget(self.new_tab_button)
        top.addStretch()
        self.close_button = self.button("", "Yopish (Ctrl+Q)", self.close)
        self.close_button.setObjectName("windowCloseButton")
        self.close_button.setIcon(QIcon(str(ASSETS / "close.svg")))
        self.close_button.setIconSize(QSize(18, 18))
        top.addWidget(self.close_button)
        self.top, self.nav, self.side = QWidget(), QWidget(), QWidget()
        self.top.setLayout(top); root.addWidget(self.top)

        nav = QHBoxLayout(self.nav)
        nav.setContentsMargins(0, 0, 0, 0)
        self.nav_buttons = {}
        for key, icon, tip, fn in [
                ("back", "arrow-left.svg", "Orqaga", self.go_back),
                ("forward", "arrow-right.svg", "Oldinga", self.go_forward),
                ("refresh", "reload.svg", "Yangilash", self.reload_page)]:
            self.nav_buttons[key] = self.button("", tip, fn)
            self.nav_buttons[key].setObjectName("navigationButton")
            self.nav_buttons[key].setIcon(QIcon(str(ASSETS / icon)))
            self.nav_buttons[key].setIconSize(QSize(20, 20))
            nav.addWidget(self.nav_buttons[key])
        self.url = QLineEdit(placeholderText="Qidiring yoki manzil yozing")
        self.url.returnPressed.connect(self.navigate)
        nav.addWidget(self.url, 1)
        self.mode_selector = QWidget(objectName="modeSelector")
        mode_layout = QHBoxLayout(self.mode_selector)
        mode_layout.setContentsMargins(3, 3, 3, 3)
        mode_layout.setSpacing(3)
        mode_group = QButtonGroup(self)
        mode_group.setExclusive(True)
        self.mode_buttons = {}
        for mode, label, tip, object_name in (
                ("normal", "Oddiy", "Oddiy rejim", "modeNormal"),
                ("game", "O'yin", "O'yin rejimi", "modeGame")):
            button = QToolButton(text=label, toolTip=tip, checkable=True,
                                 objectName=object_name)
            button.setFixedSize(76, 34)
            mode_group.addButton(button)
            mode_layout.addWidget(button)
            self.mode_buttons[mode] = button
        self.mode_buttons[self.cfg["mode"]].setChecked(True)
        self.mode_buttons["normal"].toggled.connect(
            lambda checked: checked and self.change_mode("normal"))
        self.mode_buttons["game"].toggled.connect(
            lambda checked: checked and self.change_mode("game"))
        nav.addWidget(self.mode_selector)
        self.language = QComboBox(toolTip="Veb-sahifalar uchun til")
        self.language.setMinimumWidth(150)
        self.language.setMaximumWidth(190)
        languages = {}
        for locale in QLocale.matchingLocales(
                QLocale.Language.AnyLanguage, QLocale.Script.AnyScript, QLocale.Country.AnyCountry):
            code = locale.bcp47Name().split("-")[0].lower()
            name = locale.nativeLanguageName() or QLocale.languageToString(locale.language())
            if code and code not in languages and name not in ("C", "und"):
                languages[code] = name
        languages.setdefault("en", "English")
        languages.setdefault("uz", "O'zbek")
        for code, name in sorted(languages.items(), key=lambda item: item[1].casefold()):
            self.language.addItem(name, code)
        if self.cfg["language"] not in languages:
            self.language.addItem(self.cfg["language"], self.cfg["language"])
        language_index = self.language.findData(self.cfg["language"])
        self.language.setCurrentIndex(language_index if language_index >= 0 else 0)
        self.blocker.accept_language = self.cfg["language"]
        self.language.currentIndexChanged.connect(self.change_language)
        nav.addWidget(self.language)
        self.shield = self.button("🛡", "Adblock (Ctrl+Shift+B)", self.toggle_block)
        nav.addWidget(self.shield)
        self.settings_button = self.button("", "Qidiruv tizimi va fon", self.menu)
        self.settings_button.setIcon(QIcon(str(ASSETS / "settings.svg")))
        self.settings_button.setIconSize(QSize(21, 21))
        nav.addWidget(self.settings_button)
        root.addWidget(self.nav)

        body = QHBoxLayout(); root.addLayout(body, 1)
        side = QVBoxLayout(self.side); side.setContentsMargins(2, 8, 2, 8); side.setSpacing(6)
        self.side.setFixedWidth(64)
        self.home_button = self.button("", "Bosh sahifa", self.go)
        self.home_button.setObjectName("homeButton")
        self.home_button.setIcon(QIcon(str(ASSETS / "home.svg")))
        self.home_button.setIconSize(QSize(28, 28))
        self.home_button.setFixedSize(48, 48)
        side.addWidget(self.home_button, 0, Qt.AlignmentFlag.AlignHCenter)
        for name, host in SITES.items():
            b = QToolButton(toolTip=name, objectName="siteButton")
            b.setAccessibleName(name)
            b.setIcon(QIcon(str(SITE_ICONS[host])))
            b.setIconSize(QSize(32, 32))
            b.setFixedSize(48, 48)
            b.clicked.connect(lambda _=False, h=host: self.go("https://" + h))
            side.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
        side.addStretch()
        body.addWidget(self.side); body.addWidget(self.stack, 1)
        self.status = QLabel(); root.addWidget(self.status)
        if self.download_manager is not None and shared_browser is None:
            self.download_manager.progressChanged.connect(self.update_download_progress)
            self.download_manager.downloadFailed.connect(self.show_download_failure)

        self.password_prompt = QWidget(objectName="passwordPrompt")
        prompt_layout = QHBoxLayout(self.password_prompt)
        prompt_layout.setContentsMargins(14, 6, 8, 6)
        self.password_prompt_label = QLabel(objectName="passwordPromptLabel")
        self.password_prompt_label.setTextFormat(Qt.TextFormat.PlainText)
        self.password_prompt_label.setWordWrap(True)
        prompt_layout.addWidget(self.password_prompt_label, 1)
        self.password_prompt_save = QPushButton(objectName="passwordPromptSave")
        self.password_prompt_save.clicked.connect(self.save_pending_password)
        prompt_layout.addWidget(self.password_prompt_save)
        self.password_prompt_dismiss = QPushButton(objectName="passwordPromptDismiss")
        self.password_prompt_dismiss.clicked.connect(self.dismiss_password_prompt)
        prompt_layout.addWidget(self.password_prompt_dismiss)
        self.password_prompt.hide()
        root.insertWidget(2, self.password_prompt)

        keys = {"Ctrl+T": self.new_tab, "Ctrl+N": self.open_new_window,
            "Ctrl+W": lambda: self.close_tab(self.bar.currentIndex()),
            "Ctrl+Shift+T": self.reopen, "Ctrl+Shift+N": self.open_private_window,
            "Ctrl+L": lambda: (self.url.setFocus(), self.url.selectAll()),
            "Ctrl+R": self.reload_page, "F5": self.reload_page,
            "Ctrl+Tab": lambda: self.step(1), "Ctrl+Shift+Tab": lambda: self.step(-1),
            "Alt+Left": self.go_back, "Alt+Right": self.go_forward,
            "Ctrl+=": lambda: self.zoom(.1), "Ctrl+-": lambda: self.zoom(-.1),
            "Ctrl+0": lambda: self.view().setZoomFactor(1), "Ctrl+H": self.go,
            "Ctrl+Shift+B": self.toggle_block, "Ctrl+Q": self.close,
            "F11": self.toggle_fullscreen}
        for i in range(9):
            keys[f"Ctrl+{i+1}"] = lambda i=i: self.bar.setCurrentIndex(i)
        for key, fn in keys.items():
            QShortcut(QKeySequence(key), self).activated.connect(lambda f=fn: f())

        self.update_ui_language()
        self.style_all()
        self.apply_motion_preferences()
        self.timer = QTimer(self, interval=5000, timeout=self.tick); self.timer.start()
        self.new_tab(initial_url)

    def setup(self, profile):
        profile.setUrlRequestInterceptor(self.blocker)
        if self.private_window:
            profile.downloadRequested.connect(lambda download: download.accept())
        else:
            app = QApplication.instance()
            manager = getattr(app, "neon_download_manager", None)
            if manager is None or manager.profile is not profile:
                manager = ResumableDownloadManager(profile, app)
                app.neon_download_manager = manager
            self.download_manager = manager
            profile.downloadRequested.connect(manager.handle_download_requested)
        profile.scripts().insert(self.credential_script)
        if self.blocker.enabled: profile.scripts().insert(self.script)
        return profile

    def button(self, text, tip, fn):
        b = QToolButton(text=text, toolTip=tip, objectName="toolbarButton")
        b.setAccessibleName(tip)
        b.setFixedSize(42, 40)
        b.clicked.connect(lambda _=False: fn())
        return b

    def ui_text(self, key):
        return UI_TEXT.get(self.ui_language, UI_TEXT["en"]).get(key, UI_TEXT["en"][key])

    def tor_country_label(self):
        if self.tor_country == "auto":
            return self.ui_text("tor_auto")
        code = self.tor_country.upper()
        return dict(tor_country_options(self.ui_language)).get(code, code)

    def update_ui_language(self):
        self.ui_language = "uz" if self.cfg["language"].lower().split("-")[0] == "uz" else "en"
        if self.tor_country:
            self.setWindowTitle(f"Neon — Tor ({self.tor_country_label()})")
        elif self.private_window:
            self.setWindowTitle(f"Neon — {self.ui_text('private_window')}")
        self.new_tab_button.setToolTip(self.ui_text("tab_tooltip"))
        self.new_tab_button.setAccessibleName(self.ui_text("tab_tooltip"))
        self.close_button.setToolTip(self.ui_text("close"))
        self.close_button.setAccessibleName(self.ui_text("close"))
        for key in ("back", "forward", "refresh"):
            self.nav_buttons[key].setToolTip(self.ui_text(key))
            self.nav_buttons[key].setAccessibleName(self.ui_text(key))
        self.url.setPlaceholderText(self.ui_text("search_or_address"))
        self.mode_buttons["normal"].setText(self.ui_text("normal"))
        self.mode_buttons["normal"].setToolTip(self.ui_text("normal_tip"))
        self.mode_buttons["game"].setText(self.ui_text("game"))
        self.mode_buttons["game"].setToolTip(self.ui_text("game_tip"))
        self.language.setToolTip(self.ui_text("language_tip"))
        self.shield.setToolTip(self.ui_text("adblock"))
        self.shield.setAccessibleName(self.ui_text("adblock"))
        self.settings_button.setToolTip(self.ui_text("settings"))
        self.settings_button.setAccessibleName(self.ui_text("settings"))
        self.home_button.setToolTip(self.ui_text("home"))
        self.home_button.setAccessibleName(self.ui_text("home"))
        self.password_prompt_save.setText(self.ui_text("password_save"))
        self.password_prompt_dismiss.setText(self.ui_text("password_not_now"))
        for i, v in enumerate(self.views()):
            if v.home:
                label = "private_tab" if v.private else "new_tab"
                self.bar.setTabText(i, self.ui_text(label))
            elif v.private:
                self.title(v, v.page_title)
        self.update_status()
        self.update_password_prompt()

    def update_status(self):
        if getattr(self, "current_download_message", ""):
            self.status.setText(self.current_download_message)
            return
        if self.tor_country:
            text = self.ui_text("tor_status").format(country=self.tor_country_label())
        else:
            status = ("private_status" if self.private_window else
                      "game_status" if self.cfg["mode"] == "game" else "normal_status")
            text = self.ui_text(status)
        self.status.setText(text)

    def update_download_progress(self, name, received, total):
        if not name:
            self.current_download_message = ""
            self.update_status()
            return
        if total > 0:
            percent = min(100, received * 100 // total)
            message = self.ui_text("download_progress").format(
                name=name, percent=percent)
        else:
            message = self.ui_text("download_progress_unknown").format(
                name=name, received=received)
        self.current_download_message = message
        self.status.setText(message)

    def show_download_failure(self, name, error):
        message = self.ui_text("download_failed").format(
            name=name or self.ui_text("download_title"), error=error)
        QMessageBox.warning(self, self.ui_text("download_title"), message)

    def style_all(self):
        themes = {
            "normal": {
                "accent": ACCENT, "window": "#100e17", "surface": "#1b1923",
                "border": "#302b3a", "hover": "#292633", "selected": "#302a3d",
                "panel": "#17151e", "home_top": "#262331", "home_bottom": "#191722",
                "mode_hover": "#2c2837", "combo": "#1a1822", "dropdown": "#201e29",
                "dropdown_border": "#403a4c", "field": "#191720", "tab_hover": "#282432",
                "close_hover": "#49323d", "quick": "#1a1c26", "quick_border": "#45485a",
                "zoom": "#24232e", "tool": "#343343", "dialog": "#15131c",
                "button": "#24212e", "muted": "#aaa4b5",
            },
            "game": {
                "accent": GAME_ACCENT, "window": "#090811", "surface": "#171323",
                "border": "#3f2a59", "hover": "#2c2140", "selected": "#3a2757",
                "panel": "#100d1c", "home_top": "#241a35", "home_bottom": "#120f1c",
                "mode_hover": "#322446", "combo": "#1a1427", "dropdown": "#1b1429",
                "dropdown_border": "#4d3964", "field": "#140f20", "tab_hover": "#2a2039",
                "close_hover": "#49323d", "quick": "#171323", "quick_border": "#49365e",
                "zoom": "#211a30", "tool": "#38294c", "dialog": "#100d1c",
                "button": "#211a30", "muted": "#c3addf",
            },
            "private": {
                "accent": PRIVATE_ACCENT, "window": "#041225", "surface": "#0b1b32",
                "border": "#1e3959", "hover": "#112a48", "selected": "#143b68",
                "panel": "#08162a", "home_top": "#102543", "home_bottom": "#07162b",
                "mode_hover": "#112a48", "combo": "#0a192f", "dropdown": "#0c1d34",
                "dropdown_border": "#264669", "field": "#09182c", "tab_hover": "#102743",
                "close_hover": "#16375c", "quick": "#0a192f", "quick_border": "#264669",
                "zoom": "#10233d", "tool": "#17385d", "dialog": "#07162b",
                "button": "#10233d", "muted": "#a8c5e8",
            },
        }
        theme = themes["private" if self.private_window else self.cfg["mode"]]
        self.theme = theme
        self.accent = theme["accent"]
        self.chrome_bg = theme["window"]
        close_icon = (ASSETS / "close.svg").as_posix()
        self.setStyleSheet(f"""QWidget{{color:#f3f1f8;background:transparent;font-size:13px}}
        QToolButton#toolbarButton,QToolButton#navigationButton,QToolButton#windowCloseButton{{
          color:#d8d3e2;background:{theme['surface']};border:1px solid {theme['border']};border-radius:11px;
          font-size:15px;font-weight:600}}
        QToolButton#toolbarButton:hover,QToolButton#navigationButton:hover{{
          color:#fff;background:{theme['hover']};border-color:{self.accent}}}
        QToolButton#toolbarButton:pressed,QToolButton#navigationButton:pressed{{
          background:{theme['selected']};border-color:{self.accent}}}
        QToolButton#windowCloseButton:hover{{color:#fff;background:#3a202a;border-color:#fa1e4e}}
        QToolButton#homeButton,QToolButton#siteButton{{color:#f4f1fa;
          background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {theme['home_top']},stop:1 {theme['home_bottom']});
          border:1px solid {theme['border']};border-radius:15px;padding:0}}
        QToolButton#homeButton:hover,QToolButton#siteButton:hover{{
          background:{theme['selected']};border-color:{self.accent}}}
        QWidget#modeSelector{{background:{theme['panel']};border:1px solid {theme['border']};border-radius:12px}}
        QToolButton#modeNormal,QToolButton#modeGame{{color:{theme['muted']};background:transparent;border:1px solid transparent;
          border-radius:9px;font-size:12px;font-weight:600}}
        QToolButton#modeNormal:hover,QToolButton#modeGame:hover{{color:#fff;background:{theme['mode_hover']}}}
        QToolButton#modeNormal:checked,QToolButton#modeGame:checked{{color:#fff;
          background:{self.accent};border-color:{self.accent}}}
        QComboBox{{color:#f3f1f8;background:{theme['combo']};border:1px solid {theme['border']};border-radius:11px;
          padding:0 10px;height:38px;selection-background-color:{self.accent}}}
        QComboBox:hover{{border-color:{self.accent}}}
        QComboBox:focus,QLineEdit:focus{{border:1px solid {self.accent}}}
        QComboBox::drop-down{{border:0;width:25px}}
        QComboBox QAbstractItemView{{color:#f3f1f8;background:{theme['dropdown']};border:1px solid {theme['dropdown_border']};
          selection-background-color:{self.accent};selection-color:#fff;outline:0;padding:5px}}
        QLineEdit{{color:#f7f5fb;background:{theme['field']};border:1px solid {theme['border']};border-radius:15px;
          padding:9px 15px;selection-background-color:{self.accent}}}
        QTabBar::tab{{color:#bdb7c9;background:{theme['field']};width:180px;padding:9px 24px 9px 12px;margin-right:4px;
          border:1px solid {theme['border']};border-bottom:0;border-top-left-radius:12px;border-top-right-radius:12px}}
        QTabBar::tab:hover{{color:#fff;background:{theme['tab_hover']}}}
        QTabBar::tab:selected{{color:#fff;background:{theme['selected']};border-bottom:2px solid {self.accent}}}
        QTabBar::close-button{{image:url("{close_icon}");subcontrol-position:right;
          width:18px;height:18px;margin:0 6px 0 0;border-radius:6px;background:transparent}}
        QTabBar::close-button:hover{{background:{theme['close_hover']};border:1px solid {self.accent}}}
        QMenu{{color:#f3f1f8;background:{theme['dropdown']};border:1px solid {theme['dropdown_border']};border-radius:14px;padding:8px}}
        QMenu::item{{padding:8px 18px;border-radius:7px}} QMenu::item:selected{{background:{self.accent};color:#fff}}
        QMenu::separator{{height:1px;background:{theme['dropdown_border']};margin:5px 8px}}
        QMenu::section{{color:{theme['muted']};font-size:11px;font-weight:600;padding:8px 12px 4px}}
        QLabel#menuSection{{color:#d8d3e2;background:transparent;font-size:12px;font-weight:600}}
        QWidget#passwordPrompt{{background:{theme['surface']};border:1px solid {theme['border']};border-radius:11px}}
        QLabel#passwordPromptLabel{{color:#f3f1f8;background:transparent}}
        QPushButton#passwordPromptSave{{color:#fff;background:{self.accent};border:1px solid {self.accent};
          border-radius:9px;padding:7px 14px;font-weight:600}}
        QPushButton#passwordPromptSave:hover{{background:{theme['selected']}}}
        QPushButton#passwordPromptDismiss{{color:{theme['muted']};background:{theme['button']};
          border:1px solid {theme['border']};border-radius:9px;padding:7px 12px}}
        QToolButton#menuQuickAction{{color:#c6cef1;background:{theme['quick']};border:1px solid {theme['quick_border']};
          border-radius:11px;padding:6px;font-size:11px;font-weight:500}}
        QToolButton#menuQuickAction:hover{{color:#fff;background:{theme['hover']};border-color:{self.accent}}}
        QWidget#zoomRow{{background:{theme['zoom']};border-radius:10px}}
        QToolButton#menuToolButton{{color:#f3f1f8;background:{theme['tool']};border:0;border-radius:15px;
          font-size:15px;font-weight:600}}
        QToolButton#menuToolButton:hover{{background:{self.accent};color:#fff}}
        QLabel#zoomValue{{color:#f3f1f8;font-size:13px;min-width:42px}}
        QDialog{{color:#f3f1f8;background:{theme['dialog']}}}
        QListWidget{{color:#f3f1f8;background:{theme['field']};border:1px solid {theme['border']};border-radius:12px;outline:0}}
        QListWidget::item{{border:2px solid transparent;border-radius:10px;padding:8px}}
        QListWidget::item:selected{{background:{theme['selected']};border-color:{self.accent}}}
        QLabel{{color:{theme['muted']};font-size:12px}}
        QDialogButtonBox QPushButton{{color:#f3f1f8;background:{theme['button']};border:1px solid {theme['dropdown_border']};
          border-radius:10px;padding:8px 16px;min-width:82px}}
        QDialogButtonBox QPushButton:hover{{border-color:{self.accent};background:{theme['selected']}}}""")

    def apply_motion_preferences(self):
        global DEFAULT_MOTION_EFFECTS
        if DEFAULT_MOTION_EFFECTS is None:
            DEFAULT_MOTION_EFFECTS = {
                effect: QApplication.isEffectEnabled(effect)
                for effect in MOTION_EFFECTS
            }
        for effect, default_enabled in DEFAULT_MOTION_EFFECTS.items():
            QApplication.setEffectEnabled(
                effect, default_enabled if self.cfg["mode"] == "normal" else False)
        if self.cfg["mode"] == "game" and self._open_animation is not None:
            self._open_animation.stop()
            self._open_animation = None
            self.setWindowOpacity(1.0)

    def showEvent(self, event):
        super().showEvent(event)
        if self._opening_animation_started:
            return
        self._opening_animation_started = True
        if self.cfg["mode"] != "normal":
            return
        self.setWindowOpacity(0.0)
        self._open_animation = QPropertyAnimation(self, b"windowOpacity", self)
        self._open_animation.setDuration(190)
        self._open_animation.setStartValue(0.0)
        self._open_animation.setEndValue(1.0)
        self._open_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._open_animation.finished.connect(
            lambda: setattr(self, "_open_animation", None))
        self._open_animation.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(self.chrome_bg)); p.setPen(QPen(QColor(self.accent), 2))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 20, 20)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.windowHandle():
            self.windowHandle().startSystemMove()

    def view(self): return self.stack.currentWidget()

    def views(self): return [self.bar.tabData(i) for i in range(self.bar.count())]

    def open_private_window(self):
        private_window = Browser(private_window=True, tor_country=self.tor_country)
        OPEN_PRIVATE_WINDOWS.add(private_window)
        private_window.show()

    def open_new_window(self):
        if self.private_window:
            return self.open_private_window()
        OPEN_NORMAL_WINDOWS.add(self)
        window = Browser(shared_browser=self)
        OPEN_NORMAL_WINDOWS.add(window)
        window.show()
        return window

    def sync_shared_windows(self, reload_pages=None):
        for window in tuple(OPEN_NORMAL_WINDOWS):
            if window is self or window.cfg is not self.cfg:
                continue
            language_index = window.language.findData(self.cfg["language"])
            blocked = window.language.blockSignals(True)
            if language_index >= 0:
                window.language.setCurrentIndex(language_index)
            window.language.blockSignals(blocked)
            blocked_buttons = [
                (button, button.blockSignals(True))
                for button in window.mode_buttons.values()
            ]
            for mode, button in window.mode_buttons.items():
                button.setChecked(mode == self.cfg["mode"])
            for button, previous in blocked_buttons:
                button.blockSignals(previous)
            window.update_ui_language()
            window.style_all()
            window.apply_motion_preferences()
            window.update()
            if reload_pages:
                for view in window.views():
                    if view.home:
                        if view is window.view():
                            window.go()
                        else:
                            view.reload()
                    elif reload_pages == "all" and not view.url().isLocalFile():
                        view.reload()

    def new_tab(self, url=None, blank=False):
        v = View(self, self.profile, self.private_window)
        self.stack.addWidget(v)
        label = "private_tab" if v.private else "new_tab"
        i = self.bar.addTab(self.ui_text(label))
        self.bar.setTabData(i, v)
        v.titleChanged.connect(lambda t, v=v: self.title(v, t))
        v.iconChanged.connect(lambda icon, v=v: self.set_tab_icon(v, icon))
        if v.private:
            self.bar.setTabIcon(i, QIcon(str(ASSETS / "private-mode.svg")))
        v.urlChanged.connect(lambda _, v=v: v == self.view() and self.sync())
        self.bar.setCurrentIndex(i)
        self.switch(i)
        self.bar.setTabText(i, self.ui_text(label))
        if not blank: self.go(url)
        return v

    def set_tab_icon(self, view, icon):
        if view not in self.views():
            return
        index = self.views().index(view)
        self.bar.setTabIcon(
            index, QIcon(str(ASSETS / "private-mode.svg")) if view.private else icon)

    def title(self, v, text):
        if v in self.views():
            v.page_title = text
            if v.private:
                text = (self.ui_text("private_tab") if v.home or not text else
                        self.ui_text("private_prefix") + text)
            self.bar.setTabText(self.views().index(v), text[:24])

    def switch(self, i):
        v = self.bar.tabData(i)
        if v:
            v.idle = 0
            v.page().setLifecycleState(QWebEnginePage.LifecycleState.Active)
            self.stack.setCurrentWidget(v)
            self.sync()
            self.update_password_prompt()
            if v.pending_status_message:
                QTimer.singleShot(0, lambda view=v: self.handle_page_finished(view, False))
            elif v.pending_tor_url and v.remembered_tor_route_pending:
                url = v.pending_tor_url
                QTimer.singleShot(0, lambda view=v, failed_url=url: self.open_remembered_tor(
                    view, failed_url))

    def go(self, url=None):
        v = self.view()
        v.failed_url = None
        v.pending_tor_url = None
        v.pending_status_message = None
        v.home = not url
        if url:
            v.setUrl(QUrl.fromUserInput(url)); return
        action, q = ENGINES[self.cfg["engine"]]
        if self.private_window:
            page_background = (
                "background:radial-gradient(ellipse at 72% 18%, #102b4b 0%, "
                "#07172c 48%, #030d1b 100%);")
            panel_background = "#07162bdb"
            input_background = "#08172bdc"
            if self.tor_country:
                badge_text = self.ui_text("tor_badge").format(country=self.tor_country_label())
            else:
                badge_text = self.ui_text("private_badge")
            badge = (f'<span class="mode-badge"><img src="{(ASSETS / "private-mode.svg").as_uri()}" '
                     f'alt=""><span>{badge_text}</span></span>')
            page_title = self.ui_text("private_tab_title")
        else:
            image = BACKGROUND_IMAGES.get(self.cfg["bg"], Path(self.cfg["bg"]))
            page_background = f'background:#100e17 url("{image.as_uri()}") center/cover no-repeat fixed;'
            panel_background = "#111018b8"
            input_background = "#111018d9"
            badge = (f'<span class="mode-badge game-badge">{self.ui_text("game_badge")}</span>'
                     if self.cfg["mode"] == "game" else "")
            page_title = self.ui_text("new_tab_title")
        home_page = "home-private.html" if self.private_window else "home.html"
        f = CONF / home_page
        f.write_text(f"""<!doctype html><html lang="{self.ui_language}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{page_title}</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;min-height:100vh;
{page_background}
color:#fff;font-family:Inter,system-ui,sans-serif}}
main{{position:fixed;left:30px;bottom:30px;display:flex;flex-direction:column;align-items:flex-start;
gap:12px;width:min(470px,calc(100vw - 40px));padding:16px;border:1px solid #ffffff24;
border-radius:20px;background:{panel_background};backdrop-filter:blur(16px);box-shadow:0 12px 40px #0005}}
.brand{{display:flex;align-items:center;gap:8px;width:100%}}
.brand img{{width:30px;height:30px;display:block}}
.brand>span{{font-size:16px;font-weight:700;letter-spacing:.12em}}
.mode-badge{{display:flex;align-items:center;gap:6px;margin-left:auto;padding:6px 9px;
border:1px solid {self.accent}88;border-radius:9px;color:#d9eaff;background:{self.accent}22;
font-size:10px;font-weight:700;letter-spacing:.07em}}
.mode-badge img{{width:16px;height:16px}}
.game-badge{{color:#e7d8ff;background:{self.accent}25}}
form{{width:100%}}
input{{width:100%;height:48px;padding:0 18px;border:1px solid #ffffff42;border-radius:14px;
outline:none;background:{input_background};color:#fff;font-size:15px;box-shadow:0 6px 22px #0004}}
input::placeholder{{color:#cbc6d6}} input:focus{{border-color:{self.accent};box-shadow:0 0 0 3px {self.accent}55,0 10px 38px #0005}}
</style></head><body><main><div class="brand"><img src="{(ASSETS / 'neon-mark.svg').as_uri()}" alt="">
<span>NEON</span>{badge}</div><form action="{action}"><input name="{q}" autofocus
placeholder="{self.ui_text("search_placeholder").format(engine=self.cfg['engine'])}"></form></main></body></html>""")
        v.setUrl(QUrl.fromLocalFile(str(f)))
        self.url.clear()

    def navigate(self):
        t = self.url.text().strip()
        if not t: return
        if " " in t or ("." not in t and "://" not in t and not t.startswith("localhost")):
            action, q = ENGINES[self.cfg["engine"]]
            t = f"{action}?{q}=" + bytes(QUrl.toPercentEncoding(t)).decode()
        self.view().home = False
        self.view().failed_url = None
        self.view().pending_tor_url = None
        self.view().pending_status_message = None
        self.view().setUrl(QUrl.fromUserInput(t)); self.view().setFocus()

    def sync(self):
        view = self.view()
        if view.failed_url:
            self.url.setText(view.failed_url)
            return
        u = view.url()
        self.url.setText("" if view.home or u.scheme() in ("data", "about") else u.toString())

    def go_back(self):
        view = self.view()
        view.failed_url = None
        view.pending_tor_url = None
        view.pending_status_message = None
        view.back()

    def go_forward(self):
        view = self.view()
        view.failed_url = None
        view.pending_tor_url = None
        view.pending_status_message = None
        view.forward()

    def handle_page_loading(self, view, info):
        if info.status() == QWebEngineLoadingInfo.LoadStatus.LoadStartedStatus:
            if not view.failed_url:
                view.pending_tor_url = None
                view.pending_status_message = None
                view.tor_fallback_attempted = False
            return
        if info.status() != QWebEngineLoadingInfo.LoadStatus.LoadFailedStatus:
            return

        url = info.url().toString()
        if QUrl(url).scheme().lower() not in ("http", "https"):
            return
        retryable_domains = (
            QWebEngineLoadingInfo.ErrorDomain.ConnectionErrorDomain,
            QWebEngineLoadingInfo.ErrorDomain.DnsErrorDomain,
        )
        if (info.errorDomain() not in retryable_domains
                and info.errorCode() not in TOR_RETRY_ERROR_CODES):
            return

        view.failed_url = url
        if view.form_submission_in_progress:
            view.pending_status_message = "tor_retry_form"
        elif not is_public_web_url(url):
            view.pending_status_message = "local_network_error"
        elif info.errorCode() in (-21, -106):
            view.pending_status_message = "network_unavailable"
        elif self.tor_country:
            view.pending_status_message = "tor_retry_error"
        else:
            view.pending_tor_url = url
            view.pending_status_message = "tor_retry_status"
        if self.view() is view:
            QTimer.singleShot(0, lambda: self.handle_page_finished(view, False))

    def handle_page_finished(self, view, _success):
        if view not in self.views() or self.view() is not view or view.page().isLoading():
            return
        message = view.pending_status_message
        if not message:
            view.form_submission_in_progress = False
            return
        view.pending_status_message = None
        if self.tor_country:
            self.show_tor_retry_page(view, message)
        elif view.pending_tor_url:
            self.retry_via_tor(view, view.pending_tor_url)
        else:
            self.show_tor_retry_page(view, message)
        view.form_submission_in_progress = False

    def record_history(self, view, success):
        if not success or view.private or view.home or view not in self.views():
            return
        url = view.url()
        if url.scheme().lower() not in ("http", "https") or not url.host():
            return
        url.setUserName("")
        url.setPassword("")
        try:
            with open_database() as connection:
                connection.execute(
                    "INSERT INTO history (url, title, visited_at) VALUES (?, ?, ?)",
                    (url.toString(), view.page_title or url.host(), int(time.time())))
        except (OSError, sqlite3.Error) as error:
            QMessageBox.warning(self, self.ui_text("history"), str(error))

    def offer_password_save(self, view, host, username, password):
        if view not in self.views() or not username or not password:
            return
        url = view.url()
        scheme = url.scheme().lower()
        current_host = url.host().lower().rstrip(".")
        host = host.lower().rstrip(".")
        if (scheme not in ("http", "https")
                or not current_host or current_host != host):
            return
        for pending in self.pending_passwords:
            if pending[0] is view and pending[1:3] == [host, username]:
                pending[3] = password
                pending[4] = scheme
                self.update_password_prompt()
                return
        self.pending_passwords.append([view, host, username, password, scheme])
        self.update_password_prompt()

    def update_password_prompt(self):
        open_views = self.views()
        for pending in self.pending_passwords:
            if pending[0] not in open_views:
                pending[3] = ""
        self.pending_passwords[:] = [
            pending for pending in self.pending_passwords if pending[0] in open_views]
        self.active_password_prompt = next(
            (pending for pending in self.pending_passwords if pending[0] is self.view()), None)
        if self.active_password_prompt is None:
            self.password_prompt.hide()
            return
        _, host, username, _, scheme = self.active_password_prompt
        display_host = f"{scheme}://{host}" if scheme == "http" else host
        self.password_prompt_label.setText(
            self.ui_text("save_password_prompt").format(
                host=display_host, username=username))
        self.password_prompt.setVisible(not self.isFullScreen())

    def store_password(self, host, username, password):
        if not host or not username or not password:
            raise ValueError(self.ui_text("password_fields_required"))
        with open_database() as connection:
            exists = connection.execute(
                "SELECT 1 FROM credentials WHERE host = ? AND username = ?",
                (host, username)).fetchone() is not None
        if exists:
            secret_tool("clear", host, username)
        secret_tool("store", host, username, password)
        with open_database() as connection:
            connection.execute(
                "INSERT INTO credentials (host, username) VALUES (?, ?) "
                "ON CONFLICT(host, username) DO NOTHING",
                (host, username))

    def finish_password_prompt(self, prompt):
        prompt[3] = ""
        for index, pending in enumerate(self.pending_passwords):
            if pending is prompt:
                del self.pending_passwords[index]
                break
        self.update_password_prompt()

    def save_pending_password(self):
        prompt = self.active_password_prompt
        if prompt is None:
            return
        _, host, username, password, _ = prompt
        try:
            self.store_password(host, username, password)
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:
            message = (self.ui_text("secret_service_missing")
                       if isinstance(error, RuntimeError)
                       else self.ui_text("password_error"))
            QMessageBox.warning(self, self.ui_text("password_manager"), f"{message}\n{error}")
            return
        self.finish_password_prompt(prompt)

    def dismiss_password_prompt(self):
        if self.active_password_prompt is not None:
            self.finish_password_prompt(self.active_password_prompt)

    def should_route_known_url(self, view, url):
        if self.tor_country or view.form_submission_in_progress:
            return False
        url_text = url.toString()
        if not is_public_web_url(url_text):
            return False
        host = url.host().lower().rstrip(".")
        if host not in TOR_KNOWN_BLOCKED_DOMAINS:
            return False
        view.pending_tor_url = url_text
        view.failed_url = url_text
        view.tor_fallback_attempted = True
        view.remembered_tor_route_pending = True
        if view is self.view():
            self.sync()
            QTimer.singleShot(
                0, lambda: self.open_remembered_tor(view, url_text))
        return True

    def open_remembered_tor(self, view, url):
        if (view not in self.views() or self.view() is not view
                or view.pending_tor_url != url
                or not view.remembered_tor_route_pending
                or QUrl(url).host().lower().rstrip(".") not in TOR_KNOWN_BLOCKED_DOMAINS):
            return
        view.pending_tor_url = None
        view.remembered_tor_route_pending = False
        if shutil.which("tor") is None:
            self.show_tor_retry_page(view, "tor_not_installed")
            return
        transport = "snowflake" if shutil.which("snowflake-pt-client") else "standard"
        if not self.open_tor_window(
                "auto", initial_url=url, transport=transport, show_errors=False):
            self.show_tor_retry_page(view, "tor_retry_start_failed")
            return
        message = "tor_memory_status" if transport == "snowflake" else "tor_memory_standard"
        self.show_tor_retry_page(view, message)

    def clear_tor_route_memory(self):
        count = len(TOR_KNOWN_BLOCKED_DOMAINS)
        TOR_KNOWN_BLOCKED_DOMAINS.clear()
        windows = set(OPEN_NORMAL_WINDOWS) | {self}
        for window in windows:
            for view in window.views():
                if view.remembered_tor_route_pending:
                    view.remembered_tor_route_pending = False
                    view.pending_tor_url = None
                    view.failed_url = None
                    view.tor_fallback_attempted = False
        self.sync()
        self.status.setText(self.ui_text("tor_memory_cleared").format(count=count))

    def retry_via_tor(self, view, url):
        if view not in self.views() or self.view() is not view:
            return
        if view.pending_tor_url != url or view.tor_fallback_attempted:
            return

        view.pending_tor_url = None
        view.tor_fallback_attempted = True
        if shutil.which("tor") is None:
            self.show_tor_retry_page(view, "tor_not_installed")
            return
        transport = "snowflake" if shutil.which("snowflake-pt-client") else "standard"
        if not self.open_tor_window(
                "auto", initial_url=url, transport=transport, show_errors=False):
            self.show_tor_retry_page(view, "tor_retry_start_failed")
            return
        TOR_KNOWN_BLOCKED_DOMAINS.add(QUrl(url).host().lower().rstrip("."))
        status = "tor_retry_status" if transport == "snowflake" else "tor_retry_standard"
        self.show_tor_retry_page(view, status)

    def show_tor_retry_page(self, view, message_key):
        title = html.escape(self.ui_text("tor_retry_title"))
        message = html.escape(self.ui_text(message_key))
        view.internal_status_page_pending = True
        view.setHtml(f"""<!doctype html><html lang="{self.ui_language}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
*{{box-sizing:border-box}}body{{margin:0;min-height:100vh;display:grid;place-items:center;
background:radial-gradient(ellipse at 70% 20%,#123150,#071323 55%,#030810);color:#eaf3ff;
font:16px system-ui,sans-serif}}main{{max-width:620px;margin:24px;padding:32px;
border:1px solid #ffffff24;border-radius:20px;background:#0b1c2ddd;box-shadow:0 20px 70px #0008}}
h1{{font-size:24px;margin:0 0 12px}}p{{color:#bfcede;line-height:1.65;margin:0}}
.mark{{width:42px;height:42px;border-radius:14px;display:grid;place-items:center;
margin-bottom:20px;background:#55aaff22;color:#8dcaff;font-size:23px}}
</style></head><body><main><div class="mark">↻</div><h1>{title}</h1>
<p>{message}</p></main></body></html>""", QUrl("about:blank"))
        self.status.setText(self.ui_text(message_key))

    def reload_page(self):
        view = self.view()
        if view.failed_url:
            failed_url = view.failed_url
            view.failed_url = None
            view.pending_tor_url = None
            view.pending_status_message = None
            view.setUrl(QUrl.fromUserInput(failed_url))
            return
        view.reload()

    def close_tab(self, i):
        if self.bar.count() == 1:
            self.close(); return
        v = self.bar.tabData(i)
        for pending in self.pending_passwords:
            if pending[0] is v:
                pending[3] = ""
        self.pending_passwords[:] = [
            pending for pending in self.pending_passwords if pending[0] is not v]
        if not v.private and self.url_of(v): self.closed.append(self.url_of(v))
        self.bar.removeTab(i)
        self.stack.removeWidget(v)
        v.deleteLater()
        self.switch(self.bar.currentIndex())

    def url_of(self, v):
        u = v.url()
        return "" if u.isLocalFile() else u.toString()

    def reopen(self):
        if self.closed: self.new_tab(self.closed.pop())

    def step(self, n): self.bar.setCurrentIndex((self.bar.currentIndex() + n) % self.bar.count())

    def zoom(self, n): self.view().setZoomFactor(self.view().zoomFactor() + n)

    def sleep_inactive_tabs(self):
        windows = [self]
        if not self.private_window:
            windows = [
                window for window in set(OPEN_NORMAL_WINDOWS) | {self}
                if not window.private_window and window.cfg is self.cfg
            ]
        suspended = 0
        for window in windows:
            for view in window.views():
                if view is window.view():
                    view.idle = 0
                    continue
                if view.page().lifecycleState() != QWebEnginePage.LifecycleState.Discarded:
                    view.page().setLifecycleState(QWebEnginePage.LifecycleState.Discarded)
                    view.idle = 300_000
                    suspended += 1
        message = ("tabs_suspended" if suspended else "no_tabs_to_suspend")
        self.status.setText(self.ui_text(message).format(count=suspended))

    def menu(self):
        m = QMenu(self)
        m.setMinimumWidth(290)

        def add_section(title):
            label = QLabel(title, m)
            label.setObjectName("menuSection")
            label.setContentsMargins(10, 7, 0, 3)
            action = QWidgetAction(m)
            action.setDefaultWidget(label)
            m.addAction(action)

        quick_widget = QWidget(m)
        quick_layout = QHBoxLayout(quick_widget)
        quick_layout.setContentsMargins(2, 2, 2, 2)
        quick_layout.setSpacing(7)
        actions = [
            (self.ui_text("new_tab"), "add.svg", self.new_tab),
        ]
        if self.private_window:
            actions.extend([
                (self.ui_text("private_short"), "private-mode.svg", self.open_private_window),
                (self.ui_text("home"), "home.svg", self.go),
            ])
        else:
            actions.extend([
                (self.ui_text("new_window"), "window.svg", self.open_new_window),
                (self.ui_text("private_short"), "private-mode.svg", self.open_private_window),
            ])

        def run_action(callback):
            m.close()
            callback()

        for label, icon, callback in actions:
            button = QToolButton(
                text=label,
                toolTip=label,
                objectName="menuQuickAction",
                toolButtonStyle=Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setAccessibleName(label)
            button.setIcon(QIcon(str(ASSETS / icon)))
            button.setIconSize(QSize(21, 21))
            button.setFixedSize(84, 66)
            button.clicked.connect(lambda _=False, fn=callback: run_action(fn))
            quick_layout.addWidget(button)
        quick_action = QWidgetAction(m)
        quick_action.setDefaultWidget(quick_widget)
        m.addAction(quick_action)

        add_section(self.ui_text("settings_section"))
        search_menu = m.addMenu(self.ui_text("engine_menu"))
        search_menu.setIcon(QIcon(str(ASSETS / "search.svg")))
        for name in ENGINES:
            action = search_menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(self.cfg["engine"] == name)
            action.triggered.connect(lambda _=False, value=name: self.save("engine", value))
        history_action = m.addAction(self.ui_text("history"))
        history_action.triggered.connect(self.show_history)
        password_action = m.addAction(self.ui_text("password_manager"))
        password_action.triggered.connect(self.show_password_manager)
        downloads_action = m.addAction(self.ui_text("downloads_manager"))
        downloads_action.setIcon(QIcon(str(ASSETS / "download.svg")))
        downloads_action.triggered.connect(self.show_downloads)
        backgrounds_action = m.addAction(self.ui_text("backgrounds_menu"))
        backgrounds_action.setIcon(QIcon(str(ASSETS / "background.svg")))
        backgrounds_action.triggered.connect(self.choose_background)
        custom_background_action = m.addAction(self.ui_text("custom_background_menu"))
        custom_background_action.setIcon(QIcon(str(ASSETS / "image-add.svg")))
        custom_background_action.triggered.connect(self.pick)
        vpn_menu = m.addMenu(self.ui_text("vpn_settings"))
        vpn_menu.setIcon(QIcon(str(ASSETS / "tor.svg")))
        tor_action = vpn_menu.addAction(self.ui_text("tor_window"))
        tor_action.setIcon(QIcon(str(ASSETS / "tor.svg")))
        tor_action.triggered.connect(self.choose_tor_country)
        vpn_menu.addSeparator()
        memory_count = vpn_menu.addAction(self.ui_text("tor_memory_count").format(
            count=len(TOR_KNOWN_BLOCKED_DOMAINS)))
        memory_count.setEnabled(False)
        memory_note = vpn_menu.addAction(self.ui_text("tor_memory_note"))
        memory_note.setEnabled(False)
        clear_memory_action = vpn_menu.addAction(self.ui_text("tor_memory_clear"))
        clear_memory_action.setIcon(QIcon(str(ASSETS / "close.svg")))
        clear_memory_action.setEnabled(bool(TOR_KNOWN_BLOCKED_DOMAINS))
        clear_memory_action.triggered.connect(self.clear_tor_route_memory)
        report_action = m.addAction(self.ui_text("report_problem"))
        report_action.setIcon(QIcon(str(ASSETS / "bug-report.svg")))
        report_action.triggered.connect(self.report_problem)

        m.addSeparator()
        add_section(self.ui_text("tools_section"))
        zoom_row = QWidget(m, objectName="zoomRow")
        zoom_layout = QHBoxLayout(zoom_row)
        zoom_layout.setContentsMargins(10, 5, 10, 5)
        zoom_layout.setSpacing(10)
        zoom_layout.addWidget(QLabel(self.ui_text("zoom")))
        zoom_layout.addStretch()
        zoom_value = QLabel(f"{self.view().zoomFactor() * 100:.0f}%", objectName="zoomValue")
        zoom_value.setAlignment(Qt.AlignmentFlag.AlignCenter)

        def adjust_zoom(amount):
            self.zoom(amount)
            zoom_value.setText(f"{self.view().zoomFactor() * 100:.0f}%")

        for label, amount in (("−", -.1), ("+", .1)):
            button = QToolButton(text=label, objectName="menuToolButton")
            button.setFixedSize(30, 30)
            button.clicked.connect(lambda _=False, delta=amount: adjust_zoom(delta))
            if amount > 0:
                zoom_layout.addWidget(zoom_value)
            zoom_layout.addWidget(button)
        zoom_action = QWidgetAction(m)
        zoom_action.setDefaultWidget(zoom_row)
        m.addAction(zoom_action)

        if self.cfg["mode"] == "game":
            suspend_action = m.addAction(self.ui_text("suspend_inactive"))
            suspend_action.setIcon(QIcon(str(ASSETS / "sleep.svg")))
            suspend_action.triggered.connect(self.sleep_inactive_tabs)

        fullscreen_action = m.addAction(self.ui_text("fullscreen"))
        fullscreen_action.setIcon(QIcon(str(ASSETS / "fullscreen.svg")))
        fullscreen_action.setCheckable(True)
        fullscreen_action.setChecked(self.isFullScreen())
        fullscreen_action.triggered.connect(self.toggle_fullscreen)
        about_action = m.addAction(self.ui_text("about"))
        about_action.setIcon(QIcon(str(ASSETS / "about.svg")))
        about_action.triggered.connect(
            lambda: QMessageBox.about(self, self.ui_text("about"), self.ui_text("about_message")))
        exit_action = m.addAction(self.ui_text("exit"))
        exit_action.setIcon(QIcon(str(ASSETS / "exit.svg")))
        exit_action.triggered.connect(QApplication.instance().quit)
        m.exec(QCursor.pos())

    def choose_tor_country(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.ui_text("tor_dialog_title"))
        dialog.setMinimumWidth(360)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(self.ui_text("tor_country_label")))
        countries = QComboBox()
        countries.setMaxVisibleItems(12)
        countries.addItem(self.ui_text("tor_auto"), "auto")
        for code, name in tor_country_options(self.ui_language):
            countries.addItem(f"{name} ({code})", code.lower())
        layout.addWidget(countries)
        note = QLabel(self.ui_text("tor_note"))
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(self.ui_text("tor_open"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.ui_text("cancel"))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.open_tor_window(countries.currentData())

    def open_tor_window(
            self, country, initial_url=None, transport="standard", show_errors=True):
        if shutil.which("tor") is None:
            if show_errors:
                QMessageBox.warning(
                    self, self.ui_text("tor_dialog_title"), self.ui_text("tor_not_installed"))
            return False
        if transport == "snowflake" and shutil.which("snowflake-pt-client") is None:
            if show_errors:
                QMessageBox.warning(
                    self, self.ui_text("tor_dialog_title"), self.ui_text("tor_retry_missing"))
            return False
        if transport not in ("standard", "snowflake"):
            return False
        command = [
            sys.executable, str(APP_DIR / "neon.py"),
            "--tor-country", country or "auto",
        ]
        if transport != "standard":
            command.extend(["--tor-transport", transport])
        options = {"cwd": APP_DIR, "close_fds": True, "start_new_session": True}
        if initial_url is not None:
            command.append("--start-url-stdin")
            options["stdin"] = subprocess.PIPE
        process = None
        try:
            process = subprocess.Popen(command, **options)
            if initial_url is not None:
                if process.stdin is None:
                    raise OSError("Could not pass the page URL to the Tor window.")
                process.stdin.write(initial_url.encode("utf-8"))
                process.stdin.close()
        except OSError as error:
            if process is not None and process.poll() is None:
                process.terminate()
            if show_errors:
                QMessageBox.warning(
                    self, self.ui_text("tor_dialog_title"),
                    self.ui_text("tor_start_failed").format(details=error))
            return False
        return True

    def report_problem(self):
        if self.tor_country:
            self.new_tab(REPORT_URL)
            return
        if not QDesktopServices.openUrl(QUrl(REPORT_URL)):
            QMessageBox.warning(
                self, self.ui_text("report_problem"),
                self.ui_text("report_open_failed").format(url=REPORT_URL))

    def show_history(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.ui_text("history"))
        dialog.resize(640, 500)
        layout = QVBoxLayout(dialog)
        search = QLineEdit(placeholderText=self.ui_text("history_search"))
        layout.addWidget(search)
        entries = QListWidget()
        layout.addWidget(entries)

        def refresh():
            try:
                with open_database() as connection:
                    rows = connection.execute(
                        "SELECT id, url, title, visited_at FROM history "
                        "ORDER BY visited_at DESC LIMIT 2000").fetchall()
            except (OSError, sqlite3.Error) as error:
                QMessageBox.warning(dialog, self.ui_text("history"), str(error))
                return
            entries.clear()
            term = search.text().casefold()
            for entry_id, url, title, visited_at in rows:
                display = (
                    f"{title or url}  ·  {datetime.fromtimestamp(visited_at):%Y-%m-%d %H:%M}\n{url}")
                if term and term not in f"{title} {url}".casefold():
                    continue
                item = QListWidgetItem(display)
                item.setData(Qt.ItemDataRole.UserRole, (entry_id, url))
                entries.addItem(item)
            if not entries.count():
                entries.addItem(self.ui_text("history_empty"))

        def open_entry():
            item = entries.currentItem()
            if item and item.data(Qt.ItemDataRole.UserRole):
                self.view().home = False
                self.view().setUrl(QUrl(item.data(Qt.ItemDataRole.UserRole)[1]))
                dialog.accept()

        def delete_entry():
            item = entries.currentItem()
            if not item or not item.data(Qt.ItemDataRole.UserRole):
                return
            try:
                with open_database() as connection:
                    connection.execute(
                        "DELETE FROM history WHERE id = ?",
                        (item.data(Qt.ItemDataRole.UserRole)[0],))
            except (OSError, sqlite3.Error) as error:
                QMessageBox.warning(dialog, self.ui_text("history"), str(error))
                return
            refresh()

        def clear_history():
            answer = QMessageBox.question(
                dialog, self.ui_text("history"), self.ui_text("history_clear_confirm"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return
            try:
                with open_database() as connection:
                    connection.execute("DELETE FROM history")
            except (OSError, sqlite3.Error) as error:
                QMessageBox.warning(dialog, self.ui_text("history"), str(error))
                return
            refresh()

        search.textChanged.connect(refresh)
        entries.itemDoubleClicked.connect(open_entry)
        buttons = QHBoxLayout()
        for label, callback in (
                (self.ui_text("history_open"), open_entry),
                (self.ui_text("history_delete"), delete_entry),
                (self.ui_text("history_clear"), clear_history),
                (self.ui_text("cancel"), dialog.reject)):
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        refresh()
        dialog.exec()

    def add_password_entry(self, parent):
        dialog = QDialog(parent)
        dialog.setWindowTitle(self.ui_text("password_add"))
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        host = QLineEdit(self.view().url().host())
        username = QLineEdit()
        password = QLineEdit()
        password.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(self.ui_text("password_host"), host)
        form.addRow(self.ui_text("password_username"), username)
        form.addRow(self.ui_text("password_value"), password)
        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(self.ui_text("password_save"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.ui_text("cancel"))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False
        if not host.text().strip() or not username.text() or not password.text():
            QMessageBox.warning(
                parent, self.ui_text("password_manager"),
                self.ui_text("password_fields_required"))
            return False
        host_text = host.text().strip()
        parsed = QUrl.fromUserInput(
            host_text if "://" in host_text else "https://" + host_text)
        normalized_host = parsed.host().lower().rstrip(".")
        if parsed.scheme().lower() not in ("http", "https") or not normalized_host:
            QMessageBox.warning(
                parent, self.ui_text("password_manager"),
                self.ui_text("password_fields_required"))
            return False
        try:
            self.store_password(normalized_host, username.text(), password.text())
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:
            message = (self.ui_text("secret_service_missing")
                       if isinstance(error, RuntimeError)
                       else self.ui_text("password_error"))
            QMessageBox.warning(
                parent, self.ui_text("password_manager"), f"{message}\n{error}")
            return False
        QMessageBox.information(
            parent, self.ui_text("password_manager"), self.ui_text("password_saved"))
        return True

    def show_password_manager(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.ui_text("password_manager"))
        dialog.resize(560, 420)
        layout = QVBoxLayout(dialog)
        entries = QListWidget()
        layout.addWidget(entries)

        def refresh():
            try:
                with open_database() as connection:
                    rows = connection.execute(
                        "SELECT id, host, username FROM credentials ORDER BY host, username"
                    ).fetchall()
            except (OSError, sqlite3.Error) as error:
                QMessageBox.warning(dialog, self.ui_text("password_manager"), str(error))
                return
            entries.clear()
            for entry_id, host, username in rows:
                item = QListWidgetItem(f"{host}  ·  {username}")
                item.setData(Qt.ItemDataRole.UserRole, (entry_id, host, username))
                entries.addItem(item)

        def fill_selected():
            item = entries.currentItem()
            if not item or not item.data(Qt.ItemDataRole.UserRole):
                QMessageBox.information(
                    dialog, self.ui_text("password_manager"),
                    self.ui_text("password_no_selection"))
                return
            _, host, username = item.data(Qt.ItemDataRole.UserRole)
            if self.view().url().host().lower().rstrip(".") != host:
                QMessageBox.information(
                    dialog, self.ui_text("password_manager"),
                    self.ui_text("password_fill_host"))
                return
            try:
                password = secret_tool("lookup", host, username)
                if not password:
                    raise RuntimeError("The keyring returned an empty password.")
            except RuntimeError as error:
                QMessageBox.warning(
                    dialog, self.ui_text("password_manager"),
                    f"{self.ui_text('secret_service_missing')}\n{error}")
                return
            script = (
                "(()=>{const set=(el,value)=>{"
                "const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;"
                "setter.call(el,value);"
                "el.dispatchEvent(new Event('input',{bubbles:true}));"
                "el.dispatchEvent(new Event('change',{bubbles:true}));};"
                "const visible=selector=>[...document.querySelectorAll(selector)]"
                ".find(el=>el.offsetParent!==null);"
                "const user=visible('input[autocomplete=username]')"
                "||visible('input[type=email]')||visible('input[name*=user i]')"
                "||visible('input[id*=user i]')||visible('input:not([type])')"
                "||visible('input[type=text]');"
                "const pass=[...document.querySelectorAll('input[type=password]')]"
                ".find(el=>el.offsetParent!==null);"
                f"if(user)set(user,{json.dumps(username)});"
                f"if(pass)set(pass,{json.dumps(password)});"
                "})()")
            self.view().page().runJavaScript(script)

        def delete_selected():
            item = entries.currentItem()
            if not item or not item.data(Qt.ItemDataRole.UserRole):
                QMessageBox.information(
                    dialog, self.ui_text("password_manager"),
                    self.ui_text("password_no_selection"))
                return
            _, host, username = item.data(Qt.ItemDataRole.UserRole)
            try:
                secret_tool("clear", host, username)
                with open_database() as connection:
                    connection.execute(
                        "DELETE FROM credentials WHERE host = ? AND username = ?",
                        (host, username))
            except (OSError, sqlite3.Error, RuntimeError) as error:
                QMessageBox.warning(
                    dialog, self.ui_text("password_manager"),
                    f"{self.ui_text('password_error')}\n{error}")
                return
            refresh()

        buttons = QHBoxLayout()
        def add_password():
            if self.add_password_entry(dialog):
                refresh()

        for label, callback in (
                (self.ui_text("password_add"), add_password),
                (self.ui_text("password_fill"), fill_selected),
                (self.ui_text("password_delete"), delete_selected),
                (self.ui_text("cancel"), dialog.accept)):
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        refresh()
        dialog.exec()

    def show_downloads(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.ui_text("downloads_manager"))
        dialog.resize(780, 480)
        layout = QVBoxLayout(dialog)
        entries = QListWidget()
        layout.addWidget(entries)
        manager = self.download_manager or getattr(
            QApplication.instance(), "neon_download_manager", None)
        state_labels = {
            "in_progress": "download_state_in_progress",
            "interrupted": "download_state_interrupted",
            "paused": "download_state_paused",
            "failed": "download_state_failed",
            "completed": "download_state_completed",
        }

        def format_size(size):
            units = ("B", "KB", "MB", "GB", "TB")
            value = float(size)
            for unit in units:
                if value < 1024 or unit == units[-1]:
                    return f"{int(value)} {unit}" if unit == "B" else f"{value:.1f} {unit}"
                value /= 1024

        def refresh():
            current = entries.currentItem()
            selected = current.data(Qt.ItemDataRole.UserRole) if current else None
            selected_id = selected[0] if selected else None
            try:
                with open_database() as connection:
                    rows = connection.execute(
                        "SELECT id, destination, state, created_at FROM downloads "
                        "ORDER BY CASE state WHEN 'in_progress' THEN 0 "
                        "WHEN 'interrupted' THEN 1 WHEN 'paused' THEN 2 "
                        "WHEN 'failed' THEN 3 ELSE 4 END, created_at DESC LIMIT 2000"
                    ).fetchall()
            except (OSError, sqlite3.Error) as error:
                refresh_timer.stop()
                QMessageBox.warning(dialog, self.ui_text("downloads_manager"), str(error))
                return
            entries.clear()
            for row_id, destination, state, created_at in rows:
                path = Path(destination)
                transfer = manager.active.get(row_id) if manager else None
                if transfer:
                    received = transfer["received"]
                    total = transfer["expected_total"] or -1
                else:
                    size_path = path if state == "completed" else Path(f"{path}.part")
                    try:
                        received = size_path.stat().st_size
                    except FileNotFoundError:
                        received = 0
                    except OSError as error:
                        QMessageBox.warning(
                            dialog, self.ui_text("downloads_manager"), str(error))
                        return
                    total = -1
                size = format_size(received)
                if total > 0:
                    size += f" / {format_size(total)} ({min(100, received * 100 // total)}%)"
                state_text = self.ui_text(state_labels.get(
                    state, "download_state_interrupted"))
                timestamp = datetime.fromtimestamp(created_at).strftime("%Y-%m-%d %H:%M")
                item = QListWidgetItem(
                    f"{path.name}  ·  {state_text}  ·  {size}  ·  {timestamp}")
                item.setToolTip(str(path))
                item.setData(
                    Qt.ItemDataRole.UserRole, (row_id, state, str(path)))
                entries.addItem(item)
                if row_id == selected_id:
                    entries.setCurrentItem(item)
            if not entries.count():
                entries.addItem(self.ui_text("download_empty"))

        def selected_download():
            item = entries.currentItem()
            data = item.data(Qt.ItemDataRole.UserRole) if item else None
            if data is None:
                QMessageBox.information(
                    dialog, self.ui_text("downloads_manager"),
                    self.ui_text("download_no_selection"))
            return data

        def open_selected():
            data = selected_download()
            if not data:
                return
            _, state, destination = data
            path = Path(destination)
            if state != "completed" or not path.is_file():
                QMessageBox.information(
                    dialog, self.ui_text("downloads_manager"),
                    self.ui_text("download_not_complete"))
            elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                QMessageBox.warning(
                    dialog, self.ui_text("downloads_manager"),
                    self.ui_text("download_open_failed"))

        def show_folder():
            data = selected_download()
            if not data:
                return
            folder = Path(data[2]).parent
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
                QMessageBox.warning(
                    dialog, self.ui_text("downloads_manager"),
                    self.ui_text("download_folder_failed"))

        def pause_or_resume():
            data = selected_download()
            if not data:
                return
            row_id = data[0]
            if manager is None:
                QMessageBox.information(
                    dialog, self.ui_text("downloads_manager"),
                    self.ui_text("download_cannot_resume"))
            elif row_id in manager.active:
                manager.pause_download(row_id)
            elif not manager.resume_download(row_id):
                QMessageBox.information(
                    dialog, self.ui_text("downloads_manager"),
                    self.ui_text("download_cannot_resume"))
            refresh()

        def remove_from_list():
            data = selected_download()
            if not data:
                return
            row_id = data[0]
            if manager and row_id in manager.active:
                QMessageBox.information(
                    dialog, self.ui_text("downloads_manager"),
                    self.ui_text("download_pause_before_remove"))
                return
            try:
                with open_database() as connection:
                    connection.execute("DELETE FROM downloads WHERE id = ?", (row_id,))
            except (OSError, sqlite3.Error) as error:
                QMessageBox.warning(dialog, self.ui_text("downloads_manager"), str(error))
                return
            refresh()

        def delete_file():
            data = selected_download()
            if not data:
                return
            row_id, _, destination = data
            if manager and row_id in manager.active:
                QMessageBox.information(
                    dialog, self.ui_text("downloads_manager"),
                    self.ui_text("download_pause_before_remove"))
                return
            answer = QMessageBox.question(
                dialog, self.ui_text("downloads_manager"),
                self.ui_text("download_delete_confirm"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return
            path = Path(destination)
            try:
                for file_path in (path, Path(f"{path}.part")):
                    if file_path.exists():
                        file_path.unlink()
                with open_database() as connection:
                    connection.execute("DELETE FROM downloads WHERE id = ?", (row_id,))
            except (OSError, sqlite3.Error) as error:
                QMessageBox.warning(dialog, self.ui_text("downloads_manager"), str(error))
                return
            refresh()

        entries.itemDoubleClicked.connect(open_selected)
        buttons = QHBoxLayout()
        for label, callback in (
                (self.ui_text("download_open"), open_selected),
                (self.ui_text("download_show_folder"), show_folder)):
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        pause_button = QPushButton(self.ui_text("download_pause"))
        pause_button.clicked.connect(pause_or_resume)
        buttons.addWidget(pause_button)
        for label, callback in (
                (self.ui_text("download_remove"), remove_from_list),
                (self.ui_text("download_delete_file"), delete_file),
                (self.ui_text("cancel"), dialog.accept)):
            button = QPushButton(label)
            button.clicked.connect(callback)
            buttons.addWidget(button)

        def update_pause_button():
            item = entries.currentItem()
            data = item.data(Qt.ItemDataRole.UserRole) if item else None
            transfer = manager.active.get(data[0]) if data and manager else None
            active = transfer is not None and not transfer["user_paused"]
            pause_button.setText(self.ui_text("download_pause" if active else "download_resume"))
            pause_button.setEnabled(bool(
                data and (active or (transfer is None
                                     and data[1] in ("interrupted", "paused", "failed")))))

        entries.currentItemChanged.connect(lambda *_: update_pause_button())
        entries.itemSelectionChanged.connect(update_pause_button)
        layout.addLayout(buttons)
        refresh_timer = QTimer(dialog, interval=1000, timeout=refresh)
        refresh_timer.start()
        refresh()
        dialog.exec()

    def choose_background(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(self.ui_text("background_dialog"))
        dialog.resize(780, 500)
        layout = QVBoxLayout(dialog)
        gallery = QListWidget()
        gallery.setViewMode(QListView.ViewMode.IconMode)
        gallery.setFlow(QListView.Flow.LeftToRight)
        gallery.setWrapping(True)
        gallery.setMovement(QListView.Movement.Static)
        gallery.setResizeMode(QListView.ResizeMode.Adjust)
        gallery.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        gallery.setIconSize(QSize(210, 126))
        gallery.setGridSize(QSize(238, 166))
        gallery.setSpacing(8)
        background_labels = {
            "Neon Glow": self.ui_text("neon_background"),
            "Anime qiz": self.ui_text("anime_background"),
            "Koinot": self.ui_text("space_background"),
            "Okean": self.ui_text("ocean_background"),
        }
        for name, image in BACKGROUND_IMAGES.items():
            item = QListWidgetItem(QIcon(str(image)), background_labels[name])
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom)
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setSizeHint(QSize(226, 158))
            gallery.addItem(item)
            if self.cfg["bg"] == name:
                gallery.setCurrentItem(item)
        gallery.itemDoubleClicked.connect(lambda _item: dialog.accept())
        layout.addWidget(gallery)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(self.ui_text("select"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.ui_text("cancel"))
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted and gallery.currentItem():
            self.save("bg", gallery.currentItem().data(Qt.ItemDataRole.UserRole))

    def change_mode(self, mode):
        if mode == self.cfg["mode"]:
            return
        self.cfg["mode"] = mode
        self.style_all()
        self.apply_motion_preferences()
        self.update()
        self.persist_config()
        for v in self.views():
            if v is self.view() and v.home:
                self.go()
        self.sync_shared_windows("home")

    def change_language(self, index):
        code = self.language.itemData(index)
        if not code:
            return
        self.cfg["language"] = code
        self.blocker.accept_language = code
        self.persist_config()
        self.update_ui_language()
        if self.view().home:
            self.go()
        for v in self.views():
            if v.home:
                if v is not self.view():
                    v.reload()
            elif not v.url().isLocalFile():
                v.reload()
        self.sync_shared_windows("all")

    def persist_config(self):
        (CONF / "config.json").write_text(json.dumps(self.cfg, ensure_ascii=False, indent=2))

    def pick(self):
        if getattr(self, "_file_dialog", None):
            self._file_dialog.raise_()
            self._file_dialog.activateWindow()
            return
        dialog = QFileDialog(self, self.ui_text("file_dialog"), str(Path.home()))
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptOpen)
        dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        dialog.setNameFilter(self.ui_text("image_filter"))
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)
        dialog.setWindowModality(Qt.WindowModality.NonModal)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        theme = self.theme
        dialog.setStyleSheet(f"""
            QFileDialog,QFileDialog QWidget{{color:#f3f1f8;background:{theme['dialog']}}}
            QFileDialog QTreeView,QFileDialog QListView,QFileDialog QTableView{{
              color:#f3f1f8;background:{theme['field']};alternate-background-color:{theme['dropdown']};
              selection-background-color:{self.accent};selection-color:#fff;
              border:1px solid {theme['border']}}}
            QFileDialog QHeaderView::section{{color:#d8d3e2;background:{theme['dropdown']};
              border:0;padding:5px}}
            QFileDialog QLineEdit,QFileDialog QComboBox{{
              color:#f3f1f8;background:{theme['dropdown']};border:1px solid {theme['dropdown_border']};
              border-radius:8px;padding:5px}}
            QFileDialog QPushButton,QFileDialog QToolButton{{
              color:#f3f1f8;background:{theme['button']};border:1px solid {theme['dropdown_border']};
              border-radius:8px;padding:6px}}
            QFileDialog QPushButton:hover,QFileDialog QToolButton:hover{{
              background:{theme['selected']};border-color:{self.accent}}}
            QFileDialog QLabel{{color:{theme['muted']};background:transparent}}
        """)
        self._file_dialog = dialog
        dialog.fileSelected.connect(self.apply_custom_background)
        dialog.finished.connect(lambda _result: setattr(self, "_file_dialog", None))
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def apply_custom_background(self, path):
        copy = CONF / ("custom" + Path(path).suffix.lower())
        try:
            shutil.copy2(path, copy)
        except OSError as error:
            QMessageBox.warning(
                self, self.ui_text("file_dialog"),
                self.ui_text("image_copy_failed").format(error=error))
            return
        self.save("bg", str(copy))

    def save(self, key, value):
        self.cfg[key] = value
        self.persist_config()
        for v in self.views():
            if v == self.view() and v.home: self.go()
        self.sync_shared_windows("home")

    def toggle_block(self):
        self.blocker.enabled = not self.blocker.enabled
        if self.blocker.enabled: self.profile.scripts().insert(self.script)
        else: self.profile.scripts().remove(self.script)
        for window in set(OPEN_NORMAL_WINDOWS) | {self}:
            if window.blocker is self.blocker:
                window.shield.setText("🛡" if self.blocker.enabled else "✗")
                window.view().reload()

    def set_fullscreen(self, on):
        for w in (self.top, self.nav, self.side, self.status, self.password_prompt):
            w.setVisible(not on)
        self.showFullScreen() if on else self.showNormal()
        if not on:
            self.update_password_prompt()

    def toggle_fullscreen(self):
        self.set_fullscreen(not self.isFullScreen())

    def fullscreen(self, request):
        request.accept()
        self.set_fullscreen(request.toggleOn())

    def tick(self):
        idle_limit = 300_000
        for v in self.views():
            if v is self.view():
                v.idle = 0
                continue
            if v.page().lifecycleState() == QWebEnginePage.LifecycleState.Discarded:
                continue
            v.idle += self.timer.interval()
            if v.idle >= idle_limit:
                v.page().setLifecycleState(QWebEnginePage.LifecycleState.Discarded)
        self.update_status()

    def closeEvent(self, e):
        e.accept()
        for pending in self.pending_passwords:
            pending[3] = ""
        self.pending_passwords.clear()
        self.active_password_prompt = None
        if self.private_window:
            OPEN_PRIVATE_WINDOWS.discard(self)
        else:
            OPEN_NORMAL_WINDOWS.discard(self)


def main():
    parser = argparse.ArgumentParser(description="Neon Browser")
    parser.add_argument("--tor-country", metavar="CC")
    parser.add_argument("--tor-transport", choices=("standard", "snowflake"), default="standard")
    parser.add_argument("--start-url-stdin", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("url", nargs="?")
    args = parser.parse_args()
    initial_url = args.url
    if args.start_url_stdin:
        if initial_url:
            parser.error("--start-url-stdin cannot be combined with a positional URL.")
        try:
            url_data = sys.stdin.buffer.read(65_537)
            initial_url = url_data.decode("utf-8").strip()
        except (OSError, UnicodeDecodeError) as error:
            parser.error(f"Could not read the initial URL: {error}")
        if len(url_data) > 65_536:
            parser.error("The initial URL is too long.")
        if (initial_url
                and QUrl.fromUserInput(initial_url).scheme().lower() not in ("http", "https")):
            parser.error("The initial URL must use HTTP or HTTPS.")

    tor_country = args.tor_country.lower() if args.tor_country else None
    if args.start_url_stdin and not tor_country:
        parser.error("--start-url-stdin requires a Tor window.")
    if not tor_country and args.tor_transport != "standard":
        parser.error("--tor-transport requires --tor-country.")
    tor_port = None
    if tor_country:
        available_countries = {code.lower() for code, _ in tor_country_options("en")}
        if tor_country != "auto" and tor_country not in available_countries:
            parser.error("Tor country must be 'auto' or a supported ISO country code.")
        tor_port = reserve_tor_port()
        configure_tor_proxy(tor_port)

    app = QApplication([sys.argv[0]])
    app.setApplicationName("neon-browser")
    app.setDesktopFileName("neon-browser")
    if tor_country:
        try:
            start_tor(tor_country, tor_port, args.tor_transport)
        except TorStartupError as error:
            try:
                config = json.loads((CONF / "config.json").read_text())
            except (OSError, ValueError):
                config = {}
            language = config.get("language", "en") if isinstance(config, dict) else "en"
            language = (
                "uz" if isinstance(language, str)
                and language.lower().split("-")[0] == "uz" else "en"
            )
            message = UI_TEXT[language]["tor_start_failed"].format(details=error)
            QMessageBox.critical(None, "Neon — Tor", message)
            return 1
        app.aboutToQuit.connect(stop_tor)
    window = Browser(
        private_window=bool(tor_country),
        initial_url=initial_url,
        tor_country=tor_country)
    if tor_country:
        OPEN_PRIVATE_WINDOWS.add(window)
    else:
        OPEN_NORMAL_WINDOWS.add(window)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
