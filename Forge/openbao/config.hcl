# OpenBao for the fleet forge: single-node integrated (raft) storage, reachable
# only on host loopback and inside the compose network. Seals on every restart.
ui           = false
api_addr     = "http://127.0.0.1:8200"
cluster_addr = "http://127.0.0.1:8201"

storage "raft" {
  path    = "/openbao/file"
  node_id = "fleet-forge-1"
}

listener "tcp" {
  address     = "0.0.0.0:8200"
  tls_disable = true
}

# Every request and response, HMAC-protected, to the container log.
audit "file" "stdout" {
  description = "Audit log on stdout"
  options {
    file_path = "/dev/stdout"
  }
}
