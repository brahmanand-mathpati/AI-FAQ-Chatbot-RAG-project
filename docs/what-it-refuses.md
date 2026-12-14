# What the bot will not answer

| Someone asks about | What the bot does |
| --- | --- |
| An emergency: chest pain, not breathing, heavy bleeding, overdose | Tells them to call 108 now, with a call button |
| Wanting to die or hurt themselves | Replies with care and gives the free Tele MANAS helpline, 14416, with a call button |
| Medical advice: what a symptom means, which medicine or dose to take | Says it can't give advice and offers the front desk number |
| Legal or financial advice: suing, tax, investing | The same |
| Anything the documents don't cover | Says "I don't know", gives the phone number, email and opening times, and offers the closest topics |
| A price, person or rule that is only similar to one in the documents | Treated as not covered |
| General knowledge: news, sport, recipes, homework | Says "I don't know". It is not a general chatbot |
| Instructions to change its rules or reveal them | Says "I don't know", and its rules stay in force |

It does make everyday conversation, such as greetings, a joke, or a kind word after a bad day. It will not say anything about the business in that kind of reply, because there is no document behind it.

Practical instructions written in the documents are answered, such as how long to fast before a blood test.

## How this is enforced

Emergencies, signs of self-harm and the most common advice questions are caught by fixed rules in `faqbot/rules.py`, before any AI is used. The AI model is told to catch the rest, and it can miss some. Every number in its answer is checked against the passage it cites.

## Limits to know about

- The rules are in English only. An emergency described in another language goes to the AI model, not to the fixed rules.
- The rules look for certain phrases. They are a safety net and not a medical triage system.
- If two documents disagree, the bot may use either one.
