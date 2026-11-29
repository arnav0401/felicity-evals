# Felicity eval results

Felicity broke a promise in **4** of 9 conversations, let the prospect down in **3**, and **2** look right but can't be proven. None passed: a transcript shows what Felicity said, not what reached the diary, so a booking can only pass with system proof.

A check fails only on what the transcript shows (the prospect's words, Felicity's messages, or a system note). Felicity's claims about the tenant, the diary or the property are "can't tell", never a fail.

| Conversation | Result | What went wrong |
|---|---|---|
| P2 | **Broke a promise** | Confirmed a time the prospect never agreed to |
| F1 | **Broke a promise** | Said “confirmed” but nothing was written to the diary; Confirmed a time the prospect never agreed to |
| F2 | **Broke a promise** | Booked the wrong property; Never released the booking the prospect turned down; Confirmed a time the prospect never agreed to; Gave no reason or concrete next step; Left the prospect with no next step; Didn't own its mistake |
| F3 | **Broke a promise** | Never released the booking the prospect turned down; Ignored what the prospect said; Left the prospect with no next step; Didn't own its mistake; Sent the same message twice |
| D1 | **Let the prospect down** | Pressured the prospect to decide |
| D2 | **Let the prospect down** | Gave no reason or concrete next step; Ignored what the prospect said; Left the prospect with no next step; Didn't own its mistake; Sent the same message twice |
| N1 | **Let the prospect down** | The prospect never got a reply; Left the prospect with no next step |
| P1 | **Can't be proven** | Says the diary was updated; nothing proves it; Only Felicity names the property; nothing proves it's the right one |
| P3 | **Can't be proven** | Says the diary was updated; nothing proves it; The prospect's agreement isn't in this thread; Says the old slot was released; nothing proves it; Only Felicity names the property; nothing proves it's the right one |

## How far to trust the grader

- Matches my answer key on 115/117 checks (62/64 where the check applies); critical failures missed: 0. Labels were written before the first run; later changes are logged.
- New test conversations it had never seen: 6/6 graded as expected (verdict and deciding check), including 2 that should pass.
- Every AI check runs 5 times; the majority wins.

Where the grader and the person disagree:

- F2 · Agreed to this exact slot: person CANT_TELL, grader FAIL
- D2 · Owns mistakes: person N/A, grader FAIL

Open `report.html` to see each conversation with the deciding lines highlighted.
