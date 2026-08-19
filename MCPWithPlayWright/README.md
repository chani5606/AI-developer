# MCPWithPlayWright

## מטרת הפרויקט
הפרויקט מדגים בנייה של Host שמחבר כמה שרתי MCP, ומאפשר ל-Agent לבחור ולהפעיל כלים אוטומטית לפי כוונת המשתמש.

בפרויקט הזה יש שני MCPs עיקריים:
- Israel Weather MCP: פותח את אתר Weather2day, מזין עיר בעברית, ובוחר את האפשרות הראשונה ברשימת ההשלמה.
- USA Weather MCP: מחזיר מידע תחזית והתראות עבור ערים בארה"ב (לפי היכולות המוגדרות בכלים שלו).

המטרה היא להמחיש שרשרת Tool Calls מלאה:
1. הבנת הבקשה מהמשתמש
2. בחירת MCP מתאים
3. הפעלת כלים בסדר נכון
4. החזרת תשובה למשתמש

## דרישות מוקדמות
1. Python 3.11+
2. uv מותקן במערכת
3. מפתח API עבור OpenAI בסביבת העבודה

## הגדרת סביבת עבודה
1. היכנסו לתיקיית הפרויקט:

```powershell
cd MCPWithPlayWright
```

2. צרו קובץ .env בתיקיית הפרויקט עם הערך הבא:

```env
OPENAI_API_KEY=your_key_here
```

3. התקינו תלויות:

```powershell
uv sync
```

4. אם צריך, התקינו דפדפן עבור Playwright:

```powershell
uv run playwright install chromium
```

## הרצה
להפעלת ה-Host:

```powershell
uv run host.py
```

לאחר ההפעלה יופיע prompt אינטראקטיבי בו ניתן להקליד שאלות.

## איך זה עובד בפועל
כאשר שואלים על תחזית בעיר בישראל, ה-Host אמור להפעיל את הכלים בשרשרת הזו:
1. open_weather_forecast_israel
2. enter_weather_forecast_city_israel
3. select_weather_forecast_city_israel
4. extract_weather_forecast_page_content_israel

הכלים משתמשים ב-Playwright כדי:
- לפתוח את הדפדפן
- למלא את שדה החיפוש
- לבחור את האפשרות הראשונה ברשימת התוצאות
- לחלץ את תוכן התחזית מהעמוד ולתת ל-LLM לענות ישירות מתוך התוכן

## דוגמאות לשאלות שה-Agent יודע לענות
### ישראל
- מה התחזית בירושלים?
- מה מזג האוויר בתל אביב?
- מה התחזית בחיפה היום?

### ארה"ב
- What is the forecast in New York?
- Are there weather alerts in California?
- Give me weather alerts for Texas.

## קבצים מרכזיים
- host.py: מנהל השיחה, טוען MCP clients, ומבצע Tool Calling מול מודל שפה.
- weather_Israel.py: כלים לישראל עם Playwright (פתיחה, הזנת עיר, בחירה מהרשימה, חילוץ תוכן התחזית).
- weather_USA.py: כלים ל-USA (תחזית והתראות).
- client.py: לקוח MCP שמתחבר לשרתים ומפעיל כלים.

## פתרון תקלות נפוצות
1. אם ה-Host עולה אבל לא מפעיל כלים:
- ודאו שמוגדר OPENAI_API_KEY תקין.
- ודאו שהמודל מחזיר tool calls (אפשר לבדוק בלוגים בטרמינל).

2. אם הדפדפן נפתח אך אין בחירה בעיר:
- ודאו שהעיר נשלחת בעברית עבור Israel tool.
- ודאו ש-Playwright מותקן והדפדפן chromium זמין.

3. אם יש שגיאות Import בעורך:
- ודאו שהפרויקט נפתח עם interpreter של הסביבה שנוצרה ע"י uv.

