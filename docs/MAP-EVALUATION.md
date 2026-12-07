# Map evaluation on pull requests (contract)

Status: design. Nothing here runs yet. The evaluator is a private tool and stays private; the public
repositories never contain it, a token for it, or its algorithm.

## Shape

```
maps PR (opened/synchronize, .map files changed)
  -> GitHub App event (pull_request) to the private worker
  -> worker lists the changed .map files through the API (trusted code, never PR code)
  -> worker fetches each file at the PR head sha, size-capped
  -> worker runs the evaluator in a sandbox (no network, read-only root, CPU and time limits)
  -> worker uploads the rendered image, then creates or updates ONE comment on the PR as the App
```

The public side has no step of its own: it needs no workflow, no secret and no `pull_request_target`, so fork
pull requests work the same as others. The existing `map-workflow` check stays as it is.

## Contract between the public repositories and the worker

Input event: `pull_request` with actions `opened`, `synchronize`, `reopened` on `KoG-teeworlds/maps`.
The worker selects files with status `added` or `modified` and the extension `.map`; others are ignored.

Work item key: `(head sha, sha256 of the map file)`. The worker skips a key it already evaluated (dedupe) and
rate limits per PR.

Per map the worker produces a result with these fields (taken from the evaluator's analysis output):

| Field | Meaning |
| --- | --- |
| `file` | path in the PR, shown as code text |
| `difficulty_tier`, `difficulty_value` | tier and value |
| `length_seconds`, `length_category` | estimated length |
| `platform_count`, `time_between_platforms` | platforms |
| `tiles_to_finish`, `average_weight` | path metrics |
| `evaluator_version`, `evaluated_at` | version and date |
| `image_url` | https URL of the rendered heatmap, or empty |
| `error` | generic reason, or empty |

## Comment format

One sticky comment per PR, found by the hidden first line `<!-- kog-map-evaluation -->` and updated in place.

```
<!-- kog-map-evaluation -->
## Map evaluation
Automated and advisory. It does not replace the review.

### `<file>`
| Field | Value |
| --- | --- |
| Difficulty | MN 5.2 |
| Length | 120 s (M) |
| Platforms | 5 |
| Tiles to finish | 1234 |

![Heatmap of <file>](<image_url>)

_Evaluator <version>, <date>, commit <short sha>_
```

Failure: the section says "The evaluation could not run" and a generic reason (too large, not a valid map,
timed out). Never internal names, hosts, tokens or traces.

Text that comes from the map file (name, author, info) is untrusted: the worker escapes markdown, strips HTML,
caps the length and never turns it into links or mentions.

## Image storage

GitHub comments cannot embed data URIs, a workflow artifact is not embeddable and needs a login, and
user-attachments uploads are not available to apps. The simplest option without a secret in a public repo: the
worker uploads the PNG to the object store with a public-read, unguessable key (hash of head sha, map hash and a
random part) and a lifecycle rule that expires it, and puts that https URL into the comment. Owner decision:
which bucket and how long the images live.

## Why not the others

- Publishing the evaluator as a public image: it may hold rating logic that is not meant to be public.
- Running it in the public workflow with a private image and a token: forks get no secrets, and the token would
  sit in the workflows of a public repository.

## Work items for the private side (not in this repository)

1. Worker module in the merge-train hub or a private repo: consume the `pull_request` event, API fetch, caps,
   dedupe, rate limit.
2. Sandboxed runner for the evaluator CLI (`map-eval analyze --json --heatmap`), no network, size and time caps.
3. Image upload to the object store with expiry and public-read unguessable keys.
4. Sticky comment writer as the App (needs `Pull requests: write` and `Contents: read` on `maps`).
5. Tests: marker, escaping of hostile names, failure text without internals.
