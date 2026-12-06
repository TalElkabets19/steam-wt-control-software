# תוכנת הבקרה – יחידת מדידת האחוז המשקלי של הקיטור בסינגז

טל אלקבץ, פרויקט גמר, הנדסה מכנית, אפקה. עודכן 5.12.2026.
התוכנה מתוארת בסעיף 11.2.7 בספר הפרויקט ומצורפת לקובץ ההגשה (לפי מבנה התוצרים, תוכנה אינה נכללת בספר עצמו).

**מעמד:** Screening. הקוד לא נבדק על חומרה. בלוק ה־SCL לא נטען ל־TIA Portal ולא נבדק על בקר. RH‑101 ‏(HMP7) נבחר לתכן ונקרא ב־Modbus RTU דרך CM‑101 ‏(CM 1241). מפת הרגיסטרים של HMP7 היא מציין מקום עד טבלת היצרן, וטווחי הסקאלה של הערוצים האנלוגיים הם הנחות. אין במערכת או בקוד מוכנות לניסוי סינגז: השער נמצא ב־HOLD.

## תוכן

| קובץ | תפקיד |
|---|---|
| `steamwt_core.py` | חישוב האחוז המשקלי של הקיטור ממאזן מים מלא (סעיף 10.3.7 בספר) |
| `scaling.py` | המרת 4–20 mA ליחידות הנדסיות, זיהוי שבר חוט וחריגה |
| `hmp7.py` | קריאת RH‑101 ‏(HMP7) ב־Modbus: גיל התשובה, סטטוס, ניקוי (Purge) |
| `sequencer.py` | רמת איכות התוצאה ורצף ההפעלה (IDLE, STARTING, RUNNING, STOPPING, FAULT) |
| `sources.py`, `runner.py` | מקורות נתונים (סימולציה, CSV, בקר S7 דרך python-snap7) והרצה רציפה |
| `simulator.py`, `dashboard.py`, `dashboard.html` | תהליך מדומה ומסך הדגמה עצמאי (פותחים את `dashboard.html` בדפדפן). המדמה והמסך משתמשים במסלול 4–20 mA הישן של RH‑101 (אופציית Indigo520), ולא ב‑Modbus |
| `demo.py` | הדגמה קצרה בשורת הפקודה: TT‑101, ‏FT‑101 ו‑LFT‑101 ב‑mA ונקודת טל מ‑HMP7 ב‑Modbus (תצורת הבסיס). ‏`--legacy` מריץ את מסלול 4–20 mA הישן של RH‑101 |
| `plc/SteamWt_Package.scl` | בלוקי SCL ל־S7‑1200: פרמטרים, קריאת HMP7 ב־Modbus ‏(FB_Hmp7Modbus), חישוב, רצף ומסך |
| `PLC_TAGS.csv`, `TEST_VECTORS.csv` | טבלת התגיות לייבוא ווקטורי בדיקה ל־PLCSIM |
| `SIGNALS_AND_COMMANDS_PACKAGE_2026-11-19.docx`, `CONTROL_PACKAGE_2026-11-19.xlsx` | חבילת האותות והפקודות (עודכנה 4.12.2026, שם הקובץ נשמר) |
| `SPEC_CONTROL_SOFTWARE.md` | מפרט התוכנה: ערוצים, רמות איכות, רצף, ערכי PLACEHOLDER ופערים |

## קטעי קוד מרכזיים

| קטע | תפקיד וחשיבות |
|---|---|
| [`compute`](steamwt_core.py#L78) | הליבה של הפרויקט: מחשבת את האחוז המשקלי של הקיטור מתוך מאזן מים מלא (שלבים 8–11 בספר): ספיקת גז יבש, קונדנסט שנמדד ואדים שנותרו בגז לפי נקודת הטל. כל התוצאה המדווחת נובעת ממנה, והיא גם מסמנת כניסות מחוץ לטווח |
| [`psat_kpa`](steamwt_core.py#L35), [`dew_point_c`](steamwt_core.py#L44) | לחץ אדים רווי כפונקציה של הטמפרטורה והמרה הפוכה לנקודת טל. הן קובעות את כמות האדים שנשארת בגז אחרי הקירור |
| [`late_condensation_delta_pp`](steamwt_core.py#L125) | שינוי האחוז המשקלי, בנקודות אחוז, אם הגז מתקרר בקו הקר שאינו נמדד ומתעבה שם מים אחרי המדידה. מאפשר להעריך את הטעות מעיבוי מאוחר |
| [`to_eng`](scaling.py#L34) | המרת 4–20 mA ליחידות הנדסיות, עם זיהוי שבר חוט וחריגה מהטווח |
| [`humidity_status`](hmp7.py#L51) | קביעת תקפות קריאת HMP7 ב‑Modbus: גיל התשובה, סטטוס ומצב ניקוי |
| [`evaluate_modbus`](sequencer.py#L67) | דירוג איכות התוצאה (GOOD, DEGRADED, INVALID) לפי ערוצי TT‑101, ‏FT‑101, ‏LFT‑101 והקריאה מ‑HMP7. כשנקודת הטל אינה זמינה עוברים לחישוב לפי הרוויה ב‑TT‑101 |
| [`Sequencer`](sequencer.py#L129) | מכונת מצבים להפעלה ולכיבוי (IDLE, STARTING, RUNNING, STOPPING, FAULT) |
| [`FB_Hmp7Modbus`](plc/SteamWt_Package.scl#L209), [`FB_Evaluate`](plc/SteamWt_Package.scl#L294), [`FB_Sequencer`](plc/SteamWt_Package.scl#L462) | הגרסה ל‑S7‑1200 של אותו חישוב, איכות ורצף, בשפת SCL (לא נטענה לבקר) |

## הרצה

נדרש Python 3.10 ומעלה. הליבה, הבדיקות והסימולציה משתמשות בספרייה הסטנדרטית בלבד.

```
python test_n975.py        # 18 בדיקות: הדוגמה הנומינלית C02 ורגישויות
python test_hmp7.py        # 12 בדיקות: קריאת HMP7 ב־Modbus
python test_sequencer.py   # 20 בדיקות: רמות איכות ורצף
python test_sources.py     # מקורות הנתונים
python demo.py             # תצורת הבסיס: HMP7 ב‑Modbus, דוגמה C02 נותנת 20.00%
python demo.py --legacy    # מסלול 4–20 mA הישן
python dashboard.py        # מפיק מחדש את dashboard.html
python runner.py --source sim
```

החיבור לבקר אמיתי (`runner.py --source snap7 --ip <כתובת>`) דורש `pip install python-snap7`, ולא נבדק.
