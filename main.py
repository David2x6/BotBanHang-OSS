import asyncio
import json
import os
import re
import secrets
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from html import escape
from typing import Annotated

import uvicorn
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from config import PROJECT_ROOT, load_settings

settings = load_settings()
BOT_TOKEN = settings.bot_token
BANK_ID = settings.bank_id
BANK_ACCOUNT = settings.bank_account
ACCOUNT_NAME = settings.account_name
ADMIN_ID = settings.admin_id
SEPAY_TOKEN = settings.sepay_token

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


@asynccontextmanager
async def lifespan(app: FastAPI):
    polling_task = asyncio.create_task(
        dp.start_polling(
            bot, handle_signals=False, close_bot_session=False, handle_as_tasks=False
        )
    )
    try:
        yield
    finally:
        polling_task.cancel()
        with suppress(asyncio.CancelledError):
            await polling_task
        await bot.session.close()


app = FastAPI(title="BotBanHang", lifespan=lifespan)
security = HTTPBasic()


def require_admin(
    credentials: Annotated[HTTPBasicCredentials, Depends(security)],
):
    valid_username = secrets.compare_digest(
        credentials.username.encode("utf-8"), settings.admin_username.encode("utf-8")
    )
    valid_password = secrets.compare_digest(
        credentials.password.encode("utf-8"), settings.admin_password.encode("utf-8")
    )
    if not (valid_username and valid_password):
        raise HTTPException(
            status_code=401,
            detail="Invalid administrator credentials",
            headers={"WWW-Authenticate": "Basic"},
        )


# File lưu trữ dữ liệu
USERS_FILE = str(PROJECT_ROOT / "users.json")
ITEMS_FILE = str(PROJECT_ROOT / "items.json")
CATALOG_FILE = str(PROJECT_ROOT / "data.json")
TRANSACTIONS_FILE = str(PROJECT_ROOT / "transactions.json")
HISTORY_FILE = str(PROJECT_ROOT / "history.json")

# ==========================================
# 2. HỆ THỐNG JSON DATABASE
# ==========================================


def load_json(file_path, default_value):
    if not os.path.exists(file_path):
        save_json(file_path, default_value)
        return default_value
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default_value


def save_json(file_path, data):
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def get_balance(user_id):
    users = load_json(USERS_FILE, {})
    return users.get(str(user_id), 0)


def add_balance(user_id, amount):
    users = load_json(USERS_FILE, {})
    users[str(user_id)] = users.get(str(user_id), 0) + amount
    save_json(USERS_FILE, users)


def add_history(user_id, type_msg, amount, detail, account_info=""):
    history = load_json(HISTORY_FILE, [])
    # Lấy giờ Việt Nam (GMT+7)
    now = datetime.now(timezone(timedelta(hours=7))).strftime("%d/%m/%Y %H:%M:%S")
    history.append(
        {
            "user_id": str(user_id),
            "time": now,
            "type": type_msg,
            "amount": amount,
            "detail": detail,
            "account": account_info,
        }
    )
    save_json(HISTORY_FILE, history[-1000:])


def get_actual_stock(product_id):
    items = load_json(ITEMS_FILE, [])
    return sum(1 for i in items if i["product_id"] == product_id and i["is_sold"] == 0)


def pick_item_and_sell(product_id):
    items = load_json(ITEMS_FILE, [])
    for item in items:
        if item["product_id"] == product_id and item["is_sold"] == 0:
            item["is_sold"] = 1
            save_json(ITEMS_FILE, items)
            return item["content"]
    return None


def load_products():
    return load_json(CATALOG_FILE, [])


# ==========================================
# 3. GIAO DIỆN BOT TELEGRAM
# ==========================================
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    add_balance(user_id, 0)
    keyboard = types.ReplyKeyboardMarkup(
        keyboard=[
            [
                types.KeyboardButton(text="🛒 Danh mục"),
                types.KeyboardButton(text="💰 Số dư"),
            ],
            [
                types.KeyboardButton(text="📜 Lịch sử"),
                types.KeyboardButton(text="➕ Nạp tiền"),
            ],
        ],
        resize_keyboard=True,
    )
    await message.answer(
        f"🤖 {settings.shop_name} xin chào mừng bạn!", reply_markup=keyboard
    )


@dp.message(F.text == "💰 Số dư")
async def check_balance(message: types.Message):
    balance = get_balance(message.from_user.id)
    await message.answer(
        f"💼 Số dư hiện tại của bạn là: **{balance:,}đ**\n🆔 ID: `{message.from_user.id}`",
        parse_mode="Markdown",
    )


@dp.message(F.text == "📜 Lịch sử")
async def show_history(message: types.Message):
    user_id = str(message.from_user.id)
    history = [h for h in load_json(HISTORY_FILE, []) if h["user_id"] == user_id]
    if not history:
        await message.answer("❌ Bạn chưa có giao dịch nào!")
        return
    msg = "📜 **5 GIAO DỊCH GẦN NHẤT:**\n\n"
    for h in history[-5:]:
        emoji = "➕" if "Nạp" in h["type"] else "🛒"
        msg += f"{emoji} **{escape(str(h['type']))}** ({escape(str(h['time']))})\n💰 `{h['amount']:,}đ` - {escape(str(h['detail']))}\n"
        msg += "------------------\n"
    await message.answer(msg, parse_mode="Markdown")


@dp.message(F.text == "➕ Nạp tiền")
async def cmd_naptien(message: types.Message):
    user_id = message.from_user.id
    cu_phap = f"NAP {user_id}"
    qr_url = f"https://img.vietqr.io/image/{BANK_ID}-{BANK_ACCOUNT}-compact2.png?amount=0&addInfo={cu_phap}&accountName={ACCOUNT_NAME}"
    cancel_btn = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Hủy nạp tiền", callback_data="cancel_deposit"
                )
            ]
        ]
    )
    await message.answer_photo(
        photo=qr_url,
        caption=f"💳 **CHUYỂN KHOẢN TỰ ĐỘNG**\n\n🏦 NH: {BANK_ID}\n🔢 STK: `{BANK_ACCOUNT}`\n👤 Tên: {ACCOUNT_NAME}\n📝 ND: `{cu_phap}`\n\n✅ Tiền cộng tự động sau 1-2 phút.",
        reply_markup=cancel_btn,
        parse_mode="Markdown",
    )


@dp.callback_query(F.data == "cancel_deposit")
async def process_cancel_deposit(callback: types.CallbackQuery):
    await callback.message.delete()
    await callback.answer("Đã hủy yêu cầu nạp tiền.")


async def get_catalog_text():
    # Lấy giờ Việt Nam (GMT+7)
    current_time = datetime.now(timezone(timedelta(hours=7))).strftime("%H:%M:%S")
    return f"👉 **CHỌN SẢN PHẨM BÊN DƯỚI:**\n\n*(Cập nhật lúc: {current_time})*"


@dp.message(F.text == "🛒 Danh mục")
async def show_catalog(message: types.Message):
    products = load_products()
    if not products:
        await message.answer("Hiện tại shop chưa có sản phẩm nào!")
        return
    builder = InlineKeyboardBuilder()
    for p in products:
        stock = get_actual_stock(p["id"])
        builder.row(
            types.InlineKeyboardButton(
                text=f"{p['name']} — {p['price']:,}đ (còn {stock})",
                callback_data=f"buy_{p['id']}",
            )
        )
    builder.row(types.InlineKeyboardButton(text="🔄 Làm mới", callback_data="refresh"))
    text = await get_catalog_text()
    await message.answer(text, reply_markup=builder.as_markup(), parse_mode="Markdown")


@dp.callback_query(F.data == "refresh")
async def process_refresh(callback: types.CallbackQuery):
    products = load_products()
    builder = InlineKeyboardBuilder()
    for p in products:
        stock = get_actual_stock(p["id"])
        builder.row(
            types.InlineKeyboardButton(
                text=f"{p['name']} — {p['price']:,}đ (còn {stock})",
                callback_data=f"buy_{p['id']}",
            )
        )
    builder.row(types.InlineKeyboardButton(text="🔄 Làm mới", callback_data="refresh"))
    text = await get_catalog_text()
    try:
        await callback.message.edit_text(
            text, reply_markup=builder.as_markup(), parse_mode="Markdown"
        )
        await callback.answer("🔄 Đã cập nhật!")
    except Exception:
        await callback.answer("Đã mới nhất!")


@dp.callback_query(F.data.startswith("buy_"))
async def process_buy(callback: types.CallbackQuery):
    product_id = callback.data.replace("buy_", "", 1)
    user_id = callback.from_user.id
    product = next(
        (p for p in load_json(CATALOG_FILE, []) if p["id"] == product_id), None
    )

    if not product:
        await callback.answer("❌ Gói này không còn tồn tại!", show_alert=True)
        return

    balance = get_balance(user_id)
    if balance < product["price"]:
        await callback.answer(
            f"❌ Bạn thiếu {(product['price'] - balance):,}đ", show_alert=True
        )
        return

    content = pick_item_and_sell(product_id)
    if not content:
        await callback.answer("❌ Gói này hiện đang hết hàng!", show_alert=True)
        return

    add_balance(user_id, -product["price"])
    add_history(
        user_id, "Mua hàng", product["price"], f"Gói {product['name']}", content
    )

    msg = (
        "✅ <b>MUA HÀNG THÀNH CÔNG!</b>\n\n"
        f"🛒 Sản phẩm: <b>{escape(str(product['name']))}</b>\n"
        f"💰 Giá: <b>{product['price']:,}đ</b>\n\n"
        f"👇 <b>THÔNG TIN SẢN PHẨM:</b>\n<code>{escape(content)}</code>\n\n"
        f"💼 Số dư còn lại: <b>{get_balance(user_id):,}đ</b>"
    )
    await bot.send_message(chat_id=user_id, text=msg, parse_mode="HTML")
    await callback.answer("✅ Mua thành công!")


@dp.message(Command("add"))
async def cmd_add(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    try:
        parts = message.text.split(" ", 2)
        p_id, p_content = parts[1], parts[2]
        items = load_json(ITEMS_FILE, [])
        items.append({"product_id": p_id, "content": p_content, "is_sold": 0})
        save_json(ITEMS_FILE, items)
        await message.answer(f"✅ Đã nạp hàng cho `{p_id}`")
    except Exception:
        await message.answer("Sử dụng: `/add [id_gói] [nội dung]`")


# ==========================================
# LỆNH TRỢ GIÚP (/help)
# ==========================================
@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    user_id = message.from_user.id

    # 1. Hướng dẫn cơ bản dành cho tất cả mọi người
    help_text = (
        f"🤖 **HƯỚNG DẪN SỬ DỤNG {settings.shop_name}**\n\n"
        "🔹 /start - Mở Menu chính của Shop\n"
        "🔹 **🛒 Danh mục** - Xem và mua các gói tài khoản\n"
        "🔹 **💰 Số dư** - Xem số tiền hiện có và ID của bạn\n"
        "🔹 **📜 Lịch sử** - Kiểm tra 5 giao dịch mua/nạp gần nhất\n"
        "🔹 **➕ Nạp tiền** - Nhận thông tin chuyển khoản tự động\n\n"
        "💬 *Nếu cần hỗ trợ thêm, vui lòng liên hệ Admin!*"
    )

    # 2. Hướng dẫn nâng cao CHỈ HIỆN CHO ADMIN
    if user_id == ADMIN_ID:
        help_text += (
            "\n\n👑 **LỆNH BÍ MẬT DÀNH CHO ADMIN** 👑\n"
            "🔸 `/add [id_gói] [acc_info]` - Thêm 1 acc vào kho\n"
            "   *(Ví dụ: /add grok1thang demo@example.com|demo-password)*\n"
            "🔸 `/send [Nội dung]` - Gửi thông báo cho toàn bộ khách\n"
            "🔸 `/sale [số]` - Giảm giá toàn shop (Ví dụ: `/sale 10`)\n"
            "🔸 `/tanggia [số]` - Tăng giá toàn shop (Ví dụ: `/tanggia 10`)\n"
            "🌐 **Web Admin:** Truy cập link `.../admin-pika` trên trình duyệt"
        )

    await message.answer(help_text, parse_mode="Markdown")


# ==========================================
# LỆNH ADMIN: ĐIỀU CHỈNH GIÁ HÀNG LOẠT
# ==========================================


@dp.message(Command("sale"))
async def cmd_sale(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    try:
        # Lấy số phần trăm từ tin nhắn
        percent = float(message.text.split(" ")[1])
        if percent <= 0 or percent >= 100:
            await message.answer("❌ Phần trăm giảm giá phải từ 1 đến 99!")
            return

        products = load_json(CATALOG_FILE, [])
        if not products:
            await message.answer("❌ Shop chưa có sản phẩm nào!")
            return

        msg = f"🎉 **ĐÃ ÁP DỤNG GIẢM GIÁ {int(percent)}%**\n\n"
        for p in products:
            old_price = p["price"]
            # Tính giá mới và làm tròn
            new_price = int(old_price * (1 - percent / 100))
            p["price"] = new_price
            msg += f"▫️ {p['name']}: {old_price:,}đ ➡️ **{new_price:,}đ**\n"

        save_json(CATALOG_FILE, products)
        await message.answer(msg, parse_mode="Markdown")
    except Exception:
        await message.answer(
            "⚠️ Cú pháp sai. Hãy dùng: `/sale [phần_trăm]`\nVí dụ: `/sale 10` (để giảm 10%)"
        )


@dp.message(Command("tanggia"))
async def cmd_tanggia(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    try:
        percent = float(message.text.split(" ")[1])
        if percent <= 0:
            await message.answer("❌ Phần trăm tăng giá phải lớn hơn 0!")
            return

        products = load_json(CATALOG_FILE, [])
        if not products:
            await message.answer("❌ Shop chưa có sản phẩm nào!")
            return

        msg = f"📈 **ĐÃ TĂNG GIÁ {int(percent)}% TOÀN SHOP**\n\n"
        for p in products:
            old_price = p["price"]
            # Tính giá mới và làm tròn
            new_price = int(old_price * (1 + percent / 100))
            p["price"] = new_price
            msg += f"▫️ {p['name']}: {old_price:,}đ ➡️ **{new_price:,}đ**\n"

        save_json(CATALOG_FILE, products)
        await message.answer(msg, parse_mode="Markdown")
    except Exception:
        await message.answer(
            "⚠️ Cú pháp sai. Hãy dùng: `/tanggia [phần_trăm]`\nVí dụ: `/tanggia 10` (để tăng 10%)"
        )


# --- LỆNH ADMIN: GỬI THÔNG BÁO TOÀN BỘ ---
@dp.message(Command("send"))
async def cmd_send_all(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return

    # Cú pháp: /send Nội dung thông báo
    parts = message.text.split(" ", 1)
    if len(parts) < 2:
        await message.answer("⚠️ Sử dụng: `/send [nội dung thông báo]`")
        return

    content = parts[1]
    users = load_json(USERS_FILE, {})
    total_users = len(users)

    status_msg = await message.answer(
        f"⏳ Đang bắt đầu gửi thông báo tới {total_users} người dùng..."
    )

    success = 0
    failed = 0

    for user_id in users:
        try:
            # Gửi tin nhắn đến từng user_id
            await bot.send_message(
                chat_id=int(user_id), text=content, parse_mode="Markdown"
            )
            success += 1
            # Nghỉ 0.05s mỗi tin nhắn để tránh bị Telegram đánh dấu là Spam (nếu khách đông)
            await asyncio.sleep(0.05)
        except Exception:
            # Lỗi thường do khách đã chặn (Block) Bot
            failed += 1

    await status_msg.edit_text(
        f"✅ **GỬI THÔNG BÁO HOÀN TẤT!**\n\n"
        f"🚀 Tổng số khách: {total_users}\n"
        f"✔️ Thành công: {success}\n"
        f"❌ Thất bại (đã chặn bot): {failed}",
        parse_mode="Markdown",
    )


# ==========================================
# 4. WEB DASHBOARD & WEBHOOK BẢO MẬT
# ==========================================
@app.get("/", response_class=HTMLResponse)
async def root():
    return "<h1>BotBanHang is running</h1>"


@app.get("/admin-pika", response_class=HTMLResponse)
async def admin_dashboard(_admin: Annotated[None, Depends(require_admin)]):
    history = load_json(HISTORY_FILE, [])
    users = load_json(USERS_FILE, {})
    items = load_json(ITEMS_FILE, [])
    catalog = load_json(CATALOG_FILE, [])

    rev = sum(h["amount"] for h in history if h["type"] == "Nạp tiền")
    orders = sum(1 for h in history if h["type"] == "Mua hàng")

    stock_html = "".join(
        [
            f"<li><b>{escape(str(p['name']))}</b>: Còn {sum(1 for i in items if i['product_id'] == p['id'] and i['is_sold'] == 0)}</li>"
            for p in catalog
        ]
    )
    user_list_html = "".join(
        [
            f"<tr><td><code>{escape(str(uid))}</code></td><td>{bal:,}đ</td></tr>"
            for uid, bal in users.items()
        ]
    )

    transaction_rows = "".join(
        [
            f"<tr><td>{escape(str(h['time']))}</td><td><code>{escape(str(h['user_id']))}</code></td><td>{escape(str(h['type']))}</td><td>{h['amount']:,}đ</td><td>{escape(str(h['detail']))}</td><td><small>{escape(str(h.get('account', '-')))}</small></td></tr>"
            for h in history[-20:][::-1]
        ]
    )

    return f"""
    <html><head><meta charset="utf-8"><title>BotBanHang Admin</title>
    <style>body{{font-family:sans-serif;background:#f0f2f5;padding:20px;}} .card{{background:white;padding:15px;border-radius:8px;margin-bottom:15px;box-shadow:0 2px 4px rgba(0,0,0,0.1);}}
    .stat{{font-size:20px;color:#2ecc71;font-weight:bold;}} table{{width:100%;border-collapse:collapse;}} th,td{{padding:10px;border-bottom:1px solid #ddd;text-align:left;font-size:13px;}}
    th{{background:#f8f9fa;}} code{{background:#eee;padding:2px 5px;border-radius:3px;font-family:monospace;}}</style></head>
    <body><h1>📊 {escape(settings.shop_name)} Admin</h1>
    <div style="display:flex;gap:20px;"><div class="card">💰 Tổng tiền nạp: <br><span class="stat">{rev:,}đ</span></div><div class="card">🛒 Đơn hàng: <br><span class="stat">{orders}</span></div><div class="card">👥 Khách: <br><span class="stat">{len(users)}</span></div></div>
    <div style="display:grid;grid-template-columns: 1fr 3fr; gap:20px;">
    <div><div class="card"><h3>📦 Kho hàng</h3><ul>{stock_html}</ul></div><div class="card"><h3>👥 Khách hàng</h3><table><tr><th>ID</th><th>Số dư</th></tr>{user_list_html}</table></div></div>
    <div class="card"><h3>🕒 Giao dịch (Kèm Email)</h3><table><tr><th>Time</th><th>ID Khách</th><th>Loại</th><th>Tiền</th><th>Gói hàng</th><th>Email đã bán</th></tr>{transaction_rows}</table></div>
    </div></body></html>
    """


@app.post("/sepay-webhook")
async def sepay_webhook(request: Request, authorization: str | None = Header(None)):
    if not secrets.compare_digest(
        (authorization or "").encode("utf-8"),
        f"Apikey {SEPAY_TOKEN}".encode("utf-8"),
    ):
        raise HTTPException(status_code=401, detail="Invalid webhook credentials")

    try:
        data = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON payload") from exc
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Expected a JSON object")

    if data.get("transferType") != "in":
        return {"success": True, "status": "ignored"}
    if str(data.get("accountNumber", "")).strip() != BANK_ACCOUNT:
        return {"success": True, "status": "ignored"}

    raw_id = data.get("id")
    if (
        isinstance(raw_id, bool)
        or not isinstance(raw_id, (str, int))
        or not str(raw_id).strip()
    ):
        raise HTTPException(status_code=400, detail="Missing or invalid transaction ID")
    trans_id = str(raw_id).strip()
    try:
        amount = Decimal(str(data.get("transferAmount", "")))
        if (
            not amount.is_finite()
            or amount <= 0
            or amount != amount.to_integral_value()
        ):
            raise ValueError("Expected a positive integer amount in VND")
        so_tien = int(amount)
    except (InvalidOperation, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Invalid transfer amount") from exc

    processed = load_json(TRANSACTIONS_FILE, [])
    if trans_id in {str(item) for item in processed}:
        return {"success": True, "status": "duplicate"}

    match = re.search(r"\bNAP\s*(\d+)\b", str(data.get("content", "")).upper())
    if not match or int(match.group(1)) <= 0:
        return {"success": True, "status": "no_user_found"}
    user_id = int(match.group(1))

    add_balance(user_id, so_tien)
    add_history(user_id, "Nạp tiền", so_tien, f"Mã GD: {trans_id}")
    processed.append(trans_id)
    save_json(TRANSACTIONS_FILE, processed)

    try:
        await bot.send_message(
            user_id,
            f"🎉 **NẠP TIỀN THÀNH CÔNG!**\n➕ Số tiền: **{so_tien:,}đ**\n💼 Số dư mới: **{get_balance(user_id):,}đ**",
            parse_mode="Markdown",
        )
    except Exception:
        # A blocked Telegram chat must not cause an already applied payment to retry.
        print("Could not send the deposit notification")
    return {"success": True, "status": "success"}


if __name__ == "__main__":
    uvicorn.run(app, host=settings.host, port=settings.port)
