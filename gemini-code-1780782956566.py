import os
import zipfile

# Define project directory structure
project_dir = "grizzly_bot_project"
os.makedirs(project_dir, exist_ok=True)

# 1. requirements.txt
requirements_content = """fastapi==0.111.0
uvicorn==0.30.1
requests==2.32.3
pyTelegramBotAPI==4.21.0
"""

# 2. config.py
config_content = """# إعدادات المشروع العامة
BOT_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"          # توكن البوت من BotFather
GRIZZLY_API_KEY = "YOUR_GRIZZLY_API_KEY"      # مفتاح الـ API من موقع Grizzly SMS
PROFIT_MARGIN = 1.30                           # هامش الربح الخاص بك (مثال: زيادة 30%)
WEBAPP_URL = "https://yourdomain.com/index.html" # رابط واجهة الـ Mini App بعد رفعها
"""

# 3. database.py
database_content = """import sqlite3

DB_NAME = "bot_database.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # جدول المستخدمين والمحافظ
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            telegram_id INTEGER PRIMARY KEY,
            username TEXT,
            balance REAL DEFAULT 50.0
        )
    ''')
    
    # جدول طلبات الأرقام
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            order_id INTEGER PRIMARY KEY AUTO_INCREMENT,
            telegram_id INTEGER,
            grizzly_id TEXT,
            phone_number TEXT,
            service TEXT,
            country TEXT,
            price REAL,
            status TEXT DEFAULT 'WAITING'
        )
    ''')
    conn.commit()
    conn.close()

def get_user_balance(telegram_id, username=""):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT balance FROM users WHERE telegram_id = ?", (telegram_id,))
    row = cursor.fetchone()
    if row is None:
        # تسجيل مستخدم جديد برصيد تجريبي 50 نقطة
        cursor.execute("INSERT INTO users (telegram_id, username, balance) VALUES (?, ?, 50.0)", (telegram_id, username))
        conn.commit()
        balance = 50.0
    else:
        balance = row[0]
    conn.close()
    return balance

def update_user_balance(telegram_id, amount):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET balance = balance + ? WHERE telegram_id = ?", (amount, telegram_id))
    conn.commit()
    conn.close()
"""

# 4. main.py (FastAPI Backend)
main_content = """from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import requests
import config

app = FastAPI(title="Grizzly SMS API Bridge")

# تفعيل الـ CORS لتمكين واجهة الـ Mini App من الاتصال بالسيرفر دون قيود
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

GRIZZLY_URL = "https://api.grizzly-sms.com/stubs/handler_api.php"

@app.get("/api/prices")
def get_prices():
    \"\"\" جلب الأسعار الحية من Grizzly وإضافة هامش الربح \"\"\"
    try:
        params = {
            "api_key": config.GRIZZLY_API_KEY,
            "action": "getPrices"
        }
        response = requests.get(GRIZZLY_URL, params=params)
        if response.status_code != 200:
            return {"status": "error", "message": "المزود لا يستجيب حالياً"}
        
        raw_data = response.json()
        formatted_list = []
        
        # هيكلة البيانات القادمة من Grizzly: { country_id: { service_code: { cost: X, count: Y } } }
        for country_id, services in raw_data.items():
            for service_code, details in services.items():
                cost = float(details.get("cost", 0))
                count = int(details.get("count", 0))
                
                if count > 0:  # جلب الخدمات المتاحة فقط
                    final_price = round(cost * config.PROFIT_MARGIN, 2)
                    formatted_list.append({
                        "country": country_id,
                        "service": service_code,
                        "price": final_price,
                        "available": count
                    })
        return {"status": "success", "data": formatted_list}
    except Exception as e:
        return {"status": "error", "message": str(e)}
"""

# 5. bot.py (Telegram Bot)
bot_content = """import telebot
from telebot import types
import requests
import json
import time
import threading
import config
import database

bot = telebot.TeleBot(config.BOT_TOKEN)
database.init_db()

GRIZZLY_URL = "https://api.grizzly-sms.com/stubs/handler_api.php"

@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    username = message.from_user.username or "مستخدم"
    balance = database.get_user_balance(user_id, username)
    
    markup = types.InlineKeyboardMarkup()
    # زر فتح الـ Mini App واجهة المتجر
    webapp_info = types.WebAppInfo(url=config.WEBAPP_URL)
    btn_store = types.InlineKeyboardButton("🛒 فتح متجر الأرقام", web_app=webapp_info)
    btn_balance = types.InlineKeyboardButton("💰 رصيدي ومحفظتي", callback_data="check_balance")
    markup.add(btn_store)
    markup.add(btn_balance)
    
    msg_text = (
        f"👋 أهلاً بك يا {username} في بوت تفعيل الأرقام التلقائي!\\n\\n"
        f"💵 رصيدك الحالي: {balance} نقطة.\\n\\n"
        f"اضغط على الزر أدناه لفتح واجهة المتجر واختيار رقمك الحصري."
    )
    bot.send_message(message.chat.id, msg_text, reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "check_balance")
def check_balance_callback(call):
    balance = database.get_user_balance(call.from_user.id)
    bot.answer_callback_query(call.id, f"رصيدك الحالي هو: {balance} نقطة")

# استقبال البيانات القادمة من واجهة الـ Mini App عند الضغط على شراء
@bot.message_handler(content_types=['web_app_data'])
def handle_webapp_data(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    try:
        data = json.loads(message.web_app_data.data)
        service = data.get("service")
        country = data.get("country")
        price = float(data.get("price", 0))
        
        # 1. التحقق من رصيد المستخدم في البوت
        user_balance = database.get_user_balance(user_id)
        if user_balance < price:
            bot.send_message(chat_id, "❌ عذراً! رصيدك غير كافٍ لشراء هذا الرقم. يرجى شحن محفظتك أولاً.")
            return
            
        bot.send_message(chat_id, f"⏳ جاري طلب رقم {service} لدولة ({country})... يرجى الانتظار ثواني.")
        
        # 2. إرسال طلب الشراء الحقيقي لـ Grizzly SMS
        params = {
            "api_key": config.GRIZZLY_API_KEY,
            "action": "getNumber",
            "service": service,
            "country": country
        }
        res = requests.get(GRIZZLY_URL, params=params)
        res_text = res.text
        
        # الاستجابة الناجحة تكون بصيغة: ACCESS_NUMBER:$id:$number
        if res_text.startswith("ACCESS_NUMBER"):
            _, grizzly_id, phone_number = res_text.split(":")
            
            # خصم الرصيد مؤقتاً
            database.update_user_balance(user_id, -price)
            
            # إرسال الرقم للمستخدم مع أزرار التحكم
            markup = types.InlineKeyboardMarkup()
            btn_check = types.InlineKeyboardButton("🔄 فحص وصول الكود", callback_data=f"check_{grizzly_id}_{price}")
            btn_cancel = types.InlineKeyboardButton("❌ إلغاء واسترجاع النقاط", callback_data=f"cancel_{grizzly_id}_{price}")
            markup.add(btn_check, btn_cancel)
            
            success_msg = (
                f"✅ تم استخراج الرقم بنجاح!\\n\\n"
                f"📱 الرقم: `+{phone_number}`\\n"
                f"🛠️ الخدمة: {service.upper()}\\n"
                f"💵 التكلفة: {price} نقطة\\n\\n"
                f"استخدم الرقم الآن في التطبيق، واضغط على زر الفحص بالأسفل لجلب كود التفعيل."
            )
            bot.send_message(chat_id, success_msg, reply_markup=markup, parse_mode="Markdown")
            
        else:
            bot.send_message(chat_id, f"❌ خطأ من مزود الخدمة أو أن الرقم غير متوفر حالياً. تفاصيل الخطأ: {res_text}")
            
    except Exception as e:
        bot.send_message(chat_id, f"❌ حدث خطأ أثناء معالجة الطلب: {str(e)}")

@bot.callback_query_handler(func=lambda call: call.data.startswith("check_") or call.data.startswith("cancel_"))
def handle_order_actions(call):
    action, grizzly_id, price = call.data.split("_")
    price = float(price)
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    
    if action == "check":
        # فحص حالة الكود في Grizzly
        params = {
            "api_key": config.GRIZZLY_API_KEY,
            "action": "getStatus",
            "id": grizzly_id
        }
        res = requests.get(GRIZZLY_URL, params=params)
        res_text = res.text
        
        if res_text.startswith("STATUS_OK"):
            code = res_text.split(":")[1]
            bot.send_message(chat_id, f"🎉 مبروك! وصل كود التفعيل الخاص بك:\\n\\n🔑 الكود: `{code}`", parse_mode="Markdown")
            # تأكيد تفعيل الرقم للموقع لتكتمل العملية تماماً
            requests.get(GRIZZLY_URL, params={"api_key": config.GRIZZLY_API_KEY, "action": "setStatus", "id": grizzly_id, "status": "6"})
            # مسح الأزرار القديمة لتفادي التكرار
            bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        elif "STATUS_WAIT_CODE" in res_text:
            bot.answer_callback_query(call.id, "⏳ الكود لم يصل بعد.. جاري الاستمرار في الانتظار.", show_alert=True)
        else:
            bot.send_message(chat_id, f"ℹ️ حالة الرقم الحالية: {res_text}")
            
    elif action == "cancel":
        # إلغاء الطلب في Grizzly واسترجاع الأموال للبوت
        params = {
            "api_key": config.GRIZZLY_API_KEY,
            "action": "setStatus",
            "id": grizzly_id,
            "status": "8" # حالة الإلغاء
        }
        res = requests.get(GRIZZLY_URL, params=params)
        
        # إعادة النقاط لمحفظة المستخدم بالبوت
        database.update_user_balance(user_id, price)
        bot.send_message(chat_id, f"↩️ تم إلغاء الرقم بنجاح، وإعادة {price} نقطة إلى محفظتك.")
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)

if __name__ == '__main__':
    print("البوت يعمل الآن تلقائياً...")
    bot.infinity_polling()
"""

# 6. index.html (Front-end WebApp)
index_content = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>متجر Grizzly SMS</title>
    <script src="https://telegram.org/js/telegram-web-app.js"></script>
    <style>
        :root {
            --bg-color: #182533;
            --text-color: #ffffff;
            --accent-color: #2b71b1;
            --card-bg: #202b36;
            --hint-color: #7e90a2;
            --price-color: #4ade80;
        }
        body {
            font-family: system-ui, -apple-system, sans-serif;
            background-color: var(--bg-color);
            color: var(--text-color);
            margin: 0;
            padding: 12px;
            box-sizing: border-box;
        }
        *, *::before, *::after { box-sizing: border-box; }
        .search-bar {
            width: 100%;
            padding: 12px;
            border-radius: 8px;
            border: 1px solid #2f3e4e;
            background-color: var(--card-bg);
            color: white;
            font-size: 15px;
            margin-bottom: 15px;
            outline: none;
        }
        .grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 10px;
        }
        .card {
            background-color: var(--card-bg);
            border-radius: 10px;
            padding: 12px;
            border: 1px solid #25323f;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        .title {
            font-size: 16px;
            font-weight: bold;
            color: #38bdf8;
            text-transform: uppercase;
        }
        .info {
            font-size: 12px;
            color: var(--hint-color);
            margin: 4px 0;
        }
        .price {
            font-size: 18px;
            font-weight: bold;
            color: var(--price-color);
            margin: 8px 0;
        }
        .btn {
            background-color: var(--accent-color);
            color: white;
            border: none;
            padding: 8px;
            border-radius: 6px;
            cursor: pointer;
            font-weight: bold;
            font-size: 14px;
            width: 100%;
        }
        .btn:active { transform: scale(0.97); }
        .loading {
            text-align: center;
            color: var(--hint-color);
            margin-top: 50px;
        }
    </style>
</head>
<body>

    <input type="text" id="search" class="search-bar" placeholder="🔍 ابحث عن تطبيق أو دولة..." oninput="filterData()">

    <div id="loading" class="loading">جاري مزامنة المنتجات والأسعار الحية...</div>
    <div class="grid" id="container"></div>

    <script>
        const tg = window.Telegram.WebApp;
        tg.expand();

        let items = [];
        // ضع هنا رابط سيرفر الباك إند الـ API الخاص بك بعد رفعه أونلاين
        const BACKEND_API = "http://127.0.0.1:8000/api/prices"; 

        async function loadProducts() {
            try {
                const res = await fetch(BACKEND_API);
                const result = await res.json();
                if(result.status === "success") {
                    items = result.data;
                    document.getElementById("loading").style.display = "none";
                    render(items);
                } else {
                    document.getElementById("loading").innerText = "خطأ في تحميل البيانات";
                }
            } catch (e) {
                document.getElementById("loading").innerText = "فشل الاتصال بسيرفر الـ API";
            }
        }

        function render(dataList) {
            const container = document.getElementById("container");
            container.innerHTML = "";
            dataList.forEach(item => {
                const div = document.createElement("div");
                div.className = "card";
                div.innerHTML = `
                    <div>
                        <div class="title">${item.service}</div>
                        <div class="info">الدولة ID: ${item.country}</div>
                        <div class="info">المتوفر: ${item.available} حبة</div>
                    </div>
                    <div>
                        <div class="price">${item.price} <span>نقطة</span></div>
                        <button class="btn" onclick="checkout('${item.service}', '${item.country}', ${item.price})">طلب الرقم</button>
                    </div>
                `;
                container.appendChild(div);
            });
        }

        function filterData() {
            const query = document.getElementById("search").value.toLowerCase();
            const filtered = items.filter(i => i.service.toLowerCase().includes(query) || i.country.toString().includes(query));
            render(filtered);
        }

        function checkout(service, country, price) {
            const payload = {
                service: service,
                country: country,
                price: price
            };
            // إرسال البيانات فوراً للبوت وإغلاق المتجر
            tg.sendData(JSON.stringify(payload));
            tg.close();
        }

        loadProducts();
    </script>
</body>
</html>
"""

# 7. README.txt
readme_content = """===================================================
🗂️ مشروع بوت تليجرام ومتجر Mini App لبيع أرقام Grizzly SMS
===================================================

مكونات المشروع المرفقة:
1. `config.py`      -> ملف الإعدادات ووضع الرموز والتوكن.
2. `database.py`    -> إعداد وإدارة قاعدة بيانات SQLite ومحافظ المستخدمين تلقائياً.
3. `main.py`        -> الباك إند (FastAPI) لجلب وهيكلة الأسعار والخدمات حية.
4. `bot.py`         -> كود البوت (Telebot) للتحكم بالشراء، خصم الرصيد، وفحص كود التفعيل والالغاء.
5. `index.html`     -> الواجهة الأمامية (Telegram Mini App) لعرض المنتجات والبحث السريع.
6. `requirements.txt` -> المكتبات اللازمة لتشغيل المشروع.

---------------------------------------------------
🚀 خطوات التشغيل والرفع للعمل الفعلي:
---------------------------------------------------

الخطوة 1: تنصيب المكتبات اللازمة:
افتح الترمينال (Terminal) في مجلد المشروع واكتب الأمر التالي:
pip install -r requirements.txt

الخطوة 2: تعديل الإعدادات:
افتح ملف `config.py` واكتب:
- توكن البوت الخاص بك من BotFather.
- مفتاح الـ API من حسابك في Grizzly SMS.

الخطوة 3: رفع الواجهة الأمامية (Mini App):
- خذ ملف `index.html` وقم برفعه على أي استضافة ويب (مثل GitHub Pages مجاناً، أو استضافة خاصة بك) لتحصل على رابط مباشر ينتهي بـ https.
- ضع هذا الرابط داخل ملف `config.py` عند المتغير `WEBAPP_URL`.
- افتح ملف `index.html` وقم بتحديث المتغير `BACKEND_API` برابط سيرفر الباك إند الخاص بك.

الخطوة 4: تشغيل سيرفر الأسعار الـ API:
في الترمينال اكتب الأمر التالي لتشغيل FastAPI:
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

الخطوة 5: تشغيل البوت الأساسي:
في ترمينال جديد، قم بتشغيل سكربت البوت لتبدأ المحادثات الفورية:
python bot.py

ملاحظة للمطور: البوت يقوم تلقائياً بإعطاء أي مستخدم جديد 50 نقطة تجريبية في قاعدة البيانات المحلية لتستطيع تجربة الشراء وفحص الكود والالغاء بنفسك دون عوائق!
"""

# Write all files inside the project folder
with open(os.path.join(project_dir, "requirements.txt"), "w", encoding="utf-8") as f:
    f.write(requirements_content)

with open(os.path.join(project_dir, "config.py"), "w", encoding="utf-8") as f:
    f.write(config_content)

with open(os.path.join(project_dir, "database.py"), "w", encoding="utf-8") as f:
    f.write(database_content)

with open(os.path.join(project_dir, "main.py"), "w", encoding="utf-8") as f:
    f.write(main_content)

with open(os.path.join(project_dir, "bot.py"), "w", encoding="utf-8") as f:
    f.write(bot_content)

with open(os.path.join(project_dir, "index.html"), "w", encoding="utf-8") as f:
    f.write(index_content)

with open(os.path.join(project_dir, "README.txt"), "w", encoding="utf-8") as f:
    f.write(readme_content)

# Zip everything
zip_filename = "grizzly_sms_bot_project.zip"
with zipfile.ZipFile(zip_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
    for root, dirs, files in os.walk(project_dir):
        for file in files:
            zipf.write(os.path.join(root, file), os.path.relpath(os.path.join(root, file), os.path.dirname(project_dir)))

print(f"Project created successfully: {zip_filename}")