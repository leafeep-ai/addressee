# Security

## Reporting a vulnerability

Please do not open a public issue for a security problem. Report it privately through
[GitHub security advisories](https://github.com/leafeep-ai/addressee/security/advisories/new)
or by email to contact@leafeep.com. You will get a reply within five working days.

## What to keep in mind when using addressee

- **Chat messages are untrusted input.** The message text is placed in the prompt your
  judge sends to a model. addressee limits what a hostile message can achieve: the judge's
  reply is matched against the roster, and anything else is discarded. A message can at
  most change *which listed agent* is picked.
- **The picked agent still reads the message.** Whatever your agent does next with that
  text is outside this library. Treat it as untrusted there too.
- **addressee makes no network calls.** Any request to a model provider is made by the
  judge function you supply, with credentials you manage.

## Supported versions

The latest release receives security fixes.
