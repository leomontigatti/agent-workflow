// The weekly T3 update review as a T3 Labs workflow. The procedure is SKILL.md beside this file.
import { weeklyReview } from "../../lib/weekly.ts";

weeklyReview({
  skill: "t3-update-review",
  title: "T3 update review",
  slot: { day: 1, hour: 10 }, // Monday 10:00
  gate: { script: "changes.py", args: ["--gate"] },
});
