"""Clickable bilingual questions, kept aligned with the supported evidence routes."""

# Stable category and question IDs: no switching district or language changes a key.
QUESTION_GROUPS = (
    ("now", "Hiện tại", "Right now", (
        ("overview", "Hôm nay thời tiết thế nào?", "What's the weather like today?"),
        ("heat", "Nhiệt độ cảm nhận khác nhiệt độ thật bao nhiêu?", "How different is the feels-like temperature?"),
        ("humidity", "Độ ẩm hiện tại thế nào?", "How humid is it right now?"),
        ("wind", "Tốc độ gió hiện tại bao nhiêu?", "How strong is the wind right now?"),
        ("cloud", "Trời nhiều mây không?", "How cloudy is it?"),
        ("rain_now", "Bây giờ có đang mưa không?", "Is it raining right now?"),
    )),
    ("outlook", "Dự báo", "Outlook", (
        ("tomorrow_rain", "Ngày mai có mưa không?", "Will it rain tomorrow?"),
        ("today_rain", "Hôm nay có cần mang áo mưa không?", "Will I need an umbrella today?"),
        ("tomorrow_heat", "Ngày mai nhiệt độ thế nào?", "How warm will it get tomorrow?"),
        ("three_days", "Dự báo 3 ngày tới", "What's the forecast for the next 3 days?"),
        ("week", "Dự báo mưa 7 ngày", "What's the 7-day rain forecast?"),
    )),
    ("air", "Không khí", "Air quality", (
        ("air", "Chất lượng không khí hiện tại thế nào?", "How is the air quality right now?"),
        ("pm25", "PM2.5 và PM10 hiện tại bao nhiêu?", "What are the current PM2.5 and PM10 levels?"),
        ("aqi", "Chỉ số AQI hiện tại là bao nhiêu?", "What is the current AQI?"),
        ("air_compare", "Quận nào có PM2.5 thấp nhất?", "Which district has the lowest PM2.5?"),
    )),
    ("history", "Lịch sử", "History", (
        ("month_heat", "Nhiệt độ 30 ngày qua thay đổi thế nào?", "How has temperature changed over the past 30 days?"),
        ("month_rain", "Lượng mưa 30 ngày qua là bao nhiêu?", "How much rain fell over the past 30 days?"),
        ("yesterday", "Hôm qua có mưa không?", "Did it rain yesterday?"),
        ("annual", "Lịch sử thời tiết 365 ngày", "What's the 365-day weather history?"),
    )),
    ("compare", "So sánh", "Compare", (
        ("hottest", "Quận nào nóng nhất hiện tại?", "Which district is hottest right now?"),
        ("coolest", "Quận nào mát nhất hiện tại?", "Which district is coolest right now?"),
        ("humid", "Quận nào có độ ẩm cao nhất?", "Which district has the highest humidity?"),
        ("two", "So sánh nhiệt độ Quận 1 và Quận 3", "Compare the temperature in District 1 and District 3"),
    )),
    ("research", "Đào sâu", "Explore further", (
        ("airport", "Trạm Tân Sơn Nhất ghi nhận gì?", "What is the latest Tan Son Nhat airport station report?"),
        ("elevation", "Cao độ địa hình ở đây thế nào?", "What is the terrain elevation here?"),
        ("solar", "Bức xạ mặt trời trung bình bao nhiêu?", "What is the average regional solar exposure?"),
        ("flood", "Địa hình và mưa liên quan thế nào đến ngập?", "How do terrain and rainfall relate to flooding?"),
        ("sources", "Dữ liệu lấy từ nguồn nào?", "What are the weather data sources?"),
    )),
)
POPULAR = ("overview", "tomorrow_rain", "month_heat", "hottest")
