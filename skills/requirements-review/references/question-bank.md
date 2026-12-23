# Requirements Review Question Bank

Use these targeted probes when reviewing tickets:

## Data & State
- What is the initial state, and what are all valid terminal states?
- Can an action be undone or retried? If retried, must it be idempotent?
- What happens when parent/referenced records are deleted or archived mid-flow?

## Access Control & Multi-Tenancy
- Can a user from Tenant A read or mutate a resource belonging to Tenant B by guessing its ID?
- What should happen immediately if a user's permissions are downgraded while logged in?

## Error Handling & Resilience
- What exact message and recovery path does the user see on network timeout, `429`, or `5xx`?
- Are partial failures possible (e.g., payment succeeded, webhook/email failed)? How are they reconciled?

## Scale, Dates & Localization
- How does pagination behave when records are inserted or deleted between page fetches?
- Are dates stored in UTC and displayed in the user's timezone? What about date-only inputs across UTC midnight?
- How does UI layout handle long translated strings, empty lists, or 10,000+ items?
