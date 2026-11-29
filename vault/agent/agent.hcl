pid_file = "/tmp/vault-agent.pid"

vault {
  address = "https://vault:18200" #Address of the Vault server inside the Docker network
  ca_cert = "/vault/certs/ca.crt"
}

auto_auth {
  method "approle" {
    mount_path = "auth/approle"

    config = {
      role_id_file_path = "/tmp/vault-credentials/role_id"
      secret_id_file_path = "/tmp/vault-credentials/secret_id"
      remove_secret_id_file_after_reading = true
    }
  }
}

template {
  source      = "/vault/agent/database.tpl"
  destination = "/vault/secrets/database.env"
  perms       = "0640"
}
