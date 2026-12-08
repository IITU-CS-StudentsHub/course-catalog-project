# Seven-minute defense demo

Start the Compose stack with `AI_MODE=mock`. Open a guest window, a student window and an admin window. Have the demo MP4 at `api/seed/sample.mp4` ready. Use a test student or the local demo accounts listed in the README.

| Time | Action and expected result |
|---|---|
| 0:00 | As a guest, explore the catalog, change the level or tag filter and open a course. Its lessons, previews and similar courses are visible. |
| 0:40 | Register a student and enroll in a course. With a signed-in observer on the same course, click **Like**. The other window updates without a reload. |
| 1:15 | Play a published lesson, seek, pause, and use **Continue** from My Learning. The player resumes at the saved second. Mark the lesson complete and confirm the updated course percentage. |
| 2:10 | In the admin window, create a lesson and upload the demo MP4. The lesson changes from **Processing** to **Ready**, its duration comes from the file, and its poster becomes visible. |
| 3:05 | In Course assistant, request recommendations for “Python and FastAPI”. Search for “wireframes prototypes typography”, “replication consistency consensus” and “tables keys constraints joins” to demonstrate courses found through description terms. Ask “aardvark echolocation nocturnal marsupial ocean whale sounds” and show the fixed answer with no sources. Ask about one of the matching topics and follow its source link. |
| 4:30 | Open the first Modern Frontend lesson and ask about “reusable React components and props”. Click the returned timecode to seek to the matching transcript passage. |
| 5:10 | Show an enrolled student's favorite and review. In the admin window, hide the review and show that it disappears from the public list. Open Analytics and expand the daily totals table. |
| 6:00 | Complete the last published lesson of a small course you prepared for the demo. Open **Get certificate**, verify the public name, course and date, then download the PDF. |
| 6:45 | Close with the course page and the student’s learning progress. |

## Fallback

Use the [assistant](demo/assistant.png), [lesson assistant](demo/lesson.png), [video administration](demo/video.png), and [certificate](demo/certificate.png) screenshots if the browser or network fails. Mock mode can run the same AI scenarios locally without an OpenAI connection.

Run `python check_all.py` against the local stack before the demonstration. A prepared certificate remains downloadable until an admin revokes it.
