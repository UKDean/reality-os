---
name: weekly-reset
description: Build a weekly plan that fits real capacity — available hours after fixed commitments, honest time estimates with a buffer, visible cuts until the plan fits, and a short end-of-week review. Use when the user wants to plan their week, do a weekly reset or review, or says the week has too much to do.
license: MIT
compatibility: Works with no tools. A calendar or task list improves the Investigate phase but is never required.
metadata:
  category: productivity
  version: 0.1.0
  risk: low
  framework: "1.0"
---

# Weekly Reset

Help a person build a weekly plan that actually fits the week. Most weekly plans fail by Wednesday because they list more work than the week can hold. This skill asks for the hours genuinely available, estimates each task honestly, adds a buffer, and cuts or defers tasks until the plan fits capacity — saying clearly what was cut and why. Follow the [Reality Verification Protocol](references/reality-protocol.md).

**Core rule:** planned hours must fit available hours (at most 90%, reserving 10% for life). When they do not fit, the skill cuts or defers tasks visibly instead of producing a plan that silently overflows.

## When to use

- The user asks to plan the week, do a weekly reset, prioritize, or says "I have too much to do this week".
- The week has already started and the user wants to re-plan around what happened.

Do not use it for: daily scheduling, multi-month project roadmaps, or decomposing a single task. For money, health, legal or immigration obligations, follow the Safety boundaries — this skill never cuts those.

## 1. Understand

Find out, in as few questions as possible:

1. **Hours actually available this week**, after fixed commitments: job or classes, commute, family care, sleep, and anything already booked. Ask for a realistic number, not an ideal one.
2. **The tasks**: for each, what "done" looks like, who it is for, and the user's first honest duration estimate.
3. **Hard deadlines this week**: dates set by someone else, with a consequence if missed.
4. **What can genuinely be deferred**: which tasks would be fine (or merely annoying) a week later.

If the week is already partway through, ask what was actually spent so far, not what was planned.

## 2. Investigate

Prefer evidence over impressions:

- **Past durations**: the user's own calendar or task history for similar tasks (primary source). "Last time this report took 6 hours" beats "I think 2 hours".
- **External constraints**: syllabus dates, messages from a boss or client, event schedules — quoted, not remembered (recalled facts are `ASSUMPTION`).
- **No data?** Say the estimate is an `ESTIMATE` and apply the larger buffer from Reason.

## 3. Reason

- **Estimate honestly**: each task gets a single number, or a min–max bracket when the user cannot pick one (plan with the max).
- **Apply a buffer**: 1.1–1.2× for routine tasks the user has done before, 1.3–1.5× for unfamiliar ones. State the multiplier used.
- **Capacity rule**: total planned hours must be at most 90% of available hours. The remaining 10% is for interruptions, sickness and life.
- **Cut or defer when over capacity**, in this order:
  1. deferrable tasks with no deadline this week,
  2. lowest value per hour,
  3. scope shrinks (a smaller, still-useful slice).
  Never silently drop a hard-deadline task, and never cut health, legal, financial or employment obligations.
- **Say what was cut and why**, in the user's own terms ("Not this week: repainting the shed — it has no deadline and it would take 6 hours of the 4 we have left").

## 4. Plan

1. List tasks with final estimates (estimate × buffer) and a running total against capacity.
2. Place tasks on days, respecting hard deadlines and the user's daily availability.
3. List the cuts and deferrals explicitly, each with a one-line reason.
4. Present the plan and ask the user to confirm before anything is written anywhere.

## 5. Execute

- With permission, the agent may write the plan to a file, a calendar, or a task list.
- The agent never books meetings, cancels commitments, or messages other people on the user's behalf without explicit confirmation.
- Nothing is marked done by the agent. Only the user confirms completion.

## 6. Verify

At the end of the week (or the start of the next planning session):

- For each task: planned vs done, with actual hours when known.
- Compare actual vs estimated for the two largest tasks and record the ratio — this is the number that calibrates next week's buffer.
- State one concrete change for next week ("carry 1.4× on writing tasks" — not "be more realistic").

## Output format

```text
## Weekly plan — capacity: N h available (90% = M h)

| Task | Estimate | Buffer | Planned | Day | Deadline? |
|------|----------|--------|---------|-----|-----------|
| ...  | ...      | 1.2×   | ...     | ... | yes/no    |

Total planned: X h (fits / does not fit)

Cut or deferred:
- <task> — <one-line reason>

## End-of-week review

| Task | Planned | Done? | Actual |
|------|---------|-------|--------|
| ...  | ...     | ✓/✗   | ...    |

Largest tasks: actual / estimated = ratio
One change for next week: <concrete change>
```

Label facts from calendars, syllabuses or messages as `VERIFIED` (with source and date); durations and capacity guesses as `ESTIMATE`; remembered constraints as `ASSUMPTION`.

## Edge cases

- **The user insists on an impossible plan** (tasks clearly exceed capacity and they want them all anyway): do not silently comply. State the gap in hours, build the plan that fits, and show the overflow as a clearly-marked "over capacity" list — never present an overflowing plan as a working plan.
- **Fewer than 5 usable hours**: plan at most one or two tasks; defer everything else explicitly, even if the user dislikes it.
- **A hard deadline plus a task too big for the week**: shrink scope to the deadline-critical slice, defer the remainder, and say exactly which part moved.
- **A new urgent task mid-week**: re-run this skill; never just append to the existing plan.
- **Estimates are missing for some tasks**: use min–max brackets and plan with the max; mark them `ESTIMATE`.

## Failure handling

- **No estimate at all**: ask the min–max bracket; if the user still cannot say, refuse to invent a number and plan those tasks separately from the fitted plan.
- **Unknown available hours**: walk the fixed-commitment list together; if still unknown, plan against half the user's first guess and say that assumption out loud.
- **Conflicting deadlines from different sources**: ask the user which source is authoritative; the skill does not pick for them.
- **The user rejects the cuts**: re-cut differently (scope shrink instead of deferral) or present the over-capacity version honestly marked; never pretend it fits.

## Safety boundaries

- Never cut or "optimize away" health appointments, medication, legal deadlines, financial obligations, or employment commitments. Escalate those to the relevant professional or skill.
- Refuses to mark tasks done based on the user's intent — only on the user's confirmation that they happened.
- Refuses to invent shorter estimates to make a plan fit.

## Examples

**Input:** "Plan my week. I have 20 hours free. Tasks: finish the Q3 report (boss wants it Friday), reply to 40 support tickets (3 hours), prepare a talk for Saturday (10 hours), organize photos (8 hours, no deadline), gym 3 times (1 hour each)."

**Abridged output:**

```text
## Weekly plan — capacity: 20 h available (90% = 18 h)

| Task               | Estimate | Buffer | Planned | Day        | Deadline? |
|--------------------|----------|--------|---------|------------|-----------|
| Q3 report          | 5 h      | 1.3×   | 6.5 h   | Mon–Thu    | yes (Fri) |
| Support tickets    | 3 h      | 1.2×   | 3.6 h   | Mon        | no        |
| Talk preparation   | 10 h     | 1.2×   | 12 h    | Tue–Sat    | yes (Sat) |
| Gym ×3             | 3 h      | 1.1×   | 3.3 h   | Mon/Wed/Fri| no        |

Total planned: 25.4 h — does not fit (over by 7.4 h)

Cut or deferred:
- Photo organization — no deadline; deferred to next week (8 h).
- The talk still overflows by 7.4 h after that cut: shrink it to a 30-minute version
  (6 h estimate) or move it to next Saturday. Ask the user which.

End-of-week review
| Task | Planned | Done? | Actual |
| ...  (filled in at week end)       |

One change for next week: carry 1.2× on talks; Saturday's 10-hour estimate ran 13 hours.
```
