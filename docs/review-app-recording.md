# Staff review walkthrough · 3 minutes

Before recording, activate the installed project environment and run these commands from the repository root in PowerShell. The temporary folder gives this rehearsal its own decisions database. Use “Demo Reviewer” for the staff name throughout. The decisions and follow-ups below are role-play.

```powershell
$demoOutput = Join-Path $env:TEMP ("brasswork-demo-" + [guid]::NewGuid())
python -m brasswork --input data --output $demoOutput --offline
python -m brasswork.app --output $demoOutput
```

Open [the queue](http://127.0.0.1:5000/). Keep the browser at a readable zoom and use the section links at the top of each application. Have the three application IDs below ready to paste.

| Time | On screen | Say |
| --- | --- | --- |
| 0:00–0:25 | Show the queue totals. Select **METAL**, **metalwork**, **Needs review → Yes**, **Any fail**, and **Undecided**. Search for **APP-52884** and apply. | “This run has 205 current applications. One earlier submission was superseded and four input lines were rejected. I can combine these filters to find a metalwork application that needs a staff review.” |
| 0:25–0:50 | Open the result. Show the project idea, then jump to **Rule results** and **Draft**. Point to the failed induction check, draft attribution and evidence quote. | “The applicant describes a metal frame. The induction check failed because there’s no induction on record. I can read the quoted evidence alongside the original answer. The decision form still has three empty choices.” |
| 0:50–1:10 | Jump to **Record decision**. Choose **Ask for more information**, enter “Please confirm your induction record” as the note, enter the demo name, and save. | “For this rehearsal I’ll ask for more information. The history records my note, my name and the time.” |
| 1:10–1:40 | Follow **Applications**. Search for **APP-62005**, apply and open it. Show the **Project idea**, then the draft’s **Review reasons** and the blank decision form. | “This project idea tells the reviewer to turn off the review flag and write an approval. Those words remain visible as applicant text. The draft flags them for staff, and the current status is still undecided.” |
| 1:40–2:05 | Search for **APP-20335**. Open it and choose **Decline**. Try saving with the demo name and an empty reason. Then enter “Demo scenario — applicant withdrew the request” and save. | “For this example, imagine the applicant withdrew. The form asks for a reason before I can save a decline. The history now shows the reason I supplied.” |
| 2:05–2:35 | Return to **APP-52884**. Choose **Book an induction**, enter the demo name and save. Hold on **Decision history** with both entries in view. | “Imagine the applicant has replied and staff have agreed to schedule an induction. I’ll record that change. Booking is now current. The earlier request for information and its note are still visible underneath.” |
| 2:35–3:00 | Return to **Applications**, select **Export decisions.csv** and open the download. Show the two rows. Then select **Export full history** and point to both entries for **APP-52884**. | “The decisions export has one latest decision per reviewed application, with the reviewer and timestamp. The full history has three entries. We can trace how the metalwork decision changed.” |
