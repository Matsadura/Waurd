import os
import httpx


def load_vault_secrets() -> dict:
    vault_addr = os.environ["VAULT_ADDR"].rstrip("/")
    role_id = os.environ["VAULT_ROLE_ID"]
    secret_id = os.environ["VAULT_SECRET_ID"]
    ca_cert = os.environ["VAULT_CACERT"]

    with httpx.Client(verify=ca_cert, timeout=10.0) as client:
        login = client.post(
            f"{vault_addr}/v1/auth/approle/login",
            json={
                "role_id": role_id,
                "secret_id": secret_id,
            },
        )
        login.raise_for_status()

        token = login.json()["auth"]["client_token"]

        response = client.get(
            f"{vault_addr}/v1/kv/data/waurd/backend",
            headers={"X-Vault-Token": token},
        )
        response.raise_for_status()

    secrets = response.json()["data"]["data"]

    required_secrets = {
        "DB_USER_PASSWORD",
        "GOOGLE_CLIENT_SECRET",
    }

    missing_secrets = required_secrets - secrets.keys()

    if missing_secrets:
        raise ValueError(
            f"Missing required Vault secrets: {', '.join(sorted(missing_secrets))}"
        )

    return secrets
