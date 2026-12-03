import os
import requests
import msal
import json
from pathlib import Path
from dotenv import load_dotenv
from datetime import datetime, timezone


load_dotenv()

#Azure Credentials

TENANT_ID = os.getenv("AZURE_TENANT_ID")
CLIENT_ID = os.getenv("AZURE_CLIENT_ID")
CLIENT_SECRET = os.getenv("AZURE_CLIENT_SECRET")


#Validating credentials and config token request
if not all([TENANT_ID, CLIENT_ID, CLIENT_SECRET]):
    raise SystemExit("Missing Azure credentials in .env")

AUTHORITY = f"https://login.microsoftonline.com/{TENANT_ID}"

SCOPES = ["https://graph.microsoft.com/.default"]

SNAPSHOT_FILE = Path(__file__).resolve().parent / "users_snapshot.json"


#event log location
EVENT_LOG = Path(__file__).resolve().parent / "identity_events.jsonl"

#reusable security event logging function
def log_security_event(event_type, user):
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "user_id": user.get("id"),
        "display_name": user.get("displayName"),
        "user_principal_name": user.get("userPrincipalName")
    }
    with open(EVENT_LOG, "a", encoding="utf-8") as file:
        file.write(json.dumps(event) + "\n")


# config microsoft entra id application

app = msal.ConfidentialClientApplication(
    client_id=CLIENT_ID,
    authority=AUTHORITY,
    client_credential=CLIENT_SECRET
)

#requesting access token

print("*] Requesting access token from Entra ID...")

result = app.acquire_token_for_client(scopes=SCOPES)

if "access_token" not in result:
    print("[!] Authentication failed")
    print(result.get("error"))
    print(result.get("error_description"))
    raise SystemExit(1)

print("[T] Authentication successful!")


# microsoft graph endpoint for directory users
GRAPH_URL = "https://graph.microsoft.com/v1.0/users"

#include access token in http authorization header
headers = {
    "Authorization": f"Bearer {result['access_token']}",
    "Accept": "application/json"
}

# send an authenticated get request

params = {
    "$select": "id,displayName,userPrincipalName,accountEnabled,userType"
}

response = requests.get(
    GRAPH_URL,
    headers=headers,
    params=params,
    timeout=20
)

print(f"Microsoft Graphs HTTP Status: {response.status_code}")


# Handle unsuccessful API requests
if response.status_code != 200:
    error = response.json().get("error", {})

    print(f"Graph Error Code: {error.get('code')}")
    print(f"Graph Error Message: {error.get('message')}")
    raise SystemExit(1)


# Extract user information
if response.status_code == 200:
    data = response.json()
    users = data.get("value", [])

    # Check for additional pages
    next_page = data.get("@odata.nextLink")
    print(f"Additional pages available: {bool(next_page)}")

    if next_page:
        raise SystemExit("Additional Graph pages exist; snapshot not saved.")

    print(f"[+] Retrieved {len(users)} users")

    for user in users:
        print(f"Name: {user.get('displayName')}")
        print(f"UPN: {user.get('userPrincipalName')}")
        print(f"ID: {user.get('id')}")
        print(f"Enabled: {user.get('accountEnabled')}")
        print(f"User Type: {user.get('userType')}")
        print("-------------------------")

    #determine whether this is the first execution
    is_first_run = not SNAPSHOT_FILE.exists()

    #load previous snapshot
    if not is_first_run:
        with open(SNAPSHOT_FILE, "r") as file:
            previous_users = json.load(file)
    else:
        previous_users = []

    print(f"[+] Previous snapshot contains {len(previous_users)} users")

    #index users by unique entra object IDs
    previous_by_id = {
        user["id"]: user for user in previous_users
    }

    current_by_id = {
        user["id"]: user for user in users
    }

    #detect newly appearing user accounts
    if is_first_run:
        print("[*] First execution: establishing directory baseline.")
    else:
        for user_id in current_by_id:
            if user_id not in previous_by_id:
                new_user = current_by_id[user_id]
                print(
                    f"[Alert] New Account detected:"
                    f"{new_user.get('displayName')}"
                )

                log_security_event("user_created", new_user)
    #detect account enablement and disablement

    for user_id in current_by_id:
        if user_id in previous_by_id:
            previous_enabled = previous_by_id[user_id].get("accountEnabled")
            current_enabled = current_by_id[user_id].get("accountEnabled")
            print(
                f"[DEBUG] {current_by_id[user_id].get('displayName')} | "
                f"Previous: {previous_enabled} | "
                f"Current: {current_enabled}"
            )
            if previous_enabled is True and current_enabled is False:
                print(
                    f"[ALERT] Account disabled: "
                    f"{current_by_id[user_id].get('displayName')}"
                )
                log_security_event("account_disabled", current_by_id[user_id])




            elif previous_enabled is False and current_enabled is True:
                print(
                    f"[ALERT] Account enabled: "
                    f"{current_by_id[user_id].get('displayName')}"
                )

                log_security_event("account_enabled", current_by_id[user_id])
    # Save current directory snapshot
    with open(SNAPSHOT_FILE, "w") as file:
        json.dump(users, file, indent=4)

    print(f"[+] Saved {len(users)} users to snapshot")
