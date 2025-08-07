import os
from telegram.ext import Application, MessageHandler, filters
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import time
import threading

scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
# creds = ServiceAccountCredentials.from_json_keyfile_name('credentials.json', scope)
credentials_content = os.environ.get("GOOGLE_CREDENTIALS_JSON")

with open("credentials.json", "w") as f:
    f.write(credentials_content)

creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)






client = gspread.authorize(creds)

SHEETS = [
    {"id": "18JkWk_hh8JYcqAofeMXr5r41k5TQQFYadvD29Xd_8U8", "worksheet": "Sắp Xếp Kho"},
    {"id": "1SVzD-9gYNnjwTK1bIyLC0FBh721TF4-vZkVFa55fuuc", "worksheet": "Sắp Xếp Kho 899k"},
    {"id": "1LGGjXHCswUtTbDPYbZTMwKhyvtQTideFlGwqcu_e0Nw", "worksheet": "Sắp Xếp Bảng ĐL"},
    {"id": "1sdiwRwRHgjB4jOkYiF5T_M6_IOxRnLxkzyXmNrXUdOo", "worksheet": "Sắp Xếp Bảng VNMB"},
    {"id": "1gAUA8WPDClilLxN0UK4D2NZe1byFSmPd6oQRZRT7op4", "worksheet": "Nhân Kho 1"},
    {"id": "1e9zySQJOvPVQIqf6qoV8TKYb1MOVcv1TWphg7B5WN6U", "worksheet": "Nhân Kho 2"},
    {"id": "1VxDZnDLjMOP2FQOaAGCzCT1Udu3JtYCocppZz6YKRGE", "worksheet": "Nhân Kho 3"},
]

data_cache = []  
phone_index = {}  
last_updated = 0
UPDATE_INTERVAL = 600  
cache_lock = threading.Lock()  

def normalize_phone_number(phone):
    return ''.join(filter(str.isdigit, str(phone)))

def load_data():
    global data_cache, phone_index, last_updated
    new_data_cache = []
    new_phone_index = {}
    seen_rows = set()  
    
    print("Đang tải và lập chỉ mục dữ liệu từ các Google Sheets...")
    for sheet_info in SHEETS:
        sheet_id = sheet_info["id"]
        worksheet_name = sheet_info["worksheet"]
        try:
            sheet = client.open_by_key(sheet_id).worksheet(worksheet_name)
            sheet_data = sheet.get_all_values()[1:]  
            sheet_seen_rows = set()  
            
            for row in sheet_data:
                row_tuple = tuple(row)
                if row_tuple not in sheet_seen_rows:
                    sheet_seen_rows.add(row_tuple)
                    if row_tuple not in seen_rows:
                        seen_rows.add(row_tuple)
                        new_data_cache.append({"row": row, "source": f"{worksheet_name} (ID: {sheet_id})"})
            
            for i, item in enumerate(new_data_cache):
                row = item["row"]
                if len(row) > 6:
                    phone = normalize_phone_number(row[6])
                    if phone:
                        if phone not in new_phone_index:
                            new_phone_index[phone] = []
                        if i not in new_phone_index[phone]:
                            new_phone_index[phone].append(i)
        except Exception as e:
            print(f"Lỗi khi tải dữ liệu từ sheet {worksheet_name} (ID: {sheet_id}): {e}")
    
    with cache_lock:
        global data_cache, phone_index, last_updated
        data_cache.clear()  
        phone_index.clear()  
        data_cache = new_data_cache
        phone_index = new_phone_index
        last_updated = time.time()
    
    print(f"Dữ liệu và chỉ mục đã được tải vào cache. Số hàng sau khi loại bỏ trùng lặp: {len(data_cache)}")

def background_update():
    """Chạy ngầm để cập nhật cache định kỳ"""
    while True:
        load_data()
        time.sleep(UPDATE_INTERVAL)

async def handle_message(update, context):
    user_input = normalize_phone_number(update.message.text)
    
    with cache_lock:  
        current_data_cache = data_cache
        current_phone_index = phone_index
    
    response = f"Kết quả tìm kiếm: {user_input}\n\n"
    if user_input in current_phone_index:
        first_result = True
        for row_index in current_phone_index[user_input]:
            item = current_data_cache[row_index]
            row = item["row"]
            source = item["source"]
            if len(row) > 6:
                if not first_result:
                    response += "\n=====\n"
                # response += f"Nguồn: {source}\n"
                response += f"Số: <b>{row[6]}</b>\n"
                response += f"Bảng: {row[3] if len(row) > 3 else 'Không có'}\n"
                response += f"🔥ĐL: {row[4] if len(row) > 4 else 'Không có'}\n"
                response += f"TB: {row[5] if len(row) > 5 else 'Không có'}\n"
                response += f"✅Note: {row[7] if len(row) > 7 else 'Không có'}\n"
                response += f"CMG S: {row[8] if len(row) > 8 else 'Không có'}\n"
                response += f"💥Giá ĐL: {row[9] if len(row) > 9 else 'Không có'}\n"
                response += f"Số chấm: {row[10] if len(row) > 10 else 'Không có'}\n"
                response += f"Giá thu: {row[11] if len(row) > 11 else 'Không có'}"
                first_result = False
        await update.message.reply_text(response, parse_mode='HTML')
    else:
        await update.message.reply_text(f"Không tìm thấy kết quả cho: {user_input}")

def main():
    load_data()
    
    update_thread = threading.Thread(target=background_update, daemon=True)
    update_thread.start()
    
    application = Application.builder().token("8270672357:AAGMW6Y5JMNVhesKG0qCkBi2deqB3xUgB20").build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.run_polling()

if __name__ == "__main__":
    main()