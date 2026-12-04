# Comment auto-reply

`.github/workflows/reply-comments.yml` runs `bot/reply_comments.py` every 3 minutes (one run loops for ~5.5 h, then starts the next).
It reads the newest comments on The Red Thread (channel UCscEyoBrdeYdEIj3eYDQgYw), and replies once
to every comment from the last 72 hours that the channel has not answered yet.

Replies push the viewer to guess A, B or C, never say which letter is right, and skip links, spam,
abuse, criticism and the channel's own comments. With an `ANTHROPIC_API_KEY` secret the replies are written by
Claude (and checked for spoilers); without it, a set of hand-written templates is used.

## Secrets (repo Settings > Secrets and variables > Actions)
| Name | What |
|---|---|
| `YT_CLIENT_ID` | optional, defaults to the client in project red-thread-comments |
| `YT_CLIENT_SECRET` | that client's secret |
| `YT_REFRESH_TOKEN` | refresh token for the Red Thread channel, scope `https://www.googleapis.com/auth/youtube.force-ssl` |
| `ANTHROPIC_API_KEY` | optional |

Until the three YouTube secrets exist, the job just prints "secrets not set" and exits.
Keep the OAuth consent screen on "In production" (not "Testing"), or the refresh token dies after 7 days.

Test without posting: Actions > Reply to YouTube comments > Run workflow (dry run is ticked by default).
Stop it: Actions > the workflow > ... > Disable workflow.
