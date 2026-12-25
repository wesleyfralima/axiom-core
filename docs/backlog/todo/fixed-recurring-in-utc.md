# A fixed task that repeats is worked out in UTC

> Opened on 2026-12-25. One of the lines of work of [this index](README.md).

A **fixed** due date is an instant, kept in UTC (`DateKind.FIXED`), and so is
the start of the rule of a task that repeats. The rule then works out its days
in UTC, not on the calendar of who made it:

- "every Monday at 23:00" made in São Paulo starts on the **Sunday** after: at
  23:00 there it is already Tuesday in UTC, and Monday there is Sunday evening;
- the "31st of the month" at 23:00 falls on the 30th;
- a zone with summer time sees the hour move twice a year.

A daily rule, and any hour whose day is the same in both, is right.

- [ ] The zone a fixed rule was made in, kept with it and used to work its days
  out. It is a new thing to sync: every device of an account has to understand
  it (the same `major.minor`), so it goes with a release of the CLI.
- [ ] What is already stored stays as it is: with no zone, UTC as today.

Until then the web app offers "the same moment" only for a task that does not
repeat, and reads one that starts to repeat by its hour.
