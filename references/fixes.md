# Choosing a fix

Work down the list and stop at the first one that fits. Earlier options cost less to build and have less to maintain.

| Kind | Fits when | Example | How it fails |
|---|---|---|---|
| `remove` | Nobody would notice if the work stopped | Stop sending a report and see who asks | Somebody relied on it quietly. Tell readers first and keep it easy to restart. |
| `default` | The same choice gets made every time | Set the export format once | The default drifts out of date. |
| `upstream` | The mess arrives from somewhere else | Add a required field to the request form | Needs another person to agree. Draft the ask, with counts. |
| `template` | The shape repeats but the content differs | Reply snippet, brief outline, PR template | Lives where nobody looks. Put it where the work starts. |
| `checklist` | Steps get forgotten | Release steps in the release ticket | Depends on memory. Attach it to the trigger. |
| `batch` | Small interruptions add up | Answer access requests at 11 and 4 | Urgent cases need another route. |
| `automate` | Steps are identical, stable and frequent | Script the weekly export | Breaks silently. Make failures loud and name an owner. |
| `handoff` | Someone else is better placed and agrees | Move invoice queries to finance | It only moves the pain. Count their minutes too. |

## Questions that change the answer

- **What sets it off?** A fix should sit at the trigger. If the user can't name one, log two or three more sightings first.
- **Is it one problem or several?** "Meetings overrun" might be a missing agenda on Mondays and a missing decision-maker on Thursdays.
- **Would a five-minute version do?** Try that before the proper one.
- **What will upkeep cost?** A script saving 10 minutes a week that needs 30 minutes of repair a month saves about 13 minutes a month.

## Payback

```
weeks to pay back = build minutes / (minutes lost per week - upkeep minutes per week)
```

Example: 40 minutes lost weekly, 90 minutes to build, 5 minutes weekly upkeep. 90 / 35 is about 2.6 weeks, so build it. If the bottom of the sum is zero or negative, the fix never pays back.
