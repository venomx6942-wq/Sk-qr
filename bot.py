import qrcode
import sqlite3
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
from telegram import Update, ChatMember
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import requests
import os
import logging

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# ========== DATABASE ==========
conn = sqlite3.connect('bot_data.db', check_same_thread=False)
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS promo_keys (
    key TEXT PRIMARY KEY,
    used INTEGER DEFAULT 0
)''')

c.execute('''CREATE TABLE IF NOT EXISTS bot_admins (
    user_id INTEGER PRIMARY KEY
)''')

c.execute('''CREATE TABLE IF NOT EXISTS approved_users (
    user_id INTEGER PRIMARY KEY,
    upi_id TEXT,
    keyword TEXT
)''')

# Table for storing custom QR bottom text
c.execute('''CREATE TABLE IF NOT EXISTS qr_text (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    text TEXT NOT NULL
)''')

# Insert default QR text if not exists
c.execute("INSERT OR IGNORE INTO qr_text (id, text) VALUES (1, 'SEND PAYMENT SCREENSHOT AFTER PAYMENT')")
conn.commit()

# ========== CONFIG ==========
BOT_TOKEN = "8909427578:AAFIBsp_sur9g8EKSSvpzKWAdh01VtyQgW4"
OWNER_ID = 8586849798
DEFAULT_UPI = "vanshx44@airtel"
DEFAULT_KEYWORD = "venomx"
QR_BG_URL = "https://i.ibb.co/YFvnxkzs/file-106.jpg"

# Add owner as bot admin
c.execute("INSERT OR IGNORE INTO bot_admins (user_id) VALUES (?)", (OWNER_ID,))
conn.commit()

# Promo Keys
PROMO_KEYS = [
    "OWNER-X-VENOM-ESCROW-BOT",
    "PROMO-KEY-001", "PROMO-KEY-002", "PROMO-KEY-003",
    "PROMO-KEY-004", "PROMO-KEY-005", "PROMO-KEY-006",
    "PROMO-KEY-007", "PROMO-KEY-008", "PROMO-KEY-009",
    "PROMO-KEY-010", "PROMO-KEY-011", "PROMO-KEY-012",
    "PROMO-KEY-013", "PROMO-KEY-014", "PROMO-KEY-015",
]

for key in PROMO_KEYS:
    c.execute("INSERT OR IGNORE INTO promo_keys (key) VALUES (?)", (key,))
conn.commit()

ACCESS_DENIED = """🚫 *Access Denied!*

This bot is not your father's bot.
Don't try to use me.

Get Lost!

Owner: @venomx_here"""

QR_CAPTION = """💰 *Pay ₹{amount}*
💳 UPI: `{upi_id}`

✅ Send screenshot after payment
📞 Owner: @venomx_here"""

# ========== HELPERS ==========
def is_bot_admin(user_id):
    c.execute("SELECT 1 FROM bot_admins WHERE user_id=?", (user_id,))
    return c.fetchone() is not None

def is_approved_user(user_id):
    c.execute("SELECT 1 FROM approved_users WHERE user_id=?", (user_id,))
    return c.fetchone() is not None

def get_user_upi_keyword(user_id):
    c.execute("SELECT upi_id, keyword FROM approved_users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    if row:
        return row[0], row[1]
    return DEFAULT_UPI, DEFAULT_KEYWORD

def is_authorized(user_id):
    return user_id == OWNER_ID or is_bot_admin(user_id) or is_approved_user(user_id)

def get_qr_bottom_text():
    c.execute("SELECT text FROM qr_text WHERE id=1")
    row = c.fetchone()
    return row[0] if row else "SEND PAYMENT SCREENSHOT AFTER PAYMENT"

def generate_qr(amount, upi_id):
    upi_string = f"upi://pay?pa={upi_id}&pn=VENOMX&am={amount}&cu=INR"
    
    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(upi_string)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")
    qr_pil = qr_img.convert("RGB")
    
    bg_size = 600
    qr_size = 220
    qr_resized = qr_pil.resize((qr_size, qr_size))
    
    try:
        response = requests.get(QR_BG_URL)
        bg = Image.open(BytesIO(response.content)).resize((bg_size, bg_size))
    except:
        bg = Image.new("RGB", (bg_size, bg_size), "white")
    
    x_offset = (bg_size - qr_size) // 2
    y_offset = 60
    bg.paste(qr_resized, (x_offset, y_offset))
    
    draw = ImageDraw.Draw(bg)
    try:
        font_amount = ImageFont.truetype("arial.ttf", 30)
        font_text = ImageFont.truetype("arial.ttf", 18)
        font_owner = ImageFont.truetype("arial.ttf", 20)
    except:
        font_amount = ImageFont.load_default()
        font_text = ImageFont.load_default()
        font_owner = ImageFont.load_default()
    
    # Amount
    amount_text = f"₹{amount}"
    bbox = draw.textbbox((0, 0), amount_text, font=font_amount)
    text_w = bbox[2] - bbox[0]
    draw.text(((bg_size - text_w) // 2, y_offset + qr_size + 10), amount_text, fill="white", font=font_amount)
    
    # Custom text (jo tu set karega) - niche "SEND PAYMENT SCREENSHOT AFTER PAYMENT"
    bottom_text = get_qr_bottom_text()
    
    # Text ko wrap karo agar bada ho
    lines = []
    words = bottom_text.split()
    line = ""
    for word in words:
        test_line = line + " " + word if line else word
        bbox_test = draw.textbbox((0, 0), test_line, font=font_text)
        if (bbox_test[2] - bbox_test[0]) <= bg_size - 40:
            line = test_line
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    
    # Draw wrapped text
    y_text = y_offset + qr_size + 55
    for line in lines:
        bbox_line = draw.textbbox((0, 0), line, font=font_text)
        line_w = bbox_line[2] - bbox_line[0]
        draw.text(((bg_size - line_w) // 2, y_text), line, fill="white", font=font_text)
        y_text += 22
    
    # Owner
    owner_text = "@venomx_here"
    bbox2 = draw.textbbox((0, 0), owner_text, font=font_owner)
    text_w2 = bbox2[2] - bbox2[0]
    draw.text(((bg_size - text_w2) // 2, bg_size - 30), owner_text, fill="white", font=font_owner)
    
    img_bytes = BytesIO()
    bg.save(img_bytes, format="PNG")
    img_bytes.seek(0)
    return img_bytes

# ========== COMMANDS ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    
    upi_id, keyword = get_user_upi_keyword(user_id)
    current_text = get_qr_bottom_text()
    
    if is_bot_admin(user_id) or user_id == OWNER_ID:
        await update.message.reply_text(
            "🤖 *VENOM X BOT ACTIVE*\n\n"
            f"📌 *Commands:*\n"
            f"• `{keyword} AMOUNT` - Get QR code\n"
            "• `/setupi UPI_ID KEYWORD` - Set your UPI & keyword\n\n"
            "👑 *Admin Commands:*\n"
            "• `/settext YOUR TEXT` - Set QR bottom text\n"
            "• `/addadmin USER_ID` - Add bot admin\n"
            "• `/removeadmin USER_ID` - Remove bot admin\n"
            "• `/admins` - List bot admins\n"
            "• `/adduser USER_ID UPI_ID KEYWORD` - Add approved user\n"
            "• `/removeuser USER_ID` - Remove approved user\n"
            "• `/users` - List approved users\n"
            "• `/keys` - List promo keys\n\n"
            "🔑 Promote Bot: `/venomxpromote KEY`\n"
            "👎 Demote Admin: `/venomx_here demote @username`\n\n"
            f"💳 UPI: `{upi_id}`\n"
            f"🔑 Keyword: `{keyword}`\n"
            f"📝 QR Text: `{current_text}`",
            parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(
            f"✅ *Access Granted!*\n\nSend `{keyword} AMOUNT`\nExample: `{keyword} 39`\n\n💳 UPI: `{upi_id}`\n📞 @venomx_here",
            parse_mode="Markdown"
        )

async def settext(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text("❌ Usage: `/settext YOUR_TEXT_HERE`\nExample: `/settext SEND PAYMENT SCREENSHOT AFTER PAYMENT, DONT PAY IN DM`", parse_mode="Markdown")
        return
    
    new_text = " ".join(context.args)
    c.execute("UPDATE qr_text SET text=? WHERE id=1", (new_text,))
    conn.commit()
    
    await update.message.reply_text(f"✅ *QR bottom text updated!*\n\nNew text: `{new_text}`\n\nNow generate a QR to see the change.", parse_mode="Markdown")

async def setupi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_authorized(user_id):
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    
    if len(context.args) < 2:
        await update.message.reply_text("❌ Usage: `/setupi UPI_ID KEYWORD`\nExample: `/setupi vanshx44@airtel venomx`", parse_mode="Markdown")
        return
    
    upi_id = context.args[0]
    keyword = context.args[1].lower()
    c.execute("INSERT OR REPLACE INTO approved_users (user_id, upi_id, keyword) VALUES (?, ?, ?)", (user_id, upi_id, keyword))
    conn.commit()
    await update.message.reply_text(f"✅ *Setup Complete!*\n💳 UPI: `{upi_id}`\n🔑 Keyword: `{keyword}`\nNow send `{keyword} 39`", parse_mode="Markdown")

async def add_bot_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    if len(context.args) < 1:
        await update.message.reply_text("❌ Usage: `/addadmin USER_ID`", parse_mode="Markdown")
        return
    target_id = int(context.args[0])
    c.execute("INSERT OR IGNORE INTO bot_admins (user_id) VALUES (?)", (target_id,))
    conn.commit()
    await update.message.reply_text(f"✅ User `{target_id}` is now a bot admin!", parse_mode="Markdown")

async def remove_bot_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    if len(context.args) < 1:
        await update.message.reply_text("❌ Usage: `/removeadmin USER_ID`", parse_mode="Markdown")
        return
    target_id = int(context.args[0])
    c.execute("DELETE FROM bot_admins WHERE user_id=?", (target_id,))
    conn.commit()
    await update.message.reply_text(f"✅ User `{target_id}` removed from admins!", parse_mode="Markdown")

async def list_bot_admins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_bot_admin(user_id) and user_id != OWNER_ID:
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    c.execute("SELECT user_id FROM bot_admins")
    admins = c.fetchall()
    if admins:
        admin_list = "\n".join([f"• `{a[0]}`" for a in admins])
        await update.message.reply_text(f"👑 *Bot Admins:*\n{admin_list}", parse_mode="Markdown")
    else:
        await update.message.reply_text("No bot admins found.")

async def add_approved_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_bot_admin(user_id) and user_id != OWNER_ID:
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    if len(context.args) < 3:
        await update.message.reply_text("❌ Usage: `/adduser USER_ID UPI_ID KEYWORD`", parse_mode="Markdown")
        return
    target_id = int(context.args[0])
    upi_id = context.args[1]
    keyword = context.args[2].lower()
    c.execute("INSERT OR REPLACE INTO approved_users (user_id, upi_id, keyword) VALUES (?, ?, ?)", (target_id, upi_id, keyword))
    conn.commit()
    await update.message.reply_text(f"✅ User `{target_id}` approved!\n💳 `{upi_id}`\n🔑 `{keyword}`", parse_mode="Markdown")

async def remove_approved_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_bot_admin(user_id) and user_id != OWNER_ID:
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    if len(context.args) < 1:
        await update.message.reply_text("❌ Usage: `/removeuser USER_ID`", parse_mode="Markdown")
        return
    target_id = int(context.args[0])
    c.execute("DELETE FROM approved_users WHERE user_id=?", (target_id,))
    conn.commit()
    await update.message.reply_text(f"✅ User `{target_id}` removed!", parse_mode="Markdown")

async def list_approved_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    c.execute("SELECT user_id, upi_id, keyword FROM approved_users")
    users = c.fetchall()
    if users:
        user_list = "\n".join([f"• `{u[0]}` - `{u[1]}` - `{u[2]}`" for u in users])
        await update.message.reply_text(f"👥 *Approved Users:*\n{user_list}", parse_mode="Markdown")
    else:
        await update.message.reply_text("No approved users found.")

async def list_keys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != OWNER_ID:
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    c.execute("SELECT key, used FROM promo_keys")
    keys = c.fetchall()
    unused = [k[0] for k in keys if k[1] == 0]
    used = [k[0] for k in keys if k[1] == 1]
    msg = f"🔑 *Promo Keys*\n\n✅ *Unused ({len(unused)}):*\n"
    for k in unused[:10]:
        msg += f"• `{k}`\n"
    if len(unused) > 10:
        msg += f"• ... and {len(unused)-10} more\n"
    msg += f"\n❌ *Used ({len(used)}):*\n"
    for k in used[:5]:
        msg += f"• `{k}`\n"
    if len(used) > 5:
        msg += f"• ... and {len(used)-5} more\n"
    await update.message.reply_text(msg, parse_mode="Markdown")

async def promote_bot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    text = update.message.text.strip()
    parts = text.split()
    if len(parts) < 2:
        return
    key = parts[1]
    c.execute("SELECT used FROM promo_keys WHERE key=? AND used=0", (key,))
    row = c.fetchone()
    if not row:
        await update.message.reply_text("❌ Invalid or already used promo key!")
        return
    c.execute("UPDATE promo_keys SET used=1 WHERE key=?", (key,))
    conn.commit()
    bot_member = await context.bot.get_chat_member(chat_id, context.bot.id)
    if bot_member.status in [ChatMember.ADMINISTRATOR, ChatMember.OWNER]:
        await update.message.reply_text("✅ Bot is already an admin here!")
        return
    await update.message.reply_text("✅ *Promotion Key Verified!*\n\nNow add this bot as admin in your group manually.", parse_mode="Markdown")

async def demote_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    if not is_bot_admin(user_id) and user_id != OWNER_ID:
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    text = update.message.text.strip()
    parts = text.split()
    if len(parts) < 3:
        await update.message.reply_text("❌ Usage: `/venomx_here demote @username`", parse_mode="Markdown")
        return
    target = parts[2].replace("@", "")
    try:
        members = await context.bot.get_chat_administrators(chat_id)
        target_id = None
        for member in members:
            if member.user.username == target or member.user.first_name == target:
                target_id = member.user.id
                break
        if not target_id:
            await update.message.reply_text(f"❌ Could not find @{target}")
            return
        if target_id == OWNER_ID:
            await update.message.reply_text("❌ Cannot demote bot owner!")
            return
        await context.bot.promote_chat_member(chat_id=chat_id, user_id=target_id,
            can_manage_chat=False, can_change_info=False, can_post_messages=False,
            can_edit_messages=False, can_delete_messages=False, can_invite_users=False,
            can_restrict_members=False, can_pin_messages=False, can_promote_members=False)
        await update.message.reply_text(f"✅ Demoted @{target}!")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)}")

async def handle_qr_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text.strip()
    
    if not is_authorized(user_id):
        await update.message.reply_text(ACCESS_DENIED, parse_mode="Markdown")
        return
    
    upi_id, keyword = get_user_upi_keyword(user_id)
    
    if text.lower().startswith(keyword.lower()):
        parts = text.split()
        if len(parts) >= 2:
            try:
                amount = int(parts[1])
                if amount < 1 or amount > 100000:
                    await update.message.reply_text("❌ Invalid amount (1-100000)")
                    return
                qr_bytes = generate_qr(amount, upi_id)
                caption = QR_CAPTION.format(amount=amount, upi_id=upi_id)
                await update.message.reply_photo(photo=qr_bytes, caption=caption, parse_mode="Markdown")
            except ValueError:
                await update.message.reply_text(f"❌ Example: `{keyword} 100`", parse_mode="Markdown")
        else:
            await update.message.reply_text(f"❌ Usage: `{keyword} AMOUNT`", parse_mode="Markdown")

# ========== MAIN ==========
def main():
    try:
        app = Application.builder().token(BOT_TOKEN).build()
        
        app.add_handler(CommandHandler("start", start))
        app.add_handler(CommandHandler("settext", settext))
        app.add_handler(CommandHandler("setupi", setupi))
        app.add_handler(CommandHandler("addadmin", add_bot_admin))
        app.add_handler(CommandHandler("removeadmin", remove_bot_admin))
        app.add_handler(CommandHandler("admins", list_bot_admins))
        app.add_handler(CommandHandler("adduser", add_approved_user))
        app.add_handler(CommandHandler("removeuser", remove_approved_user))
        app.add_handler(CommandHandler("users", list_approved_users))
        app.add_handler(CommandHandler("keys", list_keys))
        app.add_handler(MessageHandler(filters.Regex(r'(?i)^/?(venomxpromote)\s+'), promote_bot))
        app.add_handler(MessageHandler(filters.Regex(r'(?i)^/venomx_here\s+demote\s+'), demote_admin))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_qr_request))
        
        print("🤖 Bot started successfully...")
        app.run_polling()
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    main()