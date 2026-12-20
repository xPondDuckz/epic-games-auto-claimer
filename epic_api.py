import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

THAI_MONTHS = [
    "", "ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
    "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค.",
]
EN_MONTHS = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def parse_iso_utc(iso_str):
    if not iso_str:
        return None
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def format_local_date(iso_str, lang="en", tz=None):
    if not iso_str:
        return "เร็วๆ นี้" if lang == "th" else "Soon"
    dt = parse_iso_utc(iso_str)
    if not dt:
        return iso_str[:10]
    local_dt = dt.astimezone(tz) if tz is not None else dt.astimezone()
    if lang == "th":
        return (
            f"{local_dt.day} {THAI_MONTHS[local_dt.month]} {local_dt.year} "
            f"เวลา {local_dt.hour:02d}:{local_dt.minute:02d} น."
        )
    return (
        f"{local_dt.day} {EN_MONTHS[local_dt.month]} {local_dt.year}, "
        f"{local_dt.hour:02d}:{local_dt.minute:02d}"
    )


def _extract_slug(item):
    candidates = [item.get("productSlug")]
    for mapping in item.get("offerMappings") or []:
        if isinstance(mapping, dict) and mapping.get("pageSlug"):
            candidates.append(mapping["pageSlug"])
    catalog_ns = item.get("catalogNs") or {}
    for mapping in catalog_ns.get("mappings") or []:
        if isinstance(mapping, dict) and mapping.get("pageSlug"):
            candidates.append(mapping["pageSlug"])
    candidates.append(item.get("urlSlug"))

    for raw in candidates:
        if not raw or not isinstance(raw, str):
            continue
        slug = raw.strip().strip("/")
        if slug.endswith("/home"):
            slug = slug[:-5].strip("/")
        if slug:
            return slug
    return ""


def _is_bundle_item(item):
    if (item.get("offerType") or "").upper() == "BUNDLE":
        return True
    for cat in item.get("categories") or []:
        if isinstance(cat, dict) and (cat.get("path") or "").lower() == "bundles":
            return True
    return False


def _build_store_url(slug, is_bundle, lang="en"):
    url_locale = "th" if lang == "th" else "en-US"
    if not slug:
        return f"https://store.epicgames.com/{url_locale}/free-games"
    kind = "bundles" if is_bundle else "p"
    return f"https://store.epicgames.com/{url_locale}/{kind}/{slug}"


def _extract_image(item):
    images = item.get("keyImages") or []
    for preferred in ("OfferImageWide", "DieselStoreFrontWide", "VaultClosed", "Thumbnail"):
        for img in images:
            if isinstance(img, dict) and img.get("type") == preferred and img.get("url"):
                return img["url"]
    for img in images:
        if isinstance(img, dict) and img.get("url"):
            return img["url"]
    return ""


def parse_free_games(elements, lang="en", now_utc=None):
    now = now_utc or datetime.now(timezone.utc)
    active_games = []
    upcoming_games = []
    seen_active = set()

    for item in elements or []:
        if not isinstance(item, dict):
            continue
        promotions = item.get("promotions")
        if not promotions:
            continue

        title = item.get("title") or "Untitled"
        game_id = item.get("id") or title
        total_price = (item.get("price") or {}).get("totalPrice") or {}
        discount_price = total_price.get("discountPrice", 1)
        original_price = total_price.get("originalPrice", 0) / 100.0
        fmt_price = (total_price.get("fmtPrice") or {}).get("originalPrice") or ""
        currency = total_price.get("currencyCode") or "THB"
        if fmt_price in ("", "0", "0.00"):
            if original_price > 0:
                fmt_price = f"{original_price:.2f} {currency}"
            else:
                fmt_price = "เล่นฟรี (F2P)" if lang == "th" else "Free-to-Play"

        # 1. Active 100% free promotions
        for group in promotions.get("promotionalOffers") or []:
            for offer in (group or {}).get("promotionalOffers") or []:
                discount_pct = (offer.get("discountSetting") or {}).get("discountPercentage", 100)
                if discount_price != 0 and discount_pct != 0:
                    continue
                start_dt = parse_iso_utc(offer.get("startDate"))
                end_dt = parse_iso_utc(offer.get("endDate"))
                if start_dt and now < start_dt:
                    continue
                if end_dt and now >= end_dt:
                    continue
                if game_id in seen_active:
                    continue
                seen_active.add(game_id)

                slug = _extract_slug(item)
                is_bundle = _is_bundle_item(item)
                active_games.append({
                    "id": game_id,
                    "title": title,
                    "description": item.get("description") or "",
                    "slug": slug,
                    "is_bundle": is_bundle,
                    "url": _build_store_url(slug, is_bundle, lang=lang),
                    "original_price": original_price,
                    "formatted_price": fmt_price or f"{original_price:.2f} {currency}",
                    "currency": currency,
                    "image": _extract_image(item),
                    "start": offer.get("startDate"),
                    "end": offer.get("endDate"),
                })

        # 2. Upcoming 100% free promotions
        for group in promotions.get("upcomingPromotionalOffers") or []:
            for offer in (group or {}).get("promotionalOffers") or []:
                discount_pct = (offer.get("discountSetting") or {}).get("discountPercentage", 100)
                if discount_pct == 0:
                    upcoming_games.append({
                        "id": game_id,
                        "title": title,
                        "start": offer.get("startDate"),
                        "end": offer.get("endDate"),
                    })

    return active_games, upcoming_games


def fetch_free_games(lang="en", country="TH", timeout=15, retry_delays=(3, 6)):
    api_locale = "th" if lang == "th" else "en-US"
    country_code = (country or "TH").upper()
    url = (
        "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
        f"?locale={api_locale}&country={country_code}&allowCountries={country_code}"
    )
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
    )
    delays = list(retry_delays or ())
    last_exc = None
    for attempt in range(len(delays) + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                data = json.loads(res.read().decode("utf-8"))
            elements = (
                data.get("data", {})
                .get("Catalog", {})
                .get("searchStore", {})
                .get("elements", [])
            )
            return parse_free_games(elements, lang=lang)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt < len(delays):
                time.sleep(delays[attempt])
                continue
            break
        except (ValueError, KeyError) as exc:
            raise RuntimeError(f"Failed to fetch Epic Games promotions: {exc}") from exc
    raise RuntimeError(f"Failed to fetch Epic Games promotions: {last_exc}") from last_exc
