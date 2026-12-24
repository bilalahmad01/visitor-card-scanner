import io
import re
import numpy as np
from PIL import Image, ImageEnhance, ImageOps
from rapidocr_onnxruntime import RapidOCR

ocr_engine = RapidOCR()

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
WEBSITE_RE = re.compile(
    r"(?:https?://)?(?:www\.)[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/[^\s]*)?"
    r"|\b[a-zA-Z0-9-]+\.(?:com|pk|net|org|io|co|biz|edu|gov)(?:\.[a-z]{2})?\b",
    re.IGNORECASE,
)
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)?\d{3,4}[\s.-]?\d{3,4}(?:[\s.-]?\d{1,4})?"
)

TITLE_WORDS = [
    "ceo", "cto", "cfo", "coo", "cio", "chief", "president", "vice president", "vp",
    "director", "manager", "manger", "branch", "assistant manager", "general manager", "gm",
    "engineer", "developer", "architect", "designer", "analyst", "consultant",
    "officer", "executive", "coordinator", "specialist", "supervisor", "incharge",
    "founder", "co-founder", "owner", "proprietor", "partner", "head of", "lead",
    "sales", "marketing", "accountant", "administrator", "hr", "human resources",
    "representative", "advisor", "secretary", "auditor", "technician",
]

COMPANY_WORDS = [
    "pvt", "ltd", "limited", "inc", "llc", "corp", "corporation", "co", "& co",
    "mills", "textile", "textiles", "solutions", "technologies", "technology",
    "tech", "industries", "industrial", "group", "enterprises", "enterprise",
    "traders", "trading", "associates", "systems", "services", "international",
    "global", "financial", "bank", "holdings", "logistics", "engineering",
    "consulting", "software", "digital", "studio", "agency", "hospital",
    "university", "college", "foundation", "labs", "networks", "communications",
]

ADDRESS_WORDS = [
    "near", "opposite", "opp", "beside", "behind", "railway", "bazar", "bazaar",
    "road", "rd", "street", "st", "avenue", "ave", "block", "phase", "sector",
    "plot", "floor", "plaza", "tower", "building", "bldg", "suite", "office",
    "km", "town", "city", "colony", "market", "chowk", "boulevard", "park", "zone",
    "gulberg", "dha", "model town", "johar town", "raiwind", "manga", "kasur",
    "lahore", "karachi", "islamabad", "rawalpindi", "faisalabad", "multan",
    "sialkot", "peshawar", "quetta", "pakistan", "p.o. box", "po box",
]


def load_image(image_bytes: bytes) -> np.ndarray:
    img = Image.open(io.BytesIO(image_bytes))
    img = ImageOps.exif_transpose(img)
    if img.mode != "RGB":
        img = img.convert("RGB")

    # Upscale small/webcam photos and gently boost contrast & sharpness
    w, h = img.size
    if max(w, h) < 1600:
        scale = 1600 / max(w, h)
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    img = ImageEnhance.Contrast(img).enhance(1.15)
    img = ImageEnhance.Sharpness(img).enhance(1.2)
    return np.array(img)


def extract_phones(text: str) -> list:
    found = []
    for match in PHONE_RE.findall(text):
        cleaned = match.strip(" .-()")
        digits = re.sub(r"\D", "", cleaned)
        if 7 <= len(digits) <= 15:
            # Skip simple years or postal codes
            if len(digits) == 4:
                continue
            if cleaned not in found:
                found.append(cleaned)
    return found


def strip_label_prefix(line: str) -> str:
    return re.sub(
        r"^(?:tel|phone|ph|mob|mobile|cell|fax|email|e-mail|web|website|add|address)\s*[:.-]\s*",
        "",
        line,
        flags=re.IGNORECASE,
    ).strip()


def looks_like_person_name(line: str) -> bool:
    clean = re.sub(r"[^a-zA-Z\s.'-]", "", line).strip()
    if not clean or any(ch.isdigit() for ch in line):
        return False
    words = clean.split()
    if not (2 <= len(words) <= 4):
        return False
    lower = line.lower()
    if any(w in lower for w in COMPANY_WORDS + TITLE_WORDS + ADDRESS_WORDS):
        return False
    return True


def normalize_ocr_line(line: str) -> str:
    """Restore missing spaces OCR sometimes drops (skipping emails and URLs)."""
    text = line.strip()
    if not text:
        return ""
    if EMAIL_RE.search(text) or WEBSITE_RE.search(text):
        return text
    # Skip pure phone lines
    digits_only = re.sub(r"\D", "", text)
    letters_only = re.sub(r"[^a-zA-Z]", "", text)
    if len(digits_only) >= 7 and len(letters_only) <= 6:
        return text

    # Split CamelCase: "ChiefExecutiveOfficer" -> "Chief Executive Officer"
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    # Split word followed by number: "Office304" -> "Office 304", "Suite12" -> "Suite 12"
    text = re.sub(r"([A-Za-z])(\d)", r"\1 \2", text)
    # Split number followed by word: "123Anywhere" -> "123 Anywhere" (keep 1st/2nd/3rd/8th)
    text = re.sub(r"(\d)(?!(?:st|nd|rd|th)\b)([A-Za-z])", r"\1 \2", text)
    # Add space after comma/period followed by a letter or digit: "St.,Any" -> "St., Any"
    text = re.sub(r",([A-Za-z0-9])", r", \1", text)
    text = re.sub(r"\.([A-Z][a-z])", r". \1", text)
    # Clean spacing around ampersand: "LICERIA&CO" -> "LICERIA & CO"
    text = re.sub(r"\s*&\s*", " & ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_card_fields(ocr_items: list) -> dict:
    """
    ocr_items is a list of dicts: {"text": str, "height": float, "top": float}
    """
    cleaned_items = []
    for item in ocr_items:
        norm = normalize_ocr_line(item["text"])
        if norm:
            cleaned_items.append({"text": norm, "height": item["height"], "top": item["top"]})

    ocr_items = cleaned_items
    lines = [item["text"] for item in ocr_items]
    raw_text = "\n".join(lines)

    email = ""
    website = ""
    phones = []
    job_title = ""
    company = ""
    full_name = ""
    address_parts = []

    used_indices = set()

    # 1. Extract email, website, phones first
    for idx, line in enumerate(lines):
        if not email:
            em = EMAIL_RE.search(line)
            if em:
                email = em.group(0)
                used_indices.add(idx)

        # Website check (ignore email domain match)
        line_without_email = EMAIL_RE.sub("", line)
        if not website:
            wm = WEBSITE_RE.search(line_without_email)
            if wm:
                website = wm.group(0)
                used_indices.add(idx)

        line_phones = extract_phones(line_without_email)
        if line_phones:
            for p in line_phones:
                if p not in phones:
                    phones.append(p)
            # Mark line used if mostly phone/label text
            alpha_only = re.sub(r"[^a-zA-Z]", "", strip_label_prefix(line_without_email))
            if len(alpha_only) <= 6:
                used_indices.add(idx)

    # Hint company name from email domain if not a generic provider
    email_domain = ""
    if email and "@" in email:
        domain_part = email.split("@")[1].split(".")[0].lower()
        if domain_part not in {"gmail", "yahoo", "hotmail", "outlook", "live", "icloud"}:
            email_domain = domain_part

    # 2. Identify address lines
    for idx, line in enumerate(lines):
        if idx in used_indices:
            continue
        lower = line.lower()
        if any(re.search(rf"\b{re.escape(w)}\b", lower) for w in ADDRESS_WORDS):
            address_parts.append(strip_label_prefix(line))
            used_indices.add(idx)

    # 3. Identify company name
    for idx, line in enumerate(lines):
        if idx in used_indices:
            continue
        lower = line.lower()
        has_company_word = any(re.search(rf"\b{re.escape(w)}\b", lower) for w in COMPANY_WORDS)
        matches_domain = bool(email_domain and email_domain in re.sub(r"[^a-z]", "", lower))
        if has_company_word or matches_domain:
            company = line
            used_indices.add(idx)
            break

    # 4. Identify job title
    for idx, line in enumerate(lines):
        if idx in used_indices:
            continue
        lower = line.lower()
        if any(re.search(rf"\b{re.escape(w)}\b", lower) for w in TITLE_WORDS):
            job_title = line
            used_indices.add(idx)
            break

    # 5. Identify person name (prefer largest font height among name-like remaining lines)
    name_candidates = []
    for idx, item in enumerate(ocr_items):
        if idx in used_indices:
            continue
        text = item["text"].strip()
        if looks_like_person_name(text):
            name_candidates.append((item["height"], idx, text))

    if name_candidates:
        name_candidates.sort(key=lambda x: x[0], reverse=True)
        _, chosen_idx, full_name = name_candidates[0]
        used_indices.add(chosen_idx)

    # Fallback: if company still empty, pick the largest remaining non-used line
    if not company:
        remaining = [
            (item["height"], idx, item["text"].strip())
            for idx, item in enumerate(ocr_items)
            if idx not in used_indices and len(item["text"].strip()) >= 2
        ]
        if remaining:
            remaining.sort(key=lambda x: x[0], reverse=True)
            _, chosen_idx, company = remaining[0]
            used_indices.add(chosen_idx)

    # Fallback: if full_name still empty, use first remaining text line
    if not full_name:
        for idx, line in enumerate(lines):
            if idx not in used_indices and len(line) >= 2:
                full_name = line
                used_indices.add(idx)
                break

    return {
        "full_name": full_name,
        "job_title": job_title,
        "company": company,
        "phone": ", ".join(phones),
        "email": email,
        "website": website,
        "address": ", ".join(address_parts),
        "raw_text": raw_text,
    }


def scan_visitor_card(image_bytes: bytes) -> dict:
    img_array = load_image(image_bytes)
    result, _ = ocr_engine(img_array)

    if not result:
        return {
            "full_name": "",
            "job_title": "",
            "company": "",
            "phone": "",
            "email": "",
            "website": "",
            "address": "",
            "raw_text": "",
        }

    ocr_items = []
    for box, text, score in result:
        if score < 0.3 or not text.strip():
            continue
        ys = [pt[1] for pt in box]
        top = min(ys)
        height = max(ys) - top
        ocr_items.append({"text": text.strip(), "height": height, "top": top})

    # Sort top-to-bottom for natural reading order
    ocr_items.sort(key=lambda x: x["top"])
    return parse_card_fields(ocr_items)
