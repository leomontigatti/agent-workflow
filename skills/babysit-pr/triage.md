# Review triage

The rubric step 3 of [SKILL.md](SKILL.md) applies to every finding, whether it comes from a person,
a red check or the in-session review. Each claim is checked against the code before it is acted
on.

## The three verbs

- **fix**: the claim holds on the branch and the change is in the PR's scope. Fix it with the
  change that deletes or narrows code where one will do, rather than one that adds a guard, a
  helper or an option; reply with the SHA, resolve.
- **decline**: the code disproves the claim, or it matches a pattern below. Reply with the
  disproof (a `file:line`, a test, the invariant that covers it) and resolve. "Intentional" alone
  is not a reason. A claim that holds but whose fix lies outside the PR's goal is declined too:
  reply that it is out of scope and left as a follow-up, resolve, and list it under **Declined**
  in the report. A race or an edge case among them takes its ruling from step 2 of the `implement`
  skill: a **drop** is declined with its one line, and anything else is an **ask**. Review rounds grow a PR one cheap-looking fix at a time; this keeps it the size
  its goal needs.
- **ask**: the call is the user's. Leave the thread open and bring it to them.

Always **ask**, whatever a pattern says, when the finding touches an area in
`docs/agents/review.md` § Always ask, a migration, a destructive data path, or a term defined in
`GLOSSARY.md`; when it needs a product decision; when its fix is speculative hardening that step 2 of
the `implement` skill does not drop; and when a person opened the thread.

A finding backed by a documented standard is never declined on the triager's judgement alone: it
is a **fix**, or an **ask** when the code is a deliberate exception the user rules on. The one
ruling already given is a spec that names the exception in so many words: decline only by quoting
that line of the PRD or issue. A comment in the code is the implementer's claim, not the ruling; it
points at where to look.

## Patterns

Add one when the same shape was declined on two PRs, and delete one that starts hiding real
findings. Format:

```markdown
### <short name>

- Confidence: candidate | recurring | strong
- Decline when: <conditions that must all hold>
- Not when: <the risk boundary>
- Signal: <phrases or code shapes that identify it>
- Source: <PR or comment URL>
```

### An invariant elsewhere already covers it

- Confidence: candidate
- Decline when: the guarantee the finding asks for is enforced by a shared component, a handler
  or route guard, a schema constraint or a type, and you can cite its `file:line`.
- Not when: the invariant is assumed rather than enforced, or it depends on timing across an
  async boundary.
- Signal: "missing null check", "could be undefined", "add validation" on a value a guard already
  rejects or a schema already constrains.

### A later PR in the stack uses it

- Confidence: candidate
- Decline when: the PR is a layer of a stack and the flagged export, helper or file is used by a
  layer above it, which you can show in that layer's diff.
- Not when: the PR is not stacked, or the use cannot be shown.
- Signal: "exported but never used", "dead code" on a new symbol.

## Reading the round

In T3, two calls read the whole round: the state table's fields, then `pull_request_read` with
`include: ["threads", "comments", "checks"]`. It returns the unresolved `reviewThreads` with their
ids, every top-level comment and review body (`kind: "review"`, with its `reviewState`), and each
check run with whether it is `required`, with hidden comments already left out; while its
`truncated` is true, read on with its `nextCursor` as `cursor`:

```bash
gh pr view <n> --json state,isDraft,headRefOid,mergeable,mergeStateStatus,reviewDecision
```

Outside T3, the PR's state, then every unresolved thread with its id. A comment or review a maintainer hid on
GitHub (`isMinimized`) is left out, as T3's PR watch leaves it out, and a thread whose every
comment is hidden with it:

```bash
gh pr view <n> --json state,isDraft,headRefOid,mergeable,mergeStateStatus,reviewDecision,statusCheckRollup
gh api graphql -F owner='{owner}' -F repo='{repo}' -F n=<n> -f query='
  query($owner: String!, $repo: String!, $n: Int!) {
    repository(owner: $owner, name: $repo) { pullRequest(number: $n) {
      reviewThreads(first: 100) { nodes { id isResolved isOutdated path line
        comments(first: 20) { nodes { author { login } body url isMinimized } } } }
    } } }' \
  --jq '.data.repository.pullRequest.reviewThreads.nodes[] | select(.isResolved | not)
        | .comments.nodes |= map(select(.isMinimized | not)) | select(.comments.nodes != [])'
```

Then every review with a body, and every top-level comment, oldest first: a review-body finding
and a question asked in a comment live here, outside any thread. It reads the newest 100 of each:

```bash
gh api graphql -F owner='{owner}' -F repo='{repo}' -F n=<n> -f query='
  query($owner: String!, $repo: String!, $n: Int!) {
    repository(owner: $owner, name: $repo) { pullRequest(number: $n) {
      reviews(last: 100) { nodes { submittedAt author { login } state body isMinimized } }
      comments(last: 100) { nodes { createdAt author { login } body isMinimized } }
    } } }' \
  --jq '.data.repository.pullRequest
        | ([.reviews.nodes[] | select(.body != "" and (.isMinimized | not))
            | {at: .submittedAt, who: .author.login, state, body}]
           + [.comments.nodes[] | select(.isMinimized | not) | {at: .createdAt, who: .author.login, body}])
        | sort_by(.at)[]'
```

## Answering the round

In T3, `pull_request_respond` (step 4 of [SKILL.md](SKILL.md)). Outside T3, the thread ids come
from the review thread's `id` above.

```bash
gh api graphql -f query='mutation($id:ID!,$body:String!){
  addPullRequestReviewThreadReply(input:{pullRequestReviewThreadId:$id,body:$body}){ comment{url} } }' \
  -F id=<THREAD_ID> -F body=@reply.md

gh api graphql -f query='mutation($id:ID!){
  resolveReviewThread(input:{threadId:$id}){ thread{isResolved} } }' -F id=<THREAD_ID>

gh pr comment <n> --body-file answer.md
```
