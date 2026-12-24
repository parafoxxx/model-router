"""Eight tougher sums, used only while tuning, to see whether the top model beats the middle one.
All policies are invented. Every answer is worked out in code."""
import json
from datetime import date, timedelta
from pathlib import Path

bal = 100000
for _ in range(3): bal = round(bal * 1.01 - 8885)

d, days = date(2025, 12, 4), 0
while d < date(2025, 12, 16):
    d += timedelta(1)
    second_or_fourth_sat = d.weekday() == 5 and (d.day - 1) // 7 + 1 in (2, 4)
    days += d.weekday() != 6 and not second_or_fourth_sat and d != date(2025, 12, 10)

only = "\n\nReply with the final number only."
P = [
 ("hinglish", "Loan 1,00,000 ka hai, 12% saalana reducing, yaani har mahine bache hue balance par 1% byaj judta hai, phir 8,885 ki EMI ghat-ti hai. Har mahine ke baad balance nearest rupee me round karo. 3 EMI dene ke baad kitna principal bachega?", bal),
 ("english", "Bank policy: Sundays, the 2nd and 4th Saturdays of the month, and bank holidays are not working days; other Saturdays are. Counting starts the day after the alert. The alert came on Thursday 4 December 2025 and the customer reported it on Tuesday 16 December 2025. Wednesday 10 December was a bank holiday. On which working day (1st, 2nd, ...) was it reported? Give the number.", days),
 ("english", "Card policy: interest is 0.1% per day on the balance at the end of each day, starting on the bill date and stopping the day before the balance becomes zero. 18% GST is added to interest. The bill on 1 November was Rs 20,000. The customer paid Rs 5,000 on 10 November and Rs 15,000 on 25 November. There were no other purchases. What is the total interest including GST, in rupees?", round((9*20 + 15*15) * 1.18, 2)),
 ("hinglish", "Policy: failed UPI ka paisa shop ke case me T+5 tak aur person ke case me T+1 tak wapas aana chahiye. Uske baad har din Rs 100, lekin ek transaction par compensation us transaction ke amount se zyada nahi ho sakta. Agar customer ne galat account number dala tha to kuch nahi milta.\nA) 2 tareekh, shop, Rs 650, 15 ko wapas aaya.\nB) 4 tareekh, person, Rs 3,000, 9 ko wapas aaya.\nC) 5 tareekh, person, Rs 2,000, galat account number dala, 12 ko wapas aaya.\nD) 6 tareekh, person, Rs 900, 7 ko wapas aaya.\nTotal compensation kitna?", min(650, 100*(15-7)) + 100*(9-5)),
 ("english", "Foreclosure policy: no charge on floating-rate loans to individuals, or to proprietorships with a SANCTIONED amount up to Rs 50 lakh. Other floating-rate loans: 2% of outstanding principal, halved if repaid from own savings. Fixed-rate loans: 4%. GST of 18% is added to the charge. Case: a proprietorship has a floating-rate loan, sanctioned Rs 60 lakh, outstanding Rs 22 lakh, and will close it from own savings. What is the total charge including GST, in rupees?", round(2200000*.02/2*1.18, 2)),
 ("english", "Loan policy: total EMIs can be at most 50% of counted income. Incentives count at half their value. Existing EMIs with 3 or fewer instalments left are ignored. The new loan costs an EMI of Rs 2,224 per lakh. Round the loan DOWN to the nearest Rs 10,000. Case: net monthly pay is Rs 80,000, of which Rs 14,000 is incentive. Existing EMIs: Rs 12,000 with 2 left, and Rs 9,500 with 20 left. What is the largest loan, in rupees?", int(((66000+7000)/2 - 9500)/2224*100000 // 10000 * 10000)),
 ("hindi", "नियम: समय से पहले एफडी तोड़ने पर, जितने दिन पैसा रहा उसी अवधि की दर लगती है, और उसमें से 1 प्रतिशत अंक की पेनल्टी घटती है। 91 से 180 दिन: 5.5%, 181 से 270 दिन: 6%, 1 साल: 7%। साधारण ब्याज, 365 दिन का साल। ब्याज 5,000 रुपये से ज़्यादा हो तो पूरे ब्याज पर 10% टीडीएस कटता है। ग्राहक ने 2,00,000 रुपये की 1 साल की एफडी 200 दिन बाद तोड़ी। कुल कितने रुपये मिलेंगे? नज़दीकी रुपये में।", round(200000 + 200000*.05*200/365*.9)),
 ("hinglish", "Policy: payment pehle fees me, phir interest me, phir cash withdrawal me, phir purchases me adjust hota hai. Bill: purchases 9,000, cash withdrawal 4,000, interest 2,340, fees 1,000 plus us par 18% GST. Customer ne 10,000 diye. Ab purchases ka kitna balance bacha?", 9000 - (10000 - 1180 - 2340 - 4000)),
]
out = [dict(id=f"s{i:02d}", split="stress", level="hard", lang=l, task="policy_sum", check="number", prompt=p + only, expected=e) for i, (l, p, e) in enumerate(P, 1)]
(Path(__file__).parent / "stress.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
print([r["expected"] for r in out])
