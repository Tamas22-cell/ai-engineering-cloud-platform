resource "kubernetes_service_v1" "backend" {
  metadata {
    name      = "ai-engineering-api"
    namespace = "default"
  }

  spec {
    selector = {
      app = "ai-engineering-api"
    }

    port {
      port        = 80
      target_port = "http"
      protocol    = "TCP"
    }

    type = "ClusterIP"
  }
}
