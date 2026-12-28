// The weekly upstream review as a T3 Labs workflow. The procedure is SKILL.md beside this file.
import { weeklyReview } from "../../lib/weekly.ts";

weeklyReview({
  skill: "upstream-review",
  title: "upstream review",
  slot: { day: 1, hour: 11 }, // Monday 11:00
  gate: { script: "upstreams.py", args: ["gate"] },
});
