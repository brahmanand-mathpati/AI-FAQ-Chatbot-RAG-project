# How to update what the bot knows

The bot answers only from the documents you give it. When a price or a policy changes, change the document.

## Replace or add a document

1. Open the staff page: your bot's address followed by `/staff`.
2. Type the staff password.
3. Press **Choose File** and pick the document.
4. Press **Add document**.

Wait for the message "The bot can use it now." Then ask the bot a question about the change, to check it.

To replace an old document, give the new file **exactly the same name**. With a different name, the bot will have both and may quote the old price.

## Remove a document

Press **Remove** beside it. This deletes the file, so keep your own copy.

## Files you can use

- PDF, if you can select the text in it. A scanned photo of a page does not work.
- Word (.docx)
- Excel (.xlsx) or CSV, with the word **Question** at the top of one column and **Answer** at the top of another
- Web pages (.html), Markdown (.md) and text (.txt)

## Write documents the bot can use well

- Put a heading above each topic, such as "Cancelling an appointment".
- Keep each topic complete. Write "A dental check-up costs Rs 500", not "Rs 500".
- Put a line such as "Last updated: 2 November 2026" near the top. Visitors see this date next to every answer.
- Keep each fact in one place only. Two documents with two prices will confuse the bot and your customers.

## Find out what is missing

The staff page lists questions the bot could not answer, from visitors who agreed to save them. It also lists the topics behind "No" votes. Add those answers to a document.

## If something goes wrong

| You see | What to do |
| --- | --- |
| "We could not read…" | The old document is still in use. Open the file to check it, save it again and retry. |
| "That password is not right." | Ask whoever looks after the bot's settings file. |
| The bot gives an old answer | Look for a second document with the old information and remove it. |
| The bot says "I don't know" about something in a document | Put a clear heading above that topic, using the words customers use. |

## Doing it without the staff page

Put the files in the `documents` folder and run `python -m faqbot.search`.
