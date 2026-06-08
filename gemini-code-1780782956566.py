<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>متجر الأرقام الذكي</title>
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

    <input type="text" id="search" class="search-bar" placeholder="🔍 ابحث عن تطبيق أو كود دولة..." oninput="filterData()">

    <div id="loading" class="loading">جاري مزامنة المنتجات والأسعار الحية من السيرفر...</div>
    <div class="grid" id="container"></div>

    <script>
        const tg = window.Telegram.WebApp;
        tg.expand(); // توسيع الواجهة لتملأ شاشة الهاتف بالكامل تلقائياً

        let items = [];
        
        // هام جداً: استبدل هذا الرابط برابط سيرفر الباك إند الخاص بك بعد رفعه (مثال: https://api.yourdomain.com/api/prices)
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
                    document.getElementById("loading").innerText = "خطأ في جلب السيرفر للأسعار";
                }
            } catch (e) {
                document.getElementById("loading").innerText = "فشل الاتصال بسيرفر الباك إند الـ API";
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
            // إرسال البيانات المحددة فوراً للبوت وإغلاق واجهة المتجر تلقائياً
            tg.sendData(JSON.stringify(payload));
            tg.close();
        }

        loadProducts();
    </script>
</body>
</html>
