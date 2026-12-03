# Production deploy (backup)

How https://waurd.duckdns.org runs. These are copies of the files in `/opt/waurd`
on the server; the server is the source of truth.

## Layout on the server

```
/opt/waurd/
  compose.yml           Caddy, frontend, backend, MySQL, Redis
  Caddyfile             HTTPS for $DOMAIN; /api and /ws go to the backend, the rest to the frontend
  frontend.Dockerfile   production build of the SvelteKit app (swaps adapter-auto for adapter-node)
  make-env.sh           writes .env once, with passwords generated on the server
  .env                  not in git: DOMAIN, DB passwords, cookie and URL settings
  app/                  the code being served (a copy of the branch, no .git)
```

## First install

1. Point the DuckDNS name at the server's IP; ports 80 and 443 must be open.
2. Install Docker; on a 1 GB server add swap (2 GB is enough).
3. Copy this folder's files to `/opt/waurd` and the branch into `/opt/waurd/app`:
   `git archive <branch> | ssh <server> 'tar -x -C /opt/waurd/app'`
4. `sh make-env.sh`, then `sudo docker compose up -d --build`.

Migrations run when the backend starts, and Caddy gets the certificate by itself.

## Update

Replace `/opt/waurd/app` with the new code, then in `/opt/waurd`:

```
sudo docker compose up -d --build
```

The data (database, Redis, avatars, certificates) lives in Docker volumes and survives rebuilds.

## Notes

- One backend process only: live matches are kept in its memory.
- Email (2FA codes, password reset) and Google sign-in need `MAIL_*` and `GOOGLE_*`
  in `.env`, then `sudo docker compose up -d backend`.
- MySQL runs with a small buffer pool and no performance schema to fit in 1 GB.
