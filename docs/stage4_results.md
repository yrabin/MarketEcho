# Stage 4 results

Built: 4a edit page, 4b news sources, 4c AI recommendation with optional web search.

## Checked, with mock data only
- 87 automated tests pass here; 86 also passed in the container before the last change.
- Real request code run against a local stand-in for the AI and search services.
- Demo pages driven in a browser: add, undo, add and test a source, blind check, check now.
- Container builds, starts healthy and saves to the mounted config folder when its owner
  matches the app's user.

## Not checked
- Any real AI service, search service or news page.
- Live prices together with the new features.
- Saving from Docker Desktop on a Mac.
- Whether the recommendations are any good. There is no evidence that they are.
- The acceptance timing (add an investment in under 3 minutes): yours to try.

## Limits
- Web search takes one request and reply shape (see README); a provider with another needs a
  small adapter.
- Some models reject `temperature` or `max_tokens`; the call then shows as failed.
- The spending figure is the app's own estimate from the prices you enter. Set a limit with the
  provider too.
- Keyword marks can miss events or match unrelated text.
