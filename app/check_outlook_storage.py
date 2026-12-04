import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

def get_access_token(client_id, tenant_id, client_secret):
    url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    headers = {
        'Content-Type': 'application/x-www-form-urlencoded'
    }
    body = {
        'grant_type': 'client_credentials',
        'client_id': client_id,
        'client_secret': client_secret,
        'scope': 'https://graph.microsoft.com/.default'
    }
    response = requests.post(url, headers=headers, data=body)
    response.raise_for_status()
    return response.json()['access_token']

def check_storage(access_token, email):
    url = f"https://graph.microsoft.com/v1.0/users/{email}/mailFolders"
    headers = {
        'Authorization': f'Bearer {access_token}'
    }
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    folders = response.json()['value']
    
    total_size = sum(folder['sizeInBytes'] for folder in folders if 'sizeInBytes' in folder)  # This is in bytes
    total_size_mb = total_size / (1024 * 1024)  # Convert to megabytes
    return email, round(total_size_mb, 2)

def send_storage_report(results: list[tuple[str, float]]) -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / '.env', interpolate=False)
    sender = os.getenv('GMAIL_ACCOUNT', '').strip()
    password = os.getenv('GMAIL_APP_PASSWORD', '').strip()
    addresses = os.getenv('GMAIL_RECIPIENTS', '').strip()
    if not any((sender, password, addresses)):
        print('Gmail is not configured; saved CSV only.')
        return

    recipients = [address.strip() for address in addresses.split(',') if address.strip()]
    if not (sender and password and recipients):
        raise ValueError('Set GMAIL_ACCOUNT, GMAIL_APP_PASSWORD and GMAIL_RECIPIENTS to send the storage report.')

    message = EmailMessage()
    message['Subject'] = 'Outlook mailbox storage report'
    message['From'] = sender
    message['To'] = 'undisclosed-recipients:;'
    lines = [f'Outlook mailbox storage ({len(results)} accounts):', '']
    lines.extend(f'{email}: {size_mb:.2f} MB' for email, size_mb in results)
    message.set_content('\n'.join(lines))

    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=ssl.create_default_context(), timeout=30) as smtp:
        smtp.login(sender, password)
        refused = smtp.send_message(message, to_addrs=recipients)
    if refused:
        raise RuntimeError(f'Gmail refused {len(refused)} recipient(s); the storage CSV was saved.')
    print(f'Gmail accepted the storage report for {len(recipients)} recipient(s).')


def main():
    credentials = {}
    with open('credentials.txt', 'r') as file:
        for line in file:
            key, value = line.strip().split('=')
            credentials[key] = value

    access_token = get_access_token(credentials['ClientID'], credentials['TenantID'], credentials['ClientSecret'])
    accounts = pd.read_csv('accounts.csv')
    results = [check_storage(access_token, row['email']) for _, row in accounts.iterrows()]

    results_df = pd.DataFrame(results, columns=['Email', 'Total Size (MB)'])
    results_df.to_csv('outlook_storage.csv', index=False)
    send_storage_report(results)


if __name__ == '__main__':
    main()
