resource "kubernetes_config_map_v1" "backend" {
  metadata {
    name      = "ai-engineering-api-config"
    namespace = "default"
  }

  data = {
    ENVIRONMENT = "local"
  }
}
