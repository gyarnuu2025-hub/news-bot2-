# Construction AI Bot — Phase 1

ဒီ Phase မှာ Telegram Group ထဲက စာသားများကို SQLite Database ထဲ မှတ်တမ်းတင်ပြီး Admin က `/report` နဲ့ `/stats` ခေါ်နိုင်ပါတယ်။ AI အနှစ်ချုပ်ခြင်းကို Phase 2 မှာ ထည့်သွင်းပါမယ်။

## 1. Telegram ပြင်ဆင်ခြင်း

1. BotFather မှ Bot အသစ်ဖန်တီးပြီး Token ရယူပါ။
2. Bot ကို Construction Team Group ထဲထည့်ပါ။
3. Bot ကို Group Admin ပေးပါ၊ သို့မဟုတ် BotFather ရဲ့ `/setprivacy` မှာ Disable လုပ်ပြီး Bot ကို Group ထဲမှ ဖယ်/ပြန်ထည့်ပါ။
4. Group ထဲမှာ Bot က စာများကို လက်ခံနိုင်ကြောင်း စမ်းသပ်ပါ။
5. Management Group ကို နောက် Phase မှာ ချိတ်ဆက်ပါမယ်။

**မှတ်ချက်:** Bot သည် ထည့်ထားသည့် Group မှ စာသားနှင့် caption များကိုသာ လက်ခံသည်။ Private chat များကို မဖတ်ပါ။

## 2. Local run

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

`.env.example` ကို `.env` အဖြစ် copy လုပ်ပြီး Token နှင့် Admin Telegram user ID ထည့်ပါ။ ကိုယ့် Telegram ID သိရန် Bot ကို Private Chat မှာ `/myid` ပို့ပါ။

PowerShell မှာ environment variables သတ်မှတ်ရန် ဥပမာ:

```powershell
$env:BOT_TOKEN="YOUR_TOKEN"
$env:ADMIN_IDS="123456789"
$env:TIMEZONE="Asia/Yangon"
python main.py
```

Linux/macOS:

```bash
export BOT_TOKEN="YOUR_TOKEN"
export ADMIN_IDS="123456789"
export TIMEZONE="Asia/Yangon"
python main.py
```

## 3. Group ထဲမှာ စာရေးပုံ

Site အမည်ကို တူညီတဲ့ tag နဲ့ ရေးပါ။

- `#SiteA ဘိလပ်မြေ ၅၀ အိတ် လိုအပ်ပါတယ်။`
- `#SiteB အလုပ်သမား ၃ ဦး လိုအပ်ပါတယ်။`
- `#SiteC ရေမော်တာ ပြုပြင်ရန်လိုပါတယ်။`

Tag မပါသည့် စာများလည်း သိမ်းဆည်းမည်ဖြစ်သော်လည်း AI ခွဲခြားရာတွင် Site မသိနိုင်သည့်အတွက် Phase 2 မှာ `Site မသတ်မှတ်ရသေး` အဖြစ် ပြမည်။

## 4. Commands

- `/start`
- `/help`\n- `/myid` — ကိုယ့် Telegram user ID ကြည့်ရန်
- `/report` — Admin သာ
- `/stats` — Admin သာ

Admin ID ကို `ADMIN_IDS` ထဲ comma ခွဲထည့်နိုင်သည်။

## 5. Cloud deployment

Cloud provider ရဲ့ Environment Variables/Secrets ထဲမှာ `BOT_TOKEN`, `ADMIN_IDS`, `TIMEZONE` ထည့်ပါ။ Persistent Disk/Volume ကို project ရဲ့ working directory မှာ mount လုပ်ပါ၊ သို့မဟုတ် `DB_PATH` ကို persistent volume လမ်းကြောင်းသို့ ပြောင်းပါ။ SQLite database ကို ephemeral filesystem ပေါ်မှာ မထားပါနဲ့။

GitHub ထဲ `.env`၊ Bot Token၊ Database ဖိုင်တွေ မတင်ပါနဲ့။

## 6. Phase 1 limitations

- Text နှင့် media caption များသာ မှတ်တမ်းတင်သည်။
- ဓာတ်ပုံထဲက စာ၊ PDF၊ Excel၊ voice message များကို မဖတ်သေးပါ။
- AI အနှစ်ချုပ်၊ task extraction၊ site-wise dashboard၊ နေ့စဉ် auto report မပါသေးပါ။
- `/report` သည် လက်ရှိ raw message digest ဖြစ်ပြီး AI report မဟုတ်သေးပါ။
