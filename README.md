# Outlook365-Action-By-Python
With AI help to check outlook office 365 mail usage and delete mail on demand by python and office365 API

## Email the storage report with Gmail

The storage check writes `app/outlook_storage.csv` first, then sends one plain-text
email listing each checked mailbox and its usage in MB. There is no attachment.
Report recipients are independent of the Outlook accounts being checked.

1. Prepare `app/accounts.csv` and `app/credentials.txt` using the
   [accounts sample](app/accounts.sample.csv) and [credentials sample](app/credentials.sample.txt).
2. From the project root, copy the [Gmail settings template](.env.example):

   ```sh
   cp -n .env.example .env
   chmod 600 .env
   ```

3. Edit `.env` locally. Use a Google [App Password](https://support.google.com/accounts/answer/185833)
   from an account with 2-Step Verification enabled, not the regular account password.

   ```dotenv
   GMAIL_ACCOUNT=your-account@gmail.com
   GMAIL_APP_PASSWORD=your-app-password-without-spaces
   GMAIL_RECIPIENTS=ops@example.com,alerts@example.com
   ```

The checker uses `smtp.gmail.com:465` with TLS. Recipients do not see each
other's addresses. Leave **all three values empty** to keep CSV-only mode.
Incomplete settings or an SMTP failure make the check exit with an error; the
CSV is retained. A failed Outlook check or CSV write does not send an old report.
The real `.env` is ignored by Git and excluded from the Docker build.

## Run the check

To run **only the storage check** once in Docker, without starting either scheduled job:

```sh
docker compose run --rm --build --no-deps outlook365-clean-python python check_outlook_storage.py
```

Compose mounts the root `.env` read-only; create it even for CSV-only mode.
To run locally instead, use a Python environment with the project dependencies:

```sh
cd app
python -m pip install -r requirements.txt
python check_outlook_storage.py
```

To enable the [cron schedule](docker/outlook.cron), run `docker compose up -d --build`.
**This enables both jobs:** capacity checks daily at 23:00 and mail deletion on
Fridays at 23:00, Hong Kong time. Job output goes to `app/logs/check_outlook_storage.log`
and `app/logs/delete_all_mails.log`, respectively.
