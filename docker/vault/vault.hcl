ui = false
disable_mlock = true

storage "file" {
  path = "/vault/file"
}

listener "tcp" {
  address       = "0.0.0.0:8200"
  tls_cert_file = "/run/secrets/vault_server_cert"
  tls_key_file  = "/run/secrets/vault_server_key"
}

api_addr     = "https://vault:8200"
cluster_addr = "https://vault:8201"
