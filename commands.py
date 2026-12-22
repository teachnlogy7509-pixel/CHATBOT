"""The help message and Telegram menu share a single command list."""
import logging
from telegram import BotCommand
from telegram.error import TelegramError

SECTIONS = {
    "📚 Quiz": [
        ("start","बॉट शुरू करें"),
        ("help","सभी कमांड और उदाहरण"),
        ("quiz","Biology 40 • सामान्य क्विज़"),
        ("ncert","Genetics 10 या high Genetics 40"),
        ("assertion","Genetics 10 • कथन और कारण"),
        ("timer","on 15, on 30, on 60 या off"),
        ("explain","8 • सवाल समझें या पोल पर Reply करें"),
    ],
    "🏆 Progress": [
        ("score","अपने अंक और एक्युरेसी"),
        ("level","XP और लेवल"),
        ("attendance","आज की हाज़िरी"),
        ("leaderboard","इस चैट की रैंकिंग • अगले पेज के लिए 2"),
        ("toptoday","आज की रैंकिंग"),
        ("weekly","इस हफ़्ते की रैंकिंग"),
        ("mycard","DM में अपना गोल्ड कार्ड देखें या फोटो भेजें"),
        ("cardprofile","ग्रुप में अपनी फोटो और स्कोर वाला कार्ड दिखाएँ"),
        ("changephoto","DM में नई फोटो भेजें और मेरा Gold Card चुनें"),
        ("cardphoto","ग्रुप में upload या profile से फोटो चुनें"),
        ("mistake","अपनी गलतियाँ"),
        ("mistakequiz","गलतियों का अभ्यास"),
        ("reset","सावधान • अपने अंक, XP और गलतियाँ मिटाएँ"),
    ],
    "🧠 Study": [
        ("chat","सवाल लिखें • AI से पूछें"),
        ("audio","सवाल लिखें • आवाज़ में जवाब"),
        ("teach","विषय लिखें और खुद समझाएँ"),
        ("viva","विषय लिखें • मौखिक परीक्षा"),
        ("eli10","विषय लिखें • आसान भाषा में समझें"),
        ("motivation","प्रेरणा संदेश"),
        ("daily","on या off • सुबह 7 बजे IST, ग्रुप में केवल एडमिन"),
        ("pdfs","सेव किए हुए PDF"),
        ("song","ऑडियो पर Reply करके उसे फिर भेजें"),
        ("vip","VIP स्टेटस • एडमिन के लिए add या remove और ID"),
        ("proquiz","Genetics 40 • VIP निजी क्विज़"),
    ],
    "🔑 Admin": [
        ("winner","गोल्ड विजेता कार्ड और टॉप 3"),
        ("schedule","Biology 30 21:00 15 • रोज़ क्विज़ IST"),
        ("unschedule","क्विज़ शेड्यूल हटाएँ"),
        ("renew","निजी चैट में होस्टिंग रिमाइंडर"),
    ],
}
MENU = [BotCommand(key, desc) for items in SECTIONS.values() for key, desc in items]
HELP = "RATHOD  •  NEET STUDY BOT\n\n" + "\n\n".join(
    title + "\n" + "\n".join(f"/{key} — {desc}" for key,desc in items)
    for title,items in SECTIONS.items()
) + "\n\nउदाहरण\n/timer on 15\n/ncert high Genetics 40\n/explain 8\n/quiz Cell 30"


async def publish(app):
    try:
        await app.bot.set_my_commands(MENU)
    except TelegramError:
        logging.getLogger(__name__).warning("Menu sync failed. /help remains available.")
