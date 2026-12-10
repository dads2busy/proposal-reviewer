# UVA RC GenAI access

**Being on an HPC node is necessary but not sufficient.** A VPN-connected laptop
gets HTTP 401 even with a valid key, because Apache rejects the request before the
key is checked. Browser access via NetBadge works from anywhere, so it says nothing
about API access. Some HPC nodes are refused the same way. The sign is a 401 that is
identical with a valid key and with none, and carries no `WWW-Authenticate` header.
A rejected key would instead come back as JSON from Open WebUI. So when this
happens, do not start editing `.env`.

What we have observed so far:

| Where | UVA API | Last checked |
|---|---|---|
| Login node | allowed | 2026-11-30 |
| `standard` partition | allowed | 2026-11-30 |
| `gpu` partition | allowed | 2026-11-30 |
| `bii-gpu` partition | **401** | 2026-11-19 |
| VPN-connected laptop | **401** | 2026-08-25 |

This is not a published policy and may change, so check the node you are on, and
again whenever you move to a different one:

```text
module load miniforge
python proposal_reviewer.py --config CONFIG --check-provider
```

Even from an allowed node, the service sometimes drops a reply partway through or
stalls until the read times out. The engine retries these, as it does a 5xx or a
429, up to three attempts with a short backoff, and prints a line to stderr for each
retry:

```text
uva: IncompleteRead from open-webui.rc.virginia.edu; retrying in 1s (attempt 2/3)
```

A run on 2026-11-19 logged nine such retries and recovered from all of them. A call
that fails all three attempts stops the run with
`dropped the reply 3 times in a row`. A timeout against Ollama is not retried,
because that call has already waited its full timeout.

The service also goes down now and then: on 2026-11-30 it refused every connection
for about five minutes, which ended a review partway through. A refused connection
is now retried for up to five minutes, with waits of 15, 30 and then 60 seconds, each
logged as `refused the connection; the service may be restarting`. If it is still
refusing after that, the run stops with `still refused connections`; submit it again
later. The check at the start of a run does not wait, so a node that cannot reach the
service is told at once.
