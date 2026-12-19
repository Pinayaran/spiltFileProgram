import base64
import os
import re
import shutil
import threading
import time
import uuid
import warnings
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv
from pydantic import BaseModel, Field
import pymupdf
import litellm
from litellm import completion

warnings.filterwarnings("ignore", category=UserWarning, module="pydantic.main")

load_dotenv()

litellm.suppress_debug_info = True

LITELLM_PROXY_API_KEY = os.getenv("LITELLM_PROXY_API_KEY")

input_folder = os.getenv("Folder")
output_folder = os.getenv("OUTPUT")
cost_input = float(os.getenv("Cost_input")) / 1_000_000
cost_cached = float(os.getenv("Cost_cached")) / 1_000_000
cost_output = float(os.getenv("Cost_output")) / 1_000_000

token_usage = {
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "total_tokens": 0,
    "total_cost": 0.0,
}

# open(file, mode='r', buffering=-1, encoding=None,
#       errors=None, newline=None, closefd=True, opener=None)
# get the list of unused pro duct
with open("notUsed_product.txt", "r", encoding="utf-8") as f:
    UNUSED_PRODUCTS = [
        line.strip().upper()
        for line in f.readlines()[1:]
        if line.strip()
    ]


# create class :
#    PageInfo inherit from BaseModel which mean Pageinfo get all feature of BaseModel
#    BAseModel is a parent class (from Pydantic library)
# Field() : to tell LLM the def
class PageInfo(BaseModel):
    is_canceled: bool = Field(description="True if the page background is a clearly non-white color such as green, yellow, or pink. Pure white or slight blue tint from scanning = False.")
    shipment_date: str = Field(description="The date next to เลขที่ใบจัดส่ง / Shipment No. Format: DD/MM/YYYY. Return empty string if not found.")
    delivery_no: str = Field(description="The delivery number in the table (column header: Delivery No. / เลขที่ใบกำกับการส่ง). Return ONLY the number, 10 digits.")
    product_code: str = Field(description="The product code(s) in the 5th column (รหัสสินค้า / Product code). If multiple rows, join with comma e.g. 'GSH 95A, HSD (B7)A'.")
    bottom_right_number: str = Field(description="The large bold number at the bottom-right corner of the page e.g. '1400642'. Return ONLY the number.")
    is_unused: bool = Field(description=f"True if product_code (or any of them if multiple) matches any item in this list: {', '.join(UNUSED_PRODUCTS)}. Case-insensitive match.")


# Separate schemas per image call — each LLM call only needs to fill in the
# fields relevant to the crop it's looking at.
class FullPageInfo(BaseModel):
    is_canceled: bool = Field(description="True ONLY if background is clearly green, yellow, or pink. White or light blue = False.")
    bottom_right_number: str = Field(description="The large bold number at the bottom-right corner e.g. '1400642'. Return ONLY the number.")


class TableInfo(BaseModel):
    product_code: str = Field(description="Value under 'รหัสสินค้า' / 'Product code'. If multiple rows, separate with comma.")
    is_unused: bool = Field(description=f"True if product_code matches any item in this list (case-insensitive): {', '.join(UNUSED_PRODUCTS)}.")


# One helper for every LLM call in this script.
# Pass the image crop(s) + the prompt, and optionally a Pydantic schema:
#   - schema given  -> returns a validated model instance (structured output)
#   - schema = None -> returns the raw text reply (for the regex-parsed fields)
# Token usage + cost are accumulated into token_usage on every call, so the
# callers below don't have to repeat any of the litellm boilerplate.
def ask_llm(prompt: str, images, schema=None, detail: str = None, label: str = ""):
    # images: one base64 PNG string, or a list of them
    if isinstance(images, str):
        images = [images]

    content = []
    for img in images:
        image_url = {"url": f"data:image/png;base64,{img}"}
        if detail:
            image_url["detail"] = detail
        content.append({"type": "image_url", "image_url": image_url})
    content.append({"type": "text", "text": prompt})

    # response_format is only added when a schema is given; passing it as None
    # to some litellm versions can trip up the request.
    kwargs = {}
    if schema is not None:
        kwargs["response_format"] = schema

    # --- วัดเวลาแต่ละ call (ปิดไว้ ไม่รัน — เอา # ออกทั้ง 3 บรรทัดถ้าจะ debug เวลา) ---
    # call_start = time.time()

    response = completion(
        model="gpt-5.2",
        api_base="https://aigw.irpc.co.th",
        api_key=LITELLM_PROXY_API_KEY,
        messages=[{"role": "user", "content": content}],
        **kwargs,
    )

    # elapsed = time.time() - call_start
    # print(f"    [llm] {label or 'call'}: {elapsed:.2f}s")

    _track_usage(response.usage)

    text = response.choices[0].message.content
    if schema is None:
        return text
    return schema.model_validate_json(text)


# litellm returns token counts on response.usage; the cached-token count lives
# under usage.prompt_tokens_details when the gateway reports it (0 if it doesn't).
# The lock guards token_usage because the 4 calls per page now run on separate
# threads — without it the += updates could race and lose counts.
_usage_lock = threading.Lock()


def _track_usage(usage):
    cached = 0
    details = getattr(usage, "prompt_tokens_details", None)
    if details is not None:
        cached = getattr(details, "cached_tokens", 0) or 0

    with _usage_lock:
        token_usage["prompt_tokens"] += usage.prompt_tokens
        token_usage["completion_tokens"] += usage.completion_tokens
        token_usage["total_tokens"] += usage.total_tokens
        token_usage["total_cost"] += (
            (usage.prompt_tokens - cached) * cost_input
            + usage.completion_tokens * cost_output
            + cached * cost_cached
        )


def extract_date(raw_text: str) -> str:
    match = re.search(r"\d{2}/\d{2}/\d{4}", raw_text)
    return match.group(0) if match else ""


def extract_delivery_no(raw_text: str) -> str:
    matches = re.findall(r"\d{10}", raw_text)
    return matches[-1] if matches else ""


# Temp folder is named with a random GUID (temp_<uuid>) so runs never collide
# on a shared drive even when two people process files at the same time.
# uuid.uuid4().hex : a unique 32-char hex GUID for this run
# os.makedirs(..., exist_ok=True) : os.makedirs(name, mode=0o777 (permission ), exist_ok=False)
# Returns the temp folder path so the split/categorize/cleanup steps use the same one.
def create_folders(output_folder: str) -> str:
    temp_folder = os.path.join(output_folder, f"temp_{uuid.uuid4().hex}")
    os.makedirs(temp_folder, exist_ok=True)
    return temp_folder


#pymupdf.() -> to open new file
#insert_pdf -> to copy frome sorce page to new page
#  new_page.insert_pdf(source page, from_page= start page, to_page=end-page)
def split_to_temp(pdf_path: str, temp_folder: str):
    doc = pymupdf.open(pdf_path)
    print(f"Splitting {len(doc)} pages to temp folder...")

    for page_num in range(len(doc)):
        temp_path = os.path.join(temp_folder, f"page_{page_num + 1}.pdf")
        new_doc = pymupdf.open()
        new_doc.insert_pdf(doc, from_page=page_num, to_page=page_num)
        new_doc.save(temp_path)
        new_doc.close()
        print(f"Split {page_num} page")

    doc.close()
    print("Split done!\n")


# page is an object so page.rect is for get dimension of page
# (x0, y0) ─────────── (x1, y0)
#     │                     │
#     │      PDF page       │
#     │                     │
# (x0, y1) ─────────── (x1, y1)
# pymupdf.Rect(x0, y0, x1, y1) for the choosen area
# get_pixmap(dpi=300, clip=crop_rect) : turn pdf -> image
def analyze_page(page) -> PageInfo:
    rect = page.rect

    # Full page (clipped) for is_canceled + bottom_right_number
    full_clip = pymupdf.Rect(rect.x0, rect.height * 0.15, rect.x1, rect.y1)
    pix_full = page.get_pixmap(dpi=200, clip=full_clip)
    img_full = base64.b64encode(pix_full.tobytes("png")).decode("utf-8")

    # Date crop — top-right header block
    date_rect = pymupdf.Rect(rect.width * 0.55, rect.height * 0.13, rect.x1, rect.height * 0.25)
    pix_date = page.get_pixmap(dpi=300, clip=date_rect)
    img_date = base64.b64encode(pix_date.tobytes("png")).decode("utf-8")

    # Table crop — product_code + is_unused (high contrast)
    table_rect = pymupdf.Rect(rect.x0, rect.height * 0.38, rect.width * 0.50, rect.height * 0.65)
    pix_table = page.get_pixmap(dpi=700, clip=table_rect)
    img_table = base64.b64encode(pix_table.tobytes("png")).decode("utf-8")

    # Delivery-number zoom crop — narrow crop around just the "Delivery No."
    # column, so digits render bigger/sharper than in the wider table_rect crop.
    # If this cuts off digits or grabs the wrong column, open
    # debug_crops/delivery_zoom.png and adjust the width fractions below.
    delivery_zoom_rect = pymupdf.Rect(rect.width * 0.04, rect.height * 0.38, rect.width * 0.27, rect.height * 0.65)
    pix_delivery_zoom = page.get_pixmap(dpi=700, clip=delivery_zoom_rect)
    img_delivery_zoom = base64.b64encode(pix_delivery_zoom.tobytes("png")).decode("utf-8")

    # The 4 calls below don't depend on each other (each reads a different crop),
    # so we fire them all at once on a thread pool. Since each call is just
    # waiting on the network/model, wall time drops from the sum of the 4 to
    # roughly the slowest single one. ask_llm still tracks tokens per call.
    with ThreadPoolExecutor(max_workers=4) as pool:
        # pool.submit -> สั่งให้ทำงานดดยไม่ต้องรอผล โค้ดวิ่งต่อได้เลย
        # future = pool.submit(ฟังก์ชัน, arg1, arg2, key=value)
        # Call 1: full page → is_canceled + bottom_right_number
        f_full = pool.submit(
            ask_llm,
            prompt=(
                "Check background color for is_canceled — True ONLY if clearly green, yellow, or pink. White or light blue = False.\n"
                "Find bottom_right_number — the large bold standalone number at the bottom-right corner."
            ),
            images=img_full,
            schema=FullPageInfo,
            label="full",
        )

        # Call 2: date crop → shipment_date (raw text, no schema — structured
        # output made the model default to empty more often, since it weighs the
        # schema's Field description over the prompt text)
        f_date = pool.submit(
            ask_llm,
            prompt=(
                "This image contains a stamped or handwritten date in DD/MM/YYYY format.\n"
                "A pen line crossing through or under the digits is common and does NOT mean the date is missing — "
                "the digits are still visible beneath or around the line. Read them carefully, digit by digit.\n"
                "Only return an empty string if there are truly no digits anywhere in the image — "
                "a line through the date is not a reason to return empty.\n"
                "Return the date as 1 line, format DD/MM/YYYY.\n"
                "If you find 2 dates pls select the below one"
            ),
            images=img_date,
            label="date",
        )

        # Call 3a: delivery_no zoom crop → delivery_no (raw text, no schema —
        # same bias issue as the date field above). Only the zoomed crop is sent
        # — adding the wide table image back in as "context" made the model
        # second-guess correct reads.
        f_delivery = pool.submit(
            ask_llm,
            prompt=(
                "This image is a zoomed-in crop of the 'เลขที่ใบกำกับการส่ง' / 'Delivery No.' column.\n"
                "Read the 10-digit Delivery No.\n"
                "5 and 6 are the most commonly confused digits in this font: 5 has a flat/open bottom, "
                "6 has a fully closed loop at the bottom. Check the bottom of each digit carefully.\n"
                "First, read each digit one by one based on its actual shape — do not assume a prefix.\n"
                "Then, on the last line, write your final answer as exactly 10 digits with no spaces, "
                "prefixed with 'Final: ' (e.g. 'Final: 3012653583')."
                # """คุณเป็น OCR Engine สำหรับอ่านเอกสาร

                #     ดึงเฉพาะ Delivery No.

                #     กฎ

                #     - มองหา column "Delivery No."
                #     - อ่านเฉพาะค่าที่อยู่ใต้หัวข้อนี้
                #     - ต้องเป็นตัวเลข 10 หลัก
                #     - ห้ามเดา
                #     - ถ้าอ่านไม่ครบให้คืนค่า null
                #     - ห้ามอ่านข้อความจากคอลัมน์ Temp หรือ API
                #     - ตอบกลับตาม Structured Output เท่านั้น"""
            ),
            images=img_delivery_zoom,
            detail="high",
            label="delivery",
        )

        # Call 3b: table crop → product_code + is_unused
        f_table = pool.submit(
            ask_llm,
            prompt=(
                "From this delivery table:\n"
                "- product_code: value under 'รหัสสินค้า' / 'Product code'. Multiple rows = comma separated.\n"
                "  product_code has low chance to contain 8\n"
                f"- is_unused: True if product_code matches any of: {', '.join(UNUSED_PRODUCTS)}."
            ),
            images=img_table,
            schema=TableInfo,
            label="table",
        )

        # .result() blocks until each call finishes (and re-raises any error it
        # hit inside the thread).
        r_full = f_full.result()
        date_text = f_date.result()
        delivery_text = f_delivery.result()
        r_table = f_table.result()

    shipment_date = extract_date(date_text)
    delivery_no = extract_delivery_no(delivery_text)

    return PageInfo(
        is_canceled=r_full.is_canceled,
        bottom_right_number=r_full.bottom_right_number,
        shipment_date=shipment_date,
        delivery_no=delivery_no,
        product_code=r_table.product_code,
        is_unused=r_table.is_unused,
    )


# after llm the struct of PageInfo turn into info
# info is instance
def get_destination_folder(info: PageInfo) -> str:
    if info.is_canceled:
        return "canceled"
    if info.is_unused:
        return "unused_product"
    return "ok"


# os.listdir() : return list of file in the folder
# enumerata is give both index + value, in this term without enum its would give only filename
def categorize_pages(output_folder: str, temp_folder: str, stop_event=None):
    temp_files = sorted(os.listdir(temp_folder))
    print(f"Analyzing {len(temp_files)} pages...\n")

    for i, filename in enumerate(temp_files):
        if stop_event is not None and stop_event.is_set():
            print("Stopped by user.")
            break

        temp_path = os.path.join(temp_folder, filename)
        print(f"Analyzing {filename} ({i + 1}/{len(temp_files)})...")

        doc = pymupdf.open(temp_path)
        info = analyze_page(doc[0])
        doc.close()

        if info.is_canceled:
            new_filename = info.bottom_right_number.strip() or filename
        else:
            new_filename = info.delivery_no.strip() or filename

        folder = get_destination_folder(info)
        date_folder = info.shipment_date.strip().replace("/", "-") or "unknown_date"
        dest_folder = os.path.join(output_folder, date_folder, folder)
        os.makedirs(dest_folder, exist_ok=True)

        dest_path = os.path.join(dest_folder, f"{new_filename}.pdf")
        shutil.move(temp_path, dest_path)
        print(f"  → {date_folder}/{folder}/{new_filename}.pdf  (product: {info.product_code}, canceled: {info.is_canceled})\n")


#shutil stands for "shell utilities" — it provides file operations like copy, move, delete.
# os.remove("file.pdf")              # deletes a SINGLE file only
# os.rmdir("folder")                 # deletes a folder but ONLY if empty ❌
# shutil.rmtree("folder")            # deletes folder + ALL contents inside ✅
def cleanup_temp(temp_folder: str):
    shutil.rmtree(temp_folder)
    print("\nTemp folder removed.")


def print_token_summary():
    print("\n── Token Usage Summary ──────────────────")
    print(f"  Prompt tokens    : {token_usage['prompt_tokens']}")
    print(f"  Completion tokens: {token_usage['completion_tokens']}")
    print(f"  Total tokens     : {token_usage['total_tokens']}")
    print(f"  Total cost       : ${token_usage['total_cost']:.4f}")
    print("─────────────────────────────────────────")


def main():
    pdf_files = [f for f in os.listdir(input_folder) if f.endswith(".pdf")]

    for file_name in pdf_files:
        pdf_path = os.path.join(input_folder, file_name)
        print(f"\nProcessing: {file_name}")

        file_start = time.time()
        temp_folder = create_folders(output_folder)
        split_to_temp(pdf_path, temp_folder)
        categorize_pages(output_folder, temp_folder)
        cleanup_temp(temp_folder)
        elapsed = time.time() - file_start
        print(f"  Time for {file_name}: {elapsed:.2f}s")

    print_token_summary()
    print("\nDone!")


if __name__ == "__main__":
    main()
