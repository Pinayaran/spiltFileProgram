# Fuel DM Key In: GUI + PDF Splitter

โปรแกรม Desktop (Tkinter) สำหรับงานใบส่งของ (delivery note) ของ IRPC รวมทุกขั้นตอนไว้ในหน้าต่างเดียว
แต่ละขั้นตอนเป็นแท็บหนึ่งแท็บ เปิดด้วย `GUI.py`

---

## งานในนี้เป็นของใคร

repo นี้เก็บ **เฉพาะส่วนที่ฉันทำ** คือ

1. **GUI ทั้งหมด** (`GUI.py` + โฟลเดอร์ `GUI/`) ได้แก่หน้าต่างหลัก แท็บทั้ง 5 ช่องกรอกค่า log console
   การรันงานเบื้องหลัง และระบบ build เป็น `.exe`
2. **`splitFileProgram.py`** ตัวแยกไฟล์ PDF ใบส่งของ (Tab 1) เขียนเองทั้งหมด

ส่วน **Tab 2–5** ฉันทำแค่ **หน้า GUI ที่ครอบสคริปต์** ตัวสคริปต์ที่ทำงานจริงเป็นของ **Sea**
และไม่ได้อยู่ใน repo นี้

| Tab | หน้าที่ | หน้า GUI | สคริปต์ที่ทำงานจริง |
|---|---|---|---|
| 1 ✂ PDF Splitter | แยก PDF ทีละหน้า ใช้ LLM อ่านข้อมูลแล้วจัดเข้าโฟลเดอร์ | ฉัน | **`splitFileProgram.py`: ฉัน ✅ อยู่ใน repo** |
| 2 ✓ Verify Data | เทียบเลข Delivery ใน Excel กับชื่อไฟล์ PDF | ฉัน | `verify_data.py`: Sea ❌ |
| 3 ⇄ Excel Transform | แปลง Excel ดิบเป็น template ของแผนก | ฉัน | `appV6.py` (+ `mapping_config.py`, `data-template.xlsx`): Sea ❌ |
| 4 ⚙ RPA (Transport Report) | บอท Playwright กรอกฟอร์มบนเว็บ + แนบไฟล์ | ฉัน | `RPA-v4.py`: Sea ❌ |
| 5 📎 RPA (Attach PDF) | แนบ PDF อย่างเดียว สำหรับรายการที่กรอกฟอร์มไปแล้ว | ฉัน | `rpa-attach-only.py`: Sea ❌ |

สำหรับ Tab 2–5 ไฟล์ที่ฉันเขียนคือ `*_tab.py` (หน้าจอ) และ `*_adapter.py` (ตัวเชื่อม)
adapter มีไว้เพราะสคริปต์ของ Sea อ่านค่า config ตั้งแต่ตอน import
adapter จึงตั้งค่า environment จากช่องในฟอร์มก่อน แล้วค่อยโหลดสคริปต์
ทำให้ค่าที่เห็นในฟอร์มเป็นค่าเดียวกับที่สคริปต์ใช้จริง โดยไม่ต้องแก้โค้ดของ Sea

---

## ถ้า clone repo นี้ไปอย่างเดียว อะไรใช้ได้บ้าง

- ✅ **เปิด GUI ได้ปกติ**
- ✅ **Tab 1 (PDF Splitter) ใช้งานได้เต็มที่**
- ❌ **Tab 2–5** เปิดดูหน้าได้ แต่กด Run แล้วจะขึ้น error ใน log ของแท็บนั้น เพราะไม่มีสคริปต์ของ Sea
  ถ้าต้องการใช้ ให้ขอไฟล์จาก Sea แล้ววางไว้ที่ root ของ repo (ไฟล์พวกนี้อยู่ใน `.gitignore` แล้ว จึงไม่หลุดขึ้น git)

  ```
  verify_data.py   appV6.py   RPA-v4.py   rpa-attach-only.py
  mapping_config.py   data-template.xlsx
  ```

- ❌ **build `.exe` ไม่ได้** ถ้าไม่มีไฟล์ของ Sea เพราะ `DeliveryToolbox.spec` ต้องรวม `appV6.py`, `RPA-v4.py`,
  `rpa-attach-only.py` และ `data-template.xlsx` เข้าไปใน .exe ด้วย

---

## ติดตั้งและรัน (จาก source)

ต้องมี **Python 3.10+** บน Windows (ตัวติดตั้งปกติมี `tkinter` มาให้แล้ว)
และต้องเข้าถึง LiteLLM gateway ของ IRPC (`https://aigw.irpc.co.th`) ได้

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env      # แล้วเปิด .env ใส่ค่าจริง
python GUI.py               # หรือ: python -m GUI
```

### ไฟล์ `.env`

ทุกค่าใน `.env` เป็นแค่ **ค่าเริ่มต้น** ของช่องใน GUI แก้ในหน้าต่างก่อนกด Run ได้เสมอ
ไฟล์ `.env` อยู่ใน `.gitignore` เพราะมีรหัสผ่านและ API key **ห้าม commit เด็ดขาด**

ค่าที่ Tab 1 ต้องใช้:

| ตัวแปร | ความหมาย |
|---|---|
| `LITELLM_PROXY_API_KEY` | key ของ LiteLLM gateway |
| `Folder` | โฟลเดอร์ที่มี PDF สแกนมา |
| `OUTPUT` | โฟลเดอร์ปลายทาง |
| `Cost_input` / `Cost_cached` / `Cost_output` | ราคาต่อ 1 ล้าน token ใช้คำนวณค่าใช้จ่าย |

> ⚠️ ค่า `Cost_*` ทั้ง 3 ตัวไม่มีค่า default ถ้าไม่ใส่ splitter จะ crash ทันทีตอนเริ่ม
> ([splitFileProgram.py:27-29](splitFileProgram.py#L27-L29)) ถ้าไม่สนใจค่าใช้จ่าย ให้ใส่ `0`

---

## Tab 1: splitFileProgram.py ทำงานยังไง

1. แยก PDF ที่สแกนมาเป็นไฟล์ละ 1 หน้า เก็บไว้ในโฟลเดอร์ชั่วคราว `temp_<uuid>`
   (ใช้ uuid เพื่อให้หลายคนรันพร้อมกันบน shared drive ได้โดยไม่ชนกัน)
2. แต่ละหน้าถูก crop เป็น 4 ส่วน แล้วส่งให้ LLM (`gpt-5.2` ผ่าน gateway ของ IRPC) อ่าน **พร้อมกันทั้ง 4 ส่วน**
   - ทั้งหน้า: สีพื้นหลัง (เขียว/เหลือง/ชมพู = ยกเลิก) + เลขตัวใหญ่มุมขวาล่าง
   - หัวกระดาษขวาบน: วันที่จัดส่ง
   - คอลัมน์ Delivery No. (ซูม 700 dpi): เลข Delivery 10 หลัก
   - ตาราง: รหัสสินค้า
3. ย้ายแต่ละหน้าไปไว้ที่ `OUTPUT\<วันที่>\<หมวด>\<เลข>.pdf`
   - `canceled`: ใบยกเลิก ตั้งชื่อไฟล์ตามเลขมุมขวาล่าง
   - `unused_product`: สินค้าอยู่ในรายการ `notUsed_product.txt`
   - `ok`: ใบปกติ ตั้งชื่อไฟล์ตามเลข Delivery
4. ลบโฟลเดอร์ชั่วคราว แล้วแสดงจำนวน token และค่าใช้จ่ายรวม

รายการสินค้าที่ไม่ต้องการอยู่ใน `notUsed_product.txt` (บรรทัดแรกเป็นหัวข้อ ไม่ถูกอ่าน) แก้ได้โดยไม่ต้อง build ใหม่

`splitFileProgram.py` รันเดี่ยว ๆ โดยไม่ผ่าน GUI ได้ด้วย: `python splitFileProgram.py` (ใช้ค่า `Folder` / `OUTPUT` จาก `.env`)

---

## โฟลเดอร์ `dist/` และไฟล์ `.exe`

**ไฟล์ `DeliveryToolbox.exe` ไม่ได้อยู่ใน repo** ด้วยเหตุผลสองข้อ

- ไฟล์ใหญ่ประมาณ 140 MB เกินขนาดที่ git ควรเก็บ (GitHub รับไม่เกิน 100 MB ต่อไฟล์)
- ใน .exe มีสคริปต์ของ Sea รวมอยู่ด้วย

ใน `dist/` ของ repo จึงมีแค่ไฟล์ที่ต้องวางคู่กับ .exe:

```
dist/
  .env.example          ← copy เป็น .env แล้วใส่ค่าจริง
  notUsed_product.txt
```

### build `.exe` เอง

ต้องมีไฟล์ของ Sea ครบก่อน (ดูหัวข้อด้านบน) แล้วรัน:

```powershell
pip install pyinstaller pandas openpyxl playwright
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

จะได้ `dist\DeliveryToolbox.exe` (ไฟล์เดียว) และ `build.ps1` จะ copy `.env`, `notUsed_product.txt`,
`mapping_config.py` ไปวางข้าง .exe ให้

เวลาส่งโปรแกรมให้คนอื่น ให้ส่ง **ทั้งโฟลเดอร์ `dist\`** (.exe + ไฟล์ข้าง ๆ) และเครื่องปลายทางต้องติดตั้ง
**Google Chrome** (RPA ใช้ Chrome ที่ติดตั้งในเครื่อง ไม่ได้รวม Chromium มาใน .exe)

ข้อควรรู้ก่อนแก้ `DeliveryToolbox.spec`:

- สคริปต์ของ Sea ถูกโหลดจาก path ของไฟล์ ไม่ได้ `import` ตรง ๆ PyInstaller จึงมองไม่เห็นว่าสคริปต์เหล่านั้นใช้ library อะไร
  ต้องใส่ชื่อ library เองใน `hiddenimports` / `collect_all`
- `excludes` ตัด `torch`, `scipy`, `transformers` ฯลฯ ที่ litellm ลากมาด้วยแต่โปรแกรมนี้ไม่ได้ใช้
  ทำให้ไฟล์เล็กลงหลายร้อย MB **อย่าลบออก**
- ถ้า .exe ปิดตัวเองก่อนหน้าต่างขึ้น ให้เปลี่ยน `console=False` เป็น `True` ชั่วคราว จะเห็น error ใน terminal

---

## โครงสร้าง repo

```
GUI.py                 จุดเริ่มโปรแกรม
GUI/
  app.py               หน้าต่างหลัก, header, การจัดแท็บ
  config.py            path ของโปรเจกต์, อ่าน .env, แยกกรณีรันจาก source / จาก .exe
  theme.py             สี ฟอนต์ DPI
  widgets.py           log console, แถวฟอร์ม, class พื้นฐานของแท็บ
  runner.py            รันงานใน background thread + ส่ง log เข้าแต่ละแท็บ
  splitter_tab.py      Tab 1
  verify_tab.py        Tab 2
  transform_tab.py     Tab 3  + transform_adapter.py
  rpa_tab.py           Tab 4  + rpa_adapter.py
  attach_tab.py        Tab 5  + attach_adapter.py
splitFileProgram.py    ตัวแยก PDF (Tab 1)
notUsed_product.txt    รหัสสินค้าที่ไม่ต้องการ
irpclogo.webp          โลโก้มุมขวาบน
DeliveryToolbox.spec   ตั้งค่า PyInstaller
build.ps1              build .exe + copy ไฟล์ข้าง .exe
requirements.txt       library ที่ต้องติดตั้ง
.env.example           ตัวอย่าง .env (ไม่มีค่าจริง)
dist/                  ไฟล์ที่ต้องวางคู่กับ .exe
```

---

## ข้อควรรู้

- **รันหลายแท็บพร้อมกันได้** มีแค่การกันไม่ให้กด Run แท็บเดียวกันซ้ำ log ของแต่ละงานแยกไปตามแท็บของตัวเอง
  ถ้าปิดหน้าต่างระหว่างที่มีงานรันอยู่ โปรแกรมจะถามยืนยันก่อน
- **Tab 1 ส่งต่อให้ Tab 2 อัตโนมัติ** แยกไฟล์เสร็จแล้ว โฟลเดอร์ `ok` ที่ได้จะถูกใส่ในช่องของ Tab 2 ให้เลย
- **จะเปิดโปรแกรมจากโฟลเดอร์ไหนก็ได้** `main()` จะเปลี่ยนไปที่ root ของโปรเจกต์ (หรือโฟลเดอร์ของ .exe) เอง
  ไฟล์ `.env` และ `notUsed_product.txt` จึงต้องอยู่ที่ root หรือข้าง .exe
