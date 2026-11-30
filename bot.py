import os
import csv
from datetime import datetime, timedelta
from threading import Thread
from flask import Flask
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("TOKEN")
FILE = "pengeluaran.csv"

KATEGORI_LIST = ["makan", "minum", "bensin", "belanja", "outlet", "gaji", "pulsa", "listrik", "rokok", "lain"]

app_web = Flask(__name__)
@app_web.route('/')
def home():
    return "Bot jalan!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app_web.run(host="0.0.0.0", port=port)

if not os.path.exists(FILE):
    with open(FILE, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["tanggal", "jam", "nominal", "keterangan", "kategori", "user"])

def parse_nominal(text):
    text = text.lower().replace(".", "").replace(",", "").strip()
    if text.endswith("k"):
        return int(float(text[:-1]) * 1000)
    if text.endswith("rb"):
        return int(float(text[:-2]) * 1000)
    return int(text)

def deteksi_kategori(keterangan):
    ket_lower = keterangan.lower()
    for kat in KATEGORI_LIST:
        if kat in ket_lower:
            return kat
    return "lain"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Bot Pengeluaran v2 - Online 24 Jam!\n\n"
        "Langsung ketik aja:\n"
        "25000 makan siang\n"
        "25k bensin\n"
        "50000 belanja outlet gula\n\n"
        "Perintah:\n"
        "/rekap - hari ini\n"
        "/rekap_minggu - minggu ini\n"
        "/rekap_bulan - bulan ini\n"
        "/rekap_kategori - total per kategori"
    )

async def simpan(update: Update, nominal, keterangan):
    kategori = deteksi_kategori(keterangan)
    now = datetime.now()
    with open(FILE, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([now.strftime("%Y-%m-%d"), now.strftime("%H:%M"), nominal, keterangan, kategori, update.effective_user.first_name])
    await update.message.reply_text(f"Tersimpan: Rp {nominal:,} - [{kategori}] {keterangan}")

async def handle_pesan_biasa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    parts = text.split()
    nominal = None
    keterangan_parts = []
    try:
        nominal = parse_nominal(parts[0])
        keterangan_parts = parts[1:]
    except:
        try:
            nominal = parse_nominal(parts[-1])
            keterangan_parts = parts[:-1]
        except:
            nominal = None
    if nominal is None:
        await update.message.reply_text("Nggak nemu nominalnya. Contoh: 25000 makan siang")
        return
    keterangan = " ".join(keterangan_parts) or "-"
    await simpan(update, nominal, keterangan)

def baca_semua():
    rows = []
    try:
        with open(FILE) as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append(row)
    except:
        pass
    return rows

async def rekap(update: Update, context: ContextTypes.DEFAULT_TYPE):
    today = datetime.now().strftime("%Y-%m-%d")
    rows = [r for r in baca_semua() if r.get("tanggal") == today]
    total = sum(int(r.get("nominal", 0)) for r in rows)
    daftar = "".join([f"- Rp {int(r.get('nominal', 0)):,} | [{r.get('kategori','lain')}] {r.get('keterangan','-')}\n" for r in rows])
    await update.message.reply_text(f"Rekap Hari Ini ({today})\n\n{daftar or 'Belum ada data'}\nTotal: Rp {total:,}")

async def rekap_minggu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    today = datetime.now()
    start_minggu = today - timedelta(days=today.weekday())
    rows = []
    for r in baca_semua():
        try:
            tgl = datetime.strptime(r.get("tanggal",""), "%Y-%m-%d")
            if tgl.date() >= start_minggu.date():
                rows.append(r)
        except: pass
    total = sum(int(r.get("nominal", 0)) for r in rows)
    daftar = "".join([f"- {r.get('tanggal')} | Rp {int(r.get('nominal',0)):,} | [{r.get('kategori','lain')}] {r.get('keterangan','-')}\n" for r in rows])
    await update.message.reply_text(f"Rekap Minggu Ini\n\n{daftar or 'Belum ada data'}\nTotal: Rp {total:,}")

async def rekap_bulan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    now = datetime.now()
    rows = [r for r in baca_semua() if r.get("tanggal","").startswith(f"{now.year}-{now.month:02d}")]
    total = sum(int(r.get("nominal", 0)) for r in rows)
    per_kat = {}
    for r in rows:
        k = r.get("kategori","lain")
        per_kat[k] = per_kat.get(k, 0) + int(r.get("nominal",0))
    teks_kat = "\n".join([f"- {k}: Rp {v:,}" for k, v in per_kat.items()])
    await update.message.reply_text(f"Rekap Bulan {now.month}/{now.year}\n\n{teks_kat or 'Belum ada data'}\n\nTotal: Rp {total:,}")

async def rekap_kategori(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = baca_semua()
    per_kat = {}
    for r in rows:
        k = r.get("kategori","lain")
        per_kat[k] = per_kat.get(k, 0) + int(r.get("nominal",0))
    total = sum(per_kat.values())
    teks = "\n".join([f"- {k}: Rp {v:,}" for k, v in per_kat.items()])
    await update.message.reply_text(f"Rekap Per Kategori (Semua)\n\n{teks or 'Belum ada data'}\n\nTotal: Rp {total:,}")

def main():
    Thread(target=run_web, daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("rekap", rekap))
    app.add_handler(CommandHandler("rekap_minggu", rekap_minggu))
    app.add_handler(CommandHandler("rekap_bulan", rekap_bulan))
    app.add_handler(CommandHandler("rekap_kategori", rekap_kategori))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_pesan_biasa))
    print("Bot jalan...")
    app.run_polling()

if __name__ == "__main__":
    main()
